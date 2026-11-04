"""
Stage 13-C: Context-Gated Reversal Under the Proper Held-Out Protocol

WHY
---
The single strongest result in the SIR program is the context-gated hybrid
scoring 1.0/1.0/1.0 (phase A / phase B / retention) on reversal learning, on
three synthetic topologies and on the real human connectome. But that result
came from a SINGLE seed per topology, and the legacy protocol evaluated the
phase-B test split after EVERY epoch and reported the maximum
(`phase_b_accs` in `context_gated_hybrid.py`) — the same selection leak the
audit found in Stages 7-C and 9.

Stage 13-C re-runs the headline reversal result with:
  * stratified 60/20/20 train/val/test splits for mapping A and mapping B
  * checkpoint selection by VALIDATION accuracy
  * the test split evaluated exactly once per phase, on the selected checkpoint
  * multiple seeds (fresh data + fresh model init each)

Phase A trains net_A (net_B frozen); phase B trains net_B (net_A frozen) —
exactly as the original. The only change is the evaluation protocol.

Usage:
    python -u prototypes/stage13c_context_gated_heldout.py --stage synthetic
    python -u prototypes/stage13c_context_gated_heldout.py --stage real
    python -u prototypes/stage13c_context_gated_heldout.py --pilot
"""

import os
import sys
import json
import time
import argparse

import numpy as np
import torch
import torch.nn as nn
from scipy.stats import t as student_t

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
RESULTS_DIR = os.path.join(PROTOTYPES_DIR, 'results')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)
os.makedirs(RESULTS_DIR, exist_ok=True)

from context_gated_hybrid import (
    ContextGatedHybrid,
    generate_reversal_pair,
    make_ring_adjacency,
)
from stage13_proper_splits import stratified_split, ci95
from stage9_real_connectome_all4 import load_real_connectome, connectome_to_edge_index


def make_small_world(num_nodes, seed=42):
    import importlib
    m = importlib.import_module('anatomical_context_gated')
    return m.make_small_world_adjacency(num_nodes, seed=seed)


def make_modular(num_nodes, seed=42):
    import importlib
    m = importlib.import_module('anatomical_context_gated')
    return m.make_modular_adjacency(num_nodes, seed=seed)


def build_graph_list(x_batch, edge_index):
    from src.core import GraphData
    seq_len = x_batch.shape[1]
    out = []
    for t in range(seq_len):
        out.append(GraphData(node_features=x_batch[:, t], edge_index=edge_index))
    return out


def eval_idx(model, features, targets, idx, edge_index, context_val, active_network,
             batch_size=16):
    """Accuracy on the given sample indices. Does not touch model state."""
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(idx), batch_size):
            sel = idx[b:b + batch_size]
            x_batch = features[sel]
            y_batch = targets[sel]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=context_val,
                           active_network=active_network,
                           spiking_state_A=state_A, spiking_state_B=state_B)
            preds = output.predictions.argmax(dim=1)
            correct += int((preds == y_batch).sum().item())
            total += len(y_batch)
    return correct / total if total else 0.0


def train_phase(model, features, targets, edge_index, train_idx, val_idx,
                context_val, active_network, epochs, lr=1e-3, batch_size=16,
                verbose=False):
    """Train one phase; select the checkpoint with the best VALIDATION accuracy."""
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)

    best_val = -1.0
    best_epoch = -1
    best_state = None

    n = len(train_idx)
    for epoch in range(epochs):
        model.train()
        # Fixed training order, matching the legacy context_gated_hybrid.py
        # loop exactly. Do NOT shuffle here: 13-C is a re-test of the legacy
        # claim under a better EVALUATION protocol, not a training change,
        # and shuffling would also make the run depend on global numpy RNG
        # state (i.e. non-reproducible).
        for b in range(0, n, batch_size):
            sel = [train_idx[i] for i in range(b, min(b + batch_size, n))]
            x_batch = features[sel]
            y_batch = targets[sel]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=context_val,
                           active_network=active_network,
                           spiking_state_A=state_A, spiking_state_B=state_B)
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        val_acc = eval_idx(model, features, targets, val_idx, edge_index,
                           context_val, active_network, batch_size)
        if val_acc > best_val:
            best_val = val_acc
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        if verbose and epoch % 10 == 0:
            print(f"      epoch {epoch:3d}: val={val_acc:.4f}")

    final_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    return best_state, best_val, best_epoch, final_state


