"""
Advanced Training Experiment: Combined Hybrid Model

Extended training with:
- More epochs
- Input gain tuning for SiLIF spiking activity
- Both global (BPTT) and local (plasticity) loss tracking
- Graph-dependent classification benchmark
- Results saved to results/
"""

import os
import json
import torch
import torch.nn as nn
import math
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'prototypes'))

from option5_combined_hybrid_v2 import HybridSpikingContinuousModel, train_hybrid

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


def make_anatomical_adjacency(num_nodes, connectivity='small_world', seed=42):
    torch.manual_seed(seed)
    if connectivity == 'ring':
        A = torch.zeros(num_nodes, num_nodes)
        for i in range(num_nodes):
            A[i, (i + 1) % num_nodes] = 1.0
            A[(i + 1) % num_nodes, i] = 1.0
    elif connectivity == 'small_world':
        A = torch.zeros(num_nodes, num_nodes)
        k = 4
        for i in range(num_nodes):
            for j in range(1, k + 1):
                A[i, (i + j) % num_nodes] = 1.0
                A[(i + j) % num_nodes, i] = 1.0
        for _ in range(num_nodes):
            i, j = torch.randint(0, num_nodes, (2,))
            A[i, j] = 1.0
            A[j, i] = 1.0
    elif connectivity == 'modular':
        A = torch.zeros(num_nodes, num_nodes)
        module_size = num_nodes // 4
        for m in range(4):
            start = m * module_size
            end = min((m + 1) * module_size, num_nodes)
            for i in range(start, end):
                for j in range(start, end):
                    if i != j:
                        A[i, j] = 1.0
        for m in range(3):
            A[m * module_size, (m + 1) * module_size] = 0.5
            A[(m + 1) * module_size, m * module_size] = 0.5
    else:
        A = torch.eye(num_nodes)
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_graph_data(num_nodes, num_samples, seed=42):
    """Graph-dependent classification dataset."""
    torch.manual_seed(seed)
    A = make_anatomical_adjacency(num_nodes, 'small_world', seed)
    features, labels = [], []
    for _ in range(num_samples):
        x = torch.randn(num_nodes, 4)
        node_a = torch.randint(0, num_nodes, (1,)).item()
        node_b = torch.randint(0, num_nodes, (1,)).item()
        while node_b == node_a:
            node_b = torch.randint(0, num_nodes, (1,)).item()
        x[node_a, 0] = 2.0
        x[node_b, 0] = -2.0
        adjacent = A[node_a, node_b] > 0
        if adjacent:
            label = 1.0
        else:
            common = (A[node_a] > 0) & (A[node_b] > 0)
            label = 0.5 if common.any() else 0.0
        features.append(x)
        labels.append(label)
    return torch.stack(features), torch.tensor(labels), A


def run_advanced_experiment():
    """Run extended training experiment."""
    print("=" * 70)
    print("ADVANCED HYBRID MODEL EXPERIMENT")
    print("=" * 70)

    num_nodes = 30
    num_samples = 200
    features, labels, adjacency = generate_graph_data(num_nodes, num_samples, seed=42)
    print(f"Samples: {num_samples}, Nodes: {num_nodes}")

    # Split
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], labels[:split]
    test_x, test_y = features[split:], labels[split:]

    # Build model
    model = HybridSpikingContinuousModel(
        num_nodes=num_nodes,
        input_dim=4,
        hidden_dim=16,
        output_dim=2,
        adjacency=adjacency,
        latency_steps=8,
        combination='additive'
    )

    # Train
    print("\nTraining (100 epochs, BPTT + local plasticity)...")
    train_targets = torch.zeros(split, num_nodes, 2)
    for i, label in enumerate(train_y):
        train_targets[i, :, 0 if label > 0 else 1] = 1.0

    history = train_hybrid(
        model, train_x, train_targets, adjacency,
        n_epochs=100, lr_global=1e-3, local_plasticity_every=5
    )

    print(f"Final loss: {history['global_loss'][-1]:.6f}")
    print(f"Loss reduction: {history['global_loss'][0]:.6f} -> {history['global_loss'][-1]:.6f}")
    print(f"Local updates: {sum(1 for u in history['local_updates'] if u > 0)}/{len(history['local_updates'])}")

    # Evaluate
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for i in range(len(test_x)):
            x = test_x[i].unsqueeze(0)
            state = model.init_state(batch_size=1)
            out, _ = model(x, state)
            pred = out.mean(dim=1)
            pred_adj = 1.0 if pred[0, 0] > pred[0, 1] else 0.0
            true_label = 1.0 if labels[split + i] > 0 else 0.0
            if pred_adj == true_label:
                correct += 1
            total += 1
    acc = correct / total
    print(f"Test accuracy: {acc:.4f} ({correct}/{total})")

    # Spike activity analysis
    print("\nSpike activity analysis...")
    spike_ratios = []
    with torch.no_grad():
        for i in range(50):
            x = torch.randn(1, num_nodes, 4)
            state = model.init_state(batch_size=1)
            out, new_state = model(x, state)
            silif_state = new_state[0]
            s = silif_state[2]
            spike_ratios.append(s.mean().item())

    print(f"Mean spike ratio: {sum(spike_ratios) / len(spike_ratios):.6f}")
    print(f"Max spike ratio: {max(spike_ratios):.6f}")

    # Save results
    results = {
        'config': {
            'num_nodes': num_nodes,
            'num_samples': num_samples,
            'hidden_dim': 16,
            'output_dim': 2,
            'latency_steps': 8,
            'epochs': 100,
            'lr_global': 1e-3,
        },
        'training': {
            'initial_loss': history['global_loss'][0],
            'final_loss': history['global_loss'][-1],
            'loss_reduction': history['global_loss'][0] - history['global_loss'][-1],
            'loss_history': history['global_loss'],
            'local_updates': history['local_updates'],
            'local_update_count': sum(1 for u in history['local_updates'] if u > 0),
        },
        'evaluation': {
            'test_accuracy': acc,
            'correct': correct,
            'total': total,
        },
        'spiking': {
            'mean_spike_ratio': sum(spike_ratios) / len(spike_ratios),
            'max_spike_ratio': max(spike_ratios),
            'spike_ratios': spike_ratios,
        },
    }

    results_path = os.path.join(RESULTS_DIR, 'advanced_experiment.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Save checkpoint
    ckpt_path = os.path.join(RESULTS_DIR, 'advanced_model.pt')
    torch.save({
        'model_state_dict': model.state_dict(),
        'config': results['config'],
    }, ckpt_path)
    print(f"Checkpoint saved to {ckpt_path}")

    return results


if __name__ == "__main__":
    results = run_advanced_experiment()
    print("\nAdvanced experiment complete.")