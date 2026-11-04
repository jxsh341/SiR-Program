"""
Reversal Learning: Proper protocol.

Train on mapping A until convergence, then switch to mapping B and measure
relearning speed. This tests whether the model can adapt to changed contingencies.

Two variants:
1. Standard BPTT (gated memory)
2. Gated memory with higher LR on second phase (faster adaptation)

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


def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    for i in range(num_nodes):
        A[i, (i + 1) % num_nodes] = 1.0
        A[(i + 1) % num_nodes, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_reversal_mapping_A(num_nodes, num_samples, delay_steps, seed=42):
    """Mapping A: channel 0 → class 0, channel 1 → class 1"""
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = cue_channel
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, cue_channel] = 2.0
        seq.append(x_cue)
        for _ in range(delay_steps):
            seq.append(torch.zeros(num_nodes, 3))
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_reversal_mapping_B(num_nodes, num_samples, delay_steps, seed=42):
    """Mapping B: channel 0 → class 1, channel 1 → class 0 (flipped)"""
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 1 - cue_channel
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, cue_channel] = 2.0
        seq.append(x_cue)
        for _ in range(delay_steps):
            seq.append(torch.zeros(num_nodes, 3))
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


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


class GatedModel(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.hidden_dim = hidden_dim
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)
        self.cell = GatedSSMCell(
            state_dim=state_dim, input_dim=hidden_dim,
            threshold=threshold, seed=seed
        )
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def init_state(self, batch_size=1):
        device = self.W_in.weight.device
        return self.cell.reset_state(batch_size, device)
    
    def forward(self, graph_list, state=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if state is None:
            state = self.init_state(batch_size)
        c, h_state = state
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            edge_index = gd.edge_index
            h = torch.relu(self.W_in(x_t))
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))
            num_nodes = x_t.size(1)
            agg = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
            for b in range(batch_size):
                agg[b].index_add_(0, dst, messages[b])
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            h = h + agg
            graph_repr = h.mean(dim=1)
            cell_input = self.W_to_input(graph_repr)
            spikes, (c, h_state) = self.cell(cell_input, (c, h_state))
        predictions = self.readout(c)
        output = type('Output', (), {'predictions': predictions})()
        return output, (c, h_state)


def train_phase(model, features, targets, adjacency, n_epochs, lr,
                num_nodes=30, batch_size=16, verbose=True):
    """Train for n_epochs on a single mapping. Returns (final_loss, final_acc)."""
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.CrossEntropyLoss()

    num_batches = (split + batch_size - 1) // batch_size

    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]
            state = model.init_state(bs)

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state = model(graph_list, state=state)
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        # Evaluate
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                state = model.init_state(bs)
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output, state = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        if verbose and (epoch % 10 == 0 or epoch == n_epochs - 1):
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return acc


def run_reversal_protocol(hidden_dim=128, state_dim=128, num_nodes=30,
                          delay_steps=5, num_samples_per_mapping=80,
                          phase_a_epochs=40, phase_b_epochs=40,
                          lr_a=1e-3, lr_b=1e-3, seed=42):
    """
    Reversal learning protocol:
    Phase A: Train on mapping A until convergence
    Phase B: Switch to mapping B, measure relearning speed
    
    Returns dict with phase A and phase B results.
    """
    # Generate data for both mappings
    features_A, targets_A, adjacency = generate_reversal_mapping_A(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed)
    features_B, targets_B, adjacency_B = generate_reversal_mapping_B(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed + 100)
    
    # Initialize model
    model = GatedModel(
        node_feat_dim=3, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=0.5, seed=seed,
    )
    
    results = {}
    
    print(f"  Phase A: Training on mapping A ({phase_a_epochs} epochs, lr={lr_a})")
    acc_a = train_phase(model, features_A, targets_A, adjacency,
                        phase_a_epochs, lr_a, num_nodes, batch_size=16,
                        verbose=True)
    results['phase_a_final_acc'] = acc_a
    print(f"  Phase A final acc: {acc_a:.4f}")
    
    # Phase B: Switch to mapping B
    print(f"  Phase B: Switching to mapping B ({phase_b_epochs} epochs, lr={lr_b})")
    
    # Track accuracy per epoch in phase B
    phase_b_accs = []
    split = int(0.8 * len(features_B))
    test_x_B = features_B[split:]
    test_y_B = targets_B[split:]
    seq_len = features_B.shape[1]
    edge_index = adjacency.nonzero().t().contiguous()
    
    for epoch in range(phase_b_epochs):
        model.train()
        num_batches = (split + 15) // 16
        for b in range(num_batches):
            start = b * 16
            end = min(start + 16, split)
            x_batch = features_B[start:end]
            y_batch = targets_B[start:end]
            bs = x_batch.shape[0]
            state = model.init_state(bs)
            
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state = model(graph_list, state=state)
            loss = nn.CrossEntropyLoss()(output.predictions, y_batch)
            
            optimizer = torch.optim.Adam(model.parameters(), lr=lr_b)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        
        # Evaluate on mapping B test set
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), 16):
                x_batch = test_x_B[b:b+16]
                y_batch = test_y_B[b:b+16]
                bs = x_batch.shape[0]
                state = model.init_state(bs)
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output, state = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        phase_b_accs.append(acc)
        
        if epoch % 10 == 0 or epoch == phase_b_epochs - 1:
            print(f"    Epoch {epoch:2d}: acc={acc:.4f}")
    
    results['phase_b_accs'] = phase_b_accs
    results['phase_b_final_acc'] = phase_b_accs[-1]
    results['phase_b_best_acc'] = max(phase_b_accs)
    results['phase_b_epochs_to_50pct'] = None
    for i, a in enumerate(phase_b_accs):
        if a >= 0.5:
            results['phase_b_epochs_to_50pct'] = i
            break
    
    # Also test: does it still remember mapping A?
    print(f"  Phase A retention: Testing on mapping A after phase B")
    split_A = int(0.8 * len(features_A))
    test_x_A = features_A[split_A:]
    test_y_A = targets_A[split_A:]
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), 16):
            x_batch = test_x_A[b:b+16]
            y_batch = test_y_A[b:b+16]
            bs = x_batch.shape[0]
            state = model.init_state(bs)
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output, state = model(graph_list, state=state)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention_acc'] = acc_a_retention
    print(f"  Phase A retention acc: {acc_a_retention:.4f}")
    
    return results


def run_reversal_experiments():
    results = []
    
    configs = [
        # (hidden, state, lr_a, lr_b)
        (128, 128, 1e-3, 1e-3),    # same LR
        (128, 128, 1e-3, 5e-3),    # faster LR on phase B
        (128, 128, 1e-3, 1e-2),    # much faster LR on phase B
        (256, 256, 1e-3, 1e-3),    # larger model
    ]
    
    for hidden, state, lr_a, lr_b in configs:
        print(f"\n{'=' * 70}")
        print(f"Reversal: hidden={hidden} state={state} lr_A={lr_a} lr_B={lr_b}")
        print(f"{'=' * 70}")
        
        result = run_reversal_protocol(
            hidden_dim=hidden, state_dim=state,
            num_nodes=30, delay_steps=5,
            num_samples_per_mapping=80,
            phase_a_epochs=40, phase_b_epochs=40,
            lr_a=lr_a, lr_b=lr_b, seed=42,
        )
        
        result['hidden_dim'] = hidden
        result['state_dim'] = state
        result['lr_a'] = lr_a
        result['lr_b'] = lr_b
        results.append(result)
        
        print(f"\n  SUMMARY:")
        print(f"    Phase A final acc: {result['phase_a_final_acc']:.4f}")
        print(f"    Phase B final acc: {result['phase_b_final_acc']:.4f}")
        print(f"    Phase B best acc: {result['phase_b_best_acc']:.4f}")
        print(f"    Phase A retention: {result['phase_a_retention_acc']:.4f}")
        print(f"    Epochs to 50% in phase B: {result['phase_b_epochs_to_50pct']}")
    
    # Save
    results_path = os.path.join(RESULTS_DIR, 'reversal_protocol.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "=" * 70)
    print("REVERSAL PROTOCOL SUMMARY")
    print("=" * 70)
    print(f"{'Hidden':<8} {'State':<7} {'LR_A':<8} {'LR_B':<8} {'PhaseA':<8} {'PhaseB':<8} {'Retention':<10} {'To50%':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['hidden_dim']:<8} {r['state_dim']:<7} {r['lr_a']:<8} {r['lr_b']:<8} "
              f"{r['phase_a_final_acc']:<8.4f} {r['phase_b_final_acc']:<8.4f} "
              f"{r['phase_a_retention_acc']:<10.4f} {str(r['phase_b_epochs_to_50pct']):<8}")
    
    return results


if __name__ == "__main__":
    results = run_reversal_experiments()
    print("\nReversal protocol experiments complete.")