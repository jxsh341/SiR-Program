"""
Stage 6: Continual Learning for Icarus + ALS Integration

Test sequential task learning with retention measurement.
Protocol:
1. Train on Task 1 (reversal) -> measure acc on Task 1
2. Train on Task 2 (XOR) -> measure acc on Task 1 (retention) + Task 2
3. Train on Task 3 (long delay) -> measure acc on Task 1 + Task 2 + Task 3

Catastrophic forgetting = drop in accuracy on previously learned tasks
after learning new tasks.

Two conditions:
A. Shared weights (standard) - expect catastrophic forgetting
B. Context-gated (weight separation) - expect no forgetting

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
# Shared Backbone + Multiple Task Heads (continual learning)
# ============================================================
class ContinualModel(nn.Module):
    """
    Model with shared backbone and multiple task heads.
    Each task has its own head. Backbone is shared across tasks.
    
    For continual learning, we can either:
    - Shared weights (all tasks update backbone) -> catastrophic forgetting expected
    - Context-gated (separate backbone per task) -> no forgetting
    """
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 lmu_theta=1.0, num_tasks=3, seed=42,
                 context_gated=False):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order
        self.num_tasks = num_tasks
        self.context_gated = context_gated

        torch.manual_seed(seed)

        if context_gated:
            # Separate backbone per task (context-gated)
            self.backbones = nn.ModuleList([
                self._make_backbone(seed + i, i) for i in range(num_tasks)
            ])
        else:
            # Shared backbone (standard)
            self.backbone = self._make_backbone(seed, 0)

        # Task-specific heads
        self.heads = nn.ModuleList([
            nn.Sequential(
                nn.Linear(lmu_order, hidden_dim),
                nn.ReLU(),
                nn.Linear(hidden_dim, 2),
            )
            for _ in range(num_tasks)
        ])

    def _make_backbone(self, seed, task_idx):
        torch.manual_seed(seed)
        W_in = nn.Linear(4, 64)
        W_msg = nn.Linear(64 * 2, 64)
        W_to_lmu = nn.Linear(64, 64)

        # LMU matrices (registered as buffers on parent model)
        from scipy.linalg import expm
        order = 8
        theta = 1.0
        dt = 0.1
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
        Ad_np = expm(A_np * dt)
        A_half_np = expm(A_np * dt / 2)
        Bd_np = dt * A_half_np @ B_cont.numpy()

        # Register as buffers on parent model
        self.register_buffer(f'A_{task_idx}', torch.tensor(Ad_np, dtype=torch.float32))
        self.register_buffer(f'B_{task_idx}', torch.tensor(Bd_np, dtype=torch.float32).squeeze(-1))

        W_input = nn.Linear(64, order)
        W_out = nn.Linear(order, 64)

        return nn.ModuleDict({
            'W_in': W_in,
            'W_msg': W_msg,
            'W_to_lmu': W_to_lmu,
            'W_input': W_input,
            'W_out': W_out,
        })

    def get_backbone(self, task_idx):
        if self.context_gated:
            return self.backbones[task_idx]
        return self.backbone

    def init_memory(self, batch_size=1):
        device = next(self.parameters()).device
        return torch.zeros(batch_size, self.lmu_order, device=device)

    def forward(self, graph_list, memory=None, task_idx=0):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if memory is None:
            memory = self.init_memory(batch_size)

        backbone = self.get_backbone(task_idx)

        # For non-context-gated, all tasks share the same backbone buffers (A_0, B_0)
        lmu_task_idx = task_idx if self.context_gated else 0

        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index

            # GNN encode
            h = torch.relu(backbone['W_in'](x))
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(backbone['W_msg'](msg_input))

            num_edges = dst.size(0)
            batch_idx = torch.arange(batch_size, device=device).unsqueeze(1).expand(-1, num_edges)
            num_nodes = x.size(1)
            flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)
            flat_messages = messages.reshape(-1, 64)
            agg_flat = torch.zeros(batch_size * num_nodes, 64, device=device)
            agg_flat.index_add_(0, flat_dst, flat_messages)
            agg = agg_flat.reshape(batch_size, num_nodes, 64)

            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg

            h = h + agg
            graph_repr = h.mean(dim=1)

            # LMU update
            lmu_input = backbone['W_to_lmu'](graph_repr)
            u_proj = backbone['W_input'](lmu_input)
            A_buf = getattr(self, f'A_{lmu_task_idx}')
            B_buf = getattr(self, f'B_{lmu_task_idx}')
            memory = memory @ A_buf.T + u_proj * B_buf.unsqueeze(0)

        # Task-specific head
        predictions = self.heads[task_idx](memory)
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
def train_eval_task(model, graph_lists, targets, task_idx, epochs=20, lr=1e-3,
                    freeze_backbone=False, verbose=True):
    """Train on one task, evaluate on all tasks."""
    criterion = nn.CrossEntropyLoss()

    if freeze_backbone:
        # Only train the head for this task
        for p in model.parameters():
            p.requires_grad = False
        for p in model.heads[task_idx].parameters():
            p.requires_grad = True
        if model.context_gated:
            # For context-gated, also train this task's backbone
            for p in model.backbones[task_idx].parameters():
                p.requires_grad = True
        optimizer = torch.optim.Adam(
            [p for p in model.parameters() if p.requires_grad], lr=lr
        )
    else:
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    num_samples = len(graph_lists)
    split = int(0.8 * num_samples)
    train_seqs = graph_lists[:split]
    train_targets = targets[:split]
    test_seqs = graph_lists[split:]
    test_targets = targets[split:]

    best_acc = 0.0

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt in zip(train_seqs, train_targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = model.init_memory(batch_size)

            output = model(graph_list, memory, task_idx=task_idx)
            loss = criterion(output.predictions, tgt.unsqueeze(0))

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        # Evaluate on this task
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for graph_list, tgt in zip(test_seqs, test_targets):
                batch_size = graph_list[0].node_features.size(0)
                memory = model.init_memory(batch_size)
                output = model(graph_list, memory, task_idx=task_idx)
                preds = output.predictions.argmax(dim=1)
                correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
                total += 1

        best_acc = max(best_acc, correct / total if total > 0 else 0.0)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            acc = correct / total if total > 0 else 0.0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc


def eval_task(model, graph_lists, targets, task_idx):
    """Evaluate accuracy on a specific task."""
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for graph_list, tgt in zip(graph_lists, targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = model.init_memory(batch_size)
            output = model(graph_list, memory, task_idx=task_idx)
            preds = output.predictions.argmax(dim=1)
            correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
            total += 1
    return correct / total if total > 0 else 0.0


# ============================================================
# Continual Learning Experiment
# ============================================================
def run_continual_tests():
    """
    Continual learning protocol:
    1. Train on Task 1 (reversal) -> measure acc on Task 1
    2. Train on Task 2 (XOR) -> measure retention on Task 1 + acc on Task 2
    3. Train on Task 3 (long delay) -> measure retention on Task 1 + Task 2 + acc on Task 3
    
    Two conditions:
    A. Shared weights (standard) -> catastrophic forgetting expected
    B. Context-gated (weight separation per task) -> no forgetting expected
    """
    results = []

    print("=" * 70)
    print("STAGE 6: Continual Learning")
    print("=" * 70)

    num_nodes = 30
    num_samples = 60
    delay_steps = 5
    epochs = 20

    # Generate data
    print("\n--- Generating data ---")
    features_rev, targets_rev, _, _, adj_rev = generate_reversal_data(
        num_nodes, num_samples, delay_steps, seed=42)
    features_xor, targets_xor, adj_xor = generate_xor_data(
        num_nodes, num_samples, delay_steps, seed=100)
    features_ld, targets_ld, adj_ld = generate_long_delay_data(
        num_nodes, num_samples, delay_steps, seed=200)

    rev_graph_lists = build_graph_lists(features_rev, adj_rev.nonzero().t().contiguous())
    xor_graph_lists = build_graph_lists(features_xor, adj_xor.nonzero().t().contiguous())
    ld_graph_lists = build_graph_lists(features_ld, adj_ld.nonzero().t().contiguous())

    # Split for train/test
    split = int(0.8 * num_samples)
    rev_test = rev_graph_lists[split:]
    rev_test_t = targets_rev[split:]
    xor_test = xor_graph_lists[split:]
    xor_test_t = targets_xor[split:]
    ld_test = ld_graph_lists[split:]
    ld_test_t = targets_ld[split:]

    # =========================================================
    # Condition A: Shared weights (standard continual learning)
    # =========================================================
    print("\n--- Condition A: Shared Weights (Standard) ---")
    model_shared = ContinualModel(
        node_feat_dim=4, hidden_dim=64, lmu_order=8,
        lmu_theta=1.0, num_tasks=3, seed=42, context_gated=False,
    )

    # Task 1: Reversal
    print("  Task 1: Reversal...")
    acc_rev_1 = train_eval_task(
        model_shared, rev_graph_lists[:split], targets_rev[:split],
        task_idx=0, epochs=epochs, verbose=True,
    )
    acc_rev_1_test = eval_task(model_shared, rev_test, rev_test_t, 0)
    print(f"  Task 1 (reversal) train acc: {acc_rev_1:.4f}, test acc: {acc_rev_1_test:.4f}")

    # Task 2: XOR
    print("  Task 2: XOR...")
    acc_xor_2 = train_eval_task(
        model_shared, xor_graph_lists[:split], targets_xor[:split],
        task_idx=1, epochs=epochs, verbose=True,
    )
    # Retention on Task 1
    acc_rev_after_xor = eval_task(model_shared, rev_test, rev_test_t, 0)
    acc_xor_2_test = eval_task(model_shared, xor_test, xor_test_t, 1)
    print(f"  Task 2 (xor) train acc: {acc_xor_2:.4f}, test acc: {acc_xor_2_test:.4f}")
    print(f"  Task 1 retention after XOR: {acc_rev_after_xor:.4f} "
          f"(was {acc_rev_1_test:.4f}, change: {acc_rev_after_xor - acc_rev_1_test:+.4f})")

    # Task 3: Long Delay
    print("  Task 3: Long Delay...")
    acc_ld_3 = train_eval_task(
        model_shared, ld_graph_lists[:split], targets_ld[:split],
        task_idx=2, epochs=epochs, verbose=True,
    )
    acc_rev_after_ld = eval_task(model_shared, rev_test, rev_test_t, 0)
    acc_xor_after_ld = eval_task(model_shared, xor_test, xor_test_t, 1)
    acc_ld_3_test = eval_task(model_shared, ld_test, ld_test_t, 2)
    print(f"  Task 3 (long delay) train acc: {acc_ld_3:.4f}, test acc: {acc_ld_3_test:.4f}")
    print(f"  Task 1 retention after LD: {acc_rev_after_ld:.4f} "
          f"(change: {acc_rev_after_ld - acc_rev_1_test:+.4f})")
    print(f"  Task 2 retention after LD: {acc_xor_after_ld:.4f} "
          f"(change: {acc_xor_after_ld - acc_xor_2_test:+.4f})")

    results.append({
        'condition': 'shared_weights',
        'task1_train': acc_rev_1, 'task1_test': acc_rev_1_test,
        'task2_train': acc_xor_2, 'task2_test': acc_xor_2_test,
        'task3_train': acc_ld_3, 'task3_test': acc_ld_3_test,
        'task1_retention_after_task2': acc_rev_after_xor,
        'task1_retention_after_task3': acc_rev_after_ld,
        'task2_retention_after_task3': acc_xor_after_ld,
    })

    # =========================================================
    # Condition B: Context-gated (weight separation per task)
    # =========================================================
    print("\n--- Condition B: Context-Gated (Weight Separation) ---")
    model_ctx = ContinualModel(
        node_feat_dim=4, hidden_dim=64, lmu_order=8,
        lmu_theta=1.0, num_tasks=3, seed=42, context_gated=True,
    )

    # Task 1: Reversal
    print("  Task 1: Reversal...")
    acc_rev_1b = train_eval_task(
        model_ctx, rev_graph_lists[:split], targets_rev[:split],
        task_idx=0, epochs=epochs, verbose=True,
    )
    acc_rev_1b_test = eval_task(model_ctx, rev_test, rev_test_t, 0)
    print(f"  Task 1 (reversal) train acc: {acc_rev_1b:.4f}, test acc: {acc_rev_1b_test:.4f}")

    # Task 2: XOR
    print("  Task 2: XOR...")
    acc_xor_2b = train_eval_task(
        model_ctx, xor_graph_lists[:split], targets_xor[:split],
        task_idx=1, epochs=epochs, verbose=True,
    )
    acc_rev_after_xor_b = eval_task(model_ctx, rev_test, rev_test_t, 0)
    acc_xor_2b_test = eval_task(model_ctx, xor_test, xor_test_t, 1)
    print(f"  Task 2 (xor) train acc: {acc_xor_2b:.4f}, test acc: {acc_xor_2b_test:.4f}")
    print(f"  Task 1 retention after XOR: {acc_rev_after_xor_b:.4f} "
          f"(was {acc_rev_1b_test:.4f}, change: {acc_rev_after_xor_b - acc_rev_1b_test:+.4f})")

    # Task 3: Long Delay
    print("  Task 3: Long Delay...")
    acc_ld_3b = train_eval_task(
        model_ctx, ld_graph_lists[:split], targets_ld[:split],
        task_idx=2, epochs=epochs, verbose=True,
    )
    acc_rev_after_ld_b = eval_task(model_ctx, rev_test, rev_test_t, 0)
    acc_xor_after_ld_b = eval_task(model_ctx, xor_test, xor_test_t, 1)
    acc_ld_3b_test = eval_task(model_ctx, ld_test, ld_test_t, 2)
    print(f"  Task 3 (long delay) train acc: {acc_ld_3b:.4f}, test acc: {acc_ld_3b_test:.4f}")
    print(f"  Task 1 retention after LD: {acc_rev_after_ld_b:.4f} "
          f"(change: {acc_rev_after_ld_b - acc_rev_1b_test:+.4f})")
    print(f"  Task 2 retention after LD: {acc_xor_after_ld_b:.4f} "
          f"(change: {acc_xor_after_ld_b - acc_xor_2b_test:+.4f})")

    results.append({
        'condition': 'context_gated',
        'task1_train': acc_rev_1b, 'task1_test': acc_rev_1b_test,
        'task2_train': acc_xor_2b, 'task2_test': acc_xor_2b_test,
        'task3_train': acc_ld_3b, 'task3_test': acc_ld_3b_test,
        'task1_retention_after_task2': acc_rev_after_xor_b,
        'task1_retention_after_task3': acc_rev_after_ld_b,
        'task2_retention_after_task3': acc_xor_after_ld_b,
    })

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage6_continual_learning.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    # Summary
    print("\n" + "=" * 70)
    print("STAGE 6 SUMMARY: Continual Learning")
    print("=" * 70)
    for r in results:
        print(f"\n  Condition: {r['condition']}")
        print(f"    Task 1 (reversal): train={r['task1_train']:.4f}, test={r['task1_test']:.4f}")
        print(f"    Task 2 (xor): train={r['task2_train']:.4f}, test={r['task2_test']:.4f}")
        print(f"    Task 3 (long delay): train={r['task3_train']:.4f}, test={r['task3_test']:.4f}")
        print(f"    Task 1 retention after Task 2: {r['task1_retention_after_task2']:.4f} "
              f"(change: {r['task1_retention_after_task2'] - r['task1_test']:+.4f})")
        print(f"    Task 1 retention after Task 3: {r['task1_retention_after_task3']:.4f} "
              f"(change: {r['task1_retention_after_task3'] - r['task1_test']:+.4f})")
        print(f"    Task 2 retention after Task 3: {r['task2_retention_after_task3']:.4f} "
              f"(change: {r['task2_retention_after_task3'] - r['task2_test']:+.4f})")

    return results


if __name__ == "__main__":
    results = run_continual_tests()
    print("\nStage 6 continual learning complete.")