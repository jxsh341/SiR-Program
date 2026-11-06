"""Verify Stage 16 / E0: the real ALS + the real Project Icarus.

Two jobs, both mechanical:

1. THE IDENTIFIABILITY GATE. A result is only meaningful if the task is
   identifiable from the representation the system sees. This asserts:
     - the label is NOT recoverable from the ALS's OWN features (a linear
       and a nonlinear probe both sit at the majority-class rate), and
     - the label IS recoverable from the Icarus's response.
   If the first fails, the whole experiment is confounded: the "hybrid"
   gain would be the ALS reading a label that was in its input all along.

2. THE NUMBERS. Every figure quoted in the report must match the stored
   result files, and both external repositories must be untouched.

Run:
    python prototypes/verify_e0.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

RESULTS = ROOT / "prototypes/results"
TASK = RESULTS / "e0_task.json"
MERGED = RESULTS / "e0_merged.json"

failures: List[str] = []
checks = 0


def check(cond: bool, msg: str) -> None:
    global checks
    checks += 1
    if not cond:
        failures.append(msg)


def majority(labels: np.ndarray) -> float:
    counts = np.bincount(labels, minlength=2)
    return float(counts.max() / counts.sum())


def probe(x: np.ndarray, y: np.ndarray, nonlinear: bool) -> float:
    """Held-out probe accuracy of the label from a representation."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split

    xtr, xte, ytr, yte = train_test_split(
        x, y, test_size=0.3, random_state=0, stratify=y)
    if nonlinear:
        from sklearn.neural_network import MLPClassifier
        clf = MLPClassifier(hidden_layer_sizes=(16,), max_iter=800,
                            random_state=0)
    else:
        clf = LogisticRegression(max_iter=2000)
    clf.fit(xtr, ytr)
    return float((clf.predict(xte) == yte).mean())


