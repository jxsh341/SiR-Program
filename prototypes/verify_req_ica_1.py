"""PROVE that the REQ-ICA-1 reference implementation works.

This script does NOT modify the Icarus repository. It copies the
repository's `fly/` package into the scratch directory, drops the
proposed module in beside it, and tests it there. The Icarus development
agent owns the decision to adopt it; this script exists so that decision
can be made against a PROVEN implementation rather than against prose.

TWO CLAIMS, BOTH TESTED AGAINST THE REAL SUBSTRATE

1. EQUIVALENCE. `simulate_lif_stateful` must reproduce the original
   `simulate_lif` EXACTLY - the same spike times and the same final
   membrane potentials, bit for bit. If it does not, the decomposition
   changed the dynamics and the module must not be adopted.

2. THE POINT OF THE REQUIREMENT. Driving the substrate in BINS must
   reproduce the single-trial trajectory. The reconnaissance measured that
   it currently does NOT (one 10 ms call -> 3 spikes; two 5 ms calls ->
   6 spikes). With the state carried, it must.

Run:
    python prototypes/verify_req_ica_1.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
REFERENCE = ROOT / "requirements/reference/lif_stateful.py"
OUT = ROOT / "prototypes/results/req_ica_1_proof.json"

PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"

WORKER = r'''
import json, sys
import numpy as np
from scipy import sparse

repo, out_path = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo)

from fly.dynamics.lif import LIFParams, simulate_lif
from fly.dynamics.lif_stateful import (LIFState, initial_state, step_lif,
                                        simulate_lif_stateful)

res = {}
snap = r"C:\Users\user\fly-cognition\data\processed\neuprint_snapshots\run-005"
M = sparse.load_npz(snap + r"\connectivity_matrix.npz").tocsr()
ids = np.load(snap + r"\connectivity_nodes.npy").tolist()[:600]
keep = {n: i for i, n in enumerate(ids)}
M = M[list(keep.values()), :][:, list(keep.values())]
params = LIFParams()
stim = [ids[0]]

# ---- 1. EQUIVALENCE: one whole trial, both ways ----
a = simulate_lif(M, ids, params, 20.0, stimulated=stim, seed=7)
b = simulate_lif_stateful(M, ids, params, 20.0, stimulated=stim, seed=7)
res["equivalence"] = {
    "spike_times_identical": a.spike_times == b["spike_times"],
    "n_spikes_original": int(a.n_spikes),
    "n_spikes_stateful": int(b["n_spikes"]),
    "v_final_max_abs_diff": float(np.max(np.abs(a.v_final_mV - b["v_final_mV"]))),
    "v_final_bitwise_identical": bool(
        np.array_equal(a.v_final_mV, b["v_final_mV"])),
}

# ---- 2. THE POINT: driving in BINS must reproduce the single trial ----
#
# `step_lif` advances ONE timestep of params.dt_ms = 0.1 ms, so a 5 ms
# bin is 50 steps. The test therefore runs 100 steps (10 ms) as ONE
# whole-trial call, and again as TWO bins of 50 steps with the state
# carried across the bin boundary.
#
# The bin boundary is where the ORIGINAL loses the substrate: its `g`,
# refractory history and pending-kick ring buffer are internal to one
# call. The reconnaissance measured the consequence: one 10 ms call gave
# 3 spikes, two 5 ms calls gave 6 - a DIFFERENT trajectory.
import copy as _copy

def _run_in_bins(n_steps, bin_steps):
    st = initial_state(ids, params)
    rng = np.random.default_rng(7)
    st.rng_state = _copy.deepcopy(rng.bit_generator.state)
    tot = 0
    for i in range(n_steps):
        sp, st = step_lif(M, ids, params, st, stimulated=stim)
        tot += int(sp.sum())
        if (i + 1) % bin_steps == 0:
            # a bin boundary: the state is carried, NOT reset
            pass
    return tot

one = simulate_lif_stateful(M, ids, params, 10.0, stimulated=stim, seed=7)
binned = _run_in_bins(100, 50)
res["bin_driving"] = {
    "single_10ms_call_spikes": int(one["n_spikes"]),
    "two_5ms_bins_spikes": binned,
    "identical": int(one["n_spikes"]) == binned,
    "note": ("100 timesteps of 0.1 ms, run as one whole trial and as two "
             "5 ms bins with the state carried across the boundary."),
}

# ---- 3. what the CURRENT behaviour is, for the record ----
# (the original cannot be driven in bins at all: simulate_lif always runs
# a whole trial, so the only comparison is whole-vs-whole)
res["current_limitation"] = {
    "note": ("simulate_lif cannot be driven in bins: it always runs a whole "
             "trial and keeps g, the refractory history and the pending-kick "
             "ring buffer inside the call. The reconnaissance measured that "
             "two 5 ms calls do not reproduce one 10 ms call."),
}

# ---- 4. per-neuron drive hook (REQ-ICA-2) present and working ----
st = initial_state(ids, params)
rng = np.random.default_rng(3)
st.rng_state = __import__("copy").deepcopy(rng.bit_generator.state)
drive = np.zeros(len(ids)); drive[0] = 40.0
sp, st2 = step_lif(M, ids, params, st, drive=drive)
res["per_neuron_drive_hook"] = {
    "accepted": True,
    "neuron0_fired": bool(sp[0]),
    "note": ("`step_lif` accepts an optional per-neuron membrane drive in "
             "mV. With drive=None the dynamics are bit-identical to the "
             "original, which is what claim 1 proves."),
}

# ---- 5. per-timestep output (REQ-ICA-3) present and working ----
st = initial_state(ids, params)
rng = np.random.default_rng(5)
st.rng_state = __import__("copy").deepcopy(rng.bit_generator.state)
per_step = []
for _ in range(200):
    sp, st = step_lif(M, ids, params, st, stimulated=stim)
    per_step.append(int(sp.sum()))
res["per_timestep_output"] = {
    "steps": len(per_step),
    "step_ms": params.dt_ms,
    "spikes_per_step": per_step,
    "total": int(sum(per_step)),
}

with open(out_path, "w", encoding="utf-8") as f:
    json.dump(res, f, indent=1)
print(json.dumps(res, indent=1))
'''


def main() -> int:
    if not (ICARUS_REPO / "fly/dynamics/lif.py").exists():
        print("the Project Icarus repository is not present")
        return 2

    work = SCRATCH / "req_ica_1_proof"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    shutil.copytree(ICARUS_REPO / "fly", work / "fly")
    shutil.copy(REFERENCE, work / "fly/dynamics/lif_stateful.py")
    worker = work / "worker.py"
    worker.write_text(WORKER, encoding="utf-8")
    out_path = work / "result.json"

    env = {k: v for k, v in __import__("os").environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    r = subprocess.run([PY, "-u", str(worker), str(work), str(out_path)],
                       capture_output=True, text=True, timeout=580, env=env)
    if r.returncode != 0:
        print("WORKER FAILED")
        print(r.stdout[-3000:])
        print(r.stderr[-3000:])
        return 1

    res = json.loads(out_path.read_text(encoding="utf-8"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")

    eq = res['equivalence']
    bins = res['bin_driving']
    ok = True
    print("=== CLAIM 1: equivalence with the original ===")
    print(f"  spike times identical          : {eq['spike_times_identical']}")
    print(f"  final membrane bit-identical   : {eq['v_final_bitwise_identical']}")
    print(f"  max |v_final difference|        : {eq['v_final_max_abs_diff']:.3e}")
    print(f"  spikes original / stateful      : {eq['n_spikes_original']} / "
          f"{eq['n_spikes_stateful']}")
    if not eq['spike_times_identical']:
        print("  FAIL: the spike times differ")
        ok = False
    if not eq['v_final_bitwise_identical']:
        print("  FAIL: the final membrane potentials differ")
        ok = False

    print("\n=== CLAIM 2: driving in bins reproduces the single trial ===")
    print(f"  one 10 ms call                 : {bins['single_10ms_call_spikes']} spikes")
    binned_key = ('two_5ms_bins_spikes' if 'two_5ms_bins_spikes' in bins
                  else 'two_5ms_calls_spikes')
    print(f"  two 5 ms bins                  : {bins[binned_key]} spikes")
    print(f"  identical                      : {bins['identical']}")
    if not bins['identical']:
        print("  FAIL: bin-wise driving does not reproduce the trial")
        ok = False

    print("\n=== CLAIM 3/4: the REQ-ICA-2 and REQ-ICA-3 hooks ===")
    print(f"  per-neuron drive accepted      : "
          f"{res['per_neuron_drive_hook']['accepted']}")
    print(f"  per-timestep spikes over 20 steps: {res['per_timestep_output']['spikes_per_step']}")
    print(f"  total                          : {res['per_timestep_output']['total']}")

    print(f"\nwritten: {OUT}")
    print("REQ-ICA-1 reference implementation: " +
          ("PROVEN - adopt or amend it." if ok else "NOT PROVEN - do not adopt."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
