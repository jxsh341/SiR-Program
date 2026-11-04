"""
Training and Evaluation Harness for Hybrid Spiking-Continuous Model (v2)

Tests the combined prototype on:
1. Graph-dependent classification (adjacent vs distance >= 3) - from ALS benchmark
2. Spiking activity analysis (sparsity, latency)

Generates results in the results/ directory.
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
    """Create fixed anatomical adjacency (Icarus constraint - not learned)."""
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


def generate_graph_classification_data(num_nodes, num_samples, seed=42):
    """
    Graph-dependent classification: nodes are marked pairs.
    Label = 1 if marked nodes are adjacent, 0 if distance >= 3.
    """
    torch.manual_seed(seed)
    A = make_anatomical_adjacency(num_nodes, 'small_world', seed)

    features = []
    labels = []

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
            if common.any():
                label = 0.5
            else:
                label = 0.0

        features.append(x)
        labels.append(label)

    return torch.stack(features), torch.tensor(labels), A


def evaluate_graph_classification(model, features, labels, adjacency):
    """Evaluate accuracy on graph-dependent classification."""
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for i in range(len(features)):
            x = features[i].unsqueeze(0)  # [1, num_nodes, input_dim]
            state = model.init_state(batch_size=1)
            out, _ = model(x, state)  # [1, num_nodes, output_dim]
            pred = out.mean(dim=1)  # [1, output_dim]
            pred_adj = 1.0 if pred[0, 0] > pred[0, 1] else 0.0
            true_label = 1.0 if labels[i] > 0 else 0.0
            if pred_adj == true_label:
                correct += 1
            total += 1
    return correct / total if total > 0 else 0.0


def run_experiments():
    """Run all experiments and save results."""
    results = {}

    # Experiment 1: Graph-dependent classification
    print("=" * 60)
    print("Experiment 1: Graph-Dependent Classification")
    print("=" * 60)
    num_nodes = 30
    num_samples = 100
    features, labels, adjacency = generate_graph_classification_data(
        num_nodes, num_samples, seed=42
    )
    print(f"Samples: {num_samples}, Nodes: {num_nodes}")
    print(f"Label distribution: adj={(labels == 1).sum().item()}, "
          f"non-adj={(labels == 0).sum().item()}, "
          f"ambiguous={(labels == 0.5).sum().item()}")

    # Split train/test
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

    # Train: convert labels to targets [batch, num_nodes, output_dim]
    print("\nTraining on graph classification...")
    train_targets = torch.zeros(split, num_nodes, 2)
    for i, label in enumerate(train_y):
        train_targets[i, :, 0 if label > 0 else 1] = 1.0

    history = train_hybrid(
        model, train_x, train_targets, adjacency,
        n_epochs=30, lr_global=1e-3, local_plasticity_every=5
    )
    print(f"Final training loss: {history['global_loss'][-1]:.6f}")

    # Evaluate
    acc = evaluate_graph_classification(model, test_x, test_y, adjacency)
    print(f"Test accuracy: {acc:.4f}")

    results['graph_classification'] = {
        'num_samples': num_samples,
        'num_nodes': num_nodes,
        'final_loss': history['global_loss'][-1],
        'test_accuracy': acc,
        'loss_history': history['global_loss'],
    }

    # Experiment 2: Spiking activity analysis
    print("\n" + "=" * 60)
    print("Experiment 2: Spiking Activity Analysis")
    print("=" * 60)

    model.eval()
    spike_ratios = []
    with torch.no_grad():
        for i in range(20):
            x = torch.randn(1, num_nodes, 4)
            state = model.init_state(batch_size=1)
            out, new_state = model(x, state)
            silif_state = new_state[0]
            s = silif_state[2]
            spike_ratios.append(s.mean().item())

    print(f"Mean spike ratio across 20 forward passes: {sum(spike_ratios) / len(spike_ratios):.4f}")
    print(f"Spike ratio range: [{min(spike_ratios):.4f}, {max(spike_ratios):.4f}]")

    results['spiking_activity'] = {
        'mean_spike_ratio': sum(spike_ratios) / len(spike_ratios),
        'min_spike_ratio': min(spike_ratios),
        'max_spike_ratio': max(spike_ratios),
    }

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'experiment_results.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Save model checkpoint
    checkpoint_path = os.path.join(RESULTS_DIR, 'hybrid_model.pt')
    torch.save({
        'model_state_dict': model.state_dict(),
        'config': {
            'num_nodes': num_nodes,
            'input_dim': 4,
            'hidden_dim': 16,
            'output_dim': 2,
            'latency_steps': 8,
            'combination': 'additive',
        }
    }, checkpoint_path)
    print(f"Model checkpoint saved to {checkpoint_path}")

    return results


if __name__ == "__main__":
    results = run_experiments()
    print("\nAll experiments complete.")