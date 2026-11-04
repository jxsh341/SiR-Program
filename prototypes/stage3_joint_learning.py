"""
Stage 3: Joint Learning for Icarus + ALS Integration

Multi-task joint model: shared GNN encoder + shared LMU memory +
task-specific readout heads for reversal, XOR, and long delay.

All tasks trained simultaneously with a combined loss:
L = L_reversal + L_xor + L_delay

All work confined to SIR program directory.
"""

import os
import json
import time
import torch
import torch.nn as nn
import sys
from typing import Optional, Dict, Any, List, Tuple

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
# Shared Encoder + LMU Core (jointly learned)
# ============================================================
class SharedEncoderLMU(nn.Module):
    """
    Shared backbone: GNN encoder + LMU cell.
    Used by all three tasks. Parameters are jointly optimized.
    """
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 lmu_theta=1.0, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order

        torch.manual_seed(seed)

        # GNN encoder (shared)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # LMU cell (shared)
        self.lmu = self._make_lmu_cell(lmu_order, hidden_dim, lmu_theta, seed)

        # Projection: graph repr -> LMU input
        self.W_to_lmu = nn.Linear(hidden_dim, hidden_dim)

    def _make_lmu_cell(self, order, input_dim, theta, seed):
        """Build LMU cell with fixed A, B matrices."""
        torch.manual_seed(seed)

        # Continuous-time LMU matrices
        A_cont = torch.zeros(order, order)
        B_cont = torch.zeros(order, 1)
        for i in range(order):
            for j in range(order):
                if i == j:
                    A_cont[i, j] = -(2 * i + 1) / (2 * theta)
                elif i > j:
                    A_cont[i, j] = (2 * i + 1) / theta
            B_cont[i, 0] = ((-1) ** i) * (2 * i + 1) / theta

        # Discretize
        from scipy.linalg import expm
        A_np = A_cont.numpy()
        dt = 0.1
        Ad_np = expm(A_np * dt)
        A_half_np = expm(A_np * dt / 2)
        Bd_np = dt * A_half_np @ B_cont.numpy()

        Ad = torch.tensor(Ad_np, dtype=torch.float32)
        Bd = torch.tensor(Bd_np, dtype=torch.float32).squeeze(-1)

        self.register_buffer('A', Ad)
        self.register_buffer('B', Bd)

        W_input = nn.Linear(input_dim, order)
        W_out = nn.Linear(order, input_dim)

        return nn.ModuleDict({
            'W_input': W_input,
            'W_out': W_out,
        })

    def forward_gnn(self, x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        """GNN encode: [batch, num_nodes, feat_dim] -> [batch, hidden_dim]"""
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
        graph_repr = h.mean(dim=1)  # [batch, hidden_dim]
        return graph_repr

    def forward_lmu(self, graph_repr: torch.Tensor, memory: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """LMU update: graph_repr [batch, hidden_dim], memory [batch, order]"""
        lmu_input = self.W_to_lmu(graph_repr)  # [batch, hidden_dim]
        u_proj = self.lmu['W_input'](lmu_input)  # [batch, order]
        new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)  # [batch, order]
        lmu_output = self.lmu['W_out'](new_memory)  # [batch, hidden_dim]
        return new_memory, lmu_output


# ============================================================
# Joint Multi-Task Model
# ============================================================
class JointMultiTaskModel(nn.Module):
    """
    Joint model: shared encoder + LMU + task-specific readout heads.
    
    Tasks:
    - reversal: 2-class classification (mapping A/B)
    - xor: 2-class classification (multi-cue XOR)
    - long_delay: 2-class classification (delayed response)
    
    All tasks share the encoder and LMU; only readout heads are task-specific.
    """
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 lmu_theta=1.0, seed=42):
        super().__init__()

        self.backbone = SharedEncoderLMU(node_feat_dim, hidden_dim, lmu_order,
                                          lmu_theta, seed)

        # Task-specific readout heads
        self.head_reversal = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )
        self.head_xor = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )
        self.head_delay = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def init_memory(self, batch_size: int = 1) -> torch.Tensor:
        device = next(self.parameters()).device
        return torch.zeros(batch_size, self.backbone.lmu_order, device=device)

    def forward(self, graph_list, memory: Optional[torch.Tensor] = None,
                task: str = 'reversal') -> Any:
        """
        graph_list: list of GraphData per timestep
        memory: [batch, lmu_order] LMU state
        task: 'reversal', 'xor', or 'long_delay'
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if memory is None:
            memory = self.init_memory(batch_size)

        for graph in graph_list:
            x = graph.node_features
            edge_index = graph.edge_index

            graph_repr = self.backbone.forward_gnn(x, edge_index)
            memory, _ = self.backbone.forward_lmu(graph_repr, memory)

        # Task-specific readout from LMU memory
        if task == 'reversal':
            predictions = self.head_reversal(memory)
        elif task == 'xor':
            predictions = self.head_xor(memory)
        elif task == 'long_delay':
            predictions = self.head_delay(memory)
        else:
            raise ValueError(f"Unknown task: {task}")

        output = type('Output', (), {
            'predictions': predictions,
            'memory': memory,
        })()
        return output

    def get_task_head(self, task: str) -> nn.Module:
        if task == 'reversal':
            return self.head_reversal
        elif task == 'xor':
            return self.head_xor
        elif task == 'long_delay':
            return self.head_delay
        else:
            raise ValueError(f"Unknown task: {task}")


# ============================================================
# Data Generators (reused from prototypes)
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
    """Reversal learning data: mapping flips between phases."""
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
    """Multi-cue XOR data."""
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
    """Long delay data."""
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


def build_graph_list(x_batch, edge_index):
    """Build list of GraphData per timestep from [batch, time_steps, nodes, feat]."""
    graph_list = []
    for t in range(x_batch.shape[1]):
        x_t = x_batch[:, t]
        graph_list.append(GraphData(node_features=x_t, edge_index=edge_index))
    return graph_list


# ============================================================
# Joint Training Loop
# ============================================================
class JointTrainer:
    """
    Multi-task joint training loop.
    
    Trains all three tasks simultaneously with a combined loss:
    L = w_rev * L_rev + w_xor * L_xor + w_delay * L_delay
    
    Each training step samples a batch from one task, computes loss,
    and backpropagates through the shared backbone.
    """

    def __init__(self, model: JointMultiTaskModel, lr=1e-3,
                 task_weights: Optional[Dict[str, float]] = None,
                 grad_clip: Optional[float] = None):
        self.model = model
        self.criterion = nn.CrossEntropyLoss()
        self.optimizer = torch.optim.Adam(model.parameters(), lr=lr)
        self.task_weights = task_weights or {'reversal': 1.0, 'xor': 1.0, 'long_delay': 1.0}
        self.grad_clip = grad_clip

    def train_step(self, graph_list, targets, task: str) -> float:
        """Single training step on one task batch."""
        self.model.train()
        batch_size = graph_list[0].node_features.size(0)
        memory = self.model.init_memory(batch_size)

        output = self.model(graph_list, memory, task=task)
        loss = self.criterion(output.predictions, targets)

        # Weight the loss by task importance
        loss = loss * self.task_weights[task]

        self.optimizer.zero_grad()
        loss.backward()
        if self.grad_clip is not None:
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=self.grad_clip)
        self.optimizer.step()

        return loss.item()

    def evaluate(self, graph_list, targets, task: str) -> float:
        """Evaluate accuracy on one task batch."""
        self.model.eval()
        batch_size = graph_list[0].node_features.size(0)
        memory = self.model.init_memory(batch_size)

        with torch.no_grad():
            output = self.model(graph_list, memory, task=task)
            preds = output.predictions.argmax(dim=1)
            acc = (preds == targets).float().mean().item()

        return acc

    def train_joint_epoch(self, task_data: Dict[str, Dict], batch_size: int = 8) -> Dict[str, float]:
        """
        Train one epoch across all tasks.
        
        task_data: {
            'reversal': {'graph_lists': [...], 'targets': tensor},
            'xor': {'graph_lists': [...], 'targets': tensor},
            'long_delay': {'graph_lists': [...], 'targets': tensor},
        }
        """
        self.model.train()
        task_losses = {task: [] for task in task_data}

        for task, data in task_data.items():
            graph_lists = data['graph_lists']
            targets = data['targets']
            num_samples = len(graph_lists)

            # Shuffle
            perm = torch.randperm(num_samples)

            for i in range(0, num_samples, batch_size):
                end = min(i + batch_size, num_samples)
                idx = perm[i:end]
                bs = end - i

                # Build batch graph list
                batch_graph_lists = []
                for j in idx:
                    batch_graph_lists.append(graph_lists[j])

                # We need to handle variable-length sequences
                # Simplest: train one at a time within batch
                for j in idx:
                    loss = self.train_step(graph_lists[j], targets[j:j+1], task)
                    task_losses[task].append(loss)

        return {task: sum(losses) / len(losses) if losses else 0.0
                for task, losses in task_losses.items()}

    def evaluate_all(self, task_data: Dict[str, Dict]) -> Dict[str, float]:
        """Evaluate accuracy on all tasks."""
        self.model.eval()
        task_accs = {}

        with torch.no_grad():
            for task, data in task_data.items():
                graph_lists = data['graph_lists']
                targets = data['targets']

                correct = 0
                total = 0
                for i in range(len(graph_lists)):
                    acc = self.evaluate(graph_lists[i], targets[i:i+1], task)
                    correct += int(round(acc))
                    total += 1

                task_accs[task] = correct / total if total > 0 else 0.0

        return task_accs


# ============================================================
# Stage 3 Experiment Runner
# ============================================================
def run_stage3_test():
    """
    Stage 3: Joint Learning.
    Train shared encoder + LMU + task heads on all three tasks simultaneously.
    Compare against separately trained models.
    """
    results = []

    print("=" * 70)
    print("STAGE 3: Joint Learning (Multi-Task)")
    print("=" * 70)

    num_nodes = 30
    num_samples = 40
    delay_steps = 5
    epochs = 30

    # Generate data for all three tasks
    print("\n--- Generating data ---")
    features_A, targets_A, features_B, targets_B, adj = generate_reversal_data(
        num_nodes, num_samples, delay_steps, seed=42
    )
    features_xor, targets_xor, adj_xor = generate_xor_data(num_nodes, num_samples, delay_steps, seed=100)
    features_ld, targets_ld, adj_ld = generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=200)

    # Build graph lists for each task
    task_data = {}

    # Reversal (use phase A data)
    rev_graph_lists = []
    for i in range(len(features_A)):
        rev_graph_lists.append(build_graph_list(features_A[i:i+1], adj.nonzero().t().contiguous()))
    task_data['reversal'] = {
        'graph_lists': rev_graph_lists,
        'targets': targets_A,
    }

    # XOR
    xor_graph_lists = []
    for i in range(len(features_xor)):
        xor_graph_lists.append(build_graph_list(features_xor[i:i+1], adj_xor.nonzero().t().contiguous()))
    task_data['xor'] = {
        'graph_lists': xor_graph_lists,
        'targets': targets_xor,
    }

    # Long delay
    ld_graph_lists = []
    for i in range(len(features_ld)):
        ld_graph_lists.append(build_graph_list(features_ld[i:i+1], adj_ld.nonzero().t().contiguous()))
    task_data['long_delay'] = {
        'graph_lists': ld_graph_lists,
        'targets': targets_ld,
    }

    # --- Joint Training ---
    print(f"\n--- Joint Training: {epochs} epochs, {num_samples} samples per task ---")
    model = JointMultiTaskModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                 lmu_theta=1.0, seed=42)
    trainer = JointTrainer(model, lr=1e-3)

    for epoch in range(epochs):
        losses = trainer.train_joint_epoch(task_data, batch_size=8)
        accs = trainer.evaluate_all(task_data)

        if epoch % 5 == 0 or epoch == epochs - 1:
            loss_str = ', '.join(f"{t}={l:.4f}" for t, l in losses.items())
            acc_str = ', '.join(f"{t}={a:.4f}" for t, a in accs.items())
            print(f"  Epoch {epoch:3d}: losses=[{loss_str}] accs=[{acc_str}]")

    final_accs = trainer.evaluate_all(task_data)

    # Save results
    result = {
        'task': 'joint_multi_task',
        'model': 'joint_multi_task_model',
        'config': {
            'hidden_dim': 64,
            'lmu_order': 8,
            'num_samples': num_samples,
            'delay_steps': delay_steps,
            'epochs': epochs,
        },
        'final_accs': final_accs,
        'chance': 0.5,
    }
    results.append(result)

    results_path = os.path.join(RESULTS_DIR, 'stage3_joint_learning.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    # Summary
    print("\n" + "=" * 70)
    print("STAGE 3 SUMMARY: Joint Learning Results")
    print("=" * 70)
    print(f"  {'Task':<15} {'Joint Acc':<12} {'Chance':<8} {'Above Chance':<14}")
    print("  " + "-" * 70)
    for task, acc in final_accs.items():
        above = acc - 0.5
        print(f"  {task:<15} {acc:<12.4f} {0.5:<8.4f} {above:+.4f}")

    print(f"\n  Joint model parameters: {sum(p.numel() for p in model.parameters()):,}")
    print(f"  Shared backbone params: {sum(p.numel() for p in model.backbone.parameters()):,}")
    print(f"  Task head params: {sum(p.numel() for p in model.head_reversal.parameters()) * 3:,}")

    return results


if __name__ == "__main__":
    results = run_stage3_test()
    print("\nStage 3 joint learning complete.")