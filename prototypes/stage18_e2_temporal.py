"""E2 — the temporal task: can the hybrid use information RETAINED ACROSS
TIME to solve a task that cannot be solved from isolated observations?

This is the experiment the whole architecture was motivated by, and the
one where a null is as important as a positive.

THE TASK ("delayed match")
--------------------------
A sequence of ALS steps:

  step 1            object **v1** appears   -> the substrate is stimulated
                                              with population(v1)
  steps 2..N+1      the object is gone      -> the substrate runs with NO
                                              stimulation (the gap)
  step N+2          object **v2** appears   -> the substrate is stimulated
                                              with population(v2)

**Label:** `v1 == v2` (was the current object the same as the original?).

The substrate is stimulated whenever an object is present, exactly as the
world dictates. At the final step the substrate's activity channel
carries BOTH the current drive's signature and the retained signature of
v1:

  v1 == v2 (sugar, sugar)   -> one active population (driven + retained)
  v1 != v2 (sugar, bitter)  -> TWO active populations (one driven, one
                               retaining)

So the rule the system must learn is "is the population that is NOT being
driven still active?" — and only the substrate's retained state can answer
that, because the ALS's own memory of v1 has decayed across the gap.

THE ARMS — including the reviewer's mandatory stateless baseline
----------------------------------------------------------------

  als_only                no substrate. Its own features are
                          uninformative about the label, so it cannot
                          know v1.
  hybrid_stateful         the substrate's state CARRIED across the gap.
  hybrid_stateless        **the substrate's state RESET before the final
                          read** — identical information flow, identical
                          steps, and the ONLY difference is whether the
                          substrate's state survived the gap.
  hybrid_shuffled_history the substrate's history taken from a DIFFERENT
                          sequence.
  hybrid_random           a scale-matched noise channel.

If `hybrid_stateful` beats `hybrid_stateless`, the improvement comes from
TEMPORAL CONTINUITY, not from additional information.

IDENTIFIABILITY GATE
--------------------
The label must be unrecoverable from the ALS's own features alone (the
final step carries only v2), and recoverable from the substrate's
retained state. The gate runs on the SAME evaluation population as the
arms.

SPLITS ARE SEQUENCE-LEVEL
--------------------------
Each sequence is an independent unit. The stratified split is over
SEQUENCES, never over individual steps, so no sequence's steps can appear
in both training and testing.

Phases:
    --phase task    build the sequences and run the substrate
    --phase run     run one arm through the documented ALS activity port
    --phase merge   merge the arms and compute the paired statistics
"""

from __future__ import annotations

import argparse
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
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "prototypes/results"
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
REF_ICA = ROOT / "requirements/reference/lif_stateful.py"
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"

# --- the task geometry ---
GAP_STEPS = 12            # MEASURED compromise: the sugar signature dies
                          # by ~750 ms and the ALS's memory by ~16 steps;
                          # 12 steps = 600 ms is where both hold
STEP_MS = 50.0            # substrate time per ALS step
N_SEQUENCES = 120
N_NODES = 2               # the ALS's nodes: sugar, bitter
N_FEATURES = 6
ACTIVITY_DIM = 2          # the documented port: per-population spike counts


def stratified_split(keys, labels, train_frac=0.6, val_frac=0.2, seed=42):
    """A SEQUENCE-LEVEL stratified split: whole sequences move together."""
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


def majority_baseline(labels, idx):
    sub = np.asarray(labels)[idx]
    counts = np.bincount(sub, minlength=2)
    return float(counts.max() / counts.sum()), counts.tolist()


def ci95(values):
    from scipy.stats import t as student_t
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float(v.mean()), 0.0
    sd = float(v.std(ddof=1))
    return float(v.mean()), float(student_t.ppf(0.975, len(v) - 1) * sd / np.sqrt(len(v)))


# ---------------------------------------------------------------------------
# The substrate worker: one run per sequence, BRANCHED for the stateless arm
# ---------------------------------------------------------------------------

