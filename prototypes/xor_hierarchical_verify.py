"""
Verify Hierarchical XOR stability across seeds.
Best config: hidden=64, lmu_order=8, delay=5.

All work confined to SIR program directory.
"""

import os
import json
import torch
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from prototypes.xor_hierarchical import (
    HierarchicalXORModel, generate_xor_data, train_eval, make_ring_adjacency,
    build_graph_list,
)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')


def run_verification():
    results = []

    num_nodes = 30
    hidden_dim = 64
    lmu_order = 8
    delay_steps = 5
    num_samples = 100
    epochs = 60

    for seed in [42, 100, 200, 300, 400, 500]:
        print(f"\n{'='*70}")
        print(f"Hierarchical XOR seed={seed}, hidden={hidden_dim}, lmu_order={lmu_order}, delay={delay_steps}")
        print(f"{'='*70}")

        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=seed)

        model = HierarchicalXORModel(
            node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
            lmu_theta=1.0, num_classes=2, seed=seed,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=seed, verbose=True,
        )

        results.append({
            'task': 'xor', 'seed': seed, 'hidden_dim': hidden_dim,
            'lmu_order': lmu_order, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT seed={seed}: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'xor_hierarchical_verify.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("HIERARCHICAL XOR VERIFICATION SUMMARY")
    print("="*70)
    print(f"{'Seed':<8} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['seed']:<8} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")

    avg_best = sum(r['best_acc'] for r in results) / len(results)
    avg_final = sum(r['final_acc'] for r in results) / len(results)
    above_70 = sum(1 for r in results if r['best_acc'] >= 0.70)
    print(f"\nAverage best_acc: {avg_best:.4f}")
    print(f"Average final_acc: {avg_final:.4f}")
    print(f"Runs with best_acc >= 0.70: {above_70}/{len(results)}")

    return results


if __name__ == "__main__":
    results = run_verification()
    print("\nHierarchical XOR verification complete.")