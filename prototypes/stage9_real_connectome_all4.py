"""
Stage 9: Real Connectome Validation — All 4 Cognitive Capacities

Tests memory, perception, reasoning, and adaptation on the real
ds007739 sub-02 human structural connectome (78 regions).

Previously only reversal was validated on real connectome (1.0/1.0/1.0).
Now testing all four capacities.

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys
import numpy as np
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
# Components (same as stage7c)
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


class LMUCell(nn.Module):
    def __init__(self, input_dim, order=8, theta=1.0, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.order = order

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

    def forward(self, u, memory):
        u_proj = self.W_input(u)
        new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)
        output = self.W_out(new_memory)
        return new_memory, output


class MemoryModel(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, order=8, seed=42):
        super().__init__()
        self.gnn = GNNEncoder(node_feat_dim, hidden_dim, seed)
        self.lmu = LMUCell(hidden_dim, order, seed=seed)
        self.readout = nn.Linear(hidden_dim, 2)

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.lmu.order, device=next(self.parameters()).device)

    def forward(self, graph_list, memory=None):
        bs = graph_list[0].node_features.size(0)
        dev = graph_list[0].node_features.device
        if memory is None:
            memory = self.init_memory(bs)
        lmu_output = None
        for g in graph_list:
            gr = self.gnn(g.node_features, g.edge_index)
            memory, lmu_output = self.lmu(gr, memory)
        return type('O', (), {'predictions': self.readout(lmu_output), 'memory': memory})()


class PerceptionModel(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, seed=42):
        super().__init__()
        self.gnn = GNNEncoder(node_feat_dim, hidden_dim, seed)
        self.readout = nn.Linear(hidden_dim, 2)

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, 8, device=next(self.parameters()).device)

    def forward(self, graph_list, memory=None):
        g = graph_list[0]
        gr = self.gnn(g.node_features, g.edge_index)
        return type('O', (), {'predictions': self.readout(gr), 'memory': memory})()


class HierarchicalXORModel(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.lmu_order = lmu_order
        self.hidden_dim = hidden_dim

        self.gnn = GNNEncoder(node_feat_dim, hidden_dim, seed)
        self.cue_head = nn.Linear(hidden_dim, 2)
        self.lmu = LMUCell(2, lmu_order, seed=seed)
        self.readout = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.lmu_order, device=next(self.parameters()).device)

    def forward(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if memory is None:
            memory = self.init_memory(batch_size)

        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index
            h = self.gnn(x, edge_index, pool=False)
            cue_scores = self.cue_head(h)
            pooled_cue = cue_scores.max(dim=1)[0]
            memory, lmu_output = self.lmu(pooled_cue, memory)

        predictions = self.readout(memory)
        return type('Output', (), {'predictions': predictions, 'memory': memory})()


class ContextGatedAdaptation(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, order=8, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.order = order

        self.gnn = GNNEncoder(node_feat_dim, hidden_dim, seed)
        self.lmu = LMUCell(hidden_dim, order, seed=seed)

        adapt_input_dim = hidden_dim + order
        self.net_A = nn.Sequential(
            nn.Linear(adapt_input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )
        self.net_B = nn.Sequential(
            nn.Linear(adapt_input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )
        self.context_gate = nn.Linear(adapt_input_dim, 1)

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.order, device=next(self.parameters()).device)

    def forward(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if memory is None:
            memory = self.init_memory(batch_size)

        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index
            graph_repr = self.gnn(x, edge_index)
            memory, _ = self.lmu(graph_repr, memory)

        final_graph = graph_list[-1]
        graph_repr = self.gnn(final_graph.node_features, final_graph.edge_index)
        combined = torch.cat([graph_repr, memory], dim=-1)

        gate_logit = self.context_gate(combined)
        gate = torch.sigmoid(gate_logit)
        out_A = self.net_A(combined)
        out_B = self.net_B(combined)
        predictions = gate * out_A + (1 - gate) * out_B
        return type('Output', (), {'predictions': predictions, 'gate': gate})()


# ============================================================
# Data Generators (synthetic, same structure as before)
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


def generate_memory_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    half = num_nodes // 2
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 0 if cue_node < half else 1
        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)
        for _ in range(delay_steps):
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


def generate_perception_data(num_nodes, num_samples, seed=42):
    torch.manual_seed(seed)
    features, targets = [], []
    for i in range(num_samples):
        A = torch.zeros(num_nodes, num_nodes)
        hub = num_nodes // 2
        for j in range(num_nodes):
            if j != hub:
                A[hub, j] = 1.0
                A[j, hub] = 1.0
        A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
        x = torch.randn(num_nodes, 4) * 0.5
        x[hub, 0] += 2.0
        features.append(x)
        targets.append(1)

        A2 = torch.zeros(num_nodes, num_nodes)
        k = 4
        for n in range(num_nodes):
            for j in range(1, k // 2 + 1):
                A2[n, (n + j) % num_nodes] = 1.0
                A2[n, (n - j) % num_nodes] = 1.0
        A2 = A2 / A2.sum(dim=1, keepdim=True).clamp(min=1e-8)
        x2 = torch.randn(num_nodes, 4) * 0.5
        features.append(x2)
        targets.append(0)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_reasoning_data(num_nodes, num_samples, delay_steps, seed=42):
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


def generate_adaptation_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features_A, targets_A = [], []
    features_B, targets_B = [], []
    half = num_nodes // 2
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label_A = 0 if cue_node < half else 1
        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)
        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)
        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)
        features_A.append(torch.stack(seq))
        targets_A.append(label_A)
        label_B = 1 - label_A
        features_B.append(torch.stack(seq))
        targets_B.append(label_B)
    return (torch.stack(features_A), torch.tensor(targets_A, dtype=torch.long),
            torch.stack(features_B), torch.tensor(targets_B, dtype=torch.long), A)


def build_graph_lists_from_sequences(features, edge_index):
    graph_lists = []
    for i in range(features.shape[0]):
        seq = []
        for t in range(features.shape[1]):
            seq.append(GraphData(node_features=features[i, t].unsqueeze(0),
                                 edge_index=edge_index))
        graph_lists.append(seq)
    return graph_lists


def build_graph_lists_from_static(features, edge_index):
    graph_lists = []
    for i in range(features.shape[0]):
        seq = [GraphData(node_features=features[i].unsqueeze(0), edge_index=edge_index)]
        graph_lists.append(seq)
    return graph_lists


# ============================================================
# Training helpers
# ============================================================
def train_model(model, graph_lists, targets, epochs=30, lr=1e-3, verbose=True):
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


def eval_model(model, graph_lists, targets):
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


def train_adaptation_phases(model, features_A, targets_A, features_B, targets_B,
                            edge_index, epochs=20):
    graph_lists_A = build_graph_lists_from_sequences(features_A, edge_index)
    graph_lists_B = build_graph_lists_from_sequences(features_B, edge_index)
    split = int(0.8 * len(graph_lists_A))
    test_A = graph_lists_A[split:]
    test_targets_A = targets_A[split:]
    test_B = graph_lists_B[split:]
    test_targets_B = targets_B[split:]
    best_A, _ = train_model(model, graph_lists_A[:split], targets_A[:split],
                            epochs=epochs, verbose=False)
    acc_A_after_A = eval_model(model, test_A, test_targets_A)
    best_B, _ = train_model(model, graph_lists_B[:split], targets_B[:split],
                            epochs=epochs, verbose=False)
    acc_B_after_B = eval_model(model, test_B, test_targets_B)
    acc_A_after_B = eval_model(model, test_A, test_targets_A)
    return {
        'phase_A_best': best_A, 'phase_A_test': acc_A_after_A,
        'phase_B_best': best_B, 'phase_B_test': acc_B_after_B,
        'phase_A_retention_after_B': acc_A_after_B,
    }


# ============================================================
# Real Connectome Loading
# ============================================================
def load_real_connectome():
    connectome_path = os.path.join(PROJECT_ROOT, 'ds007739-main', 'sub-02', 'dwi', 'connectome.npy')
    if not os.path.exists(connectome_path):
        return None, None
    connectome = np.load(connectome_path)
    region_map_path = os.path.join(PROJECT_ROOT, 'ds007739-main', 'sub-02', 'dwi', 'region_map.npy')
    region_map = np.load(region_map_path) if os.path.exists(region_map_path) else None
    return connectome, region_map


def connectome_to_edge_index(connectome_np, threshold=None):
    """Convert connectome matrix to edge_index tensor."""
    if threshold is not None:
        mask = connectome_np > threshold
        connectome_np = connectome_np * mask
    # Normalize rows
    row_sums = connectome_np.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1
    connectome_np = connectome_np / row_sums
    # Get edges
    src, dst = np.nonzero(connectome_np)
    edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
    return edge_index


def make_real_node_features(num_nodes, cue_node=None, cue_value=2.0,
                            response_phase=False, seed=42):
    """Create node features for real connectome tasks."""
    torch.manual_seed(seed)
    x = torch.randn(num_nodes, 4) * 0.5
    x[:, 1] = 1.0  # baseline activity
    if cue_node is not None:
        x[cue_node, 0] = cue_value
    if response_phase:
        x[:, 2] = 1.0
    return x


# ============================================================
# Real Connectome Experiments
# ============================================================
def run_real_connectome_experiments():
    results = {}

    print("=" * 70)
    print("STAGE 9: REAL CONNECTOME VALIDATION — ALL 4 CAPACITIES")
    print("=" * 70)

    # Load real connectome
    connectome_np, region_map = load_real_connectome()
    if connectome_np is None:
        print("  ERROR: Real connectome not found at ds007739-main/sub-02/dwi/connectome.npy")
        return results

    print(f"\n  Loaded connectome: shape={connectome_np.shape}")
    print(f"  Non-zero connections: {np.count_nonzero(connectome_np)}")
    print(f"  Density: {np.count_nonzero(connectome_np) / (connectome_np.shape[0] ** 2):.4f}")

    num_nodes = connectome_np.shape[0]
    edge_index = connectome_to_edge_index(connectome_np)
    print(f"  Edge index shape: {edge_index.shape}")

    num_samples = 60
    delay_steps = 5
    epochs = 30

    # =========================================================
    # Experiment 1: Memory on Real Connectome
    # ==========================================================
    print("\n--- Memory: Long-delay recall on real connectome ---")
    features_mem, targets_mem, _ = generate_memory_data(num_nodes, num_samples,
                                                         delay_steps, seed=42)
    graph_lists_mem = build_graph_lists_from_sequences(
        features_mem, edge_index)

    torch.manual_seed(42)
    model_mem = MemoryModel(node_feat_dim=4, hidden_dim=64, order=8, seed=42)
    best_mem, final_mem = train_model(model_mem, graph_lists_mem, targets_mem,
                                       epochs=epochs, verbose=True)
    results['memory'] = {'best_acc': best_mem, 'final_acc': final_mem, 'chance': 0.5}
    print(f"  Memory: best={best_mem:.4f}, final={final_mem:.4f}")

    # =========================================================
    # Experiment 2: Perception on Real Connectome
    # ==========================================================
    print("\n--- Perception: Hub detection on real connectome ---")
    features_perc, targets_perc, _ = generate_perception_data(num_nodes, num_samples,
                                                               seed=100)
    graph_lists_perc = build_graph_lists_from_static(
        features_perc, edge_index)

    torch.manual_seed(100)
    model_perc = PerceptionModel(node_feat_dim=4, hidden_dim=64, seed=100)
    best_perc, final_perc = train_model(model_perc, graph_lists_perc, targets_perc,
                                         epochs=epochs, verbose=True)
    results['perception'] = {'best_acc': best_perc, 'final_acc': final_perc, 'chance': 0.5}
    print(f"  Perception: best={best_perc:.4f}, final={final_perc:.4f}")

    # =========================================================
    # Experiment 3: Reasoning (XOR) on Real Connectome
    # ==========================================================
    print("\n--- Reasoning: Multi-cue XOR on real connectome ---")
    for delay in [5, 10]:
        print(f"\n  Delay={delay}:")
        features_reason, targets_reason, _ = generate_reasoning_data(
            num_nodes, num_samples, delay, seed=200)
        graph_lists_reason = build_graph_lists_from_sequences(
            features_reason, edge_index)

        torch.manual_seed(200 + delay)
        model_reason = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                             lmu_order=16 if delay == 10 else 8,
                                             seed=200 + delay)
        best_reason, final_reason = train_model(model_reason, graph_lists_reason,
                                                 targets_reason, epochs=epochs,
                                                 verbose=True)
        results[f'reasoning_delay{delay}'] = {
            'best_acc': best_reason, 'final_acc': final_reason,
            'chance': 0.5, 'delay': delay
        }
        print(f"  Reasoning delay={delay}: best={best_reason:.4f}, final={final_reason:.4f}")

    # =========================================================
    # Experiment 4: Adaptation (Reversal) on Real Connectome
    # ==========================================================
    print("\n--- Adaptation: Reversal learning on real connectome ---")
    (features_adapt_A, targets_adapt_A,
     features_adapt_B, targets_adapt_B, _) = generate_adaptation_data(
        num_nodes, num_samples, delay_steps, seed=300)

    torch.manual_seed(300)
    model_adapt = ContextGatedAdaptation(node_feat_dim=4, hidden_dim=64, order=8, seed=300)
    adapt_results = train_adaptation_phases(
        model_adapt, features_adapt_A, targets_adapt_A,
        features_adapt_B, targets_adapt_B, edge_index, epochs=epochs,
    )
    results['adaptation'] = adapt_results
    print(f"  Phase A: best={adapt_results['phase_A_best']:.4f}, test={adapt_results['phase_A_test']:.4f}")
    print(f"  Phase B: best={adapt_results['phase_B_best']:.4f}, test={adapt_results['phase_B_test']:.4f}")
    print(f"  Phase A retention after B: {adapt_results['phase_A_retention_after_B']:.4f}")

    # ============================================================
    # Summary
    # ============================================================
    print("\n" + "=" * 70)
    print("STAGE 9: REAL CONNECTOME SUMMARY — ALL 4 CAPACITIES")
    print("=" * 70)
    print(f"  {'Capacity':<15} {'Best Acc':<10} {'Chance':<8} {'Status':<12}")
    print("  " + "-" * 70)
    print(f"  {'Memory':<15} {results['memory']['best_acc']:<10.4f} {0.5:<8.2f} "
          f"{'Above chance' if results['memory']['best_acc'] > 0.5 else 'At chance':<12}")
    print(f"  {'Perception':<15} {results['perception']['best_acc']:<10.4f} {0.5:<8.2f} "
          f"{'Above chance' if results['perception']['best_acc'] > 0.5 else 'At chance':<12}")
    print(f"  {'Reasoning (delay=5)':<15} {results['reasoning_delay5']['best_acc']:<10.4f} {0.5:<8.2f} "
          f"{'Above chance' if results['reasoning_delay5']['best_acc'] > 0.5 else 'At chance':<12}")
    print(f"  {'Reasoning (delay=10)':<15} {results['reasoning_delay10']['best_acc']:<10.4f} {0.5:<8.2f} "
          f"{'Above chance' if results['reasoning_delay10']['best_acc'] > 0.5 else 'At chance':<12}")
    print(f"  {'Adaptation':<15} "
          f"{(adapt_results['phase_A_best']+adapt_results['phase_B_best'])/2:<10.4f} {0.5:<8.2f} "
          f"{'Above chance' if (adapt_results['phase_A_best']+adapt_results['phase_B_best'])/2 > 0.5 else 'At chance':<12}")

    # Compare with synthetic results
    print("\n--- Synthetic vs Real Connectome Comparison ---")
    print(f"  {'Capacity':<15} {'Synthetic':<12} {'Real Connectome':<18} {'Match':<10}")
    print("  " + "-" * 70)
    syn_mem = 0.8125
    syn_perc = 1.0000
    syn_reason_5 = 0.7167
    syn_adapt = 0.6154
    real_mem = results['memory']['best_acc']
    real_perc = results['perception']['best_acc']
    real_reason_5 = results['reasoning_delay5']['best_acc']
    real_adapt = (adapt_results['phase_A_best'] + adapt_results['phase_B_best']) / 2
    print(f"  {'Memory':<15} {syn_mem:<12.4f} {real_mem:<18.4f} "
          f"{'Close' if abs(syn_mem - real_mem) < 0.15 else 'Gap':<10}")
    print(f"  {'Perception':<15} {syn_perc:<12.4f} {real_perc:<18.4f} "
          f"{'Close' if abs(syn_perc - real_perc) < 0.15 else 'Gap':<10}")
    print(f"  {'Reasoning (d=5)':<15} {syn_reason_5:<12.4f} {real_reason_5:<18.4f} "
          f"{'Close' if abs(syn_reason_5 - real_reason_5) < 0.15 else 'Gap':<10}")
    print(f"  {'Adaptation':<15} {syn_adapt:<12.4f} {real_adapt:<18.4f} "
          f"{'Close' if abs(syn_adapt - real_adapt) < 0.15 else 'Gap':<10}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage9_real_connectome_all4.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_real_connectome_experiments()
    print("\nStage 9 real connectome validation complete.")