"""
Fast batched experiment using src/ Framework.
Uses batching instead of per-sample loops for speed.
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData
from src.strategies.silif_integration import SiLIFIntegration

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


def make_anatomical_adjacency(num_nodes, connectivity='small_world', seed=42):
    torch.manual_seed(seed)
    if connectivity == 'small_world':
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
    else:
        A = torch.eye(num_nodes)
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_graph_data(num_nodes, num_samples, seed=42):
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


def run_fast_experiment(ssm_type='diagonal', n_epochs=20, lr=1e-3, threshold=0.5,
                        batch_size=16):
    """Fast batched training experiment."""
    num_nodes = 30
    num_samples = 200

    features, labels, adjacency = generate_graph_data(num_nodes, num_samples, seed=42)
    split = int(0.8 * num_samples)

    train_x, train_y = features[:split], labels[:split]
    test_x, test_y = features[split:], labels[split:]

    config = {
        'node_feat_dim': 4,
        'hidden_dim': 32,
        'ssm_state_dim': 32,
        'num_classes': 2,
        'ssm_type': ssm_type,
        'threshold': threshold,
        'surrogate_fn': 'fast_sigmoid',
        'surrogate_slope': 25.0,
        'enable_local_plasticity': True,
        'plasticity_lr': 1e-3,
    }
    model = SiLIFIntegration(config)

    edge_index = adjacency.nonzero().t().contiguous()

    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    history = {'train_loss': [], 'test_acc': []}

    num_batches = (split + batch_size - 1) // batch_size

    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []

        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]

            gd = GraphData(
                node_features=x_batch,
                edge_index=edge_index.unsqueeze(0).expand(x_batch.shape[0], -1, -1),
            )

            output = model(gd)

            target = torch.zeros(x_batch.shape[0], 2)
            for i, label in enumerate(y_batch):
                target[i, 0 if label > 0 else 1] = 1.0

            loss = ((output.predictions - target) ** 2).mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            epoch_losses.append(loss.item())

        avg_loss = sum(epoch_losses) / len(epoch_losses)
        history['train_loss'].append(avg_loss)

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                gd = GraphData(
                    node_features=x_batch,
                    edge_index=edge_index.unsqueeze(0).expand(x_batch.shape[0], -1, -1),
                )
                output = model(gd)
                preds = output.predictions.argmax(dim=1)
                for i, label in enumerate(y_batch):
                    true_label = 1 if label > 0 else 0
                    if preds[i].item() == true_label:
                        correct += 1
                    total += 1
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 5 == 0:
            print(f"  Epoch {epoch:2d}: loss={avg_loss:.4f}, test_acc={acc:.4f}")

    return {
        'ssm_type': ssm_type,
        'threshold': threshold,
        'n_epochs': n_epochs,
        'final_loss': history['train_loss'][-1],
        'initial_loss': history['train_loss'][0],
        'final_test_acc': history['test_acc'][-1],
        'best_test_acc': max(history['test_acc']),
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


def run_all_experiments():
    results = []
    configs = [
        ('diagonal', 0.5),
        ('hippo', 0.5),
        ('s4d', 0.5),
        ('leaky', 0.5),
    ]

    for ssm_type, threshold in configs:
        print(f"\n{'='*60}")
        print(f"SSM: {ssm_type}, Threshold: {threshold}")
        print(f"{'='*60}")
        result = run_fast_experiment(ssm_type=ssm_type, n_epochs=20, lr=1e-3,
                                     threshold=threshold, batch_size=16)
        results.append(result)
        print(f"Result: final_loss={result['final_loss']:.4f}, "
              f"best_test_acc={result['best_test_acc']:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'src_framework_experiments.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("SUMMARY: SSM Type Comparison")
    print("=" * 70)
    print(f"{'SSM Type':<12} {'Threshold':<10} {'Final Loss':<12} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['ssm_type']:<12} {r['threshold']:<10} {r['final_loss']:<12.4f} {r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_all_experiments()
    print("\nAll experiments complete.")