"""
Test context-gated hybrid model on REAL Connectome 2.0 anatomical adjacency.

Uses the structural connectome extracted from sub-02 DWI data:
- 78 brain regions parcellated from DWI
- 3792 deterministic streamlines
- 360 non-zero connections (12% density)

All work confined to SIR program directory.
"""

import os
import json
import numpy as np
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData
from prototypes.context_gated_hybrid import ContextGatedHybrid

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)

# Load real connectome
CONNECTOME_PATH = r"C:\Users\user\SIR program\ds007739-main\sub-02\dwi\connectome.npy"
REGION_MAP_PATH = r"C:\Users\user\SIR program\ds007739-main\sub-02\dwi\region_map.npy"

connectome = np.load(CONNECTOME_PATH)
print(f"Real connectome shape: {connectome.shape}")
print(f"Non-zero connections: {(connectome > 0).sum()}")
print(f"Connectome range: [{connectome.min():.3f}, {connectome.max():.3f}]")

num_nodes = connectome.shape[0]
adjacency = torch.tensor(connectome, dtype=torch.float32)


def generate_reversal_data_with_context(num_nodes, num_samples, delay_steps,
                                         mapping='A', seed=42, adjacency=None):
    """Mapping A: channel 0 -> class 0, channel 1 -> class 1
    Mapping B: channel 0 -> class 1, channel 1 -> class 0"""
    torch.manual_seed(seed)
    features, targets = [], []
    context_val = 1.0 if mapping == 'A' else 0.0

    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        label = cue_channel if mapping == 'A' else 1 - cue_channel

        cue_node = torch.randint(0, num_nodes, (1,)).item()
        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, cue_channel] = 2.0
        x_cue[:, 2] = context_val
        seq.append(x_cue)
        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = context_val
            seq.append(x_blank)
        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 2] = context_val
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long)


def build_graph_list(x_batch, edge_index):
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


def train_eval_on_real_connectome(model, features_A, targets_A, features_B, targets_B,
                                   adjacency, num_nodes, delay_steps,
                                   epochs=40, lr=1e-3, batch_size=16,
                                   seed=42, verbose=True):
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    seq_len = features_A.shape[1]

    split_A = int(0.8 * len(features_A))
    train_x_A, train_y_A = features_A[:split_A], targets_A[:split_A]
    test_x_A, test_y_A = features_A[split_A:], targets_A[split_A:]

    split_B = int(0.8 * len(features_B))
    train_x_B, train_y_B = features_B[:split_B], targets_B[:split_B]
    test_x_B, test_y_B = features_B[split_B:], targets_B[split_B:]

    results = {}

    # Phase A: Train net_A, freeze net_B
    model.freeze_net_B()
    model.unfreeze_net_A()
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)

    if verbose:
        print(f"  Phase A: Training net_A (freeze net_B), {epochs} epochs")

    num_batches = (split_A + batch_size - 1) // batch_size
    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_A)
            x_batch = train_x_A[start:end]
            y_batch = train_y_A[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            loss = criterion(output.predictions, y_batch)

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
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b + batch_size]
            y_batch = test_y_A[b:b + batch_size]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a = correct / total
    results['phase_a_acc'] = acc_a
    if verbose:
        print(f"  Phase A test acc (mapping A): {acc_a:.4f}")

    # Phase B: Train net_B, freeze net_A
    model.freeze_net_A()
    model.unfreeze_net_B()
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)

    if verbose:
        print(f"  Phase B: Training net_B (freeze net_A), {epochs} epochs")

    phase_b_accs = []
    num_batches = (split_B + batch_size - 1) // batch_size
    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_B)
            x_batch = train_x_B[start:end]
            y_batch = train_y_B[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=0.0, active_network='B',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b + batch_size]
                y_batch = test_y_B[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state_A = model.net_A.init_state(bs)
                state_B = model.net_B.init_state(bs)
                output = model(graph_list, context_val=0.0, active_network='B',
                              spiking_state_A=state_A, spiking_state_B=state_B)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        phase_b_accs.append(acc)
        if verbose and epoch % 10 == 0:
            print(f"    Epoch {epoch:2d}: acc={acc:.4f}")

    acc_b = phase_b_accs[-1]
    best_b = max(phase_b_accs)
    results['phase_b_acc'] = acc_b
    results['phase_b_best_acc'] = best_b
    if verbose:
        print(f"  Phase B test acc (mapping B): {acc_b:.4f}, best: {best_b:.4f}")

    # Retention
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b + batch_size]
            y_batch = test_y_A[b:b + batch_size]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention'] = acc_a_retention
    if verbose:
        print(f"  Phase A retention after phase B: {acc_a_retention:.4f}")

    return results


def run_real_connectome_experiment():
    results = []

    num_nodes = connectome.shape[0]
    delay_steps = 5
    num_samples = 80

    print(f"\n{'='*70}")
    print(f"Context-Gated Hybrid on REAL Connectome 2.0 ({num_nodes} regions)")
    print(f"{'='*70}")

    # Generate reversal data on real connectome
    torch.manual_seed(42)
    features_A, targets_A = generate_reversal_data_with_context(
        num_nodes, num_samples, delay_steps, mapping='A', seed=42)
    features_B, targets_B = generate_reversal_data_with_context(
        num_nodes, num_samples, delay_steps, mapping='B', seed=100)

    model = ContextGatedHybrid(
        node_feat_dim=4, hidden_dim=128, ssm_state_dim=128,
        num_classes=2, ssm_type='diagonal', dt=0.01, threshold=1.0,
        surrogate_fn='fast_sigmoid', surrogate_slope=10.0,
        enable_local_plasticity=False, seed=42,
    )

    result = train_eval_on_real_connectome(
        model, features_A, targets_A, features_B, targets_B,
        adjacency, num_nodes, delay_steps,
        epochs=40, lr=1e-3, batch_size=16,
        seed=42, verbose=True,
    )

    result['num_nodes'] = num_nodes
    result['data_source'] = 'Connectome 2.0 ds007739 sub-02 DWI'
    result['delay_steps'] = delay_steps
    results.append(result)

    print(f"\n  RESULT: PhaseA={result['phase_a_acc']:.4f}, "
          f"PhaseB={result['phase_b_acc']:.4f}, "
          f"Retention={result['phase_a_retention']:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'context_gated_hybrid_real_connectome.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_real_connectome_experiment()
    print("\nReal connectome experiment complete.")