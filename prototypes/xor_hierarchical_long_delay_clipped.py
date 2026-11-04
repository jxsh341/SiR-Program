"""
Step 2: Push Hierarchical XOR to longer delays (20, 50) with gradient clipping.
Try to stabilize LMU at higher orders for longer delays.

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from prototypes.xor_hierarchical import (
    HierarchicalXORModel, generate_xor_data, train_eval, make_ring_adjacency,
    build_graph_list,
)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')


def train_eval_clipped(model, features, targets, adjacency, num_nodes,
                       epochs=40, lr=1e-3, batch_size=16, seed=42,
                       grad_clip=1.0, verbose=True):
    """Training with gradient clipping to stabilize LMU."""
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]

    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_acc = 0.0
    history = []

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            memory = model.init_state(bs)

            output = model(graph_list, memory)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=grad_clip)
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                memory = model.init_state(bs)

                output = model(graph_list, memory)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history[-1], history


def run_long_delay_tests():
    results = []

    num_nodes = 30
    num_samples = 80
    hidden_dim = 64
    seeds = [42, 100]

    configs = [
        (10, 16, 1.0),
        (20, 32, 1.0),
        (20, 32, 0.5),
        (50, 32, 1.0),
        (50, 32, 0.5),
    ]

    for delay_steps, lmu_order, grad_clip in configs:
        print(f"\n{'='*70}")
        print(f"XOR delay={delay_steps}, lmu_order={lmu_order}, grad_clip={grad_clip}")
        print(f"{'='*70}")

        delay_results = []

        for seed in seeds:
            features, targets, adjacency = generate_xor_data(
                num_nodes, num_samples, delay_steps, seed=seed)

            model = HierarchicalXORModel(
                node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
                lmu_theta=1.0, num_classes=2, seed=seed,
            )

            best_acc, final_acc, history = train_eval_clipped(
                model, features, targets, adjacency, num_nodes,
                epochs=40, lr=1e-3, batch_size=16, seed=seed,
                grad_clip=grad_clip, verbose=True,
            )

            delay_results.append({
                'seed': seed, 'best_acc': best_acc, 'final_acc': final_acc,
            })
            print(f"  seed={seed}: best={best_acc:.4f}, final={final_acc:.4f}")

        avg_best = sum(r['best_acc'] for r in delay_results) / len(delay_results)
        avg_final = sum(r['final_acc'] for r in delay_results) / len(delay_results)

        results.append({
            'task': 'xor', 'delay_steps': delay_steps, 'lmu_order': lmu_order,
            'grad_clip': grad_clip, 'num_samples': num_samples,
            'avg_best_acc': avg_best, 'avg_final_acc': avg_final,
            'per_seed': delay_results,
        })

        print(f"\n  SUMMARY delay={delay_steps}, order={lmu_order}, clip={grad_clip}: "
              f"avg_best={avg_best:.4f}, avg_final={avg_final:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'xor_hierarchical_long_delay_clipped.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("XOR LONG DELAY WITH GRADIENT CLIPPING — SUMMARY")
    print("="*70)
    print(f"{'Delay':<8} {'Order':<8} {'Clip':<8} {'Avg Best':<10} {'Avg Final':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['delay_steps']:<8} {r['lmu_order']:<8} {r['grad_clip']:<8} "
              f"{r['avg_best_acc']:<10.4f} {r['avg_final_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_long_delay_tests()
    print("\nXOR long delay with clipping tests complete.")