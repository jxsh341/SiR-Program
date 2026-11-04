"""
Stage 1: Unified Interface for Icarus + ALS Integration

Common interface that all specialized models implement. Stage 1 demonstrates
that context-gated reversal, GNN+LMU long delay, and hierarchical XOR can all
be trained through a single unified training loop.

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
# Common Data Structures
# ============================================================
class GraphSequence:
    """Standardized container for a sequence of graphs over time."""
    def __init__(self, features: torch.Tensor, edge_index: torch.Tensor):
        """
        features: [batch, time_steps, num_nodes, node_feat_dim]
        edge_index: [2, num_edges]
        """
        self.features = features
        self.edge_index = edge_index
        self.batch_size = features.size(0)
        self.time_steps = features.size(1)
        self.num_nodes = features.size(2)

    def to_graph_list(self) -> List[GraphData]:
        """Convert to list of GraphData (one per timestep)."""
        graph_list = []
        for t in range(self.time_steps):
            x_t = self.features[:, t]
            graph_list.append(GraphData(node_features=x_t, edge_index=self.edge_index))
        return graph_list


class TaskResult:
    """Standardized result container."""
    def __init__(self, task_name: str, model_name: str, config: Dict[str, Any],
                 best_acc: float, final_acc: float, epochs: int,
                 train_time_s: float):
        self.task_name = task_name
        self.model_name = model_name
        self.config = config
        self.best_acc = best_acc
        self.final_acc = final_acc
        self.epochs = epochs
        self.train_time_s = train_time_s
        self.timestamp = time.time()

    def to_dict(self) -> Dict[str, Any]:
        return {
            'task_name': self.task_name,
            'model_name': self.model_name,
            'config': self.config,
            'best_acc': self.best_acc,
            'final_acc': self.final_acc,
            'epochs': self.epochs,
            'train_time_s': self.train_time_s,
            'timestamp': self.timestamp,
        }

    def save(self, filename: str):
        path = os.path.join(RESULTS_DIR, filename)
        with open(path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        print(f"  Result saved to {path}")


# ============================================================
# Common Model Interface
# ============================================================
class HybridModelInterface(nn.Module):
    """
    Base interface that all specialized models wrap.

    Required methods:
    - forward(graph_list, memory) -> output with .predictions
    - init_state(batch_size) -> memory
    - get_trainable_params() -> list of parameters
    - freeze_component(name) / unfreeze_component(name)
    - get_component_names() -> list of names
    """

    def forward(self, graph_list: List[GraphData],
                memory: Optional[Any] = None) -> Any:
        raise NotImplementedError

    def init_state(self, batch_size: int = 1) -> Any:
        raise NotImplementedError

    def get_trainable_params(self) -> List[nn.Parameter]:
        raise NotImplementedError

    def freeze_component(self, component_name: str):
        raise NotImplementedError

    def unfreeze_component(self, component_name: str):
        raise NotImplementedError

    def get_component_names(self) -> List[str]:
        raise NotImplementedError


# ============================================================
# Adapters for Existing Prototype Models
# ============================================================
class LMUModelAdapter(HybridModelInterface):
    """
    Generic adapter for models with LMU-based interface:
    forward(graph_list, memory) -> output, init_state(batch_size)

    Works with: GNNLMUModel, HierarchicalXORModel, ContextGatedLMUHybrid
    """

    def __init__(self, model, component_names: Optional[List[str]] = None):
        super().__init__()
        self.model = model
        self._component_names = component_names or []

    def forward(self, graph_list: List[GraphData],
                memory: Optional[Any] = None) -> Any:
        # Handle ContextGatedLMUHybrid which has a different forward signature
        if type(self.model).__name__ == 'ContextGatedLMUHybrid':
            if memory is None:
                memory_A = self.model.net_A.init_state(graph_list[0].node_features.size(0))
                memory_B = self.model.net_B.init_state(graph_list[0].node_features.size(0))
            else:
                memory_A, memory_B = memory
            return self.model(
                graph_list, context_val=1.0, active_network=None,
                memory_A=memory_A, memory_B=memory_B,
            )
        return self.model(graph_list, memory)

    def init_state(self, batch_size: int = 1) -> Any:
        return self.model.init_state(batch_size)

    def get_trainable_params(self) -> List[nn.Parameter]:
        return [p for p in self.model.parameters() if p.requires_grad]

    def freeze_component(self, component_name: str):
        if hasattr(self.model, component_name):
            module = getattr(self.model, component_name)
            for p in module.parameters():
                p.requires_grad = False
        else:
            raise ValueError(f"Component '{component_name}' not found in model")

    def unfreeze_component(self, component_name: str):
        if hasattr(self.model, component_name):
            module = getattr(self.model, component_name)
            for p in module.parameters():
                p.requires_grad = True
        else:
            for p in self.model.parameters():
                p.requires_grad = True

    def get_component_names(self) -> List[str]:
        return self._component_names


# ============================================================
# Unified Training Loop
# ============================================================
class UnifiedTrainer:
    """
    Single training loop that works with any HybridModelInterface implementation.
    """

    def __init__(self, model: HybridModelInterface, lr=1e-3,
                 grad_clip: Optional[float] = None):
        self.model = model
        self.criterion = nn.CrossEntropyLoss()
        self.optimizer = torch.optim.Adam(model.get_trainable_params(), lr=lr)
        self.grad_clip = grad_clip

    def train_step(self, graph_sequence: GraphSequence,
                   targets: torch.Tensor) -> float:
        """Single training step on one graph sequence batch."""
        self.model.train()
        graph_list = graph_sequence.to_graph_list()
        batch_size = graph_sequence.batch_size
        memory = self.model.init_state(batch_size)

        # Handle ContextGatedLMUHybrid which has a different forward signature
        if type(self.model).__name__ == 'ContextGatedLMUHybrid':
            memory_A, memory_B = memory
            output = self.model(
                graph_list, context_val=1.0, active_network=None,
                memory_A=memory_A, memory_B=memory_B,
            )
        else:
            output = self.model.forward(graph_list, memory)
        loss = self.criterion(output.predictions, targets)

        self.optimizer.zero_grad()
        loss.backward()
        if self.grad_clip is not None:
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=self.grad_clip)
        self.optimizer.step()

        return loss.item()

    def evaluate(self, graph_sequence: GraphSequence,
                 targets: torch.Tensor) -> float:
        """Evaluate accuracy on one graph sequence batch."""
        self.model.eval()
        graph_list = graph_sequence.to_graph_list()
        batch_size = graph_sequence.batch_size
        memory = self.model.init_state(batch_size)

        # Handle ContextGatedLMUHybrid which has a different forward signature
        if type(self.model).__name__ == 'ContextGatedLMUHybrid':
            if memory is None:
                memory_A = self.model.net_A.init_state(batch_size)
                memory_B = self.model.net_B.init_state(batch_size)
            else:
                memory_A, memory_B = memory
            with torch.no_grad():
                output = self.model(
                    graph_list, context_val=1.0, active_network=None,
                    memory_A=memory_A, memory_B=memory_B,
                )
        else:
            with torch.no_grad():
                output = self.model.forward(graph_list, memory)
        preds = output.predictions.argmax(dim=1)
        acc = (preds == targets).float().mean().item()

        return acc

    def train_eval(self, graph_sequences: List[GraphSequence],
                   targets: torch.Tensor, epochs: int = 20,
                   verbose: bool = True) -> tuple:
        """Train for N epochs (online, one sequence at a time), return (best_acc, final_acc)."""
        best_acc = 0.0
        final_acc = 0.0
        for epoch in range(epochs):
            losses = []
            for seq, tgt in zip(graph_sequences, targets):
                loss = self.train_step(seq, tgt.unsqueeze(0))
                losses.append(loss)

            correct = 0
            total = 0
            for seq, tgt in zip(graph_sequences, targets):
                acc = self.evaluate(seq, tgt.unsqueeze(0))
                correct += int(round(acc))
                total += 1

            epoch_acc = correct / total if total > 0 else 0.0
            best_acc = max(best_acc, epoch_acc)
            final_acc = epoch_acc

            if verbose and epoch % 5 == 0:
                avg_loss = sum(losses) / len(losses) if losses else 0
                print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={epoch_acc:.4f}")

        return best_acc, final_acc


# ============================================================
# Experiment Runner
# ============================================================
def run_stage1_test():
    """Test unified interface with all three model types."""
    results = []

    print("=" * 70)
    print("STAGE 1: Unified Interface Test")
    print("=" * 70)

    num_nodes = 30

    # --- Test 1: Context-Gated Reversal ---
    print("\n--- Test 1: Context-Gated Reversal ---")
    from context_gated_lmu import (
        ContextGatedLMUHybrid, generate_reversal_pair,
    )
    features_A, targets_A, features_B, targets_B, adj = generate_reversal_pair(
        num_nodes, 20, 5, seed=42)
    model = ContextGatedLMUHybrid(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                   lmu_theta=1.0, num_classes=2, seed=42)
    adapter = LMUModelAdapter(model, component_names=['net_A', 'net_B', 'context_gate'])
    trainer = UnifiedTrainer(adapter, lr=1e-3)

    edge_index = adj.nonzero().t().contiguous()
    graph_seqs = []
    for i in range(len(features_A)):
        seq = GraphSequence(features_A[i].unsqueeze(0), edge_index)
        graph_seqs.append(seq)

    start = time.time()
    best_acc, final_acc = trainer.train_eval(
        graph_seqs, targets_A, epochs=20, verbose=True
    )
    train_time = time.time() - start

    result = TaskResult('reversal', 'context_gated_lmu',
                        {'hidden_dim': 64, 'lmu_order': 8},
                        best_acc, final_acc, 20, train_time)
    result.save('stage1_reversal.json')
    results.append(result)
    print(f"  RESULT: best={best_acc:.4f}, final={final_acc:.4f}, time={train_time:.1f}s")

    # --- Test 2: GNN+LMU Long Delay ---
    print("\n--- Test 2: GNN+LMU Long Delay ---")
    from gnn_lmu_single import GNNLMUModel, generate_long_delay_data
    features, targets, adj2 = generate_long_delay_data(num_nodes, 20, 50, seed=42)
    model2 = GNNLMUModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                          lmu_theta=1.0, num_classes=2, seed=42)
    adapter2 = LMUModelAdapter(model2, component_names=['W_in', 'W_msg', 'lmu', 'readout'])
    trainer2 = UnifiedTrainer(adapter2, lr=1e-3)

    graph_seqs2 = []
    for i in range(len(features)):
        seq = GraphSequence(features[i].unsqueeze(0),
                            adj2.nonzero().t().contiguous())
        graph_seqs2.append(seq)

    start = time.time()
    best_acc2, final_acc2 = trainer2.train_eval(
        graph_seqs2, targets, epochs=20, verbose=True
    )
    train_time2 = time.time() - start

    result2 = TaskResult('long_delay', 'gnn_lmu',
                         {'hidden_dim': 64, 'lmu_order': 8},
                         best_acc2, final_acc2, 20, train_time2)
    result2.save('stage1_long_delay.json')
    results.append(result2)
    print(f"  RESULT: best={best_acc2:.4f}, final={final_acc2:.4f}, time={train_time2:.1f}s")

    # --- Test 3: Hierarchical XOR ---
    print("\n--- Test 3: Hierarchical XOR ---")
    from xor_hierarchical import HierarchicalXORModel, generate_xor_data
    features3, targets3, adj3 = generate_xor_data(num_nodes, 20, 5, seed=42)
    model3 = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                   lmu_theta=1.0, num_classes=2, seed=42)
    adapter3 = LMUModelAdapter(model3, component_names=['W_in', 'W_msg', 'cue_scorer', 'lmu', 'readout'])
    trainer3 = UnifiedTrainer(adapter3, lr=1e-3)

    graph_seqs3 = []
    for i in range(len(features3)):
        seq = GraphSequence(features3[i].unsqueeze(0),
                            adj3.nonzero().t().contiguous())
        graph_seqs3.append(seq)

    start = time.time()
    best_acc3, final_acc3 = trainer3.train_eval(
        graph_seqs3, targets3, epochs=20, verbose=True
    )
    train_time3 = time.time() - start

    result3 = TaskResult('xor', 'hierarchical_xor',
                         {'hidden_dim': 64, 'lmu_order': 8},
                         best_acc3, final_acc3, 20, train_time3)
    result3.save('stage1_xor.json')
    results.append(result3)
    print(f"  RESULT: best={best_acc3:.4f}, final={final_acc3:.4f}, time={train_time3:.1f}s")

    # Summary
    print("\n" + "=" * 70)
    print("STAGE 1 SUMMARY: Unified interface works with all three models")
    print("=" * 70)
    for r in results:
        print(f"  {r.task_name:<15} {r.model_name:<20} "
              f"best={r.best_acc:.4f} final={r.final_acc:.4f} "
              f"time={r.train_time_s:.1f}s")

    return results


if __name__ == "__main__":
    results = run_stage1_test()
    print("\nStage 1 unified interface test complete.")