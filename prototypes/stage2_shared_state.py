"""
Stage 2: Shared State for Icarus + ALS Integration

A shared memory buffer that all three specialized models can read from and
write to, enabling cross-task communication and knowledge transfer.

Shared state design:
- SharedWorkingMemory: a buffer that stores task-agnostic representations
- Each model can write its LMU memory to the shared buffer after training
- Each model can read from the shared buffer to initialize its own memory
- Enables cross-task transfer: reversal learning representations help XOR,
  long-delay memory helps reversal, etc.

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
from stage1_unified_interface import (
    GraphSequence, TaskResult, HybridModelInterface, LMUModelAdapter,
    UnifiedTrainer,
)


# ============================================================
# Shared Working Memory
# ============================================================
class SharedWorkingMemory:
    """
    A shared memory buffer that stores task-agnostic representations.
    
    After each model trains on its task, its LMU memory state is written
    to the shared buffer. Other models can read from it to initialize
    their own memory, enabling cross-task transfer.
    
    The buffer stores:
    - task_memories: dict mapping task_name -> memory tensor
    - shared_representation: a consolidated vector aggregated across tasks
    - write_count: how many times each task has written
    """
    def __init__(self, memory_dim: int = 16):
        self.memory_dim = memory_dim
        self.task_memories: Dict[str, torch.Tensor] = {}
        self.shared_representation: Optional[torch.Tensor] = None
        self.write_count: Dict[str, int] = {}
        self.read_count: Dict[str, int] = {}

    def write(self, task_name: str, memory: torch.Tensor):
        """Write a task's memory state to the shared buffer."""
        # Store the raw memory
        self.task_memories[task_name] = memory.detach().clone()
        self.write_count[task_name] = self.write_count.get(task_name, 0) + 1

        # Update shared representation as running average of all task memories
        all_memories = list(self.task_memories.values())
        if all_memories:
            stacked = torch.stack([m.flatten() for m in all_memories])
            # Pad or truncate to memory_dim
            if stacked.size(1) > self.memory_dim:
                self.shared_representation = stacked.mean(dim=0)[:self.memory_dim]
            elif stacked.size(1) < self.memory_dim:
                padded = torch.zeros(len(all_memories), self.memory_dim)
                padded[:, :stacked.size(1)] = stacked
                self.shared_representation = padded.mean(dim=0)
            else:
                self.shared_representation = stacked.mean(dim=0)

    def read(self, task_name: str) -> Optional[torch.Tensor]:
        """Read a task's memory state from the shared buffer."""
        self.read_count[task_name] = self.read_count.get(task_name, 0) + 1
        return self.task_memories.get(task_name, None)

    def read_shared(self) -> Optional[torch.Tensor]:
        """Read the consolidated shared representation."""
        return self.shared_representation

    def get_stats(self) -> Dict[str, Any]:
        return {
            'task_memories': list(self.task_memories.keys()),
            'write_count': self.write_count,
            'read_count': self.read_count,
            'has_shared_representation': self.shared_representation is not None,
        }


