"""
Context-Gated Hybrid + Gated SSM Memory
Combines:
- Context-gated networks: two independent sub-networks per mapping + context gate (solves stability-plasticity)
- Gated SSM memory: LSTM-style gates on cell state (solves working memory/long delay)
- Tested on XOR with higher capacity

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# Gated SSM Cell (from gated_memory.py)
# ============================================================
class GatedSSMCell(nn.Module):
    """SSM cell with LSTM-style gates on cell state."""

    def __init__(self, state_dim, input_dim, threshold=0.5, seed=42):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold

        torch.manual_seed(seed)

        # Base SSM transition (fixed, slow decay)
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, input_dim) * 0.1)

        # Gating networks (all trainable)
        self.W_f = nn.Linear(input_dim + state_dim, state_dim)
        self.W_i = nn.Linear(input_dim + state_dim, state_dim)
        self.W_o = nn.Linear(input_dim + state_dim, state_dim)
        self.W_c = nn.Linear(input_dim + state_dim, state_dim)

        self.input_gain = nn.Parameter(torch.tensor(1.0))

    def reset_state(self, batch_size=1, device=None):
        device = device or self.A_base.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),
            torch.zeros(batch_size, self.state_dim, device=device),
        )

    def forward(self, input_current, state):
        c, h = state
        I = input_current * self.input_gain
        combined = torch.cat([I, h], dim=-1)

        f = torch.sigmoid(self.W_f(combined))
        i = torch.sigmoid(self.W_i(combined))
        o = torch.sigmoid(self.W_o(combined))
        g = torch.tanh(self.W_c(combined))

        new_c = f * c + i * g
        new_c = self.A_base.unsqueeze(0) * new_c + torch.matmul(I, self.B.t())
        new_h = o * torch.tanh(new_c)

        s_hard = (new_h >= self.threshold).float()
        if self.training:
            x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
            s_soft = x_sig
            spikes = s_soft + (s_hard - s_soft).detach()
        else:
            spikes = s_hard

        new_h = new_h - spikes * (self.threshold - 0.1)

        return spikes, (new_c, new_h)


# ============================================================
# Context-Gated + Gated SSM Sub-Network
# ============================================================
class ContextGatedGatedSSMSubNetwork(nn.Module):
    """Single sub-network: GNN encoder -> Gated SSM cell -> readout."""

    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        torch.manual_seed(seed)

        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes

        # GNN Encoder
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # Project graph repr -> cell input
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)

        # Gated SSM cell
        self.cell = GatedSSMCell(
            state_dim=state_dim, input_dim=hidden_dim,
            threshold=threshold, seed=seed,
        )

        # Readout from cell state
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        return self.cell.reset_state(batch_size, device)

    def forward(self, graph, state=None):
        batch_size = graph.node_features.size(0) if graph.node_features.dim() == 3 else 1
        device = graph.node_features.device

        if state is None:
            state = self.init_state(batch_size)

        x = graph.node_features
        if not x.is_contiguous():
            x = x.contiguous()
        edge_index = graph.edge_index

        # Node-level encoding
        h = torch.relu(self.W_in(x))

        # Message passing
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))

        num_nodes = x.size(1)
        agg = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg

        h = h + agg
        graph_repr = h.mean(dim=1)

        # Project to cell input
        cell_input = self.W_to_input(graph_repr)

        # Gated cell forward
        spikes, new_state = self.cell(cell_input, state)

        # Readout from cell state
        c, h_out = new_state
        predictions = self.readout(c)

        output = type('Output', (), {
            'predictions': predictions,
            'spiking_state': new_state,
            'continuous_state': c,
        })()
        return output, new_state


# ============================================================
# Context-Gated + Gated SSM Hybrid Model
# ============================================================
class ContextGatedGatedSSMHybrid(nn.Module):
    """
    Two independent ContextGatedGatedSSMSubNetworks (one per mapping) + context gate.
    
    Network A: trained on mapping A (context=1.0), frozen during phase B
    Network B: trained on mapping B (context=0.0), frozen during phase A
    Context gate: learns to select network based on context channel value
    
    Each sub-network has a gated SSM cell for working memory.
    """

    def __init__(self, node_feat_dim=4, hidden_dim=256, state_dim=256,
                 num_classes=2, threshold=0.5, seed=42):
        super().__init__()

        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes

        # Two independent sub-networks
        self.net_A = ContextGatedGatedSSMSubNetwork(
            node_feat_dim, hidden_dim, state_dim, num_classes,
            threshold=threshold, seed=seed,
        )
        self.net_B = ContextGatedGatedSSMSubNetwork(
            node_feat_dim, hidden_dim, state_dim, num_classes,
            threshold=threshold, seed=seed + 1,
        )

        # Context gate: learns to select network based on context channel
        self.context_gate = nn.Sequential(
            nn.Linear(1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
            nn.Softmax(dim=-1),
        )

    def freeze_net_A(self):
        for p in self.net_A.parameters():
            p.requires_grad = False

    def unfreeze_net_A(self):
        for p in self.net_A.parameters():
            p.requires_grad = True

    def freeze_net_B(self):
        for p in self.net_B.parameters():
            p.requires_grad = False

    def unfreeze_net_B(self):
        for p in self.net_B.parameters():
            p.requires_grad = True

    def forward(self, graph_list, context_val=1.0, active_network=None,
                state_A=None, state_B=None):
        """
        graph_list: list of GraphData per timestep
        context_val: 1.0 for mapping A, 0.0 for mapping B
        active_network: 'A', 'B', or None (use learned context gate)
        Returns: predictions, new_states
        """
        batch_size = graph_list[0].node_features.size(0) if graph_list[0].node_features.dim() == 3 else 1
        device = graph_list[0].node_features.device

        if state_A is None:
            state_A = self.net_A.init_state(batch_size)
        if state_B is None:
            state_B = self.net_B.init_state(batch_size)

        # Process ALL timesteps, carrying gated SSM state through time
        last_out_A = None
        last_out_B = None
        for t, graph in enumerate(graph_list):
            out_A, state_A = self.net_A(graph, state_A)
            out_B, state_B = self.net_B(graph, state_B)
            last_out_A = out_A
            last_out_B = out_B

        pred_A = last_out_A.predictions
        pred_B = last_out_B.predictions

        # Context gate selection
        if active_network == 'A':
            gate_A = torch.ones(batch_size, 1, device=device)
            gate_B = torch.zeros(batch_size, 1, device=device)
        elif active_network == 'B':
            gate_A = torch.zeros(batch_size, 1, device=device)
            gate_B = torch.ones(batch_size, 1, device=device)
        else:
            context_tensor = torch.full((batch_size, 1), context_val, device=device)
            gates = self.context_gate(context_tensor)
            gate_A = gates[:, 0:1]
            gate_B = gates[:, 1:2]

        predictions = gate_A * pred_A + gate_B * pred_B

        output = type('Output', (), {
            'predictions': predictions,
            'gate_A': gate_A,
            'gate_B': gate_B,
            'pred_A': pred_A,
            'pred_B': pred_B,
            'state_A': state_A,
            'state_B': state_B,
        })()
        return output


# ============================================================
# Data generators for XOR (higher capacity test)
# ============================================================
def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    k = 4
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            A[i, (i + j) % num_nodes] = 1.0
            A[i, (i - j) % num_nodes] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_xor_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Multi-cue XOR: two cues on different channels, label = XOR of which channels.
    Features: channel 0 (cue A), channel 1 (cue B), channel 2 (context=1), channel 3 (response)
    Label: 1 if exactly one cue is active, 0 if both or neither.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_a_active = torch.randint(0, 2, (1,)).item()
        cue_b_active = torch.randint(0, 2, (1,)).item()
        label = int(cue_a_active != cue_b_active)

        cue_node_a = torch.randint(0, num_nodes, (1,)).item()
        cue_node_b = torch.randint(0, num_nodes, (1,)).item()
        seq = []

        x_cue = torch.zeros(num_nodes, 4)
        if cue_a_active:
            x_cue[cue_node_a, 0] = 2.0
        if cue_b_active:
            x_cue[cue_node_b, 1] = 2.0
        x_cue[:, 2] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 2] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def build_graph_list(x_batch, edge_index):
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


# ============================================================
# Training: Phase A (train net_A, freeze net_B) then Phase B (train net_B, freeze net_A)
# ============================================================
def train_eval_xor(model, features_A, targets_A, features_B, targets_B,
                    adjacency, num_nodes, delay_steps,
                    epochs=60, lr=1e-3, batch_size=16, seed=42, verbose=True):
    """
    Train context-gated gated-SSM hybrid on reversal task (needed for XOR context).
    For XOR itself, we train on both mappings combined since XOR is symmetric.
    """
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    seq_len = features_A.shape[1]

    # For XOR: combine both mappings since XOR is symmetric (same labels regardless of context)
    # But we still use context gating to test if it helps
    all_features = torch.cat([features_A, features_B], dim=0)
    all_targets = torch.cat([targets_A, targets_B], dim=0)
    split = int(0.8 * len(all_features))
    train_x, train_y = all_features[:split], all_targets[:split]
    test_x, test_y = all_features[split:], all_targets[split:]

    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_acc = 0.0
    history = []

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=1.0, active_network=None,
                          state_A=state_A, state_B=state_B)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state_A = model.net_A.init_state(bs)
                state_B = model.net_B.init_state(bs)
                output = model(graph_list, context_val=1.0, active_network=None,
                              state_A=state_A, state_B=state_B)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history


# ============================================================
# Run XOR with higher capacity
# ============================================================
def run_xor_higher_capacity():
    results = []

    configs = [
        # (num_nodes, hidden_dim, state_dim, delay_steps, num_samples, epochs)
        (30, 256, 256, 5, 120, 80),
        (30, 512, 512, 5, 120, 80),
        (30, 256, 256, 10, 120, 80),
        (50, 256, 256, 5, 120, 80),
    ]

    for num_nodes, hidden_dim, state_dim, delay_steps, num_samples, epochs in configs:
        print(f"\n{'='*70}")
        print(f"XOR Higher Capacity: {num_nodes} nodes, hidden={hidden_dim}, state={state_dim}, delay={delay_steps}")
        print(f"{'='*70}")

        features_A, targets_A, adjacency = generate_xor_data(num_nodes, num_samples, delay_steps, seed=42)
        features_B, targets_B, _ = generate_xor_data(num_nodes, num_samples, delay_steps, seed=100)

        model = ContextGatedGatedSSMHybrid(
            node_feat_dim=4, hidden_dim=hidden_dim, state_dim=state_dim,
            num_classes=2, threshold=0.5, seed=42,
        )

        best_acc, history = train_eval_xor(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, delay_steps,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'num_nodes': num_nodes,
            'hidden_dim': hidden_dim,
            'state_dim': state_dim,
            'delay_steps': delay_steps,
            'num_samples': num_samples,
            'epochs': epochs,
            'best_acc': best_acc,
            'final_acc': history[-1],
        })

        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={history[-1]:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'xor_higher_capacity.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("XOR HIGHER CAPACITY SUMMARY")
    print("="*70)
    print(f"{'Nodes':<8} {'Hidden':<8} {'State':<7} {'Delay':<7} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['num_nodes']:<8} {r['hidden_dim']:<8} {r['state_dim']:<7} "
              f"{r['delay_steps']:<7} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_xor_higher_capacity()
    print("\nXOR higher capacity experiments complete.")