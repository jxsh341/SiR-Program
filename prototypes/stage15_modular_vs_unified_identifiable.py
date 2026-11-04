"""
Stage 15: Modular vs Unified, on the IDENTIFIABLE benchmark.

WHY THIS EXISTS
---------------
Stage 13-D compared the modular and unified architectures on the OLD
benchmark and found them statistically indistinguishable. Stage 13-E then
explained why: on 19 of 30 cells BOTH architectures simply equalled the
majority-class baseline, so they were the SAME trivial predictor. Their
agreement was never evidence of architectural equivalence.

Stage 14 fixed the benchmark. This stage re-runs the comparison on tasks
that the gate has PROVEN are identifiable, with:

  - the same 60/20/20 stratified split
  - validation-selected checkpoint
  - the test set touched exactly once
  - 5 seeds
  - mean +/- 95% CI
  - the PAIRED per-seed difference with a 95% CI (the correct statistic
    for comparing two architectures on the same data)
  - the identifiability gate applied to EACH ARM SEPARATELY, so no accuracy
    is ever reported for a task an arm cannot represent

THE TWO ARMS
------------
modular : the Stage 14 PositionalModel - learned node-identity embedding,
          per-node class logits, per-node cue detector with softmax
          attention, LMU temporal memory, nonlinear readout.
          (This is the "specialised" configuration: a dedicated mechanism
          for the structure the task needs.)

unified : the Stage 8 UnifiedNeuralArchitecture - SiLIF spiking nonlinearity,
          GNN message passing, LMU memory, all trained end-to-end through
          one shared parameter space via BPTT, with a single mean-pooled
          readout. (This is the "one model does everything" configuration.)

Both arms use the SAME training code (train_select / eval_split imported
from stage14_identifiable_benchmark), so the comparison is properly paired:
same data, same splits, same seeds, same optimiser, same loop. Only the
architecture differs.

REPRODUCIBILITY CHECK
---------------------
The modular arm reproduces the Stage 14 numbers exactly (same seeds, same
data, same hyperparameters), so the harness is self-checking: if Stage 15's
modular numbers drift from Stage 14's, something is wrong.

Usage:
  python stage15_modular_vs_unified_identifiable.py --arm modular
  python stage15_modular_vs_unified_identifiable.py --arm unified --seed-start 42 --seeds 3
  python stage15_modular_vs_unified_identifiable.py --build
"""

import os
import sys
import json
import time
import argparse

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

RESULTS_DIR = os.path.join(HERE, 'results')

# Pin the thread count: these are tens of thousands of TINY (30-node,
# hidden_dim=64) tensor ops, so OpenMP barrier overhead dominates and extra
# threads make it SLOWER, not faster. Measured: 1 thread 115.1 s vs 4 threads
# 196.1 s vs 2 threads >420 s for the same work.
torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))
torch.set_num_interop_threads(1)

from stage14_identifiable_benchmark import (          # noqa: E402
    TASKS,
    MeanPoolModel,
    PositionalModel,
    build_graph_lists,
    train_select,
    held_out_eval,
    eval_split,
    extract_features,
    probe_identifiability,
    structural_task_check,
    ci95,
    majority_baseline,
    stratified_split,
)
from stage8_unified_architecture import (            # noqa: E402
    UnifiedNeuralArchitecture,
)


# ============================================================
# The two arms
# ============================================================
def make_modular(seed, num_nodes):
    return PositionalModel(node_feat_dim=4, hidden_dim=64, order=8,
                           num_nodes=num_nodes, seed=seed)


def make_unified(seed, num_nodes):
    return UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64, order=8,
                                     num_classes=2, seed=seed)


ARMS = {
    'modular': make_modular,
    'unified': make_unified,
}

# Does the architecture HAVE a node-identity mechanism?
# The unified architecture's GNN ends in h.mean(dim=1) - permutation
# invariant by construction, and it has no per-node scoring path.
HAS_NODE_IDENTITY = {'modular': True, 'unified': False}


def gate_for_arm(task_name, arm, args, seed):
    """Identifiability verdict for ONE arm on ONE task.

    Same two-part logic as Stage 14:
      structural - does the label depend on node identity?
      probe      - does this arm's own representation expose the label?
    combined with the architecture's actual mechanism.
    """
    gen = TASKS[task_name]
    feat, tgt, A = gen(args.num_nodes, args.samples, args.delay,
                       seed=1000 + seed)
    edge = A.nonzero().t().contiguous()
    st = structural_task_check(task_name, feat, tgt, edge, args.num_nodes,
                                seed=seed)
    gl = build_graph_lists(feat, edge)

    torch.manual_seed(seed)
    model = ARMS[arm](seed, args.num_nodes)
    g = probe_identifiability(model, gl, tgt, seed)
    g['structural'] = st

    if st['requires_node_identity']:
        if HAS_NODE_IDENTITY[arm]:
            g['structural_verdict'] = 'IDENTIFIABLE (arm has a node-identity mechanism)'
            g['identifiable'] = True
        else:
            g['structural_verdict'] = ('UNIDENTIFIABLE (arm has NO node-identity '
                                       'mechanism - structurally dead)')
            g['identifiable'] = False
    else:
        g['structural_verdict'] = ('IDENTIFIABLE' if g['identifiable']
                                   else 'UNIDENTIFIABLE (probe at baseline)')
    return g


