"""
Plain Gated SSM Model on XOR (no context gating)
Tests whether gated SSM memory alone can solve multi-cue XOR with higher capacity.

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
# Gated SSM Cell
# ============================================================
class GatedSSMCell(nn.Module):
    def __init__(self, state_dim, input_dim, threshold=0.5, seed=42):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold

        torch.manual_seed(seed)

        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, input_dim) * 0.1)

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
# Plain Gated SSM Model (no context gating)
# ============================================================
class PlainGatedSSMModel(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes

        torch.manual_seed(seed)

        # GNN Encoder
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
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
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        return self.cell.reset_state(batch_size, device)

    def forward(self, graph_list, state=None):
        batch_size = graph_list[0].node_features.size(0) if graph_list[0].node_features.dim() == 3 else 1
        device = graph_list[0].node_features.device

        if state is None:
            state = self.init_state(batch_size)

        for t, graph in enumerate(graph_list):
            x = graph.node_features
            if not x.is_contiguous():
                x = x.contiguous()
            edge_index = graph.edge_index

            h = torch.relu(self.W_in(x))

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

            cell_input = self.W_to_input(graph_repr)
            spikes, state = self.cell(cell_input, state)

        c, h_out = state
        predictions = self.readout(c)

        output = type('Output', (), {
            'predictions': predictions,
            'spiking_state': state,
            'continuous_state': c,
        })()
        return output, state


# ============================================================
# Data generators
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


def generate_xor_data_strong(num_nodes, num_samples, delay_steps, cue_strength=5.0, seed=42):
    """
    Multi-cue XOR with stronger cue signal.
    Label: 1 if exactly one cue channel is active, 0 if both or neither.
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
            x_cue[cue_node_a, 0] = cue_strength
        if cue_b_active:
            x_cue[cue_node_b, 1] = cue_strength
        x_cue[:, 2] = 1.0  # context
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


def generate_xor_data_two_cues(num_nodes, num_samples, delay_steps, seed=42):
    """
    Two separate cue timesteps (cue A then cue B), XOR of which channels had cues.
    More natural temporal XOR task.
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

        # Timestep 0: cue A
        x_a = torch.zeros(num_nodes, 4)
        if cue_a_active:
            x_a[cue_node_a, 0] = 5.0
        x_a[:, 2] = 1.0
        seq.append(x_a)

        # Timestep 1: blank
        seq.append(torch.zeros(num_nodes, 4))

        # Timestep 2: cue B
        x_b = torch.zeros(num_nodes, 4)
        if cue_b_active:
            x_b[cue_node_b, 1] = 5.0
        x_b[:, 2] = 1.0
        seq.append(x_b)

        # Remaining delay
        remaining = delay_steps - 3
        for _ in range(max(0, remaining)):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = 1.0
            seq.append(x_blank)

        # Response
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
# Training
# ============================================================
def train_eval_xor(model, features, targets, adjacency, num_nodes,
                    epochs=80, lr=1e-3, batch_size=16, seed=42, verbose=True):
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    seq_len = features.shape[1]

    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]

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
            state = model.init_state(bs)

            output, state = model(graph_list, state=state)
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
                state = model.init_state(bs)

                output, state = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history[-1], history


# ============================================================
# Run experiments
# ============================================================
def run_plain_gated_ssm_xor():
    results = []

    configs = [
        # (num_nodes, hidden_dim, state_dim, delay_steps, num_samples, epochs, data_fn, cue_strength)
        (30, 256, 256, 5, 120, 80, 'strong', 5.0),
        (30, 512, 512, 5, 120, 80, 'strong', 5.0),
        (30, 256, 256, 10, 120, 80, 'strong', 5.0),
        (30, 256, 256, 5, 120, 80, 'two_cues', None),
        (50, 256, 256, 5, 120, 80, 'strong', 5.0),
    ]

    for num_nodes, hidden_dim, state_dim, delay_steps, num_samples, epochs, data_fn, cue_strength in configs:
        print(f"\n{'='*70}")
        print(f"Plain Gated SSM XOR: {num_nodes} nodes, hidden={hidden_dim}, state={state_dim}, delay={delay_steps}, data={data_fn}")
        print(f"{'='*70}")

        if data_fn == 'strong':
            features, targets, adjacency = generate_xor_data_strong(
                num_nodes, num_samples, delay_steps, cue_strength=cue_strength, seed=42)
        else:
            features, targets, adjacency = generate_xor_data_two_cues(
                num_nodes, num_samples, delay_steps, seed=42)

        model = PlainGatedSSMModel(
            node_feat_dim=4, hidden_dim=hidden_dim, state_dim=state_dim,
            num_classes=2, threshold=0.5, seed=42,
        )

        best_acc, final_acc, history = train_eval_xor(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'num_nodes': num_nodes,
            'hidden_dim': hidden_dim,
            'state_dim': state_dim,
            'delay_steps': delay_steps,
            'data_fn': data_fn,
            'cue_strength': cue_strength,
            'num_samples': num_samples,
            'epochs': epochs,
            'best_acc': best_acc,
            'final_acc': final_acc,
        })

        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'plain_gated_ssm_xor.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("PLAIN GATED SSM XOR SUMMARY")
    print("="*70)
    print(f"{'Nodes':<8} {'Hidden':<8} {'State':<7} {'Delay':<7} {'Data':<10} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['num_nodes']:<8} {r['hidden_dim']:<8} {r['state_dim']:<7} "
              f"{r['delay_steps']:<7} {r['data_fn']:<10} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_plain_gated_ssm_xor()
    print("\nPlain Gated SSM XOR experiments complete.")