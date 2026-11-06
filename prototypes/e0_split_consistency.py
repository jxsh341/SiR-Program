"""Settle the E0 baseline discrepancy: the identifiability gate and the
held-out arms must speak about the SAME evaluation population.

WHAT WAS WRONG
--------------
The identifiability gate computed the majority rate over the WHOLE task
(120 samples, 86/34 -> 0.7167). The held-out arms computed it over the
exact TEST split (26 samples, 18/8 -> 0.6923). Two different populations,
so the two numbers were not comparable, and a reader comparing them would
be comparing a 120-sample majority against a 26-sample one.

Neither number was WRONG. But the report quoted both without saying which
population each came from, which is exactly the kind of quiet mismatch
that makes a reader draw a conclusion the data does not support.

WHAT THIS DOES
--------------
Re-runs the identifiability gate on the SAME split the arms use, with the
same split function and the same seed:

  - probes fit on train+val, evaluated on TEST;
  - the baseline is the TEST split's majority rate;
  - the Icarus-readout probe is evaluated on TEST too.

Then it reports BOTH populations side by side, so the discrepancy is
documented rather than merely resolved.

Run:
    python prototypes/e0_split_consistency.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

RESULTS = ROOT / "prototypes/results"
TASK = RESULTS / "e0_task.json"
OUT = RESULTS / "e0_split_consistency.json"


def stratified_split(labels, train_frac=0.6, val_frac=0.2, seed=42):
    """IDENTICAL to the one the arms used - same fractions, same seed."""
    labels = np.asarray(labels)
    rng = np.random.RandomState(seed)
    tr, va, te = [], [], []
    for cls in np.unique(labels):
        idx = np.where(labels == cls)[0]
        rng.shuffle(idx)
        n = len(idx)
        n_tr = int(train_frac * n)
        n_va = int(val_frac * n)
        tr.extend(idx[:n_tr])
        va.extend(idx[n_tr:n_tr + n_va])
        te.extend(idx[n_tr + n_va:])
    return (np.array(sorted(tr)), np.array(sorted(va)), np.array(sorted(te)))


def majority(labels: np.ndarray) -> float:
    counts = np.bincount(labels, minlength=2)
    return float(counts.max() / counts.sum())


def probe_on_train_test(x_fit, y_fit, x_test, y_test, nonlinear: bool) -> float:
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    if nonlinear:
        clf = MLPClassifier(hidden_layer_sizes=(16,), max_iter=800, random_state=0)
    else:
        clf = LogisticRegression(max_iter=2000)
    clf.fit(x_fit, y_fit)
    return float((clf.predict(x_test) == y_test).mean())


def main() -> None:
    task = json.loads(TASK.read_text(encoding="utf-8"))
    y = np.asarray(task['labels'])
    feats = np.asarray(task['features'], dtype=float)
    resp = np.asarray(task['icarus']['responses'], dtype=float)
    hz = np.asarray(task['icarus']['mn9_hz'], dtype=float)
    reserved = task['reserved_column']

    tr, va, te = stratified_split(y, seed=42)
    fit_idx = np.concatenate([tr, va])

    own = feats[:, :, :reserved].reshape(len(y), -1)
    readout = resp[:, 3].reshape(-1, 1)

    out: Dict[str, Any] = {
        'purpose': ('Reconcile the identifiability gate with the held-out '
                    'arms by putting both on the SAME evaluation '
                    'population.'),
        'populations': {
            'whole_task': {
                'n': int(len(y)),
                'class_counts': np.bincount(y, minlength=2).tolist(),
                'majority': majority(y),
                'used_by': 'the ORIGINAL identifiability gate',
            },
            'test_split': {
                'n': int(len(te)),
                'class_counts': np.bincount(y[te], minlength=2).tolist(),
                'majority': majority(y[te]),
                'used_by': 'the held-out arms (their reported baseline)',
            },
            'train': {'n': int(len(tr)),
                      'class_counts': np.bincount(y[tr], minlength=2).tolist(),
                      'majority': majority(y[tr])},
            'val': {'n': int(len(va)),
                    'class_counts': np.bincount(y[va], minlength=2).tolist(),
                    'majority': majority(y[va])},
        },
        'discrepancy': {
            'whole_task_majority': majority(y),
            'test_split_majority': majority(y[te]),
            'difference': majority(y) - majority(y[te]),
            'explanation': ('The two figures were computed on different '
                            'populations: the gate used all 120 samples, '
                            'the arms used the 26-sample test split. '
                            'Neither was wrong; they were not comparable, '
                            'and the report did not say so.'),
            'resolution': ('The gate is re-run below on the TEST split, '
                           'fitted on train+val, so both speak about the '
                           'same 26 samples with the same baseline.'),
        },
    }

    # ---- the gate, on the arms' test split -------------------------------
    gate = {}
    for name, nonlinear in (('linear', False), ('nonlinear', True)):
        gate[name] = {
            'own_features_test_acc': probe_on_train_test(
                own[fit_idx], y[fit_idx], own[te], y[te], nonlinear),
            'icarus_readout_test_acc': probe_on_train_test(
                readout[fit_idx], y[fit_idx], readout[te], y[te], nonlinear),
        }
    out['gate_on_test_split'] = gate
    out['test_split_majority'] = majority(y[te])
    out['label_unrecoverable_from_own_features'] = bool(
        gate['linear']['own_features_test_acc'] <= majority(y[te]) + 0.12
        and gate['nonlinear']['own_features_test_acc'] <= majority(y[te]) + 0.12)
    out['label_recoverable_from_icarus_readout'] = bool(
        gate['linear']['icarus_readout_test_acc'] >= 0.90)

    # the substrate's OWN threshold, on the test split
    fires = hz >= 41.5
    out['substrate_threshold_agreement_test_split'] = float(
        (fires[te] == (y[te] == 1)).mean())
    out['substrate_threshold_agreement_whole_task'] = float(
        (fires == (y == 1)).mean())

    # ---- and the original whole-task figures, for the record -------------
    def probe_whole(x, yy, nonlinear):
        from sklearn.model_selection import train_test_split
        from sklearn.linear_model import LogisticRegression
        from sklearn.neural_network import MLPClassifier
        xtr, xte, ytr, yte = train_test_split(x, yy, test_size=0.3,
                                               random_state=0, stratify=yy)
        clf = (MLPClassifier(hidden_layer_sizes=(16,), max_iter=800, random_state=0)
               if nonlinear else LogisticRegression(max_iter=2000))
        clf.fit(xtr, ytr)
        return float((clf.predict(xte) == yte).mean())
    out['gate_on_whole_task'] = {
        'linear_own_features': probe_whole(own, y, False),
        'nonlinear_own_features': probe_whole(own, y, True),
        'linear_icarus_readout': probe_whole(readout, y, False),
        'whole_task_majority': majority(y),
    }

    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

    print("=== POPULATIONS ===")
    for k, v in out['populations'].items():
        print(f"  {k:12s} n={v['n']:3d} counts={v['class_counts']} "
              f"majority={v['majority']:.6f}   ({v.get('used_by','')})")
    print("\n=== DISCREPANCY ===")
    print(f"  whole task {out['discrepancy']['whole_task_majority']:.6f}  vs  "
          f"test split {out['discrepancy']['test_split_majority']:.6f}  "
          f"(difference {out['discrepancy']['difference']:+.6f})")
    print("\n=== THE GATE, ON THE ARMS' TEST SPLIT ===")
    print(f"  baseline (test majority)            {out['test_split_majority']:.4f}")
    print(f"  own features, linear probe          "
          f"{gate['linear']['own_features_test_acc']:.4f}")
    print(f"  own features, nonlinear probe        "
          f"{gate['nonlinear']['own_features_test_acc']:.4f}")
    print(f"  Icarus readout, linear probe         "
          f"{gate['linear']['icarus_readout_test_acc']:.4f}")
    print(f"  substrate's own 41.5 Hz threshold     "
          f"{out['substrate_threshold_agreement_test_split']:.4f} agreement")
    print(f"\n  label UNRECOVERABLE from own features: "
          f"{out['label_unrecoverable_from_own_features']}")
    print(f"  label RECOVERABLE from Icarus readout: "
          f"{out['label_recoverable_from_icarus_readout']}")
    print(f"\nwritten: {OUT}")


if __name__ == "__main__":
    main()
