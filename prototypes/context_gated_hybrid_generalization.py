"""
Test context-gated hybrid model on multi-cue XOR and long-delay tasks.
Generalizes the reversal-learning breakthrough to other hard temporal tasks.
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData
from prototypes.context_gated_hybrid import (
    ContextGatedHybrid, make_ring_adjacency,
)

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# Multi-cue XOR task data
# ============================================================
def generate_xor_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Multi-cue XOR: two cues on different channels, label = XOR of which channels.
    Features: channel 0 (cue A), channel 1 (cue B), channel 2 (context=1), channel 3 (response)
    Label: 1 if exactly one cue is active, 0 if both or neither.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_a_active = torch.randint(0, 2, (1,)).item()
        cue_b_active = torch.randint(0, 2, (1,)).item()
        label = int(cue_a_active != cue_b_active)  # XOR

        cue_node_a = torch.randint(0, num_nodes, (1,)).item()
        cue_node_b = torch.randint(0, num_nodes, (1,)).item()
        seq = []

        x_cue = torch.zeros(num_nodes, 4)
        if cue_a_active:
            x_cue[cue_node_a, 0] = 2.0
        if cue_b_active:
            x_cue[cue_node_b, 1] = 2.0
        x_cue[:, 2] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 2] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


# ============================================================
# Long-delay task data
# ============================================================
def generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Long delay: single cue at start, response after delay_steps.
    Must maintain temporal state through delay.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        label = cue_channel

        cue_node = torch.randint(0, num_nodes, (1,)).item()
        seq = []

        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, cue_channel] = 2.0
        x_cue[:, 2] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 2] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


# ============================================================
# Build graph list per timestep
# ============================================================
def build_graph_list(x_batch, edge_index):
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


# ============================================================
# Train and evaluate context-gated hybrid on a single task
# ============================================================
def train_eval_hybrid(model, features, targets, adjacency, num_nodes,
                       epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True):
    criterion = nn.CrossEntropyLoss()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = features.shape[1]
    edge_index = adjacency.nonzero().t().contiguous()

    num_batches = (split + batch_size - 1) // batch_size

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
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            loss = criterion(output.predictions, y_batch)

            optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}")

    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x), batch_size):
            x_batch = test_x[b:b + batch_size]
            y_batch = test_y[b:b + batch_size]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)

    acc = correct / total
    return acc


# ============================================================
# Run experiments
# ============================================================
def run_generalization_experiments():
    results = []

    # Multi-cue XOR
    print(f"\n{'='*70}")
    print("Context-Gated Hybrid: Multi-cue XOR")
    print(f"{'='*70}")
    num_nodes = 30
    delay_steps = 5
    num_samples = 80
    features, targets, adjacency = generate_xor_data(num_nodes, num_samples, delay_steps, seed=42)

    model = ContextGatedHybrid(
        node_feat_dim=4, hidden_dim=128, ssm_state_dim=128,
        num_classes=2, ssm_type='diagonal', dt=0.01, threshold=1.0,
        surrogate_fn='fast_sigmoid', surrogate_slope=10.0,
        enable_local_plasticity=False, seed=42,
    )

    acc_xor = train_eval_hybrid(model, features, targets, adjacency, num_nodes,
                                 epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True)
    print(f"  RESULT: XOR acc = {acc_xor:.4f}")
    results.append({'task': 'multi_cue_xor', 'nodes': num_nodes, 'delay': delay_steps,
                    'accuracy': acc_xor})

    # Long delay (50 steps)
    print(f"\n{'='*70}")
    print("Context-Gated Hybrid: Long Delay (50 steps)")
    print(f"{'='*70}")
    delay_steps = 50
    num_samples = 80
    features, targets, adjacency = generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42)

    model = ContextGatedHybrid(
        node_feat_dim=4, hidden_dim=128, ssm_state_dim=128,
        num_classes=2, ssm_type='diagonal', dt=0.01, threshold=1.0,
        surrogate_fn='fast_sigmoid', surrogate_slope=10.0,
        enable_local_plasticity=False, seed=42,
    )

    acc_delay = train_eval_hybrid(model, features, targets, adjacency, num_nodes,
                                   epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True)
    print(f"  RESULT: Long delay acc = {acc_delay:.4f}")
    results.append({'task': 'long_delay_50', 'nodes': num_nodes, 'delay': delay_steps,
                    'accuracy': acc_delay})

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'context_gated_hybrid_generalization.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("CONTEXT-GATED HYBRID GENERALIZATION SUMMARY")
    print("="*70)
    print(f"{'Task':<20} {'Nodes':<8} {'Delay':<8} {'Accuracy':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['task']:<20} {r['nodes']:<8} {r['delay']:<8} {r['accuracy']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_generalization_experiments()
    print("\nGeneralization experiments complete.")