# ============================================================
# Shared-State Model Wrapper
# ============================================================
class SharedStateModel(HybridModelInterface):
    """
    Wraps a model with shared working memory capabilities.
    
    After training, the model's memory is written to shared state.
    Before training, the model can initialize from shared state.
    """

    def __init__(self, model: HybridModelInterface, shared_memory: SharedWorkingMemory,
                 task_name: str, memory_dim: int = 16):
        super().__init__()
        self.model = model
        self.shared_memory = shared_memory
        self.task_name = task_name
        self.memory_dim = memory_dim

    def forward(self, graph_list: List,
                memory: Optional[Any] = None) -> Any:
        return self.model.forward(graph_list, memory)

    def init_state(self, batch_size: int = 1) -> Any:
        """Initialize state — try shared memory first, fall back to model init."""
        shared = self.shared_memory.read_shared()
        model_memory = self.model.init_state(batch_size)

        if shared is not None:
            # Try to use shared representation to initialize model memory
            # This is task-dependent; for LMU-based models, memory is [batch, order]
            if isinstance(model_memory, tuple):
                # Context-gated: (memory_A, memory_B)
                memory_A, memory_B = model_memory
                # Use shared rep to bias memory_A
                if shared.dim() == 1 and shared.size(0) >= memory_A.size(-1):
                    bias = shared[:memory_A.size(-1)].unsqueeze(0).expand_as(memory_A)
                    memory_A = memory_A + 0.1 * bias
                return (memory_A, memory_B)
            else:
                # Single memory tensor
                if shared.dim() == 1 and shared.size(0) >= model_memory.size(-1):
                    bias = shared[:model_memory.size(-1)].unsqueeze(0).expand_as(model_memory)
                    model_memory = model_memory + 0.1 * bias
                return model_memory

        return model_memory

    def get_trainable_params(self) -> List[nn.Parameter]:
        return self.model.get_trainable_params()

    def freeze_component(self, component_name: str):
        self.model.freeze_component(component_name)

    def unfreeze_component(self, component_name: str):
        self.model.unfreeze_component(component_name)

    def get_component_names(self) -> List[str]:
        return self.model.get_component_names()

    def write_to_shared(self, memory: Any):
        """Write the model's memory to shared state after training."""
        # Extract a flat vector from memory for sharing
        if isinstance(memory, tuple):
            # Context-gated: use memory_A
            mem_tensor = memory[0]
        else:
            mem_tensor = memory

        if mem_tensor.dim() > 1:
            mem_flat = mem_tensor.mean(dim=0)  # [order] or [hidden]
        else:
            mem_flat = mem_tensor

        # Project to memory_dim if needed
        if mem_flat.size(0) != self.memory_dim:
            if mem_flat.size(0) > self.memory_dim:
                mem_flat = mem_flat[:self.memory_dim]
            else:
                padded = torch.zeros(self.memory_dim)
                padded[:mem_flat.size(0)] = mem_flat
                mem_flat = padded

        self.shared_memory.write(self.task_name, mem_flat)

    def read_from_shared(self) -> Optional[torch.Tensor]:
        """Read shared representation."""
        return self.shared_memory.read_shared()


