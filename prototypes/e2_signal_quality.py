"""E2 SIGNAL QUALITY — does the substrate's retained state stay
DISCRIMINATIVE as the gap grows, or merely active?

The reviewer's safeguard, made concrete: the bitter residual GROWS with
the gap (1 -> 364 spikes over 500 ms). Growing activity is not growing
memory quality. If the two histories' residuals become harder to tell
apart as the gap lengthens, then the substrate's "memory" is degrading
even while its activity increases — and an E2 task built on a long gap
would be testing an increasingly noisy signal.

Two questions, both measured on the real 40,290-neuron substrate:

  P4  STABILITY / SATURATION. Stimulate a population, then run long gaps
      in windows and record the residual per window. Does it saturate,
      decay, or grow without bound? A signal that explodes is not a
      memory; it is an instability.

  P5  DISCRIMINABILITY OVER TIME. For each gap, run K trials with a
      sugar history and K with a bitter history, read the residual
      vector, and measure how separable the two histories are — by
      margin and by a held-out linear probe. Also record the total
      activity, so "more activity" can be compared against "more
      information" directly.

Run:
    python prototypes/e2_signal_quality.py
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "prototypes/results"
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
REF_ICA = ROOT / "requirements/reference/lif_stateful.py"
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"

WORKER = r'''
import copy, json, os, sys, time
import numpy as np
from scipy import sparse

root, out_path = sys.argv[1], sys.argv[2]
sys.path.insert(0, root)
from fly.dynamics.lif import LIFParams
from fly.dynamics.lif_stateful import initial_state, step_lif

snap = "C:/Users/user/fly-cognition/data/processed/neuprint_snapshots/run-007"
M = sparse.load_npz(snap + "/connectivity_matrix_signed.npz").tocsr()
ids = np.load(snap + "/connectivity_nodes.npy").tolist()
params = LIFParams()
grn = json.load(open(os.path.join(os.path.dirname(snap), "wp6c_grn_seeds.json"), encoding="utf-8"))
pops = {"sugar": [r["bodyId"] for r in grn["sugar_R"]],
        "bitter": [r["bodyId"] for r in grn["bitter_R"]]}
idx_of = {b: i for i, b in enumerate(ids)}
pops = {k: [b for b in v if b in idx_of] for k, v in pops.items()}
cols = {k: [idx_of[b] for b in v] for k, v in pops.items()}
dt = params.dt_ms
RATE = 1000.0
STIM_MS = 20.0

def stim(state, population, n_steps):
    for _ in range(n_steps):
        sp, state = step_lif(M, ids, params, state,
                             stimulated2=pops[population],
                             r_poisson2_Hz=RATE)
    return state

def run_gap_and_read(state, gap_ms, window_ms=100.0):
    """Run a gap with NO stimulation, recording the residual per window."""
    n_steps = int(round(gap_ms / dt))
    w = int(round(window_ms / dt))
    windows = []
    buf = {"sugar": 0, "bitter": 0, "total": 0}
    for s in range(n_steps):
        sp, state = step_lif(M, ids, params, state)
        n = int(sp.sum())
        if sp.any():
            for k in ("sugar", "bitter"):
                if cols[k]:
                    buf[k] += int(sp[cols[k]].sum())
        buf["total"] += n
        if (s + 1) % w == 0 or s == n_steps - 1:
            windows.append(dict(buf))
            buf = {"sugar": 0, "bitter": 0, "total": 0}
    return windows, state

# ---- P4: stability / saturation over LONG gaps ----
p4 = []
for population in ("sugar", "bitter"):
    st = initial_state(ids, params)
    rng = np.random.default_rng(4242)
    st.rng_state = copy.deepcopy(rng.bit_generator.state)
    st = stim(st, population, int(round(STIM_MS / dt)))
    windows, st = run_gap_and_read(st, 4000.0, window_ms=250.0)
    p4.append({"population": population, "windows_ms_start": [i*250 for i in range(len(windows))],
               "residual_sugar": [w["sugar"] for w in windows],
               "residual_bitter": [w["bitter"] for w in windows],
               "residual_total": [w["total"] for w in windows]})

# ---- P5: discriminability of the two histories, as a function of gap ----
GAPS_MS = [10, 20, 50, 100, 200, 500, 1000]
K = 6
p5 = []
for gap_ms in GAPS_MS:
    rows = []
    for history in ("sugar", "bitter"):
        for k in range(K):
            st = initial_state(ids, params)
            rng = np.random.default_rng(1000 * K + 17 * k + (0 if history == "sugar" else 1))
            st.rng_state = copy.deepcopy(rng.bit_generator.state)
            st = stim(st, history, int(round(STIM_MS / dt)))
            windows, st = run_gap_and_read(st, gap_ms, window_ms=gap_ms)
            last = windows[-1] if windows else {"sugar": 0, "bitter": 0, "total": 0}
            rows.append({"history": history, "trial": k,
                         "residual_sugar": last["sugar"],
                         "residual_bitter": last["bitter"],
                         "residual_total": last["total"]})
    s_res = np.array([r["residual_sugar"] for r in rows if r["history"] == "sugar"], dtype=float)
    b_res = np.array([r["residual_sugar"] for r in rows if r["history"] == "bitter"], dtype=float)
    s_tot = np.array([r["residual_total"] for r in rows if r["history"] == "sugar"], dtype=float)
    b_tot = np.array([r["residual_total"] for r in rows if r["history"] == "bitter"], dtype=float)
    # a held-out linear probe on the 2-dim residual vector
    X = np.stack([[r["residual_sugar"], r["residual_bitter"]] for r in rows]).astype(float)
    y = np.array([0 if r["history"] == "sugar" else 1 for r in rows])
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split
    acc = None
    try:
        xtr, xte, ytr, yte = train_test_split(X, y, test_size=0.34, random_state=0, stratify=y)
        clf = LogisticRegression(max_iter=2000).fit(xtr, ytr)
        acc = float((clf.predict(xte) == yte).mean())
    except Exception as e:
        acc = None
    # the margin: how far apart are the two classes' sugar-channel residuals,
    # relative to their spread?
    spread = float(s_res.std(ddof=1) + b_res.std(ddof=1)) or 1.0
    margin = float(abs(s_res.mean() - b_res.mean()) / spread)
    p5.append({"gap_ms": gap_ms, "n_trials_per_history": K,
               "sugar_history_residual_sugar": s_res.tolist(),
               "bitter_history_residual_sugar": b_res.tolist(),
               "sugar_history_total": s_tot.tolist(),
               "bitter_history_total": b_tot.tolist(),
               "mean_total_sugar_history": float(s_tot.mean()),
               "mean_total_bitter_history": float(b_tot.mean()),
               "probe_accuracy": acc, "margin_units": margin})

out = {"p4_stability_saturation": p4, "p5_discriminability": p5,
       "stim_ms": STIM_MS, "rate_hz": RATE}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print(json.dumps({"p5": [{"gap_ms": r["gap_ms"], "acc": r["probe_accuracy"],
                          "margin": round(r["margin_units"], 3),
                          "tot_s": round(r["mean_total_sugar_history"], 1),
                          "tot_b": round(r["mean_total_bitter_history"], 1)} for r in p5]}, indent=1))
'''


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    work = SCRATCH / "e2_signal"
    if work.exists():
        shutil.rmtree(work)
    (work / "fly").mkdir(parents=True)
    shutil.copytree(ICARUS_REPO / "fly", work / "fly", dirs_exist_ok=True)
    shutil.copy(REF_ICA, work / "fly/dynamics/lif_stateful.py")
    worker = work / "worker.py"
    worker.write_text(WORKER, encoding="utf-8")
    out = work / "signal.json"
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    r = subprocess.run([PY, "-u", str(worker), str(work), str(out)],
                       capture_output=True, text=True, timeout=5400, env=env)
    if r.returncode != 0:
        print(r.stdout[-2500:])
        print(r.stderr[-2500:])
        raise SystemExit("the signal-quality probe failed")
    res = json.loads(out.read_text(encoding="utf-8"))
    (RESULTS / "e2_signal_quality.json").write_text(
        json.dumps(res, indent=1), encoding="utf-8")

    print("=== P4: stability / saturation over 4000 ms ===")
    for blk in res["p4_stability_saturation"]:
        tot = blk["residual_total"]
        print(f"  {blk['population']:7s}: first 250 ms window {tot[0]:6d} spikes, "
              f"last {tot[-1]:6d}; peak {max(tot):6d}; "
              f"windows={len(tot)}")
        print(f"            per-window totals: {tot[:12]}{'...' if len(tot)>12 else ''}")

    print("\n=== P5: discriminability of the two histories vs gap ===")
    print("  gap(ms)  probe-acc  margin(units)  mean total activity (sugar-hist / bitter-hist)")
    for r in res["p5_discriminability"]:
        acc = "n/a" if r["probe_accuracy"] is None else f"{r['probe_accuracy']:.3f}"
        print(f"  {r['gap_ms']:7d}  {acc:>9}  {r['margin_units']:12.3f}  "
              f"{r['mean_total_sugar_history']:8.1f} / {r['mean_total_bitter_history']:8.1f}")
    print(f"\nwritten: {RESULTS / 'e2_signal_quality.json'}")


if __name__ == "__main__":
    main()
