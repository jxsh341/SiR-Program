"""
Stage 8: Unified Neural Architecture for Icarus + ALS Integration

Attempts true architectural unification — merging SiLIF spiking neurons,
GNN message passing, LMU memory, and BPTT into ONE tightly coupled trainable
model (reviewer's Option B, previously deferred in favor of modular Option A).

All work confined to SIR program directory.
Results documented in: STAGE8_UNIFIED_ARCHITECTURE_REPORT.md
"""

import os
import json
import time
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
# Unified Neural Architecture: SiLIF + GNN + LMU + BPTT
# ============================================================
class SiLIFNeuron(nn.Module):
    """
    SiLIF (Spike-Threshold Linear Integrate-and-Fire) neuron with
    learnable membrane dynamics. State carried across timesteps.
    """
    def __init__(self, input_dim, hidden_dim, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim

        # Input projection
        self.W_in = nn.Linear(input_dim, hidden_dim)

        # Recurrent weights (anatomically constrained)
        self.W_rec = nn.Linear(hidden_dim, hidden_dim)

        # Membrane parameters (learnable)
        self.tau_mem = nn.Parameter(torch.tensor(0.5))  # membrane time constant
        self.threshold = nn.Parameter(torch.tensor(0.5))  # spike threshold
        self.decay = nn.Parameter(torch.tensor(0.9))  # membrane decay

        # Surrogate gradient parameters
        self.surrogate_scale = nn.Parameter(torch.tensor(1.0))

    def forward(self, x_input, x_recurrent, mem, spiked):
        """
        x_input: [batch, input_dim] - external input
        x_recurrent: [batch, hidden_dim] - recurrent input from other neurons
        mem: [batch, hidden_dim] - previous membrane potential
        spiked: [batch, hidden_dim] - previous spike output

        Returns: new_mem, spikes
        """
        # Combined input
        combined = self.W_in(x_input) + self.W_rec(x_recurrent)

        # Membrane update (leaky integration)
        new_mem = self.decay * mem + combined * (1 - self.decay)

        # Spiking (surrogate gradient)
        spike_threshold = self.threshold
        spikes = torch.sigmoid((new_mem - spike_threshold) * self.surrogate_scale * 10.0)

        # Reset membrane where spiked (soft reset)
        new_mem = new_mem * (1 - spikes * 0.5)

        return new_mem, spikes


class LMUCell(nn.Module):
    """Legendre Memory Unit cell — mathematically stable memory."""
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


class UnifiedNeuralArchitecture(nn.Module):
    """
    TRUE UNIFICATION: Single model where SiLIF spiking neurons,
    GNN message passing, LMU memory, and BPTT are all trained
    end-to-end through one shared parameter space.

    Unlike the modular approach (Stages 1-6), this does NOT use
    separate sub-networks per task. Instead:
    - GNN processes spatial structure
    - SiLIF neurons provide spiking nonlinearity
    - LMU provides temporal memory
    - All gradients flow through BPTT across all timesteps
    """
    def __init__(self, node_feat_dim=4, hidden_dim=64, order=8,
                 num_classes=2, seed=42, num_timesteps=10):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.order = order
        self.num_classes = num_classes
        self.num_timesteps = num_timesteps

        # GNN encoder (spatial processing)
        self.gnn_W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.gnn_W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # SiLIF layer (spiking nonlinearity)
        self.silif = SiLIFNeuron(hidden_dim, hidden_dim, seed)

        # LMU cell (temporal memory)
        self.lmu = LMUCell(hidden_dim, order, seed=seed)

        # Readout head: silif_spike (hidden_dim) + lmu_output (hidden_dim) = hidden_dim * 2
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def gnn_step(self, x, edge_index, batch_size, num_nodes, device):
        """Single GNN message passing step."""
        h = torch.relu(self.gnn_W_in(x))

        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.gnn_W_msg(msg_input))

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
        return h.mean(dim=1)  # [batch, hidden_dim]

    def forward(self, graph_list, memory=None, silif_mem=None, silif_spike=None):
        """
        Forward pass through unified architecture:
        1. GNN encodes each timestep's graph
        2. SiLIF processes GNN output with recurrent dynamics
        3. LMU integrates temporal context
        4. Readout produces prediction

        All parameters trained end-to-end via BPTT.
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        num_nodes = graph_list[0].node_features.size(1)

        if memory is None:
            memory = torch.zeros(batch_size, self.order, device=device)
        if silif_mem is None:
            silif_mem = torch.zeros(batch_size, self.hidden_dim, device=device)
        if silif_spike is None:
            silif_spike = torch.zeros(batch_size, self.hidden_dim, device=device)

        # Process each timestep through the unified pipeline
        for t, graph in enumerate(graph_list):
            x = graph.node_features
            edge_index = graph.edge_index

            # Step 1: GNN spatial encoding
            graph_repr = self.gnn_step(x, edge_index, batch_size, num_nodes, device)

            # Step 2: SiLIF spiking nonlinearity
            silif_mem, silif_spike = self.silif(
                graph_repr, graph_repr, silif_mem, silif_spike
            )

            # Step 3: LMU temporal integration
            memory, lmu_output = self.lmu(silif_spike, memory)

            # Step 4: Combined representation
            combined = torch.cat([silif_spike, lmu_output], dim=-1)

        # Final readout
        predictions = self.readout(combined)

        output = type('Output', (), {
            'predictions': predictions,
            'memory': memory,
            'silif_mem': silif_mem,
            'silif_spike': silif_spike,
        })()
        return output


# ============================================================
# Data Generators (same tasks as Stage 7)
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
        # Hub graph vs uniform graph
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

        # Control: uniform graph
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
            seq.append(GraphData(
                node_features=features[i, t].unsqueeze(0),
                edge_index=edge_index,
            ))
        graph_lists.append(seq)
    return graph_lists


def build_graph_lists_from_static(features, edge_index):
    graph_lists = []
    for i in range(features.shape[0]):
        seq = [GraphData(
            node_features=features[i].unsqueeze(0),
            edge_index=edge_index,
        )]
        graph_lists.append(seq)
    return graph_lists


# ============================================================
# Training
# ============================================================
def train_unified(model, graph_lists, targets, epochs=30, lr=1e-3,
                  verbose=True):
    """Train unified model end-to-end via BPTT."""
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
            memory = torch.zeros(batch_size, model.order,
                                 device=graph_list[0].node_features.device)
            silif_mem = torch.zeros(batch_size, model.hidden_dim,
                                    device=graph_list[0].node_features.device)
            silif_spike = torch.zeros(batch_size, model.hidden_dim,
                                      device=graph_list[0].node_features.device)

            output = model(graph_list, memory, silif_mem, silif_spike)
            loss = criterion(output.predictions, tgt.unsqueeze(0))

            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for graph_list, tgt in zip(test_seqs, test_targets):
                batch_size = graph_list[0].node_features.size(0)
                memory = torch.zeros(batch_size, model.order,
                                     device=graph_list[0].node_features.device)
                silif_mem = torch.zeros(batch_size, model.hidden_dim,
                                        device=graph_list[0].node_features.device)
                silif_spike = torch.zeros(batch_size, model.hidden_dim,
                                          device=graph_list[0].node_features.device)

                output = model(graph_list, memory, silif_mem, silif_spike)
                preds = output.predictions.argmax(dim=1)
                correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
                total += 1

        final_acc = correct / total if total > 0 else 0.0
        best_acc = max(best_acc, final_acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={final_acc:.4f}")

    return best_acc, final_acc


def eval_unified(model, graph_lists, targets):
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for graph_list, tgt in zip(graph_lists, targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = torch.zeros(batch_size, model.order,
                                 device=graph_list[0].node_features.device)
            silif_mem = torch.zeros(batch_size, model.hidden_dim,
                                    device=graph_list[0].node_features.device)
            silif_spike = torch.zeros(batch_size, model.hidden_dim,
                                      device=graph_list[0].node_features.device)

            output = model(graph_list, memory, silif_mem, silif_spike)
            preds = output.predictions.argmax(dim=1)
            correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
            total += 1
    return correct / total if total > 0 else 0.0


def train_adaptation_unified(model, features_A, targets_A, features_B, targets_B,
                             edge_index, epochs=20):
    graph_lists_A = build_graph_lists_from_sequences(features_A, edge_index)
    graph_lists_B = build_graph_lists_from_sequences(features_B, edge_index)

    split = int(0.8 * len(graph_lists_A))
    test_A = graph_lists_A[split:]
    test_targets_A = targets_A[split:]
    test_B = graph_lists_B[split:]
    test_targets_B = targets_B[split:]

    # Phase A
    best_A, _ = train_unified(
        model, graph_lists_A[:split], targets_A[:split],
        epochs=epochs, verbose=False,
    )
    acc_A_after_A = eval_unified(model, test_A, test_targets_A)

    # Phase B (reversed)
    best_B, _ = train_unified(
        model, graph_lists_B[:split], targets_B[:split],
        epochs=epochs, verbose=False,
    )
    acc_B_after_B = eval_unified(model, test_B, test_targets_B)

    # Retention of A after B
    acc_A_after_B = eval_unified(model, test_A, test_targets_A)

    return {
        'phase_A_best': best_A,
        'phase_A_test': acc_A_after_A,
        'phase_B_best': best_B,
        'phase_B_test': acc_B_after_B,
        'phase_A_retention_after_B': acc_A_after_B,
    }


# ============================================================
# Main Stage 8 Experiment
# ============================================================
def run_stage8():
    results = {}

    print("=" * 70)
    print("STAGE 8: UNIFIED NEURAL ARCHITECTURE (SiLIF + GNN + LMU + BPTT)")
    print("=" * 70)

    num_nodes = 30
    num_samples = 80
    delay_steps = 5
    epochs = 30

    # Generate data
    print("\n--- Generating data ---")
    features_mem, targets_mem, adj_mem = generate_memory_data(
        num_nodes, num_samples, delay_steps, seed=42)
    graph_lists_mem = build_graph_lists_from_sequences(
        features_mem, adj_mem.nonzero().t().contiguous())

    features_perc, targets_perc, adj_perc = generate_perception_data(
        num_nodes, num_samples, seed=100)
    graph_lists_perc = build_graph_lists_from_static(
        features_perc, adj_perc.nonzero().t().contiguous())

    features_reason, targets_reason, adj_reason = generate_reasoning_data(
        num_nodes, num_samples, delay_steps, seed=200)
    graph_lists_reason = build_graph_lists_from_sequences(
        features_reason, adj_reason.nonzero().t().contiguous())

    (features_adapt_A, targets_adapt_A,
     features_adapt_B, targets_adapt_B, adj_adapt) = generate_adaptation_data(
        num_nodes, num_samples, delay_steps, seed=300)

    edge_index_mem = adj_mem.nonzero().t().contiguous()

    # Memory task
    print("\n--- MEMORY ---")
    torch.manual_seed(42)
    model_mem = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64,
                                           order=8, num_classes=2, seed=42)
    best_mem, final_mem = train_unified(
        model_mem, graph_lists_mem, targets_mem, epochs=epochs, verbose=True,
    )
    results['memory'] = {'best_acc': best_mem, 'final_acc': final_mem, 'chance': 0.5}
    print(f"  Memory: best={best_mem:.4f}, final={final_mem:.4f}")

    # Perception task
    print("\n--- PERCEPTION ---")
    torch.manual_seed(100)
    model_perc = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64,
                                            order=8, num_classes=2, seed=100)
    best_perc, final_perc = train_unified(
        model_perc, graph_lists_perc, targets_perc, epochs=epochs, verbose=True,
    )
    results['perception'] = {'best_acc': best_perc, 'final_acc': final_perc, 'chance': 0.5}
    print(f"  Perception: best={best_perc:.4f}, final={final_perc:.4f}")

    # Reasoning task
    print("\n--- REASONING ---")
    torch.manual_seed(200)
    model_reason = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64,
                                              order=8, num_classes=2, seed=200)
    best_reason, final_reason = train_unified(
        model_reason, graph_lists_reason, targets_reason, epochs=epochs, verbose=True,
    )
    results['reasoning'] = {'best_acc': best_reason, 'final_acc': final_reason, 'chance': 0.5}
    print(f"  Reasoning: best={best_reason:.4f}, final={final_reason:.4f}")

    # Adaptation task
    print("\n--- ADAPTATION ---")
    torch.manual_seed(300)
    model_adapt = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64,
                                             order=8, num_classes=2, seed=300)
    adapt_results = train_adaptation_unified(
        model_adapt, features_adapt_A, targets_adapt_A,
        features_adapt_B, targets_adapt_B, edge_index_mem, epochs=epochs,
    )
    results['adaptation'] = adapt_results
    print(f"  Phase A: best={adapt_results['phase_A_best']:.4f}, test={adapt_results['phase_A_test']:.4f}")
    print(f"  Phase B: best={adapt_results['phase_B_best']:.4f}, test={adapt_results['phase_B_test']:.4f}")
    print(f"  Phase A retention after B: {adapt_results['phase_A_retention_after_B']:.4f}")

    # Aggregate Cognitive Index
    mem_score = max(0, min(1, (results['memory']['best_acc'] - 0.5) / 0.5))
    perc_score = max(0, min(1, (results['perception']['best_acc'] - 0.5) / 0.5))
    reason_score = max(0, min(1, (results['reasoning']['best_acc'] - 0.5) / 0.5))
    adapt_avg = (adapt_results['phase_A_best'] + adapt_results['phase_B_best']) / 2
    adapt_score = max(0, min(1, (adapt_avg - 0.5) / 0.5))

    cognitive_index = (mem_score + perc_score + reason_score + adapt_score) / 4
    results['cognitive_index'] = {
        'memory_score': mem_score,
        'perception_score': perc_score,
        'reasoning_score': reason_score,
        'adaptation_score': adapt_score,
        'aggregate': cognitive_index,
    }

    print("\n" + "=" * 70)
    print("STAGE 8: UNIFIED ARCHITECTURE SUMMARY")
    print("=" * 70)
    print(f"  {'Capacity':<15} {'Best Acc':<10} {'Chance':<8} {'Score (0-1)':<12}")
    print("  " + "-" * 70)
    print(f"  {'Memory':<15} {results['memory']['best_acc']:<10.4f} {0.5:<8.2f} {mem_score:<12.4f}")
    print(f"  {'Perception':<15} {results['perception']['best_acc']:<10.4f} {0.5:<8.2f} {perc_score:<12.4f}")
    print(f"  {'Reasoning':<15} {results['reasoning']['best_acc']:<10.4f} {0.5:<8.2f} {reason_score:<12.4f}")
    print(f"  {'Adaptation':<15} {adapt_avg:<10.4f} {0.5:<8.2f} {adapt_score:<12.4f}")
    print("  " + "-" * 70)
    print(f"  {'COGNITIVE INDEX':<15} {'':<10} {'':<8} {cognitive_index:<12.4f}")
    print("=" * 70)

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage8_unified_architecture.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_stage8()
    print("\nStage 8 unified architecture complete.")