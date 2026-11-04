"""
Lightweight experiment using src/ Framework.
Processes samples individually (no batching) but with small scale for speed.
"""

import os
import json
import torch
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData
from src.strategies.silif_integration import SiLIFIntegration

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


def make_anatomical_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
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
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_graph_data(num_nodes, num_samples, seed=42):
    torch.manual_seed(seed)
    A = make_anatomical_adjacency(num_nodes, seed)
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


def run_light_experiment(ssm_type='diagonal', n_epochs=10, lr=1e-3, threshold=0.5,
                         num_samples=50, num_nodes=30):
    """Lightweight training experiment."""
    features, labels, adjacency = generate_graph_data(num_nodes, num_samples, seed=42)
    split = int(0.8 * num_samples)

    train_x, train_y = features[:split], labels[:split]
    test_x, test_y = features[split:], labels[split:]

    config = {
        'node_feat_dim': 4,
        'hidden_dim': 16,
        'ssm_state_dim': 16,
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

    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []

        for i in range(split):
            x = train_x[i].unsqueeze(0)
            gd = GraphData(node_features=x, edge_index=edge_index)
            output = model(gd)

            target = torch.zeros(1, 2)
            target[0, 0 if train_y[i] > 0 else 1] = 1.0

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
            for i in range(len(test_x)):
                x = test_x[i].unsqueeze(0)
                gd = GraphData(node_features=x, edge_index=edge_index)
                output = model(gd)
                pred = output.predictions.argmax(dim=1).item()
                true_label = 1 if test_y[i] > 0 else 0
                if pred == true_label:
                    correct += 1
                total += 1
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 5 == 0 or epoch == n_epochs - 1:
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
    ]

    for ssm_type, threshold in configs:
        print(f"\n{'='*60}")
        print(f"SSM: {ssm_type}, Threshold: {threshold}")
        print(f"{'='*60}")
        result = run_light_experiment(ssm_type=ssm_type, n_epochs=10, lr=1e-3,
                                      threshold=threshold, num_samples=50, num_nodes=30)
        results.append(result)
        print(f"Result: final_loss={result['final_loss']:.4f}, "
              f"best_test_acc={result['best_test_acc']:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'src_framework_light.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"{'SSM Type':<12} {'Threshold':<10} {'Final Loss':<12} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['ssm_type']:<12} {r['threshold']:<10} {r['final_loss']:<12.4f} {r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_all_experiments()
    print("\nAll experiments complete.")