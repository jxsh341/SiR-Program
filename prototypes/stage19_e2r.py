"""E2-R — robustness and transfer of the E2-A mechanism.

The review's requirements for the next experiment:

  1. MORE independently generated sequences, and a larger held-out set.
  2. MULTIPLE delays within the measured sugar-survival window (<= ~750 ms).
  3. DISTRACTOR stimuli between v1 and v2.
  4. VARIED stimulus intensity - does the residual representation survive
     changes in input magnitude?
  5. TRANSFER - does the learned conjunction transfer to a different
     stimulus configuration WITHOUT retraining the entire hybrid?

WHAT ONE SUBSTRATE RUN CAN AND CANNOT DO
----------------------------------------
A single run of a sequence fixes that sequence's stimulation history, so
intensity and distractors cannot be varied within it - each condition
needs its own run. But the DELAY can: the residual can be read at
several points along ONE gap, because reading does not disturb the
substrate. So one run yields the whole delay curve, and therefore also
the delay-transfer test (train the conjunction at one delay, evaluate it
at another with no retraining).

Runs:
  A   the reference: 1000 Hz, no distractor, 100 NEW sequences, residual
      read at 100 / 300 / 600 ms  -> the scale-up, the delay curve and
      the delay-transfer test.
  B   low intensity: 250 Hz, no distractor, 40 sequences -> intensity
      robustness and intensity transfer.
  C   distractor: a third population is stimulated during the gap,
      40 sequences -> robustness to interference.

Phases:
    --phase task-A|B|C   run the substrate
    --phase task         (the arms are driven by stage18's worker)
"""

from __future__ import annotations

import argparse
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

STEP_MS = 50.0
DELAY_POINTS_MS = [100, 300, 600]      # within the measured ~750 ms window
STIM_MS = 50.0                          # one ALS step of stimulation


WORKER = r'''
import copy, json, os, sys, time
import numpy as np
from scipy import sparse

root, task_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, root)
from fly.dynamics.lif import LIFParams
from fly.dynamics.lif_stateful import initial_state, step_lif

task = json.load(open(task_path, encoding="utf-8"))
seqs = task["sequences"]
snap = "C:/Users/user/fly-cognition/data/processed/neuprint_snapshots/run-007"
M = sparse.load_npz(snap + "/connectivity_matrix_signed.npz").tocsr()
ids = np.load(snap + "/connectivity_nodes.npy").tolist()
params = LIFParams()
grn = json.load(open(os.path.join(os.path.dirname(snap),
                                  "wp6c_grn_seeds.json"), encoding="utf-8"))
pops = {"sugar": [r["bodyId"] for r in grn["sugar_R"]],
        "bitter": [r["bodyId"] for r in grn["bitter_R"]]}
idx_of = {b: i for i, b in enumerate(ids)}
pops = {k: [b for b in v if b in idx_of] for k, v in pops.items()}
cols = {k: [idx_of[b] for b in v] for k, v in pops.items()}
dt = params.dt_ms
RATE = float(task["stim_hz"])
DELAYS = [int(round(d / dt)) for d in task["delay_points_ms"]]
STEPS_PER_ALS_STEP = int(round(float(task["step_ms"]) / dt))
STIM_STEPS = int(round(float(task["stim_ms"]) / dt))
DISTRACTOR = task.get("distractor")       # None, or a population name
DIST_STEPS = int(round(float(task.get("distractor_ms", 50.0)) / dt))


def run_steps(state, n_steps, stimulated, rate, count=False):
    """Advance the substrate. `count` tallies the population spikes;
    only the READ steps count, which is where the measurement is."""
    tot = {"sugar": 0, "bitter": 0, "total": 0}
    for _ in range(n_steps):
        sp, state = step_lif(M, ids, params, state,
                             stimulated2=pops[stimulated] if stimulated else None,
                             r_poisson2_Hz=rate if stimulated else None)
        if count and sp.any():
            for k in ("sugar", "bitter"):
                if cols[k]:
                    tot[k] += int(sp[cols[k]].sum())
            tot["total"] += int(sp.sum())
    return tot, state


reads = []          # per sequence: the residual at each delay point
t0 = time.time()
for si, sq in enumerate(seqs):
    st = initial_state(ids, params)
    rng = np.random.default_rng(90000 + si)
    st.rng_state = copy.deepcopy(rng.bit_generator.state)

    # the v1 stimulus
    _, st = run_steps(st, STIM_STEPS, sq["v1"], RATE, count=False)

    # the gap, read at each delay point. The gap is split so that each
    # read happens at the right elapsed time; the read itself CONSUMES an
    # ALS step of substrate time, exactly as E2-A's read did.
    elapsed = 0
    per_delay = {}
    for di, delay_ms in enumerate(task["delay_points_ms"]):
        target = int(round(delay_ms / dt))
        gap_steps = target - elapsed
        if gap_steps > 0:
            if DISTRACTOR and di == 1:
                # a DISTRACTOR fires during the gap, between the first and
                # second read points
                _, st = run_steps(st, DIST_STEPS, DISTRACTOR, RATE, count=False)
            _, st = run_steps(st, gap_steps, None, None, count=False)
            elapsed += gap_steps
        # the read: one ALS step, counted
        tot, st = run_steps(st, STEPS_PER_ALS_STEP, None, None, count=True)
        elapsed += STEPS_PER_ALS_STEP
        per_delay[str(delay_ms)] = {"sugar": tot["sugar"], "bitter": tot["bitter"],
                                    "total": tot["total"]}
    reads.append(per_delay)

out = {"reads": reads, "seconds": round(time.time() - t0, 2),
       "delay_points_ms": task["delay_points_ms"], "stim_hz": RATE,
       "distractor": DISTRACTOR,
       "note": ("The residual is read at several points along ONE gap; "
                "reading does not disturb the substrate, so one run yields "
                "the whole delay curve.")}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print(json.dumps({"seconds": out["seconds"], "n": len(reads)}))
'''


