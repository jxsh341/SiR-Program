"""
Step 2 quick test: XOR delay=20 with gradient clipping, lmu_order=32.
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
    HierarchicalXORModel, generate_xor_data, build_graph_list,
)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')


def train_eval_clipped(model, features, targets, adjacency, num_nodes,
                       epochs=40, lr=1e-3, batch_size=16, seed=42,
                       grad_clip=1.0, verbose=True):
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]

    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_acc = 0.0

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

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, acc


def run_tests():
    results = []

    num_nodes = 30
    num_samples = 80
    hidden_dim = 64
    seed = 42

    for delay_steps, lmu_order, grad_clip in [(20, 32, 1.0), (20, 32, 0.5)]:
        print(f"\n{'='*70}")
        print(f"XOR delay={delay_steps}, lmu_order={lmu_order}, grad_clip={grad_clip}, seed={seed}")
        print(f"{'='*70}")

        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=seed)

        model = HierarchicalXORModel(
            node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
            lmu_theta=1.0, num_classes=2, seed=seed,
        )

        best_acc, final_acc = train_eval_clipped(
            model, features, targets, adjacency, num_nodes,
            epochs=40, lr=1e-3, batch_size=16, seed=seed,
            grad_clip=grad_clip, verbose=True,
        )

        results.append({
            'task': 'xor', 'delay_steps': delay_steps, 'lmu_order': lmu_order,
            'grad_clip': grad_clip, 'seed': seed,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best={best_acc:.4f}, final={final_acc:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'xor_hierarchical_delay20_clipped.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved to {results_path}")

    print("\n" + "="*70)
    print("XOR DELAY=20 WITH GRADIENT CLIPPING — SUMMARY")
    print("="*70)
    for r in results:
        print(f"  order={r['lmu_order']}, clip={r['grad_clip']}: best={r['best_acc']:.4f}, final={r['final_acc']:.4f}")

    return results


if __name__ == "__main__":
    results = run_tests()
    print("\nStep 2 quick test complete.")