SUB_WORKER = r'''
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
grn = json.load(open(os.path.join(os.path.dirname(snap), "wp6c_grn_seeds.json"), encoding="utf-8"))
pops = {"sugar": [r["bodyId"] for r in grn["sugar_R"]],
        "bitter": [r["bodyId"] for r in grn["bitter_R"]]}
idx_of = {b: i for i, b in enumerate(ids)}
pops = {k: [b for b in v if b in idx_of] for k, v in pops.items()}
cols = {k: [idx_of[b] for b in v] for k, v in pops.items()}
dt = params.dt_ms
RATE = 1000.0
STIM_MS = float(task["stim_ms"])
STEP_MS = float(task["step_ms"])
GAP = int(task["gap_steps"])
steps_per_als_step = int(round(STEP_MS / dt))

# A "blank" ALS step still advances the substrate (the world's clock does
# not stop), it just carries no stimulation.

responses = []          # per sequence: the final-step activity vector
stateful_res = []
stateless_res = []
gap_res = []            # the residual at the last gap step, for the gate
t0 = time.time()
for si, sq in enumerate(seqs):
    st = initial_state(ids, params)
    rng = np.random.default_rng(99000 + si)
    st.rng_state = copy.deepcopy(rng.bit_generator.state)

    # `st` is passed and returned explicitly: assigning to it inside a
    # nested function makes it LOCAL, and reading it before that
    # assignment raises UnboundLocalError.
    def advance(state, n_als_steps, stimulated):
        tot = {"sugar": 0, "bitter": 0, "total": 0}
        for _ in range(n_als_steps):
            for _ in range(steps_per_als_step):
                sp, state = step_lif(M, ids, params, state,
                                     stimulated2=pops[stimulated] if stimulated else None,
                                     r_poisson2_Hz=RATE if stimulated else None)
                if sp.any():
                    for k in ("sugar", "bitter"):
                        if cols[k]:
                            tot[k] += int(sp[cols[k]].sum())
                    tot["total"] += int(sp.sum())
        return tot, state

    # step 1: v1 appears
    _, st = advance(st, 1, sq["v1"])
    # the gap: no stimulation
    _, st = advance(st, GAP, None)
    gap_tot, st = advance(st, 1, None)
    gap_res.append({"seq": si, **gap_tot})
    # BRANCH: the stateless arm RESETS the substrate here; the stateful
    # arm carries it. Everything else is identical.
    st_stateless = initial_state(ids, params)
    rng2 = np.random.default_rng(99000 + si)
    st_stateless.rng_state = copy.deepcopy(rng2.bit_generator.state)
    # step N+2: v2 appears, on BOTH branches
    a_stateful, st = advance(st, 1, sq["v2"])
    # replay the same step on the reset branch
    tot_sl = {"sugar": 0, "bitter": 0, "total": 0}
    for _ in range(steps_per_als_step):
        sp, st_stateless = step_lif(M, ids, params, st_stateless,
                                    stimulated2=pops[sq["v2"]],
                                    r_poisson2_Hz=RATE)
        if sp.any():
            for k in ("sugar", "bitter"):
                if cols[k]:
                    tot_sl[k] += int(sp[cols[k]].sum())
            tot_sl["total"] += int(sp.sum())
    stateful_res.append([a_stateful["sugar"], a_stateful["bitter"], a_stateful["total"]])
    stateless_res.append([tot_sl["sugar"], tot_sl["bitter"], tot_sl["total"]])
    responses.append([a_stateful["sugar"], a_stateful["bitter"]])

out = {"responses_stateful": responses,
       "responses_stateless": stateless_res,
       "gap_residuals": gap_res,
       "seconds": round(time.time() - t0, 2),
       "note": ("One substrate run per sequence. The stateless answer is "
                "obtained by BRANCHING the state at the read step, so both "
                "arms see the same history except for the reset."),
       "stim_ms": STIM_MS, "step_ms": STEP_MS, "gap_steps": GAP,
       "steps_per_als_step": steps_per_als_step}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print(json.dumps({"seconds": out["seconds"], "n": len(responses)}))
'''


def phase_task(n_sequences: int, gap_steps: int) -> Dict[str, Any]:
    work = SCRATCH / "e2_task"
    if work.exists():
        shutil.rmtree(work)
    (work / "fly").mkdir(parents=True)
    shutil.copytree(ICARUS_REPO / "fly", work / "fly", dirs_exist_ok=True)
    shutil.copy(REF_ICA, work / "fly/dynamics/lif_stateful.py")

    rng = np.random.default_rng(4242)
    seqs = []
    labels = []
    for i in range(n_sequences):
        v1 = "sugar" if rng.random() < 0.5 else "bitter"
        v2 = "sugar" if rng.random() < 0.5 else "bitter"
        seqs.append({"seq": i, "v1": v1, "v2": v2})
        labels.append(1 if v1 == v2 else 0)
    task = {"sequences": seqs, "labels": labels, "gap_steps": gap_steps,
            "gap_basis": ("12 ALS steps x 50 ms = 600 ms: inside the sugar "
                          "signature's ~750 ms life (measured) and past most "
                          "of the ALS's own memory decay (measured)"),
            "step_ms": STEP_MS, "stim_ms": 20.0,
            "n_sequences": n_sequences}
    tp = work / "task.json"
    tp.write_text(json.dumps(task), encoding="utf-8")

    worker = work / "sub_worker.py"
    worker.write_text(SUB_WORKER, encoding="utf-8")
    out = work / "sub.json"
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    r = subprocess.run([PY, "-u", str(worker), str(work), str(tp), str(out)],
                       capture_output=True, text=True, timeout=14000, env=env)
    if r.returncode != 0:
        print(r.stdout[-2500:])
        print(r.stderr[-2500:])
        raise SystemExit("the E2 substrate worker failed")
    sub = json.loads(out.read_text(encoding="utf-8"))

    task["substrate"] = sub
    (RESULTS / "e2_task.json").write_text(json.dumps(task), encoding="utf-8")
    print(f"sequences: {n_sequences}  labels: {np.bincount(labels, minlength=2).tolist()}")
    print(f"substrate run: {sub['seconds']}s  "
          f"({sub['seconds']/n_sequences:.1f} s/sequence)")
    return task