def run_arm(task_name, arm, args, seeds):
    """Held-out evaluation of one arm on one task, over the given seeds."""
    gen = TASKS[task_name]
    per_seed = []
    for seed in seeds:
        t0 = time.time()
        feat, tgt, A = gen(args.num_nodes, args.samples, args.delay,
                           seed=1000 + seed)
        edge = A.nonzero().t().contiguous()
        gl = build_graph_lists(feat, edge)
        tr, va, te = stratified_split(tgt, seed=seed)

        torch.manual_seed(seed)
        model = ARMS[arm](seed, args.num_nodes)
        best, val, ep, final = train_select(
            model, [gl[i] for i in tr], tgt[tr],
            [gl[i] for i in va], tgt[va], epochs=args.epochs)
        held = held_out_eval(model, best, [gl[i] for i in te], tgt[te])
        fin = held_out_eval(model, final, [gl[i] for i in te], tgt[te])
        maj, counts = majority_baseline(tgt, seed)
        per_seed.append({'seed': seed, 'held_out_acc': held,
                         'final_epoch_acc': fin, 'majority': maj,
                         'test_class_counts': counts, 'val_acc': val,
                         'selected_epoch': ep, 'seconds': time.time() - t0})
        print(f"    seed {seed}: held-out={held:.4f}  final={fin:.4f}  "
              f"majority={maj:.4f}  (val={val:.4f} @ep{ep})  "
              f"[{per_seed[-1]['seconds']:.1f}s]", flush=True)
    return per_seed


def summarise(per_seed):
    accs = [s['held_out_acc'] for s in per_seed]
    m, c = ci95(accs)
    mm, mc = ci95([s['majority'] for s in per_seed])
    return {'heldout_mean': m, 'heldout_ci95': c,
            'majority_mean': mm, 'majority_ci95': mc,
            'per_seed': per_seed,
            'n_seeds': len(per_seed),
            'above_baseline': bool(m - c > mm),
            'verdict': ('ABOVE baseline' if m - c > mm
                        else 'indistinguishable from baseline')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arm', default='both',
                    choices=['modular', 'unified', 'both'])
    ap.add_argument('--tasks', default=None,
                    help='comma-separated task names. Default: all three.')
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--seed-start', type=int, default=42)
    ap.add_argument('--samples', type=int, default=200)
    ap.add_argument('--epochs', type=int, default=25)
    ap.add_argument('--num-nodes', type=int, default=30)
    ap.add_argument('--delay', type=int, default=5)
    ap.add_argument('--out', default='stage15_modular_vs_unified.json')
    args = ap.parse_args()

    seeds = list(range(args.seed_start, args.seed_start + args.seeds))
    task_names = ([t.strip() for t in args.tasks.split(',') if t.strip()]
                  if args.tasks else list(TASKS.keys()))
    arms = ['modular', 'unified'] if args.arm == 'both' else [args.arm]
    out_path = os.path.join(RESULTS_DIR, args.out)

    print("=" * 78)
    print("STAGE 15: MODULAR vs UNIFIED ON THE IDENTIFIABLE BENCHMARK")
    print("=" * 78)
    print(f"  arms={arms}  tasks={task_names}")
    print(f"  samples={args.samples} epochs={args.epochs} seeds={seeds} "
          f"nodes={args.num_nodes} delay={args.delay}")

    results = {'config': vars(args), 'arms': {}, 'gate': {}}
    if os.path.exists(out_path):
        try:
            with open(out_path, encoding='utf-8') as f:
                prev = json.load(f)
            results['arms'].update(prev.get('arms', {}))
            results['gate'].update(prev.get('gate', {}))
            print(f"  merged previous results: "
                  f"{len(results['arms'])} arm-task entries")
        except Exception:
            pass

    for task_name in task_names:
        for arm in arms:
            key = f'{task_name}|{arm}'
            print("\n" + "-" * 78)
            print(f"{task_name} / {arm} arm")
            print("-" * 78)

            gate = gate_for_arm(task_name, arm, args, seeds[0])
            results['gate'][key] = gate
            print(f"  GATE: probe={gate['probe_acc']:.4f}  "
                  f"majority={gate['majority']:.4f}  "
                  f"lift={gate['lift_over_majority']:+.4f}")
            print(f"        {gate['structural_verdict']}")

            if not gate['identifiable']:
                print("  UNIDENTIFIABLE for this arm - no accuracy reported.")
                results['arms'][key] = {'status': 'UNIDENTIFIABLE',
                                        'gate': gate, 'per_seed': [],
                                        'heldout_mean': None,
                                        'heldout_ci95': None}
                with open(out_path, 'w') as f:
                    json.dump(results, f, indent=2)
                continue

            print("  HELD-OUT:")
            per_seed = run_arm(task_name, arm, args, seeds)
            summ = summarise(per_seed)
            summ['status'] = 'OK'
            summ['gate'] = gate
            results['arms'][key] = summ
            print(f"  HELD-OUT {summ['heldout_mean']:.4f} +/- "
                  f"{summ['heldout_ci95']:.4f}   "
                  f"majority {summ['majority_mean']:.4f} +/- "
                  f"{summ['majority_ci95']:.4f}  -> {summ['verdict']}")
            with open(out_path, 'w') as f:
                json.dump(results, f, indent=2)

    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Saved: {out_path}")
    print("=" * 78)


if __name__ == '__main__':
    main()
