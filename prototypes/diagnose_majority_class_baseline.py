"""
DIAGNOSTIC: Are the Stage 13 held-out accuracies just the MAJORITY-CLASS
BASELINE?

Hypothesis (raised by the first run of diagnose_architecture_agreement.py):
the memory task's labels are imbalanced (82/118), so a model that predicts
the majority class for every sample scores ~0.55 on the test split - and
seed 42's reported held-out memory accuracy was EXACTLY 0.5750, which is
also the best constant predictor's accuracy on that split.

If true, it explains why the modular and unified architectures agree on 26 of
30 cells: neither learned anything on those capacities, and both are
predicting the same constant class, so their accuracy is determined entirely
by the test split's class balance - which is identical for both because they
share the data generators and split seed.

This script computes, for every capacity and seed in Stage 13-A and 13-D:
  - the majority-class (constant predictor) accuracy on the held-out test split
  - the reported held-out accuracy
and reports how often they coincide.

It also computes the accuracy of the balanced-coin baseline (always 0.5),
which is what the reports currently use as "chance".

No training required - this is pure arithmetic over the data generators.

Run:  python -u prototypes/diagnose_majority_class_baseline.py
"""

import os
import sys
import json
import numpy as np
import torch

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
RESULTS = os.path.join(PROTOTYPES_DIR, 'results')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from stage7c_cognitive_benchmark_hierarchical import (
    generate_memory_data,
    generate_perception_data,
    generate_reasoning_data,
    generate_adaptation_data,
)
from stage13_proper_splits import stratified_split


def majority_acc(labels, split_seed):
    """Accuracy of the best constant predictor on the held-out test split."""
    labels = np.asarray(labels)
    tr, va, te = stratified_split(labels, seed=split_seed)
    counts = np.bincount(labels[te], minlength=2)
    return float(counts.max() / len(te)), counts.tolist()


