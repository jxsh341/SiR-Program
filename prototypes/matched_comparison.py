"""
Matched comparison: context-gated networks on ring vs anatomical graphs
with identical hyperparameters (80 samples, 40 epochs, lr=1e-3).
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData
from prototypes.anatomical_context_gated import (
    make_ring_adjacency, make_small_world_adjacency, make_modular_adjacency,
    make_anatomical_adjacency, generate_reversal_pair, ContextGatedNetwork,
)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


def train_context_gated_matched(model, features_A, targets_A, features_B, targets_B,
                                 adjacency, num_nodes, delay_steps,
                                 phase_a_epochs=40, phase_b_epochs=40,
                                 lr=1e-3, num_samples=80, batch_size=16,
                                 seed=42, verbose=True):
    split_A = int(0.8 * len(features_A))
    train_x_A, train_y_A = features_A[:split_A], targets_A[:split_A]
    test_x_A, test_y_A = features_A[split_A:], targets_A[split_A:]
    
    split_B = int(0.8 * len(features_B))
    train_x_B, train_y_B = features_B[:split_B], targets_B[:split_B]
    test_x_B, test_y_B = features_B[split_B:], targets_B[split_B:]
    
    seq_len = train_x_A.shape[1]
    edge_index = adjacency.nonzero().t().contiguous()
    
    # Phase A
    model.freeze_network(model.encoder_B)
    model.freeze_network(model.readout_B)
    model.unfreeze_network(model.encoder_A)
    model.unfreeze_network(model.readout_A)
    
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    criterion = nn.CrossEntropyLoss()
    num_batches = (split_A + batch_size - 1) // batch_size
    
    for epoch in range(phase_a_epochs):
        model.train()
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_A)
            x_batch = train_x_A[start:end]
            y_batch = train_y_A[start:end]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0, active_network='A')
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b+batch_size]
            y_batch = test_y_A[b:b+batch_size]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0, active_network='A')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a = correct / total
    
    # Phase B
    model.freeze_network(model.encoder_A)
    model.freeze_network(model.readout_A)
    model.unfreeze_network(model.encoder_B)
    model.unfreeze_network(model.readout_B)
    
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    num_batches = (split_B + batch_size - 1) // batch_size
    
    for epoch in range(phase_b_epochs):
        model.train()
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_B)
            x_batch = train_x_B[start:end]
            y_batch = train_y_B[start:end]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=0.0, active_network='B')
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_B), batch_size):
            x_batch = test_x_B[b:b+batch_size]
            y_batch = test_y_B[b:b+batch_size]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=0.0, active_network='B')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_b = correct / total
    
    # Retention
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b+batch_size]
            y_batch = test_y_A[b:b+batch_size]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0, active_network='A')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_ret = correct / total
    
    return acc_a, acc_b, acc_a_ret


def run_matched_comparison():
    results = []
    
    configs = [
        ('ring', make_ring_adjacency, {}),
        ('small_world', make_small_world_adjacency, {}),
        ('modular', make_modular_adjacency, {}),
    ]
    
    for topo_name, topo_fn, topo_kwargs in configs:
        print(f"\n{'='*60}")
        print(f"Topology: {topo_name}")
        print(f"{'='*60}")
        
        adjacency = topo_fn(30, seed=42)
        (features_A, targets_A), (features_B, targets_B), _ = generate_reversal_pair(
            30, num_samples_per_mapping=80, delay_steps=5,
            seed=42, adjacency=adjacency)
        
        model = ContextGatedNetwork(
            node_feat_dim=4, hidden_dim=128, num_classes=2,
            threshold=0.5, seed=42,
        )
        
        acc_a, acc_b, acc_a_ret = train_context_gated_matched(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, 30, 5,
            phase_a_epochs=40, phase_b_epochs=40,
            lr=1e-3, num_samples=80, batch_size=16,
            seed=42, verbose=True,
        )
        
        results.append({
            'topology': topo_name,
            'phase_a_acc': acc_a,
            'phase_b_acc': acc_b,
            'phase_a_retention': acc_a_ret,
        })
        
        print(f"  RESULT: PhaseA={acc_a:.4f}, PhaseB={acc_b:.4f}, Retention={acc_a_ret:.4f}")
    
    results_path = os.path.join(RESULTS_DIR, 'matched_comparison.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "="*60)
    print("MATCHED COMPARISON SUMMARY")
    print("="*60)
    print(f"{'Topology':<15} {'PhaseA':<8} {'PhaseB':<8} {'Retention':<10}")
    print("-" * 60)
    for r in results:
        print(f"{r['topology']:<15} {r['phase_a_acc']:<8.4f} {r['phase_b_acc']:<8.4f} "
              f"{r['phase_a_retention']:<10.4f}")
    
    return results


if __name__ == "__main__":
    results = run_matched_comparison()
    print("\nMatched comparison complete.")