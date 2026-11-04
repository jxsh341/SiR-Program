"""
Stage 5: Cross-Task Transfer for Icarus + ALS Integration

Test whether representations learned on one task transfer to another.
Protocol:
1. Train model on Task A (reversal) until convergence
2. Freeze the shared backbone (encoder + LMU)
3. Replace the task head with a new head for Task B (XOR or long delay)
4. Train only the new head on Task B
5. Compare against training Task B from scratch

If transfer works, Task B should learn faster/reach higher accuracy with
frozen backbone + new head than from scratch.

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
# Shared Backbone (from stage3)
# ============================================================
class SharedBackbone(nn.Module):
    """Shared GNN encoder + LMU cell."""
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 lmu_theta=1.0, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order

        torch.manual_seed(seed)

        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        self._make_lmu(lmu_order, hidden_dim, lmu_theta, seed)

        self.W_to_lmu = nn.Linear(hidden_dim, hidden_dim)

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

    def forward_gnn(self, x, edge_index):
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
        graph_repr = h.mean(dim=1)
        return graph_repr

    def forward_lmu(self, graph_repr, memory):
        lmu_input = self.W_to_lmu(graph_repr)
        u_proj = self.W_input(lmu_input)
        new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)
        lmu_output = self.W_out(new_memory)
        return new_memory, lmu_output


class TransferModel(nn.Module):
    """
    Model with shared backbone and task-specific head.
    Supports: train backbone on task A, freeze backbone, train head on task B.
    """
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 lmu_theta=1.0, num_classes=2, seed=42):
        super().__init__()

        self.backbone = SharedBackbone(node_feat_dim, hidden_dim, lmu_order,
                                        lmu_theta, seed)
        self.head = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_memory(self, batch_size=1):
        device = next(self.parameters()).device
        return torch.zeros(batch_size, self.backbone.lmu_order, device=device)

    def forward(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if memory is None:
            memory = self.init_memory(batch_size)

        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index

            graph_repr = self.backbone.forward_gnn(x, edge_index)
            memory, _ = self.backbone.forward_lmu(graph_repr, memory)

        predictions = self.head(memory)
        output = type('Output', (), {
            'predictions': predictions,
            'memory': memory,
        })()
        return output

    def freeze_backbone(self):
        for p in self.backbone.parameters():
            p.requires_grad = False

    def unfreeze_backbone(self):
        for p in self.backbone.parameters():
            p.requires_grad = True

    def replace_head(self, num_classes=2):
        self.head = nn.Sequential(
            nn.Linear(self.backbone.lmu_order, 64),
            nn.ReLU(),
            nn.Linear(64, num_classes),
        )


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


def generate_reversal_data(num_nodes, num_samples, delay_steps, seed=42):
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


def generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    half = num_nodes // 2

    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 0 if cue_node < num_nodes // 2 else 1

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


def build_graph_lists(features, edge_index):
    """Build graph lists: one list per sample, each containing per-timestep GraphData."""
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
# Training / Evaluation
# ============================================================
def train_eval_model(model, graph_lists, targets, epochs=30, lr=1e-3,
                     freeze_backbone=False, verbose=True):
    """Train and evaluate a model."""
    criterion = nn.CrossEntropyLoss()

    if freeze_backbone:
        model.freeze_backbone()
        optimizer = torch.optim.Adam(model.head.parameters(), lr=lr)
    else:
        model.unfreeze_backbone()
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


# ============================================================
# Cross-Task Transfer Experiment
# ============================================================
def run_transfer_tests():
    """
    Cross-task transfer protocol:
    1. Train on Task A (reversal) - backbone learns representations
    2. Freeze backbone, replace head, train on Task B (XOR or long delay)
    3. Compare against training Task B from scratch (backbone not frozen)
    
    If transfer works: frozen backbone + new head should learn Task B
    faster/better than from scratch.
    """
    results = []

    print("=" * 70)
    print("STAGE 5: Cross-Task Transfer")
    print("=" * 70)

    num_nodes = 30
    num_samples = 60
    delay_steps = 5
    epochs = 30

    # Generate data
    print("\n--- Generating data ---")
    features_rev, targets_rev, features_rev_b, targets_rev_b, adj_rev = generate_reversal_data(
        num_nodes, num_samples, delay_steps, seed=42)
    features_xor, targets_xor, adj_xor = generate_xor_data(
        num_nodes, num_samples, delay_steps, seed=100)
    features_ld, targets_ld, adj_ld = generate_long_delay_data(
        num_nodes, num_samples, delay_steps, seed=200)

    # Build graph lists
    rev_graph_lists = build_graph_lists(features_rev, adj_rev.nonzero().t().contiguous())
    xor_graph_lists = build_graph_lists(features_xor, adj_xor.nonzero().t().contiguous())
    ld_graph_lists = build_graph_lists(features_ld, adj_ld.nonzero().t().contiguous())

    # Split targets
    split = int(0.8 * num_samples)

    # --- Experiment 1: Reversal -> XOR transfer ---
    print("\n--- Transfer 1: Reversal -> XOR ---")

    # Model A: Train on reversal
    model_a = TransferModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                             lmu_theta=1.0, num_classes=2, seed=42)
    print("  Training backbone on reversal...")
    best_rev, _ = train_eval_model(
        model_a, rev_graph_lists, targets_rev, epochs=epochs, verbose=True,
    )
    print(f"  Reversal best acc: {best_rev:.4f}")

    # Model B: Freeze backbone, new head for XOR
    model_b = TransferModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                             lmu_theta=1.0, num_classes=2, seed=42)
    # Copy backbone weights from model_a
    model_b.backbone.load_state_dict(model_a.backbone.state_dict())
    model_b.replace_head(num_classes=2)
    model_b.freeze_backbone()

    print("  Training XOR head with frozen backbone (transfer)...")
    best_xor_transfer, _ = train_eval_model(
        model_b, xor_graph_lists, targets_xor, epochs=epochs,
        freeze_backbone=True, verbose=True,
    )

    # Model C: Train XOR from scratch (no transfer)
    model_c = TransferModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                             lmu_theta=1.0, num_classes=2, seed=42)
    print("  Training XOR from scratch (no transfer)...")
    best_xor_scratch, _ = train_eval_model(
        model_c, xor_graph_lists, targets_xor, epochs=epochs,
        freeze_backbone=False, verbose=True,
    )

    transfer_gain = best_xor_transfer - best_xor_scratch
    results.append({
        'transfer': 'reversal->xor',
        'scratch_acc': best_xor_scratch,
        'transfer_acc': best_xor_transfer,
        'gain': transfer_gain,
    })
    print(f"  Scratch: {best_xor_scratch:.4f}, Transfer: {best_xor_transfer:.4f}, "
          f"Gain: {transfer_gain:+.4f}")

    # --- Experiment 2: Reversal -> Long Delay transfer ---
    print("\n--- Transfer 2: Reversal -> Long Delay ---")

    # Model D: Freeze backbone, new head for long delay
    model_d = TransferModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                             lmu_theta=1.0, num_classes=2, seed=42)
    model_d.backbone.load_state_dict(model_a.backbone.state_dict())
    model_d.replace_head(num_classes=2)
    model_d.freeze_backbone()

    print("  Training long delay head with frozen backbone (transfer)...")
    best_ld_transfer, _ = train_eval_model(
        model_d, ld_graph_lists, targets_ld, epochs=epochs,
        freeze_backbone=True, verbose=True,
    )

    # Model E: Train long delay from scratch
    model_e = TransferModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                             lmu_theta=1.0, num_classes=2, seed=42)
    print("  Training long delay from scratch (no transfer)...")
    best_ld_scratch, _ = train_eval_model(
        model_e, ld_graph_lists, targets_ld, epochs=epochs,
        freeze_backbone=False, verbose=True,
    )

    transfer_gain_ld = best_ld_transfer - best_ld_scratch
    results.append({
        'transfer': 'reversal->long_delay',
        'scratch_acc': best_ld_scratch,
        'transfer_acc': best_ld_transfer,
        'gain': transfer_gain_ld,
    })
    print(f"  Scratch: {best_ld_scratch:.4f}, Transfer: {best_ld_transfer:.4f}, "
          f"Gain: {transfer_gain_ld:+.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage5_cross_task_transfer.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    # Summary
    print("\n" + "=" * 70)
    print("STAGE 5 SUMMARY: Cross-Task Transfer")
    print("=" * 70)
    print(f"  {'Transfer':<20} {'Scratch':<10} {'Transfer':<10} {'Gain':<10}")
    print("  " + "-" * 70)
    for r in results:
        print(f"  {r['transfer']:<20} {r['scratch_acc']:<10.4f} "
              f"{r['transfer_acc']:<10.4f} {r['gain']:+.4f}")

    return results


if __name__ == "__main__":
    results = run_transfer_tests()
    print("\nStage 5 cross-task transfer complete.")