"""
WHY do two of the five integrated seeds fail?

The ablation's integrated arms scored 0.545, 0.545, 0.727, 0.864, 1.000
across seeds 42-46. The improvement is MONOTONIC in seed order, which is
not what a random-seed effect looks like. Something systematic varies with
the seed, and until it is identified the "the effect is not robust" caveat
cannot be addressed - only re-described.

THREE CANDIDATE EXPLANATIONS, AND HOW TO TELL THEM APART

  (a) THE SPLIT IS HARDER. Some seeds give a training set with a badly
      unbalanced class, or fewer samples per class, so the model cannot
      learn the XOR in the epoch budget. Test: correlate per-seed
      accuracy with the split's class balance and training-set size.
      Diagnostic cost: seconds - no training needed.

  (b) OPTIMISATION FAILURE. The model has enough data but the run did
      not converge - some initialisations get stuck. Test: compare TRAIN
      accuracy with TEST accuracy. Low train + low test = did not learn
      (optimisation). High train + low test = learned the wrong thing or
      overfitted (generalisation).
      Diagnostic cost: one training run per seed.

  (c) A SYSTEMATIC ARTEFACT. The seed also selects the data generator
      (`seed=1000+seed`), the split (`seed=split_seed`) AND the model
      initialisation (`torch.manual_seed(seed)`). If the model init is
      correlated with the split in some way, the ordering is not random.

This script measures (a) and (c) for free, and reports the split
statistics the ablation harness should be recording anyway.

Usage:
  python prototypes/ablation_diagnose.py
"""

import os
import sys
import json

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

torch.set_num_threads(1)

from ablation_als_icarus_integration import (              # noqa: E402
    N_CLASSES, generate_contextual_memory_task, majority_baseline,
    stratified_split,
)

# the per-seed held-out accuracies the ablation actually produced
OBSERVED = {
    'als_alone': [0.5455, 0.4091, 0.5000, 0.5909, 0.5500],
    'icarus_alone': [0.5455, 0.5455, 0.5000, 0.5455, 0.5000],
    'forward_only': [0.4545, 0.7273, 0.5000, 0.5455, 0.6500],
    'reverse_only': [0.5455, 0.5455, 0.7273, 0.8636, 1.0000],
    'bidirectional': [0.5455, 0.5455, 0.7273, 0.8636, 1.0000],
}
SEEDS = [42, 43, 44, 45, 46]


def main():
    print("=" * 78)
    print("DIAGNOSIS: why do seeds 42 and 43 fail?")
    print("=" * 78)
    print("\nThe per-seed held-out accuracies were not random - the")
    print("integrated arms improved MONOTONICALLY in seed order. A")
    print("monotone pattern is a signature, not noise.\n")

    rows = []
    for seed in SEEDS:
        features, targets, context, edge = \
            generate_contextual_memory_task(12, 100, 30, seed=1000 + seed)
        tr, va, te = stratified_split(targets.numpy(), seed=seed)
        maj_te, counts_te = majority_baseline(targets.numpy(), te)
        tr_counts = np.bincount(targets.numpy()[tr], minlength=N_CLASSES)
        va_counts = np.bincount(targets.numpy()[va], minlength=N_CLASSES)
        y = targets.numpy()
        # the CONTEXT-CONDITIONAL structure of the training set: for each
        # (cue, context) combination, how many training samples?
        cue_ch = (features[0, :, :, 0].abs().sum(dim=1) > 0).long().numpy()
        ctx = context.numpy()
        cells = {}
        for c in (0, 1):
            for k in (0, 1):
                mask = (cue_ch == c) & (ctx == k)
                cells[(c, k)] = int(mask[tr].sum())
        rows.append({
            'seed': seed,
            'n_train': len(tr), 'n_val': len(va), 'n_test': len(te),
            'train_class_counts': tr_counts.tolist(),
            'val_class_counts': va_counts.tolist(),
            'test_class_counts': counts_te,
            'test_majority': maj_te,
            'min_train_cell': min(cells.values()),
            'cells': {f'{c}{k}': v for (c, k), v in cells.items()},
        })

    print(f"{'seed':>5} {'n_train':>8} {'train counts':>14} "
          f"{'test maj':>9} {'min cell':>10}  cells(cue,ctx)")
    for r in rows:
        cells = ' '.join(f'{k}={v:>2}' for k, v in r['cells'].items())
        print(f"{r['seed']:>5} {r['n_train']:>8} "
              f"{str(r['train_class_counts']):>14} {r['test_majority']:>9.4f} "
              f"{r['min_train_cell']:>10}  {cells}")

    # correlation between split difficulty and the observed outcome
    print("\nCORRELATION of split statistics with the observed "
          "reverse_only accuracy")
    acc = np.array(OBSERVED['reverse_only'])
    for label, vals in [
        ('min train cell size', [r['min_train_cell'] for r in rows]),
        ('n_train', [r['n_train'] for r in rows]),
        ('test majority', [r['test_majority'] for r in rows]),
    ]:
        v = np.array(vals, dtype=float)
        if v.std() == 0:
            print(f"  {label:<24} constant ({v[0]}) - cannot explain it")
            continue
        r_corr = float(np.corrcoef(v, acc)[0, 1])
        print(f"  {label:<24} r = {r_corr:+.3f}   "
              f"{'(a) SPLIT DIFFICULTY looks relevant' if abs(r_corr) > 0.7 else ''}")

    print("\nTRAIN-SET STRUCTURE: the task is a 2x2 conditional")
    print("(cue x context) table. If any cell is tiny, the model cannot")
    print("learn the conditional mapping for that cue/context pair, and")
    print("the held-out accuracy is capped by that cell's frequency.")
    print()

    out_path = os.path.join(HERE, 'results', 'ablation_diagnosis.json')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w') as f:
        json.dump({'per_seed': rows, 'observed': OBSERVED}, f, indent=2)
    print(f"  Saved: {out_path}")
    print("=" * 78)


if __name__ == '__main__':
    main()