def run_one_seed(features_A, targets_A, features_B, targets_B, adjacency,
                 seed, epochs, batch_size=16, lr=1e-3):
    """Full reversal protocol with proper splits, one seed."""
    edge_index = adjacency.nonzero().t().contiguous()

    trA, vaA, teA = stratified_split(targets_A, seed=seed)
    trB, vaB, teB = stratified_split(targets_B, seed=seed + 1)

    torch.manual_seed(seed)
    model = ContextGatedHybrid(node_feat_dim=4, hidden_dim=128, ssm_state_dim=128,
                               num_classes=2, ssm_type='diagonal', seed=seed)

    # ---- Phase A: train net_A, freeze net_B ----
    model.freeze_net_B()
    model.unfreeze_net_A()
    bestA, valA, epA, finalA = train_phase(
        model, features_A, targets_A, edge_index, trA, vaA,
        context_val=1.0, active_network='A', epochs=epochs, lr=lr, batch_size=batch_size)
    model.load_state_dict(bestA)
    phaseA_test = eval_idx(model, features_A, targets_A, teA, edge_index, 1.0, 'A', batch_size)

    # ---- Phase B: train net_B, freeze net_A ----
    model.freeze_net_A()
    model.unfreeze_net_B()
    bestB, valB, epB, finalB = train_phase(
        model, features_B, targets_B, edge_index, trB, vaB,
        context_val=0.0, active_network='B', epochs=epochs, lr=lr, batch_size=batch_size)
    model.load_state_dict(bestB)
    phaseB_test = eval_idx(model, features_B, targets_B, teB, edge_index, 0.0, 'B', batch_size)
    retention = eval_idx(model, features_A, targets_A, teA, edge_index, 1.0, 'A', batch_size)

    return {
        'phase_A_held_out': phaseA_test,
        'phase_B_held_out': phaseB_test,
        'phase_A_retention_after_B': retention,
        'val_A': valA, 'val_B': valB,
        'selected_epoch_A': epA, 'selected_epoch_B': epB,
        'n_train': len(trA), 'n_val': len(vaA), 'n_test': len(teA),
    }


def summarise(per_seed):
    def agg(vals):
        m, h, sd = ci95(vals)
        return {'mean': m, 'ci95_halfwidth': h, 'std': sd,
                'values': [float(v) for v in vals]}
    return {
        'phase_A': agg([s['phase_A_held_out'] for s in per_seed]),
        'phase_B': agg([s['phase_B_held_out'] for s in per_seed]),
        'retention': agg([s['phase_A_retention_after_B'] for s in per_seed]),
    }


def run_synthetic(seeds, samples, epochs):
    print("=" * 74)
    print("STAGE 13-C: CONTEXT-GATED REVERSAL — SYNTHETIC, HELD-OUT PROTOCOL")
    print("=" * 74)
    print(f"  samples/mapping={samples}  epochs/phase={epochs}  seeds={seeds}")

    topologies = [('ring', make_ring_adjacency),
                  ('small_world', make_small_world),
                  ('modular', make_modular)]
    results = {}

    for topo_name, adj_fn in topologies:
        print(f"\n--- topology: {topo_name} ---")
        per_seed = []
        for seed in seeds:
            t0 = time.time()
            torch.manual_seed(seed)
            adjacency = adj_fn(30, seed=42)
            (fA, tA), (fB, tB), _ = generate_reversal_pair(
                30, num_samples_per_mapping=samples, delay_steps=5, seed=seed)
            r = run_one_seed(fA, tA, fB, tB, adjacency, seed=seed, epochs=epochs)
            per_seed.append(r)
            print(f"  seed {seed}: A={r['phase_A_held_out']:.4f}  "
                  f"B={r['phase_B_held_out']:.4f}  "
                  f"retention={r['phase_A_retention_after_B']:.4f}  "
                  f"({time.time()-t0:.0f}s)")
            # Incremental save so a stalled/killed run keeps completed seeds.
            results[topo_name] = {'per_seed': list(per_seed), 'summary': summarise(per_seed)}
            with open(os.path.join(RESULTS_DIR,
                                   'stage13c_context_gated_synthetic_heldout.json'), 'w') as fh:
                json.dump(results, fh, indent=2)
        s = summarise(per_seed)
        results[topo_name] = {'per_seed': per_seed, 'summary': s}
        print(f"  {topo_name:<12} A={s['phase_A']['mean']:.4f}±{s['phase_A']['ci95_halfwidth']:.4f}"
              f"  B={s['phase_B']['mean']:.4f}±{s['phase_B']['ci95_halfwidth']:.4f}"
              f"  retention={s['retention']['mean']:.4f}±{s['retention']['ci95_halfwidth']:.4f}")

    return results


