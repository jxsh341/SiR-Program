"""
Quick hierarchical XOR test at delay=10, lmu_order=16, single seed.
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


def run_quick_test():
    num_nodes = 30
    hidden_dim = 64
    lmu_order = 16
    delay_steps = 10
    seed = 42
    epochs = 40
    num_samples = 80

    print(f"Hierarchical XOR: delay={delay_steps}, lmu_order={lmu_order}, seed={seed}, epochs={epochs}")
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

    print(f"\nRESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    result = {
        'task': 'xor', 'delay_steps': delay_steps, 'seed': seed,
        'hidden_dim': hidden_dim, 'lmu_order': lmu_order,
        'num_samples': num_samples, 'epochs': epochs,
        'best_acc': best_acc, 'final_acc': final_acc,
    }
    results_path = os.path.join(RESULTS_DIR, 'xor_hierarchical_delay10_lmu16.json')
    with open(results_path, 'w') as f:
        json.dump(result, f, indent=2)
    print(f"Saved to {results_path}")


if __name__ == "__main__":
    run_quick_test()