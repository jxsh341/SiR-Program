"""
Hierarchical XOR: delay=20 and delay=50 with lmu_order=32.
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


def run_test(delay_steps, lmu_order, seed, epochs=40, num_samples=80, hidden_dim=64):
    print(f"\n{'='*70}")
    print(f"Hierarchical XOR: delay={delay_steps}, lmu_order={lmu_order}, seed={seed}")
    print(f"{'='*70}")
    features, targets, adjacency = generate_xor_data(
        30, num_samples, delay_steps, seed=seed)

    model = HierarchicalXORModel(
        node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
        lmu_theta=1.0, num_classes=2, seed=seed,
    )

    best_acc, final_acc, history = train_eval(
        model, features, targets, adjacency, 30,
        epochs=epochs, lr=1e-3, batch_size=16, seed=seed, verbose=True,
    )

    print(f"RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")
    return best_acc, final_acc


if __name__ == "__main__":
    results = []

    # delay=20, lmu_order=32
    b, f = run_test(20, 32, seed=42)
    results.append({'delay': 20, 'lmu_order': 32, 'seed': 42, 'best_acc': b, 'final_acc': f})

    # delay=50, lmu_order=32
    b, f = run_test(50, 32, seed=42)
    results.append({'delay': 50, 'lmu_order': 32, 'seed': 42, 'best_acc': b, 'final_acc': f})

    results_path = os.path.join(RESULTS_DIR, 'xor_hierarchical_delay20_50.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("HIERARCHICAL XOR: DELAY 20 AND 50")
    print("="*70)
    print(f"{'Delay':<8} {'LMU':<6} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['delay']:<8} {r['lmu_order']:<6} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")