def run_real(seeds, samples, epochs):
    connectome_np, _ = load_real_connectome()
    if connectome_np is None:
        print("  ERROR: real connectome not found")
        return {}
    num_nodes = connectome_np.shape[0]
    adjacency = torch.tensor(connectome_np, dtype=torch.float32)

    print("=" * 74)
    print("STAGE 13-C: CONTEXT-GATED REVERSAL — REAL CONNECTOME, HELD-OUT PROTOCOL")
    print("=" * 74)
    print(f"  nodes={num_nodes}  samples/mapping={samples}  epochs/phase={epochs}  seeds={seeds}")

    per_seed = []
    for seed in seeds:
        t0 = time.time()
        torch.manual_seed(seed)
        (fA, tA), (fB, tB), _ = generate_reversal_pair(
            num_nodes, num_samples_per_mapping=samples, delay_steps=5, seed=seed)
        r = run_one_seed(fA, tA, fB, tB, adjacency, seed=seed, epochs=epochs)
        per_seed.append(r)
        print(f"  seed {seed}: A={r['phase_A_held_out']:.4f}  "
              f"B={r['phase_B_held_out']:.4f}  "
              f"retention={r['phase_A_retention_after_B']:.4f}  "
              f"({time.time()-t0:.0f}s)")
        # Incremental save so a stalled/killed run keeps completed seeds.
        out = {'per_seed': list(per_seed), 'summary': summarise(per_seed)}
        with open(os.path.join(RESULTS_DIR,
                               'stage13c_context_gated_real_heldout.json'), 'w') as fh:
            json.dump(out, fh, indent=2)
    s = summarise(per_seed)
    print(f"  real         A={s['phase_A']['mean']:.4f}±{s['phase_A']['ci95_halfwidth']:.4f}"
          f"  B={s['phase_B']['mean']:.4f}±{s['phase_B']['ci95_halfwidth']:.4f}"
          f"  retention={s['retention']['mean']:.4f}±{s['retention']['ci95_halfwidth']:.4f}")
    return {'per_seed': per_seed, 'summary': s}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', choices=['synthetic', 'real', 'both'], default='both')
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--samples', type=int, default=200)
    ap.add_argument('--epochs', type=int, default=30)
    ap.add_argument('--pilot', action='store_true')
    args = ap.parse_args()

    if args.pilot:
        args.seeds, args.samples, args.epochs = 1, 40, 6

    seeds = list(range(42, 42 + args.seeds))
    out = {}

    if args.stage in ('synthetic', 'both'):
        res = run_synthetic(seeds, args.samples, args.epochs)
        out['synthetic'] = res
        path = os.path.join(RESULTS_DIR, 'stage13c_context_gated_synthetic_heldout.json')
        with open(path, 'w') as f:
            json.dump(res, f, indent=2)
        print(f"\n  Saved: {path}")

    if args.stage in ('real', 'both'):
        res = run_real(seeds, args.samples, args.epochs)
        out['real'] = res
        path = os.path.join(RESULTS_DIR, 'stage13c_context_gated_real_heldout.json')
        with open(path, 'w') as f:
            json.dump(res, f, indent=2)
        print(f"\n  Saved: {path}")


if __name__ == '__main__':
    main()