def phase_task(n_sequences: int, stim_hz: float, distractor: str | None,
               seed: int, tag: str) -> Dict[str, Any]:
    work = SCRATCH / f"e2r_{tag}"
    if work.exists():
        shutil.rmtree(work)
    (work / "fly").mkdir(parents=True)
    shutil.copytree(ICARUS_REPO / "fly", work / "fly", dirs_exist_ok=True)
    shutil.copy(REF_ICA, work / "fly/dynamics/lif_stateful.py")

    rng = np.random.default_rng(seed)
    seqs, labels = [], []
    for i in range(n_sequences):
        v1 = "sugar" if rng.random() < 0.5 else "bitter"
        v2 = "sugar" if rng.random() < 0.5 else "bitter"
        seqs.append({"seq": i, "v1": v1, "v2": v2})
        labels.append(1 if v1 == v2 else 0)
    task = {"sequences": seqs, "labels": labels,
            "n_sequences": n_sequences,
            "delay_points_ms": DELAY_POINTS_MS,
            "step_ms": STEP_MS, "stim_ms": STIM_MS,
            "stim_hz": stim_hz, "distractor": distractor,
            "generation_seed": seed,
            "generation_note": ("independently generated: a NEW seed from "
                                "E2's 4242, so no sequence is shared with the "
                                "E2 run")}
    tp = work / "task.json"
    tp.write_text(json.dumps(task), encoding="utf-8")
    worker = work / "worker.py"
    worker.write_text(WORKER, encoding="utf-8")
    out = work / "sub.json"
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    r = subprocess.run([PY, "-u", str(worker), str(work), str(tp), str(out)],
                       capture_output=True, text=True, timeout=20000, env=env)
    if r.returncode != 0:
        print(r.stdout[-2500:])
        print(r.stderr[-2500:])
        raise SystemExit(f"the E2-R substrate worker failed for run {tag}")
    sub = json.loads(out.read_text(encoding="utf-8"))
    task["substrate"] = sub
    (RESULTS / f"e2r_task_{tag}.json").write_text(json.dumps(task),
                                                   encoding="utf-8")
    print(f"run {tag}: {n_sequences} sequences, stim {stim_hz} Hz, "
          f"distractor={distractor}, {sub['seconds']}s "
          f"({sub['seconds']/n_sequences:.1f} s/sequence)")
    return task


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', required=True)
    ap.add_argument('--n', type=int, default=100)
    ap.add_argument('--stim-hz', type=float, default=1000.0)
    ap.add_argument('--distractor', default=None)
    ap.add_argument('--seed', type=int, default=777)
    ap.add_argument('--tag', default='A')
    a = ap.parse_args()
    phase_task(a.n, a.stim_hz, a.distractor, a.seed, a.tag)