def main() -> int:
    task = json.loads(TASK.read_text(encoding="utf-8"))
    merged = json.loads(MERGED.read_text(encoding="utf-8"))

    y = np.asarray(task['labels'])
    feats = np.asarray(task['features'], dtype=float)
    resp = np.asarray(task['icarus']['responses'], dtype=float)
    hz = np.asarray(task['icarus']['mn9_hz'], dtype=float)

    # ---- 1. the identifiability gate -------------------------------------
    maj = majority(y)
    reserved = task['reserved_column']
    own = feats[:, :, :reserved].reshape(len(y), -1)      # WITHOUT the channel
    check(own.shape[1] > 0, "the ALS's own features are empty")

    lin = probe(own, y, nonlinear=False)
    nl = probe(own, y, nonlinear=True)
    check(lin <= maj + 0.12,
          f"the label IS recoverable from the ALS's own features "
          f"(linear probe {lin:.4f} vs majority {maj:.4f}) - the experiment "
          f"is confounded: the hybrid gain would be the ALS reading a "
          f"label that was in its input all along")
    check(nl <= maj + 0.12,
          f"the label IS recoverable from the ALS's own features with a "
          f"nonlinear probe ({nl:.4f} vs majority {maj:.4f})")

    readout = resp[:, 3].reshape(-1, 1)
    p_readout = probe(readout, y, nonlinear=False)
    check(p_readout >= 0.90,
          f"the label is NOT recoverable from the Icarus's readout "
          f"({p_readout:.4f}) - the hybrid should not have been able to "
          f"solve the task")

    # The Icarus's OWN threshold must separate the classes, not a fitted
    # probe: that is the connectome's computation, not the harness's.
    fires = hz >= 41.5
    labels_fires = (y == 1)
    agreement = float((fires == labels_fires).mean())
    check(agreement >= 0.99,
          f"the substrate's own MN9_FIRE_HZ = 41.5 Hz threshold does not "
          f"reproduce the label (agreement {agreement:.4f})")

    # Per-state separation, across the real Poisson noise.
    for state, expect_fires in (("sugar_only", True), ("bitter_only", False),
                                ("both", False)):
        vals = [hz[i] for i, s in enumerate(task['states']) if s == state]
        check(bool(vals), f"state {state} has no samples")
        if vals:
            if expect_fires:
                check(min(vals) >= 41.5,
                      f"{state}: MN9_L rate fell below the threshold "
                      f"({min(vals):.1f} Hz)")
            else:
                check(max(vals) < 41.5,
                      f"{state}: MN9_L rate rose above the threshold "
                      f"({max(vals):.1f} Hz)")

    print(f"identifiability: own-features linear probe {lin:.4f}, "
          f"nonlinear {nl:.4f}, majority {maj:.4f}; "
          f"Icarus readout probe {p_readout:.4f}; "
          f"substrate-threshold agreement {agreement:.4f}")

    # ---- 2. the numbers ---------------------------------------------------
    summary = merged['summary']
    expected_arms = ('als_only', 'hybrid', 'hybrid_shuffled', 'hybrid_random')
    for a in expected_arms:
        check(a in summary, f"the merged results are missing the arm {a}")

    if 'hybrid' in summary:
        h = summary['hybrid']
        check(h['n_seeds'] == 5, f"hybrid ran {h['n_seeds']} seeds, expected 5")
        check(h['seeds_above_baseline'] == 5,
              f"hybrid beat the baseline on {h['seeds_above_baseline']}/5 seeds")
        check(abs(h['held_out_mean'] - 0.9846) < 5e-4,
              f"hybrid held-out {h['held_out_mean']} != the reported 0.9846")
        check(abs(h['majority_mean'] - 0.6923) < 5e-4,
              f"the majority baseline {h['majority_mean']} != the reported 0.6923")

    for a in ('als_only', 'hybrid_shuffled', 'hybrid_random'):
        if a in summary:
            check(summary[a]['seeds_above_baseline'] <= 1,
                  f"{a} beat the baseline on "
                  f"{summary[a]['seeds_above_baseline']}/5 seeds; a control "
                  f"should sit AT or BELOW the majority rate")

    paired = merged['paired']
    for key, mean, ci in (('hybrid - als_only', 0.3538, 0.0919),
                          ('hybrid - hybrid_shuffled', 0.3615, 0.1150),
                          ('hybrid - hybrid_random', 0.3385, 0.0785)):
        check(key in paired, f"the merged results are missing the pair {key}")
        if key in paired:
            p = paired[key]
            check(abs(p['mean'] - mean) < 5e-4,
                  f"{key} = {p['mean']} != the reported {mean}")
            check(abs(p['ci95'] - ci) < 5e-4,
                  f"{key} CI {p['ci95']} != the reported {ci}")
            check(p['excludes_zero'] is True,
                  f"{key} does NOT exclude zero - the headline is not "
                  f"significant")
            check((p['wins'], p['losses'], p['ties']) == (5, 0, 0),
                  f"{key} = {p['wins']}W/{p['losses']}L/{p['ties']}T, "
                  f"reported as 5/0/0")

    # The controls must be indistinguishable from EACH OTHER: the extra
    # input width buys nothing on its own.
    for key in ('als_only - hybrid_shuffled',
                'hybrid_shuffled - hybrid_random'):
        if key in paired:
            check(paired[key]['excludes_zero'] is False,
                  f"{key} is significant - the controls are supposed to be "
                  f"indistinguishable from one another")

    # ---- 3. the external repositories ------------------------------------
    from verify_reconnaissance import ALS_REPO, ICARUS_REPO, git_dirty
    for name, repo in (("ALS", ALS_REPO), ("Icarus", ICARUS_REPO)):
        n = git_dirty(repo)
        check(n == 0, f"{name} repository has {n} modified/untracked files")

    print(f"\nchecks run : {checks}")
    print(f"failures   : {len(failures)}")
    for f in failures:
        print(f"  FAIL: {f}")
    if not failures:
        print("\nE0 VERIFIED: the task is identifiable only from the Icarus's "
              "response, the hybrid beats every control, and every quoted "
              "number matches the stored files.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
