"""
Stage 13-D: Unified Architecture (Stage 8) Under the Held-Out Protocol

WHY
---
Stage 13-A/13-B re-ran the MODULAR architecture (Stage 7-C) under a proper
train/validation/test protocol. The headline comparison in the program —
"modular integration (Option A) beats unified architecture (Option B)",
Cognitive Index 0.6514 vs 0.4639 — still rested on best-epoch statistics,
because Stage 8 was never re-run under the same protocol.

Stage 13-D closes that gap. It re-runs the Stage 8 unified architecture with
exactly the same protocol, data generators, hyperparameters and capacity
definitions as Stage 13-A, so the two Cognitive Indices are directly
comparable and both are generalisation estimates.

Protocol (identical to Stage 13-A):
  1. stratified 60/20/20 train/val/test split per capacity
  2. train on train only
  3. select the checkpoint with the best VALIDATION accuracy
  4. evaluate TEST exactly once, on the selected checkpoint
  5. 5 seeds (fresh data + fresh model init each), mean +/- 95% CI

Usage:
    python -u prototypes/stage13d_unified_heldout.py
    python -u prototypes/stage13d_unified_heldout.py --pilot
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

# Thread count matters enormously here: the unified architecture runs tens of
# thousands of TINY (30-node, hidden_dim=64) tensor ops, so OpenMP barrier
# overhead dominates and extra threads make it slower, not faster. An earlier
# run with 13 threads stalled to <8% CPU with the machine otherwise idle.
# Pin the torch thread pool to the same value as the OMP env var.
_THREADS = int(os.environ.get('OMP_NUM_THREADS', '2'))
torch.set_num_threads(_THREADS)
torch.set_num_interop_threads(1) if _THREADS > 1 else None
print(f"[stage13d] torch threads = {_THREADS}")

# Reuse the Stage 8 components verbatim.
from stage8_unified_architecture import (
    UnifiedNeuralArchitecture,
    generate_memory_data,
    generate_perception_data,
    generate_reasoning_data,
    generate_adaptation_data,
    build_graph_lists_from_sequences,
    build_graph_lists_from_static,
)

from stage13_proper_splits import stratified_split, ci95


# ============================================================
# Protocol helpers for the unified model
# ============================================================
def _init_states(model, graph_list, batch_size):
    """The unified model carries three state tensors (see train_unified in
    stage8_unified_architecture.py)."""
    dev = graph_list[0].node_features.device
    memory = torch.zeros(batch_size, model.order, device=dev)
    silif_mem = torch.zeros(batch_size, model.hidden_dim, device=dev)
    silif_spike = torch.zeros(batch_size, model.hidden_dim, device=dev)
    return memory, silif_mem, silif_spike


def eval_split(model, graph_lists, targets):
    if not graph_lists:
        return 0.0
    model.eval()
    correct = 0
    with torch.no_grad():
        for gl, tgt in zip(graph_lists, targets):
            bs = gl[0].node_features.size(0)
            memory, silif_mem, silif_spike = _init_states(model, gl, bs)
            out = model(gl, memory, silif_mem, silif_spike)
            preds = out.predictions.argmax(dim=1)
            correct += int((preds == tgt.unsqueeze(0)).float().mean().item())
    return correct / len(graph_lists)


def train_select(model, train_gl, train_t, val_gl, val_t, epochs, lr=1e-3):
    """Train on train_gl; select by best VALIDATION accuracy. Test never seen."""
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    best_val = -1.0
    best_epoch = -1
    best_state = None

    for epoch in range(epochs):
        model.train()
        for gl, tgt in zip(train_gl, train_t):
            bs = gl[0].node_features.size(0)
            memory, silif_mem, silif_spike = _init_states(model, gl, bs)
            out = model(gl, memory, silif_mem, silif_spike)
            loss = criterion(out.predictions, tgt.unsqueeze(0))
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()

        val_acc = eval_split(model, val_gl, val_t)
        if val_acc > best_val:
            best_val = val_acc
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}

    final_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    return best_state, best_val, best_epoch, final_state


def held_out_eval(model, state, test_gl, test_t):
    model.load_state_dict(state)
    return eval_split(model, test_gl, test_t)


def build_model(seed):
    torch.manual_seed(seed)
    return UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64, order=8,
                                     num_classes=2, seed=seed)


def run_memory(feat, tgt, edge_index, build_seq, seed, epochs):
    tr, va, te = stratified_split(tgt, seed=seed)
    gl = build_seq(feat, edge_index)
    model = build_model(seed)
    best, val, ep, final = train_select(model, [gl[i] for i in tr], tgt[tr],
                                         [gl[i] for i in va], tgt[va], epochs=epochs)
    return {
        'held_out_acc': held_out_eval(model, best, [gl[i] for i in te], tgt[te]),
        'final_epoch_test_acc': held_out_eval(model, final, [gl[i] for i in te], tgt[te]),
        'val_acc_at_selection': val, 'selected_epoch': ep,
        'n_train': len(tr), 'n_val': len(va), 'n_test': len(te),
    }


def run_perception(feat, tgt, edge_index, build_static, seed, epochs):
    tr, va, te = stratified_split(tgt, seed=seed)
    gl = build_static(feat, edge_index)
    model = build_model(seed)
    best, val, ep, final = train_select(model, [gl[i] for i in tr], tgt[tr],
                                         [gl[i] for i in va], tgt[va], epochs=epochs)
    return {
        'held_out_acc': held_out_eval(model, best, [gl[i] for i in te], tgt[te]),
        'final_epoch_test_acc': held_out_eval(model, final, [gl[i] for i in te], tgt[te]),
        'val_acc_at_selection': val, 'selected_epoch': ep,
        'n_train': len(tr), 'n_val': len(va), 'n_test': len(te),
    }


def run_adaptation(featA, tgtA, featB, tgtB, edge_index, build_seq, seed, epochs):
    trA, vaA, teA = stratified_split(tgtA, seed=seed)
    trB, vaB, teB = stratified_split(tgtB, seed=seed + 1)
    glA = build_seq(featA, edge_index)
    glB = build_seq(featB, edge_index)
    model = build_model(seed)

    bestA, valA, epA, _ = train_select(model, [glA[i] for i in trA], tgtA[trA],
                                       [glA[i] for i in vaA], tgtA[vaA], epochs=epochs)
    phaseA = held_out_eval(model, bestA, [glA[i] for i in teA], tgtA[teA])

    model.load_state_dict(bestA)
    bestB, valB, epB, finalB = train_select(model, [glB[i] for i in trB], tgtB[trB],
                                             [glB[i] for i in vaB], tgtB[vaB], epochs=epochs)
    phaseB = held_out_eval(model, bestB, [glB[i] for i in teB], tgtB[teB])
    retention = held_out_eval(model, bestB, [glA[i] for i in teA], tgtA[teA])

    return {
        'phase_A_held_out': phaseA, 'phase_B_held_out': phaseB,
        'phase_A_retention_after_B': retention,
        'val_A': valA, 'val_B': valB,
        'selected_epoch_A': epA, 'selected_epoch_B': epB,
        'n_train': len(trA), 'n_val': len(vaA), 'n_test': len(teA),
    }


def cognitive_index(per_seed, use='held_out_acc'):
    """
    Recompute the Cognitive Index from held-out accuracies, using the SAME
    normalisation the original report used: score = (acc - 0.5) / 0.5, clipped
    to [0, 1]; adaptation = mean of phase A and phase B; index = mean of the
    four capacity scores.
    """
    def norm(acc):
        return max(0.0, min(1.0, (acc - 0.5) / 0.5))

    mem = np.mean([norm(s['memory'][use]) for s in per_seed])
    perc = np.mean([norm(s['perception'][use]) for s in per_seed])
    reas = np.mean([norm(s['reasoning'][use]) for s in per_seed])
    adapt = np.mean([
        (norm(s['adaptation']['phase_A_held_out']) + norm(s['adaptation']['phase_B_held_out'])) / 2
        for s in per_seed])
    return {
        'memory_score': float(mem), 'perception_score': float(perc),
        'reasoning_score': float(reas), 'adaptation_score': float(adapt),
        'aggregate': float((mem + perc + reas + adapt) / 4),
    }


def summarise(per_seed):
    def agg(vals):
        m, h, sd = ci95(vals)
        return {'mean': m, 'ci95_halfwidth': h, 'std': sd,
                'values': [float(v) for v in vals]}
    return {
        'memory': agg([s['memory']['held_out_acc'] for s in per_seed]),
        'perception': agg([s['perception']['held_out_acc'] for s in per_seed]),
        'reasoning': agg([s['reasoning']['held_out_acc'] for s in per_seed]),
        'adaptation_phase_A': agg([s['adaptation']['phase_A_held_out'] for s in per_seed]),
        'adaptation_phase_B': agg([s['adaptation']['phase_B_held_out'] for s in per_seed]),
        'adaptation_retention': agg([s['adaptation']['phase_A_retention_after_B'] for s in per_seed]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--seed-start', type=int, default=42,
                    help='first seed value (default 42)')
    ap.add_argument('--out', type=str, default='stage13d_unified_heldout.json',
                    help='output JSON filename (use distinct names when '
                         'splitting the seed range across parallel jobs)')
    ap.add_argument('--samples', type=int, default=200)
    ap.add_argument('--epochs', type=int, default=30)
    ap.add_argument('--pilot', action='store_true')
    args = ap.parse_args()

    if args.pilot:
        args.seeds, args.samples, args.epochs = 1, 40, 8

    seeds = list(range(args.seed_start, args.seed_start + args.seeds))
    num_nodes, delay_steps = 30, 5

    print("=" * 74)
    print("STAGE 13-D: UNIFIED ARCHITECTURE (STAGE 8) — HELD-OUT PROTOCOL")
    print("=" * 74)
    print(f"  nodes={num_nodes}  samples={args.samples}  delay={delay_steps}  epochs={args.epochs}")
    print(f"  split: 60% train / 20% val / 20% test (stratified)   seeds={seeds}")

    per_seed = []
    results = {'protocol': {
        'split': 'stratified 60/20/20',
        'selection': 'best epoch by validation accuracy',
        'test_usage': 'evaluated exactly once per capacity, on the selected checkpoint',
        'samples': args.samples, 'epochs': args.epochs,
        'nodes': num_nodes, 'delay': delay_steps,
        'architecture': 'stage8_unified_architecture.UnifiedNeuralArchitecture',
    }}

    for seed in seeds:
        t0 = time.time()
        print(f"\n--- seed {seed} ---")

        f, t, adj = generate_memory_data(num_nodes, args.samples, delay_steps, seed=1000 + seed)
        r_mem = run_memory(f, t, adj.nonzero().t().contiguous(),
                           build_graph_lists_from_sequences, seed, args.epochs)
        print(f"  memory    : held-out={r_mem['held_out_acc']:.4f}  "
              f"final={r_mem['final_epoch_test_acc']:.4f}  "
              f"(val={r_mem['val_acc_at_selection']:.4f} @ep{r_mem['selected_epoch']})")

        f, t, adj = generate_perception_data(num_nodes, args.samples, seed=2000 + seed)
        r_perc = run_perception(f, t, adj.nonzero().t().contiguous(),
                                build_graph_lists_from_static, seed, args.epochs)
        print(f"  perception: held-out={r_perc['held_out_acc']:.4f}  "
              f"final={r_perc['final_epoch_test_acc']:.4f}  "
              f"(val={r_perc['val_acc_at_selection']:.4f} @ep{r_perc['selected_epoch']})")

        f, t, adj = generate_reasoning_data(num_nodes, args.samples, delay_steps, seed=3000 + seed)
        r_reason = run_memory(f, t, adj.nonzero().t().contiguous(),
                              build_graph_lists_from_sequences, seed, args.epochs)
        print(f"  reasoning : held-out={r_reason['held_out_acc']:.4f}  "
              f"final={r_reason['final_epoch_test_acc']:.4f}  "
              f"(val={r_reason['val_acc_at_selection']:.4f} @ep{r_reason['selected_epoch']})")

        fA, tA, fB, tB, adj = generate_adaptation_data(
            num_nodes, args.samples, delay_steps, seed=4000 + seed)
        r_adapt = run_adaptation(fA, tA, fB, tB, adj.nonzero().t().contiguous(),
                                 build_graph_lists_from_sequences, seed, args.epochs)
        print(f"  adaptation: A={r_adapt['phase_A_held_out']:.4f}  "
              f"B={r_adapt['phase_B_held_out']:.4f}  "
              f"retention={r_adapt['phase_A_retention_after_B']:.4f}")

        per_seed.append({'seed': seed, 'memory': r_mem, 'perception': r_perc,
                         'reasoning': r_reason, 'adaptation': r_adapt,
                         'seconds': time.time() - t0})
        print(f"  ({per_seed[-1]['seconds']:.1f}s)")

        # Incremental save so a stalled/killed run keeps completed seeds.
        results['per_seed'] = list(per_seed)
        results['summary'] = summarise(per_seed)
        results['cognitive_index_heldout'] = cognitive_index(per_seed)
        with open(os.path.join(RESULTS_DIR, args.out), 'w') as f:
            json.dump(results, f, indent=2)

    results['per_seed'] = per_seed
    results['summary'] = summarise(per_seed)
    results['cognitive_index_heldout'] = cognitive_index(per_seed)

    s = results['summary']
    print()
    print("=" * 74)
    print("STAGE 13-D SUMMARY — UNIFIED ARCHITECTURE, HELD-OUT TEST ACCURACY")
    print("=" * 74)
    print(f"  {'Capacity':<26} {'Held-out (95% CI)':<24} {'Final-epoch':<14} Chance")
    print("  " + "-" * 74)
    for name, key in [('Memory', 'memory'), ('Perception', 'perception'),
                      ('Reasoning (delay 5)', 'reasoning'),
                      ('Adaptation phase A', 'adaptation_phase_A'),
                      ('Adaptation phase B', 'adaptation_phase_B'),
                      ('Adaptation retention', 'adaptation_retention')]:
        a = s[key]
        fin = a.get('values') and ''
        print(f"  {name:<26} {a['mean']:.4f} +/- {a['ci95_halfwidth']:.4f}{'':<8} "
              f"{'':<14} 0.5")
    ci = results['cognitive_index_heldout']
    print("  " + "-" * 74)
    print(f"  COGNITIVE INDEX (held-out): memory {ci['memory_score']:.4f} | "
          f"perception {ci['perception_score']:.4f} | reasoning {ci['reasoning_score']:.4f} | "
          f"adaptation {ci['adaptation_score']:.4f} | AGGREGATE {ci['aggregate']:.4f}")
    print("=" * 74)

    path = os.path.join(RESULTS_DIR, args.out)
    with open(path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"  Saved: {path}")


if __name__ == '__main__':
    main()