def main():
    print("=" * 82)
    print("IS THE HELD-OUT ACCURACY JUST THE MAJORITY-CLASS BASELINE?")
    print("=" * 82)

    seeds = [42, 43, 44, 45, 46]
    num_nodes, delay_steps, n_samples = 30, 5, 200

    # load reported results
    m = json.load(open(os.path.join(RESULTS, 'stage13a_synthetic_proper_splits.json')))
    p1 = json.load(open(os.path.join(RESULTS, 'stage13d_unified_heldout_part1.json')))
    p2 = json.load(open(os.path.join(RESULTS, 'stage13d_unified_heldout_part2.json')))
    MOD = {s['seed']: s for s in m['per_seed']}
    UNI = {s['seed']: s for s in p1['per_seed'] + p2['per_seed']}

    rows = []

    for seed in seeds:
        # ---- memory ----
        _, tgt, _ = generate_memory_data(num_nodes, n_samples, delay_steps,
                                         seed=1000 + seed)
        maj, counts = majority_acc(tgt, seed)
        rows.append(('memory', seed, maj, MOD[seed]['memory']['held_out_acc'],
                     UNI[seed]['memory']['held_out_acc'], counts))

        # ---- perception ----
        _, tgt, _ = generate_perception_data(num_nodes, n_samples, seed=2000 + seed)
        maj, counts = majority_acc(tgt, seed)
        rows.append(('perception', seed, maj, MOD[seed]['perception']['held_out_acc'],
                     UNI[seed]['perception']['held_out_acc'], counts))

        # ---- reasoning ----
        _, tgt, _ = generate_reasoning_data(num_nodes, n_samples, delay_steps,
                                            seed=3000 + seed)
        maj, counts = majority_acc(tgt, seed)
        rows.append(('reasoning', seed, maj, MOD[seed]['reasoning']['held_out_acc'],
                     UNI[seed]['reasoning']['held_out_acc'], counts))

        # ---- adaptation (phase A and B use separate splits) ----
        _, tgtA, _, tgtB, _ = generate_adaptation_data(
            num_nodes, n_samples, delay_steps, seed=4000 + seed)
        majA, cA = majority_acc(tgtA, seed)
        majB, cB = majority_acc(tgtB, seed + 1)
        rows.append(('adaptA', seed, majA, MOD[seed]['adaptation']['phase_A_held_out'],
                     UNI[seed]['adaptation']['phase_A_held_out'], cA))
        rows.append(('adaptB', seed, majB, MOD[seed]['adaptation']['phase_B_held_out'],
                     UNI[seed]['adaptation']['phase_B_held_out'], cB))
        # retention is measured on the phase-A test split with the phase-B model
        rows.append(('retention', seed, majA,
                     MOD[seed]['adaptation']['phase_A_retention_after_B'],
                     UNI[seed]['adaptation']['phase_A_retention_after_B'], cA))

    print(f"\n{'capacity':<12}{'seed':<6}{'test counts':<14}"
          f"{'maj-class':<11}{'modular':<10}{'unified':<10}{'mod==maj':<10}{'uni==maj'}")
    print("-" * 82)

    n = len(rows)
    mod_hit = uni_hit = both_hit = 0
    for cap, seed, maj, mv, uv, counts in rows:
        mh = abs(mv - maj) < 1e-9
        uh = abs(uv - maj) < 1e-9
        mod_hit += mh
        uni_hit += uh
        both_hit += (mh and uh)
        print(f"{cap:<12}{seed:<6}{str(counts):<14}{maj:<11.4f}{mv:<10.4f}{uv:<10.4f}"
              f"{('YES' if mh else 'no'):<10}{'YES' if uh else 'no'}")

    print("-" * 82)
    print(f"  cells total                              : {n}")
    print(f"  modular held-out == majority-class baseline: {mod_hit}/{n} "
          f"({100*mod_hit/n:.0f}%)")
    print(f"  unified held-out == majority-class baseline: {uni_hit}/{n} "
          f"({100*uni_hit/n:.0f}%)")
    print(f"  BOTH == majority-class baseline           : {both_hit}/{n} "
          f"({100*both_hit/n:.0f}%)")

    print("\n### Per-capacity summary")
    print(f"\n{'capacity':<12}{'maj-class mean':<18}{'modular mean':<16}"
          f"{'unified mean':<16}{'both==maj'}")
    print("-" * 82)
    for cap in ['memory', 'perception', 'reasoning', 'adaptA', 'adaptB', 'retention']:
        sub = [r for r in rows if r[0] == cap]
        maj_m = np.mean([r[2] for r in sub])
        mod_m = np.mean([r[3] for r in sub])
        uni_m = np.mean([r[4] for r in sub])
        hits = sum(1 for r in sub
                    if abs(r[3] - r[2]) < 1e-9 and abs(r[4] - r[2]) < 1e-9)
        print(f"{cap:<12}{maj_m:<18.4f}{mod_m:<16.4f}{uni_m:<16.4f}{hits}/{len(sub)}")

    print("\n" + "=" * 82)
    print("INTERPRETATION")
    print("=" * 82)
    if both_hit / n > 0.8:
        print("  The overwhelming majority of held-out cells equal the")
        print("  MAJORITY-CLASS baseline of the test split. The architectures are")
        print("  not solving these tasks; they are predicting the majority class,")
        print("  and the reported 'accuracy' is the class imbalance of the split,")
        print("  not a learned capability.")
        print()
        print("  The two architectures agree with each other for the same reason:")
        print("  they are the same trivial predictor. Their agreement is NOT")
        print("  evidence that the architectures are equivalent.")
    else:
        print("  Majority-class baseline explains only part of the picture;")
        print("  some capacities carry genuine signal.")
    print("=" * 82)

    out = {
        'cells': [{'capacity': c, 'seed': s, 'majority_class_acc': maj,
                   'modular_held_out': mv, 'unified_held_out': uv,
                   'test_class_counts': counts,
                   'modular_equals_majority': abs(mv - maj) < 1e-9,
                   'unified_equals_majority': abs(uv - maj) < 1e-9}
                  for c, s, maj, mv, uv, counts in rows],
        'summary': {
            'n_cells': n,
            'modular_equals_majority': mod_hit,
            'unified_equals_majority': uni_hit,
            'both_equals_majority': both_hit,
            'fraction_both_equals_majority': both_hit / n,
        },
    }
    path = os.path.join(RESULTS, 'majority_class_baseline_diagnostic.json')
    with open(path, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"Saved: {path}")


if __name__ == '__main__':
    main()
