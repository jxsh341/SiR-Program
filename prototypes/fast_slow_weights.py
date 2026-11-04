"""
Fast/Slow Weights Architecture.

Core hypothesis: Local plasticity updates fast recurrent weights (quick adaptation),
while BPTT trains slow encoder/readout weights (stable long-term mapping).

This directly tests whether local plasticity has a role in reversal learning
and catastrophic forgetting prevention.

Tests:
1. Fast weights (LP) + Slow weights (BPTT) on reversal learning
2. Measure catastrophic forgetting and relearning speed
3. Compare against pure BPTT baseline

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


# ============================================================
# Channel-based reversal data
# ============================================================
def generate_reversal_mapping_A(num_nodes, num_samples, delay_steps, seed=42):
    """Mapping A: channel 0 → class 0, channel 1 → class 1"""
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        label = cue_channel
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        cue_node = torch.randint(0, num_nodes, (1,)).item()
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
        label = 1 - cue_channel
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        cue_node = torch.randint(0, num_nodes, (1,)).item()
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


# ============================================================
# Fast/Slow Gated Model
# ============================================================
class FastSlowGatedModel(nn.Module):
    """
    Two-timescale weight system:
    
    SLOW weights (trained by BPTT):
    - GNN encoder (W_in, W_msg)
    - Readout head
    - Base SSM decay (A_base)
    
    FAST weights (updated by local plasticity only, no BPTT):
    - Recurrent gating weights (W_f, W_i, W_o, W_c in the gated cell)
    - Input gain
    
    The fast weights adapt quickly to new contingencies (mapping B),
    while slow weights maintain the stable mapping (mapping A).
    """
    
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42, lp_lr=1e-3):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        self.threshold = threshold
        self.lp_lr = lp_lr
        
        torch.manual_seed(seed)
        
        # SLOW weights - BPTT trained
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, hidden_dim) * 0.1)
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )
        
        # FAST weights - local plasticity only (no BPTT gradients)
        self.W_f = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_i = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_o = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_c = nn.Linear(hidden_dim + state_dim, state_dim)
        self.input_gain = nn.Parameter(torch.tensor(1.0), requires_grad=False)
        
        # Mark fast weights so we can exclude them from BPTT
        self._fast_weight_names = ['W_f', 'W_i', 'W_o', 'W_c', 'input_gain']
    
    def init_state(self, batch_size=1):
        device = self.W_in.weight.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),
            torch.zeros(batch_size, self.state_dim, device=device),
        )
    
    def get_slow_params(self):
        """Return parameters trained by BPTT (exclude fast weights)."""
        fast_params = set()
        for name in self._fast_weight_names:
            module = getattr(self, name, None)
            if module is not None and hasattr(module, 'parameters'):
                for p in module.parameters():
                    fast_params.add(id(p))
            elif isinstance(module, nn.Parameter):
                fast_params.add(id(module))
        
        slow_params = []
        for p in self.parameters():
            if id(p) not in fast_params:
                slow_params.append(p)
        return slow_params
    
    def forward(self, graph_list, state=None):
        """
        Forward pass. Returns (output, state, activity_traces).
        activity_traces: list of dicts with pre/post activity for each timestep,
        used by local plasticity after backward.
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if state is None:
            state = self.init_state(batch_size)
        c, h_state = state
        
        activity_traces = []
        
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            edge_index = gd.edge_index
            
            # GNN encoding (SLOW weights)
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
            
            # Gated cell (FAST weights)
            combined = torch.cat([cell_input, h_state], dim=-1)
            f = torch.sigmoid(self.W_f(combined))
            i = torch.sigmoid(self.W_i(combined))
            o = torch.sigmoid(self.W_o(combined))
            g = torch.tanh(self.W_c(combined))
            
            # Capture activity traces for LP (detached copies)
            activity_traces.append({
                'pre': combined.detach(),
                'post_f': f.detach(),
                'post_i': i.detach(),
                'post_o': o.detach(),
                'post_c': g.detach(),
            })
            
            new_c = f * c + i * g
            new_c = self.A_base.unsqueeze(0) * new_c + torch.matmul(cell_input, self.B.t())
            new_h = o * torch.tanh(new_c)
            
            # Spike generation
            s_hard = (new_h >= self.threshold).float()
            if self.training:
                x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
                s_soft = x_sig
                spikes = s_soft + (s_hard - s_soft).detach()
            else:
                spikes = s_hard
            new_h = new_h - spikes * (self.threshold - 0.1)
            
            c, h_state = new_c, new_h
        
        predictions = self.readout(c)
        output = type('Output', (), {'predictions': predictions})()
        return output, (c, h_state), activity_traces
    
    def apply_local_plasticity(self, activity_traces, lp_lr=1e-3):
        """
        Apply Hebbian local plasticity to fast weights.
        Called AFTER backward+optimizer.step() in the training loop.
        
        Update rule: delta_W = -lp_lr * E[pre_outer_post]
        (Hebbian: strengthen co-active pre-post pairs)
        """
        with torch.no_grad():
            for trace in activity_traces:
                pre = trace['pre']  # [batch, pre_dim]
                
                gates = {
                    'W_f': trace['post_f'],
                    'W_i': trace['post_i'],
                    'W_o': trace['post_o'],
                    'W_c': trace['post_c'],
                }
                
                for weight_name, post in gates.items():
                    W = getattr(self, weight_name)
                    pre_outer_post = torch.matmul(
                        pre.unsqueeze(-1),    # [batch, pre_dim, 1]
                        post.unsqueeze(-2),   # [batch, 1, post_dim]
                    )  # [batch, pre_dim, post_dim]
                    delta_W = lp_lr * pre_outer_post.mean(dim=0).t()
                    W.weight.add_(-delta_W)