# ============================================================
# Stage 2 Experiment: Cross-Task Transfer via Shared State
# ============================================================
def run_stage2_test():
    """
    Test Stage 2: Train model A on task A, write to shared memory,
    then train model B on task B initialized from shared memory.
    Measure if shared state helps or hurts.
    """
    results = []

    print("=" * 70)
    print("STAGE 2: Shared State / Cross-Task Transfer")
    print("=" * 70)

    num_nodes = 30
    shared_memory = SharedWorkingMemory(memory_dim=16)

    num_samples = 20
    epochs = 15

    # --- Phase 1: Train reversal model, write to shared ---
    print("\n--- Phase 1: Context-Gated Reversal (writes to shared) ---")
    from context_gated_lmu import (
        ContextGatedLMUHybrid, generate_reversal_pair,
    )
    features_A, targets_A, features_B, targets_B, adj = generate_reversal_pair(
        num_nodes, num_samples, 5, seed=42)
    model_rev = ContextGatedLMUHybrid(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                       lmu_theta=1.0, num_classes=2, seed=42)
    adapter_rev = LMUModelAdapter(model_rev, component_names=['net_A', 'net_B', 'context_gate'])
    wrapper_rev = SharedStateModel(adapter_rev, shared_memory, 'reversal', memory_dim=16)
    trainer_rev = UnifiedTrainer(wrapper_rev, lr=1e-3)

    edge_index = adj.nonzero().t().contiguous()
    graph_seqs_rev = []
    for i in range(len(features_A)):
        seq = GraphSequence(features_A[i].unsqueeze(0), edge_index)
        graph_seqs_rev.append(seq)

    start = time.time()
    best_acc_rev, final_acc_rev = trainer_rev.train_eval(
        graph_seqs_rev, targets_A, epochs=epochs, verbose=True
    )
    train_time_rev = time.time() - start

    # Write reversal memory to shared state
    # Use the last memory state from training
    last_seq = graph_seqs_rev[-1]
    graph_list = last_seq.to_graph_list()
    mem = wrapper_rev.init_state(len(targets_A[-1:].unsqueeze(0)))
    wrapper_rev.write_to_shared(mem)

    print(f"  Reversal: best={best_acc_rev:.4f}, final={final_acc_rev:.4f}")
    print(f"  Shared state after reversal: {shared_memory.get_stats()}")

    result_rev = TaskResult('reversal', 'context_gated_lmu_shared',
                            {'hidden_dim': 64, 'lmu_order': 8, 'epochs': epochs},
                            best_acc_rev, final_acc_rev, epochs, train_time_rev)
    result_rev.save('stage2_reversal.json')
    results.append(result_rev)

    # --- Phase 2: Train XOR model, initialized from shared ---
    print("\n--- Phase 2: Hierarchical XOR (reads from shared) ---")
    from xor_hierarchical import HierarchicalXORModel, generate_xor_data
    features_xor, targets_xor, adj_xor = generate_xor_data(num_nodes, num_samples, 5, seed=100)
    model_xor = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                                      lmu_theta=1.0, num_classes=2, seed=100)
    adapter_xor = LMUModelAdapter(model_xor, component_names=['W_in', 'W_msg', 'cue_scorer', 'lmu', 'readout'])
    wrapper_xor = SharedStateModel(adapter_xor, shared_memory, 'xor', memory_dim=16)
    trainer_xor = UnifiedTrainer(wrapper_xor, lr=1e-3)

    graph_seqs_xor = []
    for i in range(len(features_xor)):
        seq = GraphSequence(features_xor[i].unsqueeze(0), adj_xor.nonzero().t().contiguous())
        graph_seqs_xor.append(seq)

    start = time.time()
    best_acc_xor, final_acc_xor = trainer_xor.train_eval(
        graph_seqs_xor, targets_xor, epochs=epochs, verbose=True
    )
    train_time_xor = time.time() - start

    # Write XOR memory to shared state
    last_seq_xor = graph_seqs_xor[-1]
    mem_xor = wrapper_xor.init_state(len(targets_xor[-1:].unsqueeze(0)))
    wrapper_xor.write_to_shared(mem_xor)

    print(f"  XOR: best={best_acc_xor:.4f}, final={final_acc_xor:.4f}")
    print(f"  Shared state after XOR: {shared_memory.get_stats()}")

    result_xor = TaskResult('xor', 'hierarchical_xor_shared',
                            {'hidden_dim': 64, 'lmu_order': 8, 'epochs': epochs,
                             'initialized_from_shared': True},
                            best_acc_xor, final_acc_xor, epochs, train_time_xor)
    result_xor.save('stage2_xor.json')
    results.append(result_xor)

    # --- Phase 3: Train long delay model, initialized from shared ---
    print("\n--- Phase 3: GNN+LMU Long Delay (reads from shared) ---")
    from gnn_lmu_single import GNNLMUModel, generate_long_delay_data
    features_ld, targets_ld, adj_ld = generate_long_delay_data(num_nodes, num_samples, 50, seed=200)
    model_ld = GNNLMUModel(node_feat_dim=4, hidden_dim=64, lmu_order=8,
                            lmu_theta=1.0, num_classes=2, seed=200)
    adapter_ld = LMUModelAdapter(model_ld, component_names=['W_in', 'W_msg', 'lmu', 'readout'])
    wrapper_ld = SharedStateModel(adapter_ld, shared_memory, 'long_delay', memory_dim=16)
    trainer_ld = UnifiedTrainer(wrapper_ld, lr=1e-3)

    graph_seqs_ld = []
    for i in range(len(features_ld)):
        seq = GraphSequence(features_ld[i].unsqueeze(0), adj_ld.nonzero().t().contiguous())
        graph_seqs_ld.append(seq)

    start = time.time()
    best_acc_ld, final_acc_ld = trainer_ld.train_eval(
        graph_seqs_ld, targets_ld, epochs=epochs, verbose=True
    )
    train_time_ld = time.time() - start

    print(f"  Long Delay: best={best_acc_ld:.4f}, final={final_acc_ld:.4f}")
    print(f"  Shared state after long delay: {shared_memory.get_stats()}")

    result_ld = TaskResult('long_delay', 'gnn_lmu_shared',
                           {'hidden_dim': 64, 'lmu_order': 8, 'epochs': epochs,
                            'initialized_from_shared': True},
                           best_acc_ld, final_acc_ld, epochs, train_time_ld)
    result_ld.save('stage2_long_delay.json')
    results.append(result_ld)

    # Summary
    print("\n" + "=" * 70)
    print("STAGE 2 SUMMARY: Shared state cross-task transfer")
    print("=" * 70)
    for r in results:
        print(f"  {r.task_name:<15} {r.model_name:<25} "
              f"best={r.best_acc:.4f} final={r.final_acc:.4f} "
              f"time={r.train_time_s:.1f}s")
    print(f"\n  Shared memory stats: {shared_memory.get_stats()}")

    return results


if __name__ == "__main__":
    results = run_stage2_test()
    print("\nStage 2 shared state test complete.")