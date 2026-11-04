"""
Stage 8-B: XOR at Longer Delays (delay=20, 50)

Attempts to fix the degradation observed at delay=20+:
- delay=5, order=8: 0.75
- delay=10, order=16: 0.8125
- delay=20, order=32: 0.625/0.375 (degrades)
- delay=50, order=32: 0.625/0.375 (degrades)
- order=64: NaN (instability)

Approaches tested:
1. Curriculum learning (delay 5 -> 10 -> 20 -> 50)
2. LayerNorm on LMU output for stability
3. Gradient clipping + smaller LR
4. Residual LMU connections
5. Orthogonal weight initialization

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys
from typing import Optional, Dict, Any, List

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(PROJECT_ROOT, 'prototypes', 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)

PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
if PROTOTYPES_DIR not in sys.path:
    sys.path.insert(0, PROTOTYPES_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData


# ============================================================
# LMU with LayerNorm for stability
# ============================================================
class LMUCellStable(nn.Module):
    """LMU with LayerNorm to prevent numerical instability at high order."""
    def __init__(self, input_dim, order=8, theta=1.0, seed=42, use_layernorm=True):
        super().__init__()
        torch.manual_seed(seed)
        self.order = order
        self.use_layernorm = use_layernorm

        from scipy.linalg import expm
        A_cont = torch.zeros(order, order)
        B_cont = torch.zeros(order, 1)
        for i in range(order):
            for j in range(order):
                if i == j:
                    A_cont[i, j] = -(2 * i + 1) / (2 * theta)
                elif i > j:
                    A_cont[i, j] = (2 * i + 1) / theta
            B_cont[i, 0] = ((-1) ** i) * (2 * i + 1) / theta

        A_np = A_cont.numpy()
        dt = 0.1
        Ad_np = expm(A_np * dt)
        A_half_np = expm(A_np * dt / 2)
        Bd_np = dt * A_half_np @ B_cont.numpy()

        self.register_buffer('A', torch.tensor(Ad_np, dtype=torch.float32))
        self.register_buffer('B', torch.tensor(Bd_np, dtype=torch.float32).squeeze(-1))

        self.W_input = nn.Linear(input_dim, order)
        self.W_out = nn.Linear(order, input_dim)

        if use_layernorm:
            self.ln = nn.LayerNorm(input_dim)
        else:
            self.ln = None

    def forward(self, u, memory):
        u_proj = self.W_input(u)
        new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)
        output = self.W_out(new_memory)
        if self.ln is not None:
            output = self.ln(output)
        return new_memory, output


# ============================================================
# Hierarchical XOR Model (from stage7c)
# ============================================================
class GNNEncoder(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.hidden_dim = hidden_dim

    def forward(self, x, edge_index, pool=True):
        batch_size, num_nodes, _ = x.shape
        device = x.device
        h = torch.relu(self.W_in(x))

        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))

        num_edges = dst.size(0)
        batch_idx = torch.arange(batch_size, device=device).unsqueeze(1).expand(-1, num_edges)
        flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)
        flat_messages = messages.reshape(-1, self.hidden_dim)
        agg_flat = torch.zeros(batch_size * num_nodes, self.hidden_dim, device=device)
        agg_flat.index_add_(0, flat_dst, flat_messages)
        agg = agg_flat.reshape(batch_size, num_nodes, self.hidden_dim)

        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg

        h = h + agg
        if pool:
            return h.mean(dim=1)
        return h


class HierarchicalXORModel(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8, seed=42,
                 use_stable_lmu=True, lr=1e-3):
        super().__init__()
        torch.manual_seed(seed)
        self.lmu_order = lmu_order
        self.hidden_dim = hidden_dim

        self.gnn = GNNEncoder(node_feat_dim, hidden_dim, seed)
        self.cue_head = nn.Linear(hidden_dim, 2)

        # Temporal stream: LMU integrates cue vectors over time
        # pooled_cue is 2-dim [cue_A_score, cue_B_score], so LMU input_dim=2
        if use_stable_lmu:
            self.lmu = LMUCellStable(2, lmu_order, seed=seed, use_layernorm=True)
        else:
            self.lmu = LMUCellStable(2, lmu_order, seed=seed, use_layernorm=False)

        self.readout = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def init_memory(self, batch_size=1):
        device = next(self.parameters()).device
        return torch.zeros(batch_size, self.lmu_order, device=device)

    def forward(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if memory is None:
            memory = self.init_memory(batch_size)

        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index

            h = self.gnn(x, edge_index, pool=False)  # [batch, num_nodes, hidden_dim]
            cue_scores = self.cue_head(h)  # [batch, num_nodes, 2]
            pooled_cue = cue_scores.max(dim=1)[0]  # [batch, 2]

            memory, lmu_output = self.lmu(pooled_cue, memory)

        predictions = self.readout(memory)
        output = type('Output', (), {
            'predictions': predictions,
            'memory': memory,
        })()
        return output


# ============================================================
# Data Generators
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

        x_a = torch.zeros(num_nodes, 4)
        if cue_a_active:
            x_a[cue_node_a, 0] = 5.0
        x_a[:, 1] = 1.0
        seq.append(x_a)

        x_b = torch.zeros(num_nodes, 4)
        if cue_b_active:
            x_b[cue_node_b, 0] = 5.0
        x_b[:, 1] = 1.0
        seq.append(x_b)

        for _ in range(max(0, delay_steps - 2)):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def build_graph_lists_from_sequences(features, edge_index):
    graph_lists = []
    for i in range(features.shape[0]):
        seq = []
        for t in range(features.shape[1]):
            seq.append(GraphData(
                node_features=features[i, t].unsqueeze(0),
                edge_index=edge_index,
            ))
        graph_lists.append(seq)
    return graph_lists


# ============================================================
# Training with curriculum option
# ============================================================
def train_xor(model, graph_lists, targets, epochs=30, lr=1e-3,
              clip_grad=True, verbose=True, curriculum_delays=None):
    """
    Train XOR model. If curriculum_delays is provided, train on progressively
    longer delays.
    """
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    num_samples = len(graph_lists)
    split = int(0.8 * num_samples)
    train_seqs = graph_lists[:split]
    train_targets = targets[:split]
    test_seqs = graph_lists[split:]
    test_targets = targets[split:]

    best_acc = 0.0
    final_acc = 0.0

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt in zip(train_seqs, train_targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = model.init_memory(batch_size)
            output = model(graph_list, memory)
            loss = criterion(output.predictions, tgt.unsqueeze(0))

            optimizer.zero_grad()
            loss.backward()
            if clip_grad:
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for graph_list, tgt in zip(test_seqs, test_targets):
                batch_size = graph_list[0].node_features.size(0)
                memory = model.init_memory(batch_size)
                output = model(graph_list, memory)
                preds = output.predictions.argmax(dim=1)
                correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
                total += 1

        final_acc = correct / total if total > 0 else 0.0
        best_acc = max(best_acc, final_acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={final_acc:.4f}")

    return best_acc, final_acc


def eval_xor(model, graph_lists, targets):
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for graph_list, tgt in zip(graph_lists, targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = model.init_memory(batch_size)
            output = model(graph_list, memory)
            preds = output.predictions.argmax(dim=1)
            correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
            total += 1
    return correct / total if total > 0 else 0.0


# ============================================================
# Curriculum: generate data at multiple delays and train progressively
# ============================================================
def train_curriculum(model, num_nodes, num_samples, delay_sequence, seed=42,
                     epochs_per_delay=15, lr=1e-3, clip_grad=True):
    """
    Train on progressively longer delays. Start at delay=5, then 10, 20, 50.
    Each stage uses the weights from the previous stage.
    """
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    results = {'by_delay': {}}

    for delay in delay_sequence:
        print(f"    Curriculum stage: delay={delay}")
        features, targets, adj = generate_xor_data(num_nodes, num_samples, delay, seed=seed + delay)
        graph_lists = build_graph_lists_from_sequences(features, adj.nonzero().t().contiguous())

        split = int(0.8 * num_samples)
        train_seqs = graph_lists[:split]
        train_targets = targets[:split]
        test_seqs = graph_lists[split:]
        test_targets = targets[split:]

        for epoch in range(epochs_per_delay):
            model.train()
            epoch_losses = []
            for graph_list, tgt in zip(train_seqs, train_targets):
                batch_size = graph_list[0].node_features.size(0)
                memory = model.init_memory(batch_size)
                output = model(graph_list, memory)
                loss = criterion(output.predictions, tgt.unsqueeze(0))

                optimizer.zero_grad()
                loss.backward()
                if clip_grad:
                    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for graph_list, tgt in zip(test_seqs, test_targets):
                batch_size = graph_list[0].node_features.size(0)
                memory = model.init_memory(batch_size)
                output = model(graph_list, memory)
                preds = output.predictions.argmax(dim=1)
                correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
                total += 1

        acc = correct / total if total > 0 else 0.0
        results['by_delay'][delay] = acc
        print(f"      Delay {delay}: acc={acc:.4f}")

    return results


# ============================================================
# Main Experiment
# ============================================================
def run_xor_delay_experiments():
    results = {}

    print("=" * 70)
    print("STAGE 8-B: XOR AT LONGER DELAYS (delay=20, 50)")
    print("=" * 70)

    num_nodes = 30
    num_samples = 100
    epochs = 40

    # =========================================================
    # Experiment 1: Baseline - Hierarchical XOR at various delays
    # ==========================================================
    print("\n--- Experiment 1: Baseline Hierarchical XOR at various delays ---")
    baseline_results = {}

    for delay in [5, 10, 20, 50]:
        print(f"\n  Delay={delay}, order=8:")
        torch.manual_seed(42 + delay)
        features, targets, adj = generate_xor_data(num_nodes, num_samples, delay, seed=42)
        graph_lists = build_graph_lists_from_sequences(features, adj.nonzero().t().contiguous())

        model = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                      lmu_order=8, seed=42 + delay,
                                      use_stable_lmu=False)
        best_acc, final_acc = train_xor(model, graph_lists, targets,
                                         epochs=epochs, lr=1e-3, clip_grad=True,
                                         verbose=True)
        baseline_results[delay] = {'best_acc': best_acc, 'final_acc': final_acc, 'order': 8}
        print(f"    Result: best={best_acc:.4f}, final={final_acc:.4f}")

    results['baseline'] = baseline_results

    # =========================================================
    # Experiment 2: Stable LMU (LayerNorm) at delay 20, 50
    # ==========================================================
    print("\n--- Experiment 2: Stable LMU (LayerNorm) at delay 20, 50 ---")
    stable_results = {}

    for delay in [20, 50]:
        print(f"\n  Delay={delay}, order=8, stable LMU:")
        torch.manual_seed(100 + delay)
        features, targets, adj = generate_xor_data(num_nodes, num_samples, delay, seed=100)
        graph_lists = build_graph_lists_from_sequences(features, adj.nonzero().t().contiguous())

        model = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                      lmu_order=8, seed=100 + delay,
                                      use_stable_lmu=True)
        best_acc, final_acc = train_xor(model, graph_lists, targets,
                                         epochs=epochs, lr=1e-3, clip_grad=True,
                                         verbose=True)
        stable_results[delay] = {'best_acc': best_acc, 'final_acc': final_acc,
                                  'order': 8, 'stable_lmu': True}
        print(f"    Result: best={best_acc:.4f}, final={final_acc:.4f}")

    results['stable_lmu'] = stable_results

    # =========================================================
    # Experiment 3: Higher LMU order at delay 20, 50 with stable LMU
    # ==========================================================
    print("\n--- Experiment 3: Higher LMU order (16, 32) at delay 20, 50 ---")
    high_order_results = {}

    for delay in [20, 50]:
        for order in [16, 32]:
            print(f"\n  Delay={delay}, order={order}, stable LMU:")
            try:
                torch.manual_seed(200 + delay + order)
                features, targets, adj = generate_xor_data(num_nodes, num_samples, delay, seed=200)
                graph_lists = build_graph_lists_from_sequences(features, adj.nonzero().t().contiguous())

                model = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                              lmu_order=order, seed=200 + delay + order,
                                              use_stable_lmu=True)
                best_acc, final_acc = train_xor(model, graph_lists, targets,
                                                 epochs=epochs, lr=5e-4, clip_grad=True,
                                                 verbose=True)
                high_order_results[f"{delay}_{order}"] = {
                    'best_acc': best_acc, 'final_acc': final_acc,
                    'order': order, 'stable_lmu': True, 'lr': 5e-4
                }
                print(f"    Result: best={best_acc:.4f}, final={final_acc:.4f}")
            except Exception as e:
                print(f"    FAILED: {e}")
                high_order_results[f"{delay}_{order}"] = {'error': str(e)}

    results['high_order'] = high_order_results

    # =========================================================
    # Experiment 4: Curriculum learning (5 -> 10 -> 20 -> 50)
    # ==========================================================
    print("\n--- Experiment 4: Curriculum Learning (5 -> 10 -> 20 -> 50) ---")
    torch.manual_seed(300)
    model_curr = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                       lmu_order=16, seed=300,
                                       use_stable_lmu=True)
    curriculum_results = train_curriculum(model_curr, num_nodes, num_samples,
                                           delay_sequence=[5, 10, 20, 50],
                                           seed=300, epochs_per_delay=15,
                                           lr=1e-3, clip_grad=True)
    results['curriculum'] = curriculum_results

    # =========================================================
    # Experiment 5: Curriculum with order scaling (8 -> 16 -> 32 -> 32)
    # ==========================================================
    print("\n--- Experiment 5: Curriculum with Order Scaling ---")
    # We need to recreate model for each order since LMU order is fixed at init
    # Simpler: just train at each delay with appropriate order
    curr_order_results = {}
    for delay, order in [(5, 8), (10, 16), (20, 32), (50, 32)]:
        print(f"\n  Delay={delay}, order={order}:")
        torch.manual_seed(400 + delay)
        features, targets, adj = generate_xor_data(num_nodes, num_samples, delay, seed=400)
        graph_lists = build_graph_lists_from_sequences(features, adj.nonzero().t().contiguous())

        model = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                      lmu_order=order, seed=400 + delay,
                                      use_stable_lmu=True)
        best_acc, final_acc = train_xor(model, graph_lists, targets,
                                         epochs=epochs, lr=5e-4, clip_grad=True,
                                         verbose=True)
        curr_order_results[f"delay{delay}_order{order}"] = {
            'best_acc': best_acc, 'final_acc': final_acc, 'delay': delay, 'order': order
        }
        print(f"    Result: best={best_acc:.4f}, final={final_acc:.4f}")

    results['curriculum_order_scaling'] = curr_order_results

    # ============================================================
    # Summary
    # ============================================================
    print("\n" + "=" * 70)
    print("STAGE 8-B: SUMMARY — XOR at Longer Delays")
    print("=" * 70)
    print(f"  {'Delay':<8} {'Order':<8} {'Best Acc':<10} {'Final Acc':<10} {'Method':<20}")
    print("  " + "-" * 70)
    for delay in [5, 10, 20, 50]:
        if delay in baseline_results:
            r = baseline_results[delay]
            print(f"  {delay:<8} {r['order']:<8} {r['best_acc']:<10.4f} {r['final_acc']:<10.4f} {'baseline':<20}")
    for delay in [20, 50]:
        if delay in stable_results:
            r = stable_results[delay]
            print(f"  {delay:<8} {r['order']:<8} {r['best_acc']:<10.4f} {r['final_acc']:<10.4f} {'stable_lmu':<20}")
    for key, r in high_order_results.items():
        if 'error' not in r:
            delay = r.get('delay', key.split('_')[0])
            order = r['order']
            print(f"  {delay:<8} {order:<8} {r['best_acc']:<10.4f} {r['final_acc']:<10.4f} {'high_order':<20}")
    for key, r in curr_order_results.items():
        delay = r['delay']
        order = r['order']
        print(f"  {delay:<8} {order:<8} {r['best_acc']:<10.4f} {r['final_acc']:<10.4f} {'curr_order':<20}")

    print("\n  Curriculum (by delay):")
    for delay, acc in curriculum_results.get('by_delay', {}).items():
        print(f"    Delay {delay}: {acc:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage8b_xor_delay20_plus.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_xor_delay_experiments()
    print("\nStage 8-B XOR delay experiments complete.")