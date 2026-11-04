"""
Extended training: 60 epochs, larger hidden dim, tracking local plasticity activation.
Tests if local plasticity updates become non-zero with sufficient spike activity.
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


def run_extended(hidden_dim=64, ssm_dim=64, n_epochs=60, lr=5e-4, threshold=0.3,
                 num_samples=200, num_nodes=30, batch_size=16):
    """Extended training with larger capacity."""
    features, labels, adjacency = generate_graph_data(num_nodes, num_samples, seed=42)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], labels[:split]
    test_x, test_y = features[split:], labels[split:]

    config = {
        'node_feat_dim': 4, 'hidden_dim': hidden_dim, 'ssm_state_dim': ssm_dim,
        'num_classes': 2, 'ssm_type': 'diagonal',
        'threshold': threshold,
        'surrogate_fn': 'fast_sigmoid', 'surrogate_slope': 25.0,
        'enable_local_plasticity': True, 'plasticity_lr': 1e-3,
    }
    model = SiLIFIntegration(config)
    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    history = {'train_loss': [], 'test_acc': [], 'spike_ratio': [],
               'lp_updates': []}
    num_batches = (split + batch_size - 1) // batch_size

    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []
        epoch_spike_ratios = []
        epoch_lp_norms = []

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
            if output.spiking_state is not None:
                epoch_spike_ratios.append(output.spiking_state.abs().mean().item())
            if output.local_plasticity_updates:
                for k, v in output.local_plasticity_updates.items():
                    if torch.is_tensor(v):
                        epoch_lp_norms.append(v.abs().mean().item())

        avg_loss = sum(epoch_losses) / len(epoch_losses)
        avg_spike = sum(epoch_spike_ratios) / len(epoch_spike_ratios) if epoch_spike_ratios else 0
        avg_lp = sum(epoch_lp_norms) / len(epoch_lp_norms) if epoch_lp_norms else 0
        history['train_loss'].append(avg_loss)
        history['spike_ratio'].append(avg_spike)
        history['lp_updates'].append(avg_lp)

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

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}, "
                  f"spike={avg_spike:.4f}, lp_norm={avg_lp:.6f}")

    return {
        'hidden_dim': hidden_dim, 'ssm_dim': ssm_dim, 'n_epochs': n_epochs,
        'threshold': threshold,
        'final_loss': history['train_loss'][-1],
        'initial_loss': history['train_loss'][0],
        'final_test_acc': history['test_acc'][-1],
        'best_test_acc': max(history['test_acc']),
        'final_spike_ratio': history['spike_ratio'][-1],
        'final_lp_norm': history['lp_updates'][-1],
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
        'spike_history': history['spike_ratio'],
        'lp_history': history['lp_updates'],
    }


def run_all():
    results = []
    configs = [
        (32, 32, 0.3),
        (64, 64, 0.3),
    ]
    for hd, sd, th in configs:
        print(f"\n{'='*60}")
        print(f"Hidden={hd}, SSM={sd}, Threshold={th}")
        print(f"{'='*60}")
        result = run_extended(hidden_dim=hd, ssm_dim=sd, n_epochs=60,
                              lr=5e-4, threshold=th, batch_size=16)
        results.append(result)
        print(f"Result: final_loss={result['final_loss']:.4f}, "
              f"best_acc={result['best_test_acc']:.4f}, "
              f"final_spike={result['final_spike_ratio']:.4f}, "
              f"final_lp={result['final_lp_norm']:.6f}")

    results_path = os.path.join(RESULTS_DIR, 'extended_experiment.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("SUMMARY: Extended Training")
    print("=" * 70)
    print(f"{'Hidden':<8} {'SSM':<6} {'Thresh':<8} {'Final Loss':<12} {'Best Acc':<10} {'Spike':<8} {'LP Norm':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['hidden_dim']:<8} {r['ssm_dim']:<6} {r['threshold']:<8} "
              f"{r['final_loss']:<12.4f} {r['best_test_acc']:<10.4f} "
              f"{r['final_spike_ratio']:<8.4f} {r['final_lp_norm']:<10.6f}")

    return results


if __name__ == "__main__":
    results = run_all()
    print("\nAll experiments complete.")