# ============================================================
# Training: BPTT on slow weights only
# ============================================================
def train_phase(model, features, targets, adjacency, n_epochs, lr,
                num_nodes=30, batch_size=16, verbose=True,
                apply_lp=False, phase_name="train"):
    """Train for n_epochs using BPTT on slow weights only."""
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.get_slow_params(), lr=lr)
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
            
            output, state, activity_traces = model(graph_list, state=state)
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            # Apply LP to fast weights after backward
            if apply_lp:
                model.apply_local_plasticity(activity_traces, lp_lr=lp_lr)
            epoch_losses.append(loss.item())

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
                output, state, _ = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        if verbose and (epoch % 10 == 0 or epoch == n_epochs - 1):
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    {phase_name} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return acc


def run_fast_slow_reversal(hidden_dim=128, state_dim=128, num_nodes=30,
                           delay_steps=5, num_samples_per_mapping=80,
                           phase_a_epochs=40, phase_b_epochs=40,
                           lr_a=1e-3, lr_b=1e-3, lp_lr=1e-3,
                           use_lp_phase_b=False, seed=42):
    """
    Reversal learning with fast/slow weights.
    
    Phase A: Train on mapping A (BPTT on slow weights, optional LP on fast)
    Phase B: Switch to mapping B
    
    If use_lp_phase_b=True, fast weights are updated by local plasticity
    during phase B, allowing quick adaptation without changing slow weights.
    """
    features_A, targets_A, adjacency = generate_reversal_mapping_A(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed)
    features_B, targets_B, adjacency_B = generate_reversal_mapping_B(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed + 100)
    
    model = FastSlowGatedModel(
        node_feat_dim=3, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=0.5, seed=seed, lp_lr=lp_lr,
    )
    
    results = {}
    
    print(f"  Phase A: Mapping A ({phase_a_epochs} epochs, lr={lr_a}, LP={use_lp_phase_b})")
    acc_a = train_phase(model, features_A, targets_A, adjacency,
                        phase_a_epochs, lr_a, num_nodes, batch_size=16,
                        verbose=True, apply_lp=False, phase_name="Phase A")
    results['phase_a_final_acc'] = acc_a
    
    # Phase B: Switch to mapping B
    print(f"  Phase B: Mapping B ({phase_b_epochs} epochs, lr={lr_b}, LP={use_lp_phase_b})")
    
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
            
            output, state, activity_traces = model(graph_list, state=state)
            loss = nn.CrossEntropyLoss()(output.predictions, y_batch)
            
            # BPTT only on slow weights
            optimizer = torch.optim.Adam(model.get_slow_params(), lr=lr_b)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            if use_lp_phase_b:
                model.apply_local_plasticity(activity_traces, lp_lr=lp_lr)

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
                output, state, _ = model(graph_list, state=state)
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
    
    # Retention of mapping A after phase B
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
            output, state, _ = model(graph_list, state=state)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention_acc'] = acc_a_retention
    print(f"  Phase A retention acc: {acc_a_retention:.4f}")
    
    return results


