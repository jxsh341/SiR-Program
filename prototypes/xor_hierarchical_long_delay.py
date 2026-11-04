"""
Hierarchical XOR: Longer Delay Tests (delay=10, 20, 50)
Verify the hierarchical model works with extended temporal gaps.

All work confined to SIR program directory.
"""

import os
import json
import torch
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from prototypes.xor_hierarchical import (
    HierarchicalXORModel, generate_xor_data, train_eval,
)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')


def run_long_delay_tests():
    results = []

    num_nodes = 30
    num_samples = 100
    hidden_dim = 64
    lmu_order = 8

    seeds = [42, 100, 200]

    for delay_steps in [10, 20, 50]:
        epochs = 40
        print(f"\n{'='*70}")
        print(f"Hierarchical XOR: hidden={hidden_dim}, lmu_order={lmu_order}, delay={delay_steps}")
        print(f"{'='*70}")

        delay_results = []

        for seed in seeds:
            features, targets, adjacency = generate_xor_data(
                num_nodes, num_samples, delay_steps, seed=seed)

            model = HierarchicalXORModel(
                node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
                lmu_theta=1.0, num_classes=2, seed=seed,
            )

            best_acc, final_acc, history = train_eval(
                model, features, targets, adjacency, num_nodes,
                epochs=epochs, lr=1e-3, batch_size=16, seed=seed,
                verbose=True,
            )

            delay_results.append({
                'seed': seed, 'best_acc': best_acc, 'final_acc': final_acc,
            })
            print(f"  seed={seed}: best={best_acc:.4f}, final={final_acc:.4f}")

        avg_best = sum(r['best_acc'] for r in delay_results) / len(delay_results)
        avg_final = sum(r['final_acc'] for r in delay_results) / len(delay_results)
        above_70 = sum(1 for r in delay_results if r['best_acc'] >= 0.70)

        results.append({
            'task': 'xor', 'hidden_dim': hidden_dim, 'lmu_order': lmu_order,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'avg_best_acc': avg_best, 'avg_final_acc': avg_final,
            'above_70': above_70, 'total_runs': len(delay_results),
            'per_seed': delay_results,
        })

        print(f"\n  DELAY={delay_steps} SUMMARY: avg_best={avg_best:.4f}, avg_final={avg_final:.4f}, "
              f">=0.70: {above_70}/{len(delay_results)}")

    results_path = os.path.join(RESULTS_DIR, 'xor_hierarchical_long_delay.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("HIERARCHICAL XOR LONG DELAY SUMMARY")
    print("="*70)
    print(f"{'Delay':<8} {'Avg Best':<10} {'Avg Final':<10} {'>=0.70':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['delay_steps']:<8} {r['avg_best_acc']:<10.4f} {r['avg_final_acc']:<10.4f} "
              f"{r['above_70']}/{r['total_runs']}")

    return results


if __name__ == "__main__":
    results = run_long_delay_tests()
    print("\nHierarchical XOR long delay tests complete.")