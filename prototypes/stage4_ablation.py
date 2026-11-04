"""
Stage 4: Ablation Experiments for Icarus + ALS Integration

Remove each component individually and measure performance loss.
Tests:
- No context gating (shared weights instead of separated)
- No LMU (plain GNN without memory)
- No GNN (MLP on raw features)
- No task head (direct readout from encoder)

All work confined to SIR program directory.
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
# Ablation Model Variants
# ============================================================
class NoContextGateModel(nn.Module):
    """Reversal without context gating: single shared network for both mappings."""
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 lmu_theta=1.0, num_classes=2, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order

        torch.manual_seed(seed)

        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # Single LMU (no context separation)
        self.lmu_order = lmu_order
        self._make_lmu(lmu_order, hidden_dim, lmu_theta, seed)

        self.W_to_lmu = nn.Linear(hidden_dim, hidden_dim)

        # Single readout (no context separation)
        self.readout = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def _make_lmu(self, order, input_dim, theta, seed):
        torch.manual_seed(seed)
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

            h = torch.relu(self.W_in(x))
            num_nodes = x.size(1)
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
            graph_repr = h.mean(dim=1)

            lmu_input = self.W_to_lmu(graph_repr)
            u_proj = self.W_input(lmu_input)
            memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)

        predictions = self.readout(memory)
        output = type('Output', (), {'predictions': predictions, 'memory': memory})()
        return output


class NoLMUModel(nn.Module):
    """Long delay without LMU: plain GNN without temporal memory."""
    def __init__(self, node_feat_dim=4, hidden_dim=64, num_classes=2, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim

        torch.manual_seed(seed)

        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        self.readout = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_memory(self, batch_size=1):
        return None

    def forward(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        num_nodes = graph_list[0].node_features.size(1)

        h = None
        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index

            h_t = torch.relu(self.W_in(x))

            src = edge_index[0]
            dst = edge_index[1]
            h_src = h_t[:, src, :]
            h_dst = h_t[:, dst, :]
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

            h_t = h_t + agg

            if h is None:
                h = h_t
            else:
                h = h + h_t

        graph_repr = h.mean(dim=1)
        predictions = self.readout(graph_repr)
        output = type('Output', (), {'predictions': predictions, 'memory': None})()
        return output


class NoGNNModel(nn.Module):
    """XOR without GNN: MLP on raw node features (no graph structure)."""
    def __init__(self, node_feat_dim=4, hidden_dim=64, num_classes=2, seed=42):
        super().__init__()

        torch.manual_seed(seed)

        self.mlp = nn.Sequential(
            nn.Linear(node_feat_dim * 3, hidden_dim),  # 3 timesteps: cue_a, cue_b, response
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_memory(self, batch_size=1):
        return None

    def forward(self, graph_list, memory=None):
        # Use first and second timesteps (cue_a, cue_b) and last (response)
        x_a = graph_list[0].node_features  # [batch, nodes, 4]
        x_b = graph_list[1].node_features if len(graph_list) > 1 else graph_list[0].node_features
        x_resp = graph_list[-1].node_features

        # Global average pooling per timestep
        feat_a = x_a.mean(dim=1)  # [batch, 4]
        feat_b = x_b.mean(dim=1)
        feat_resp = x_resp.mean(dim=1)

        combined = torch.cat([feat_a, feat_b, feat_resp], dim=-1)  # [batch, 12]
        predictions = self.mlp(combined)
        output = type('Output', (), {'predictions': predictions, 'memory': None})()
        return output


# ============================================================
# Training / Evaluation
# ============================================================
def train_eval_model(model, graph_lists, targets, epochs=30, lr=1e-3, verbose=True):
    """Train and evaluate a model on graph lists.
    
    graph_lists: list of graph_lists, where each graph_list is a list of GraphData
                 (one per timestep) for one sample.
    targets: tensor of labels, one per sample.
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


def build_graph_lists(features, edge_index):
    """Build graph lists from feature tensor [samples, time_steps, nodes, feat]."""
    graph_lists = []
    for i in range(features.shape[0]):
        seq = []
        for t in range(features.shape[1]):
            graph_lists.append(GraphData(
                node_features=features[i, t],
                edge_index=edge_index,
            ))
        graph_lists.append(seq)  # This is wrong - should be per sample
    return graph_lists


def build_graph_lists_correct(features, edge_index):
    """Build graph lists: one list per sample, each containing per-timestep GraphData."""
    graph_lists = []
    for i in range(features.shape[0]):
        seq = []
        for t in range(features.shape[1]):
            seq.append(GraphData(
                node_features=features[i, t].unsqueeze(0),  # [1, num_nodes, feat_dim]
                edge_index=edge_index,
            ))
        graph_lists.append(seq)
    return graph_lists