def _build_als_sandbox(work: Path) -> Dict[str, Path]:
    """Copy the ALS's src/ and apply the PROVEN reference patch, so the
    documented `activity_features` port is the interface exercised. The
    real repository is never written to."""
    import importlib.util
    als_root = work / "als"
    if not (als_root / "src").exists():
        als_root.mkdir(parents=True)
        shutil.copytree(ALS_REPO / "src", als_root / "src")
        spec = importlib.util.spec_from_file_location(
            "vreq", ROOT / "prototypes/verify_req_als_1.py")
        vreq = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vreq)
        for rel, old_t, new_t in vreq.EDITS:
            fp = als_root / rel
            txt = fp.read_text(encoding="utf-8")
            if old_t not in txt:
                raise SystemExit(f"the patch anchor is stale in {rel}")
            fp.write_text(txt.replace(old_t, new_t, 1), encoding="utf-8")
    return {"als_src": als_root / "src", "als_root": als_root}


def _run_arms_worker(phase: str, extra: List[str],
                     variant: str = "B") -> Dict[str, Any]:
    work = SCRATCH / "e2_task"
    box = _build_als_sandbox(work)
    shutil.copy(HERE / "e2_arms_worker.py", work / "e2_arms_worker.py")
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    env["PYTHONPATH"] = str(box["als_src"])
    env["E2_TASK_FILE"] = (RESULTS / f"e2_task_{a.variant}.json").name
    if a.variant == "B":
        env["E2_TASK_FILE"] = "e2_task.json"
    cmd = [PY, "-u", str(work / "e2_arms_worker.py"), phase,
           str(RESULTS), str(box["als_root"])] + extra
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=14000, env=env)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        raise SystemExit(f"the E2 arms worker failed in phase {phase}")
    art = RESULTS / f"e2_{phase}_result.json"
    if not art.exists():
        print(r.stdout[-2000:])
        raise SystemExit(f"the worker wrote no result file for phase {phase}")
    return json.loads(art.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', required=True)
    ap.add_argument('--n', type=int, default=N_SEQUENCES)
    ap.add_argument('--gap', type=int, default=GAP_STEPS)
    ap.add_argument('--arm', default=None)
    ap.add_argument('--seed-start', type=int, default=42)
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--restarts', type=int, default=2)
    ap.add_argument('--variant', choices=('A', 'B'), default='B')
    a = ap.parse_args()
    if a.phase == 'task':
        phase_task(a.n, a.gap)
    elif a.phase in ('run', 'merge'):
        if a.variant == 'A':
            # Variant A reads the SAME substrate run differently: the
            # channel is the residual at an UNSTIMULATED read step, and the
            # ALS never sees the history. No substrate compute is needed.
            base = json.loads((RESULTS / "e2_task.json").read_text(encoding="utf-8"))
            base["variant"] = "A"
            base["variant_note"] = (
                "hidden history: the ALS never sees v1, so the substrate is "
                "the only route to it; the channel is the substrate's "
                "residual at an UNSTIMULATED read step, so the retained "
                "state is not swamped by a concurrent drive")
            (RESULTS / "e2_task_A.json").write_text(
                json.dumps(base), encoding="utf-8")
        if a.phase == 'run':
            out = _run_arms_worker('run', [
                '--arm', a.arm, '--seed-start', str(a.seed_start),
                '--seeds', str(a.seeds), '--epochs', str(a.epochs),
                '--restarts', str(a.restarts)], variant=a.variant)
            print(json.dumps(out, indent=1)[:1500])
        else:
            out = _run_arms_worker('merge', [], variant=a.variant)
        (RESULTS / f"e2_merged_{a.variant}.json").write_text(
            json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps(out, indent=1)[:2500])