def run_fast_slow_experiments():
    results = []
    
    configs = [
        # (hidden, state, lr_a, lr_b, lp_lr, use_lp_phase_b, label)
        (128, 128, 1e-3, 1e-3, 1e-3, False,  "BPTT_only"),
        (128, 128, 1e-3, 1e-3, 1e-3, True,   "LP_on_fast_B"),
        (128, 128, 1e-3, 5e-3, 1e-3, True,   "LP+fastLR_B"),
        (256, 256, 1e-3, 1e-3, 1e-3, False,  "Large_BPTT_only"),
        (256, 256, 1e-3, 1e-3, 1e-3, True,   "Large_LP_on_fast_B"),
    ]
    
    for hidden, state, lr_a, lr_b, lp_lr, use_lp, label in configs:
        print(f"\n{'=' * 70}")
        print(f"Fast/Slow Reversal: {label}")
        print(f"  hidden={hidden} state={state} lr_A={lr_a} lr_B={lr_b} lp_lr={lp_lr} use_LP={use_lp}")
        print(f"{'=' * 70}")
        
        result = run_fast_slow_reversal(
            hidden_dim=hidden, state_dim=state,
            num_nodes=30, delay_steps=5,
            num_samples_per_mapping=80,
            phase_a_epochs=40, phase_b_epochs=40,
            lr_a=lr_a, lr_b=lr_b, lp_lr=lp_lr,
            use_lp_phase_b=use_lp, seed=42,
        )
        
        result['hidden_dim'] = hidden
        result['state_dim'] = state
        result['lr_a'] = lr_a
        result['lr_b'] = lr_b
        result['lp_lr'] = lp_lr
        result['use_lp_phase_b'] = use_lp
        result['label'] = label
        results.append(result)
        
        print(f"\n  SUMMARY ({label}):")
        print(f"    Phase A final: {result['phase_a_final_acc']:.4f}")
        print(f"    Phase B final: {result['phase_b_final_acc']:.4f}")
        print(f"    Phase B best: {result['phase_b_best_acc']:.4f}")
        print(f"    Phase A retention: {result['phase_a_retention_acc']:.4f}")
        print(f"    Epochs to 50%: {result['phase_b_epochs_to_50pct']}")
    
    results_path = os.path.join(RESULTS_DIR, 'fast_slow_weights.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "=" * 70)
    print("FAST/SLOW WEIGHTS SUMMARY")
    print("=" * 70)
    print(f"{'Label':<20} {'PhaseA':<8} {'PhaseB':<8} {'BestB':<8} {'Retention':<10} {'To50%':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['label']:<20} {r['phase_a_final_acc']:<8.4f} {r['phase_b_final_acc']:<8.4f} "
              f"{r['phase_b_best_acc']:<8.4f} {r['phase_a_retention_acc']:<10.4f} "
              f"{str(r['phase_b_epochs_to_50pct']):<8}")
    
    return results


if __name__ == "__main__":
    results = run_fast_slow_experiments()
    print("\nFast/slow weights experiments complete.")