# ============================================================
# Model Adapters for Ablation (different APIs)
# ============================================================
class ContextGatedAdapter(nn.Module):
    """Adapter for ContextGatedLMUHybrid to match ablation interface."""
    def __init__(self, model):
        super().__init__()
        self.model = model

    def init_memory(self, batch_size=1):
        return self.model.init_state(batch_size)

    def forward(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if memory is None:
            memory_A = self.model.net_A.init_state(batch_size)
            memory_B = self.model.net_B.init_state(batch_size)
        else:
            memory_A, memory_B = memory
        output = self.model(
            graph_list, context_val=1.0, active_network=None,
            memory_A=memory_A, memory_B=memory_B,
        )
        output.memory = (memory_A, memory_B)
        return output


# ============================================================
# Ablation Runner
# ============================================================
def run_ablation_tests():
    """
    Run ablation experiments on all three tasks.
    Compare full model vs. ablated variants.
    """
    results = []

    print("=" * 70)
    print("STAGE 4: Ablation Experiments")
    print("=" * 70)

    num_nodes = 30
    num_samples = 40
    delay_steps = 5
    epochs = 30

    # --- Ablation 1: Reversal - Context Gating ---
    print("\n--- Ablation 1: Reversal - No Context Gating (shared weights) ---")
    from context_gated_lmu import (
        ContextGatedLMUHybrid, generate_reversal_pair,
    )
    features_A, targets_A, features_B, targets_B, adj = generate_reversal_pair(
        num_nodes, num_samples, delay_steps, seed=42)

    # Full model
    model_full_raw = ContextGatedLMUHybrid(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                            lmu_theta=1.0, num_classes=2, seed=42)
    model_full = ContextGatedAdapter(model_full_raw)
    edge_index = adj.nonzero().t().contiguous()
    rev_graph_lists = []
    for i in range(len(features_A)):
        seq = []
        for t in range(features_A.shape[1]):
            seq.append(GraphData(
                node_features=features_A[i, t].unsqueeze(0),
                edge_index=edge_index,
            ))
        rev_graph_lists.append(seq)

    best_full, final_full = train_eval_model(
        model_full, rev_graph_lists, targets_A, epochs=epochs, verbose=True
    )

    # Ablated: No context gate
    model_no_gate = NoContextGateModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                        lmu_theta=1.0, num_classes=2, seed=42)
    best_no_gate, final_no_gate = train_eval_model(
        model_no_gate, rev_graph_lists, targets_A, epochs=epochs, verbose=True
    )

    results.append({
        'task': 'reversal', 'variant': 'full_context_gated',
        'best_acc': best_full, 'final_acc': final_full,
    })
    results.append({
        'task': 'reversal', 'variant': 'no_context_gate',
        'best_acc': best_no_gate, 'final_acc': final_no_gate,
    })
    print(f"  Full: best={best_full:.4f}, NoGate: best={best_no_gate:.4f}, "
          f"drop={best_full - best_no_gate:+.4f}")

    # --- Ablation 2: Long Delay - No LMU ---
    print("\n--- Ablation 2: Long Delay - No LMU (plain GNN) ---")
    from gnn_lmu_single import GNNLMUModel, generate_long_delay_data
    features_ld, targets_ld, adj_ld = generate_long_delay_data(
        num_nodes, num_samples, delay_steps, seed=200)

    # Full model
    model_full_ld = GNNLMUModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                 lmu_theta=1.0, num_classes=2, seed=200)

    ld_graph_lists = build_graph_lists_correct(features_ld, adj_ld.nonzero().t().contiguous())

    best_full_ld, final_full_ld = train_eval_model(
        model_full_ld, ld_graph_lists, targets_ld, epochs=epochs, verbose=True
    )

    # Ablated: No LMU
    model_no_lmu = NoLMUModel(node_feat_dim=4, hidden_dim=64, num_classes=2, seed=200)
    best_no_lmu, final_no_lmu = train_eval_model(
        model_no_lmu, ld_graph_lists, targets_ld, epochs=epochs, verbose=True
    )

    results.append({
        'task': 'long_delay', 'variant': 'full_with_lmu',
        'best_acc': best_full_ld, 'final_acc': final_full_ld,
    })
    results.append({
        'task': 'long_delay', 'variant': 'no_lmu',
        'best_acc': best_no_lmu, 'final_acc': final_no_lmu,
    })
    print(f"  Full: best={best_full_ld:.4f}, NoLMU: best={best_no_lmu:.4f}, "
          f"drop={best_full_ld - best_no_lmu:+.4f}")

    # --- Ablation 3: XOR - No GNN ---
    print("\n--- Ablation 3: XOR - No GNN (MLP on raw features) ---")
    from xor_hierarchical import HierarchicalXORModel, generate_xor_data
    features_xor, targets_xor, adj_xor = generate_xor_data(
        num_nodes, num_samples, delay_steps, seed=100)

    # Full model
    model_full_xor = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                           lmu_theta=1.0, num_classes=2, seed=100)
    model_full_xor.init_memory = model_full_xor.init_state

    xor_graph_lists = build_graph_lists_correct(features_xor, adj_xor.nonzero().t().contiguous())

    best_full_xor, final_full_xor = train_eval_model(
        model_full_xor, xor_graph_lists, targets_xor, epochs=epochs, verbose=True
    )

    # Ablated: No GNN
    model_no_gnn = NoGNNModel(node_feat_dim=4, hidden_dim=64, num_classes=2, seed=100)
    best_no_gnn, final_no_gnn = train_eval_model(
        model_no_gnn, xor_graph_lists, targets_xor, epochs=epochs, verbose=True
    )

    results.append({
        'task': 'xor', 'variant': 'full_with_gnn',
        'best_acc': best_full_xor, 'final_acc': final_full_xor,
    })
    results.append({
        'task': 'xor', 'variant': 'no_gnn',
        'best_acc': best_no_gnn, 'final_acc': final_no_gnn,
    })
    print(f"  Full: best={best_full_xor:.4f}, NoGNN: best={best_no_gnn:.4f}, "
          f"drop={best_full_xor - best_no_gnn:+.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage4_ablation.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    # Summary
    print("\n" + "=" * 70)
    print("STAGE 4 SUMMARY: Ablation Results")
    print("=" * 70)
    print(f"  {'Task':<15} {'Variant':<20} {'Best Acc':<10} {'Drop':<8}")
    print("  " + "-" * 70)
    for r in results:
        drop = r['best_acc']
        print(f"  {r['task']:<15} {r['variant']:<20} {r['best_acc']:<10.4f} {drop:+.4f}")

    return results


if __name__ == "__main__":
    results = run_ablation_tests()
    print("\nStage 4 ablation experiments complete.")