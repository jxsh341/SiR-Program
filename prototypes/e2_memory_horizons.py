"""E2 FEASIBILITY PROBE — measure the three memory horizons before designing
the experiment.

The reviewer asked for E2: can the hybrid use information ACCUMULATED OVER
TIME to solve a task that cannot be solved from isolated observations?

Before designing that task, the feasible gap length must be MEASURED. If
the substrate's retained state decays in 5 ms, a task with a 500 ms gap is
unsolvable by the substrate and the experiment would be rigged before it
starts. Three horizons decide the design:

  P1  THE SUBSTRATE'S FAST STATE. Stimulate a population, wait a gap G,
      measure the RESIDUAL activity. How far does the substrate's own
      state carry, and does what it carries depend on WHAT was
      stimulated?

  P2  THE SUBSTRATE'S PLASTIC STATE. Does the weight matrix change, and
      does a later trial's response depend on the earlier one? This is
      the only route with an unbounded horizon on the real substrate
      (tau_syn = 5 ms).

  P3  THE ALS'S OWN MEMORY. The ALS is recurrent too. If its state
      remembers across the same gap, then "the hybrid remembers" is not
      evidence that the SUBSTRATE remembers. Its horizon must be known or
      the comparison is meaningless.

Run:
    python prototypes/e2_memory_horizons.py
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
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "prototypes/results"
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
REF_ICA = ROOT / "requirements/reference/lif_stateful.py"
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"
SNAP = ICARUS_REPO / "data/processed/neuprint_snapshots/run-007"

# --- the substrate probe, run inside the sandbox with the stateful module ---
SUBSTRATE_WORKER = r'''
import copy, json, os, sys, time
import numpy as np
from scipy import sparse

root, out_path = sys.argv[1], sys.argv[2]
sys.path.insert(0, root)
from fly.dynamics.lif import LIFParams
from fly.dynamics.lif_stateful import initial_state, step_lif

snap = "C:/Users/user/fly-cognition/data/processed/neuprint_snapshots/run-007"
M = sparse.load_npz(snap + r"\connectivity_matrix_signed.npz").tocsr()
ids = np.load(snap + r"\connectivity_nodes.npy").tolist()
params = LIFParams()
grn = json.load(open("C:/Users/user/fly-cognition/data/processed/neuprint_snapshots/wp6c_grn_seeds.json", encoding="utf-8"))
pops = {"sugar": [r["bodyId"] for r in grn["sugar_R"]],
        "bitter": [r["bodyId"] for r in grn["bitter_R"]]}
idx_of = {b: i for i, b in enumerate(ids)}
pops = {k: [b for b in v if b in idx_of] for k, v in pops.items()}
cols = {k: [idx_of[b] for b in v] for k, v in pops.items()}
dt = params.dt_ms
RATE = 1000.0

def stim_run(state, population, n_steps):
    sp_total = 0
    for _ in range(n_steps):
        sp, state = step_lif(M, ids, params, state,
                             stimulated2=pops[population] if population else None,
                             r_poisson2_Hz=RATE if population else None)
        sp_total += int(sp.sum())
    return sp_total, state

def residual(state, n_steps):
    """Spikes during a gap with NO stimulation."""
    tot = {"sugar": 0, "bitter": 0}
    for _ in range(n_steps):
        sp, state = step_lif(M, ids, params, state)
        if sp.any():
            for k in tot:
                if cols[k]:
                    tot[k] += int(sp[cols[k]].sum())
    return tot, state

# ---- P1: the fast-state carry, as a function of the gap ----
GAPS_MS = [0, 2, 5, 10, 20, 50, 100, 500]
p1 = []
for population in ("sugar", "bitter"):
    for gap_ms in GAPS_MS:
        st = initial_state(ids, params)
        rng = np.random.default_rng(12345)
        st.rng_state = copy.deepcopy(rng.bit_generator.state)
        _, st = stim_run(st, population, int(round(20.0 / dt)))
        tot, st = residual(st, int(round(gap_ms / dt)))
        p1.append({"population": population, "gap_ms": gap_ms,
                   "residual_sugar": tot["sugar"],
                   "residual_bitter": tot["bitter"],
                   "total_residual": tot["sugar"] + tot["bitter"]})

# ---- P1b: does the carry encode WHAT happened, not just THAT something did? ----
# Same gap, different history. If the residual differs by history, the
# substrate's state carries INFORMATION, not just a refractory artefact.
p1b = []
for gap_ms in (2, 5, 10, 20):
    rows = []
    for history in ("sugar", "bitter", None):
        st = initial_state(ids, params)
        rng = np.random.default_rng(999)
        st.rng_state = copy.deepcopy(rng.bit_generator.state)
        if history:
            _, st = stim_run(st, history, int(round(20.0 / dt)))
        tot, st = residual(st, int(round(gap_ms / dt)))
        rows.append({"history": history or "none", **tot})
    p1b.append({"gap_ms": gap_ms, "rows": rows})

# ---- P2: the PLASTIC carry (the only unbounded horizon on this substrate) ----
# The fast state decays with tau_syn = 5 ms; the WEIGHT MATRIX does not
# decay at all. If the substrate is to remember across a long gap, this
# is the route - so it must be measured, not assumed.
from fly.api import FlySubstrate, InputEvent, StimulusPort

p2 = []
try:
    sub = FlySubstrate.from_snapshot(
        "C:/Users/user/fly-cognition/data/processed/neuprint_snapshots/run-007")
    sub.initialize(); sub.resume()
    for history in ("sugar", "bitter", None):
        s2 = FlySubstrate.from_snapshot(
            "C:/Users/user/fly-cognition/data/processed/neuprint_snapshots/run-007")
        s2.initialize(); s2.resume()
        h0 = s2.export_state()["weight_hash"]
        if history:
            ports = [StimulusPort(name=history, slot=2, role="drive",
                                  body_ids=pops[history], rate_hz=RATE)]
            ev = InputEvent(seed=7, duration_ms=200.0, ports=ports)
            s2.run_trial(ev)          # LEARNING ARMED
        h1 = s2.export_state()["weight_hash"]
        # probe trial: the SAME probe for every history
        probe_ports = [StimulusPort(name="cue", slot=1, role="cue",
                                    body_ids=[15957, 16327], rate_hz=RATE)]
        ev2 = InputEvent(seed=8, duration_ms=200.0, ports=probe_ports)
        obs = s2.step(ev2)            # no learning
        counts = {k: int(v) for k, v in obs.spike_counts.items()}
        sugar_sp = sum(counts.get(b, 0) for b in pops["sugar"])
        bitter_sp = sum(counts.get(b, 0) for b in pops["bitter"])
        p2.append({"history": history or "none",
                   "weight_changed": bool(h0 != h1),
                   "probe_sugar_spikes": sugar_sp,
                   "probe_bitter_spikes": bitter_sp,
                   "probe_total_spikes": int(sum(counts.values()))})
except Exception as e:
    p2.append({"error": f"{type(e).__name__}: {e}"})

# ---- P1c: does the residual encode the drive RATE? ----
# If the residual's magnitude scales with the drive rate, the object
# identity can be encoded as a continuous value rather than only as
# WHICH population is active.
p1c = []
for rate in (250.0, 500.0, 1000.0, 2000.0):
    for gap_ms in (20, 100):
        st = initial_state(ids, params)
        rng = np.random.default_rng(555)
        st.rng_state = copy.deepcopy(rng.bit_generator.state)
        for _ in range(int(round(20.0 / dt))):
            sp, st = step_lif(M, ids, params, st,
                               stimulated2=pops["sugar"],
                               r_poisson2_Hz=rate)
        tot, st = residual(st, int(round(gap_ms / dt)))
        p1c.append({"drive_hz": rate, "gap_ms": gap_ms,
                    "residual_sugar": tot["sugar"],
                    "residual_bitter": tot["bitter"]})

out = {"p1_fast_state_carry": p1, "p1b_carry_encodes_history": p1b,
       "p1c_residual_encodes_rate": p1c,
       "p2_plastic_carry": p2,
       "tau_syn_ms": params.tau_syn_ms, "tau_mbr_ms": params.tau_mbr_ms,
       "t_refractory_ms": params.t_refractory_ms}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1)[:1500])
'''


def substrate_probe() -> Dict[str, Any]:
    work = SCRATCH / "e2_probe"
    if work.exists():
        shutil.rmtree(work)
    (work / "fly").mkdir(parents=True)
    shutil.copytree(ICARUS_REPO / "fly", work / "fly", dirs_exist_ok=True)
    shutil.copy(REF_ICA, work / "fly/dynamics/lif_stateful.py")
    worker = work / "sub_worker.py"
    worker.write_text(SUBSTRATE_WORKER, encoding="utf-8")
    out = work / "sub.json"
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    r = subprocess.run([PY, "-u", str(worker), str(work), str(out)],
                       capture_output=True, text=True, timeout=3000, env=env)
    if r.returncode != 0:
        print(r.stdout[-2500:])
        print(r.stderr[-2500:])
        raise SystemExit("the substrate probe failed")
    return json.loads(out.read_text(encoding="utf-8"))


def als_memory_horizon(horizons: List[int]) -> Dict[str, Any]:
    """P3: how long does the REAL ALS's own state remember?

    Feed value v1 at step 1, then N blank steps, then v2. Does the final
    logit still depend on v1? If it does, the ALS has a memory of that
    length - and 'the hybrid remembers' is NOT then evidence that the
    substrate remembers.

    Uses the ALS's OWN GraphData and build_model, from the real
    repository (read-only).
    """
    sys.path.insert(0, str(ALS_REPO / "src"))
    from artificial_system.data.schema import GraphData
    from artificial_system.models.gnn_ssm import build_model

    N, F, H = 2, 4, 16
    edges = torch.tensor([[0], [1]], dtype=torch.long)

    def graph(v1_marker: float, v2_marker: float):
        nf = torch.tensor([[v1_marker, 0.0, 0.0, 0.0],
                           [0.0, 0.0, 0.0, v2_marker]], dtype=torch.float32)
        return GraphData(node_features=nf, edge_index=edges)

    out = []
    for horizon in horizons:
        torch.manual_seed(0)
        cfg = {"gnn": {"hidden_dim": H, "layers": 2},
               "ssm": {"state_dim": H, "output_dim": H},
               "readout": {"pooling": "mean"}}
        model = build_model(cfg, node_feature_dim=F, num_actions=2)
        model.eval()
        with torch.no_grad():
            # v1 = 5.0 or -5.0 at step 1; blank steps; v2 fixed at step N+2
            logits = []
            for v1 in (5.0, -5.0):
                state = model.initial_state(1)
                _, state, _ = model.step(graph(v1, 0.0), state)
                for _ in range(horizon):
                    _, state, _ = model.step(graph(0.0, 0.0), state)
                lg, state, _ = model.step(graph(0.0, 1.0), state)
                logits.append(lg.clone())
            delta = float((logits[0] - logits[1]).abs().max().item())
        out.append({"blank_steps": horizon, "max_abs_logit_dependence_on_v1": delta,
                    "remembers": bool(delta > 1e-6)})
    return {"als_memory_horizon": out}


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    print("=== P1/P1b: the substrate's FAST state ===")
    sub = substrate_probe()
    print("  gap_ms  stim=sugar -> residual sugar/bitter   "
          "stim=bitter -> residual sugar/bitter")
    by = {(r["population"], r["gap_ms"]): r for r in sub["p1_fast_state_carry"]}
    gaps = sorted({r["gap_ms"] for r in sub["p1_fast_state_carry"]})
    for g in gaps:
        a = by.get(("sugar", g)); b = by.get(("bitter", g))
        if a and b:
            print(f"  {g:6d}  {a['residual_sugar']:6d}/{a['residual_bitter']:6d}"
                  f"                         {b['residual_sugar']:6d}/{b['residual_bitter']:6d}")

    print("\n=== P1b: does the carry encode WHAT happened? ===")
    for r in sub["p1b_carry_encodes_history"]:
        parts = "  ".join(f"{x['history']}: s={x['sugar']} b={x['bitter']}"
                          for x in r["rows"])
        print(f"  gap {r['gap_ms']:5d} ms   {parts}")

    print("\n=== P1c: does the residual encode the drive RATE? ===")
    for r in sub.get("p1c_residual_encodes_rate", []):
        print(f"  drive {r['drive_hz']:6.0f} Hz  gap {r['gap_ms']:4d} ms -> "
              f"residual sugar {r['residual_sugar']:5d}  bitter {r['residual_bitter']:5d}")

    print("\n=== P2: the PLASTIC carry (the unbounded horizon) ===")
    for r in sub.get("p2_plastic_carry", []):
        if "error" in r:
            print(f"  ERROR: {r['error']}")
        else:
            print(f"  history={r['history']:7s} weights_changed={r['weight_changed']}"
                  f"  probe spikes: sugar {r['probe_sugar_spikes']:5d}"
                  f"  bitter {r['probe_bitter_spikes']:5d}"
                  f"  total {r['probe_total_spikes']:6d}")

    print("\n=== P3: the REAL ALS's own memory horizon ===")
    horizons = [0, 1, 2, 4, 8, 16, 32]
    als = als_memory_horizon(horizons)
    for r in als["als_memory_horizon"]:
        print(f"  {r['blank_steps']:3d} blank steps -> "
              f"logit dependence on the first value: "
              f"{r['max_abs_logit_dependence_on_v1']:.6f}  "
              f"{'REMEMBERS' if r['remembers'] else 'forgotten'}")

    out = {"probe": "e2_memory_horizons",
           "substrate": {k: v for k, v in sub.items()
                         if k not in ("p1_fast_state_carry",)},
           "substrate_fast_state_carry": sub["p1_fast_state_carry"],
           **als}
    (RESULTS / "e2_memory_horizons.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    print(f"\nwritten: {RESULTS / 'e2_memory_horizons.json'}")


if __name__ == "__main__":
    main()
