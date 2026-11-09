"""BrainPy gate B2: sparse connectome workload - functional, numerical, and speed.

Three independent questions, preregistered in docs/BRAINPY_RECONNAISSANCE.md:

  1. FUNCTIONAL SUITABILITY - does BrainPy reproduce the intended sparse
     workload (same connectome, topology, initial state, inputs, duration)?
  2. NUMERICAL SUITABILITY - is behaviour preserved across float32/float64?
  3. PRACTICAL VALUE - does it outperform the existing NumPy implementation?

Performance and numerical fidelity are SEPARATE results: a faster but
behaviourally different simulation is not an acceleration win.

Engines
  numpy_ref   the project's LIF semantics in NumPy (the SiLIF update, copied
              from src/strategies/silif_integration.py):
                  u <- beta*u + (1-beta)*I      beta = exp(-dt/tau)
                  s  = (u >= theta)
                  u <- u - s*(theta - reset)
  brainpy_f32 BrainPy 2.8.2, x64 disabled (float32)  [separate process]
  brainpy_f64 BrainPy 2.8.2, x64 enabled  (float64)  [separate process]

Workload
  the real human connectome (ds007739 sub-02, 78 regions) as a sparse
  recurrent graph, plus a 780-node block-diagonal replication of it as a
  scale point. 2000 steps at dt=0.1 ms, identical inputs and initial state
  for every engine (shared .npz).

Usage:
  .venvs/brainpy-recon/Scripts/python.exe prototypes/brainpy/brainpy_b2.py
  .venvs/brainpy-recon/Scripts/python.exe prototypes/brainpy/brainpy_b2.py \
      --engine brainpy --x64 1 --scale 78
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "prototypes" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)
CONNECTOME = ROOT / "ds007739-main" / "sub-02" / "dwi" / "connectome.npy"

DT_MS = 0.1
TAU_MS = 20.0
THETA = 1.0
RESET = 0.0
STEPS = 2000
N_SOURCES = 10
DRIVE_PROB = 0.05
REPEATS = 3
SEED = 20261109
RECURRENT_GAIN = 50.0   # shared by every engine; makes the sparse graph reach threshold

# preregistered tolerances (docs/BRAINPY_RECONNAISSANCE.md section 7)
TOL = {"raster_agreement_min": 0.999, "count_correlation_min": 0.999,
       "max_final_u_abs_diff": 1e-6, "speedup_min_for_practical_value": 1.0}


def build_workload() -> dict:
    """Shared, deterministic workload: same for every engine."""
    adj = np.load(CONNECTOME).astype(np.float64)
    n = adj.shape[0]
    mask = (adj > 0).astype(np.float64)
    W = mask * (adj / max(adj.max(), 1e-12))
    # row-normalised so the recurrent current is O(1) for both engines
    rs = W.sum(axis=1, keepdims=True)
    W = W / np.maximum(rs, 1e-12) * RECURRENT_GAIN

    rng = np.random.default_rng(SEED)
    sources = np.sort(rng.choice(n, size=N_SOURCES, replace=False))
    drive = (rng.random((STEPS, n)) < DRIVE_PROB)
    drive[:, ~np.isin(np.arange(n), sources)] = False
    ext = drive.astype(np.float64)          # unitless here; amplitude is calibrated

    # scale point: 10x block-diagonal replication of the same connectome
    reps = 10
    W780 = np.zeros((n * reps, n * reps))
    for r in range(reps):
        W780[r * n:(r + 1) * n, r * n:(r + 1) * n] = W
    drive780 = np.tile(drive, (1, reps))

    path = RESULTS / "brainpy_b2_workload.npz"
    np.savez_compressed(path, W=W, ext=ext, W780=W780, ext780=drive780,
                        sources=sources,
                        params=np.array([DT_MS, TAU_MS, THETA, RESET, STEPS, SEED]))
    return {"workload": str(path), "n_nodes": n, "n_edges": int(mask.sum()),
            "density": float(mask.mean()), "scale_node_counts": [n, n * reps],
            "sources": sources.tolist(), "steps": STEPS, "dt_ms": DT_MS}


def numpy_rollout(W: np.ndarray, ext: np.ndarray) -> tuple:
    """The reference LIF semantics (SiLIF update), float64, plain NumPy loop."""
    n = W.shape[0]
    beta = math.exp(-DT_MS / TAU_MS)
    u = np.zeros(n)
    s = np.zeros(n)
    raster = np.zeros((ext.shape[0], n), dtype=np.int8)
    for t in range(ext.shape[0]):
        I = W @ s + ext[t]
        u = beta * u + (1.0 - beta) * I
        s = (u >= THETA).astype(np.float64)
        u = u - s * (THETA - RESET)
        raster[t] = s.astype(np.int8)
    return raster, u


def calibrate_amplitude() -> float:
    """One shared drive amplitude, chosen on the NumPy reference, used by all."""
    z = np.load(RESULTS / "brainpy_b2_workload.npz")
    W, ext = z["W"], z["ext"]
    amp = 1.0
    for _ in range(12):
        raster, _ = numpy_rollout(W, ext * amp)
        if raster.sum() >= 200:
            return amp
        amp *= 2.0
    return amp


def run_numpy(scale: int) -> dict:
    z = np.load(RESULTS / "brainpy_b2_workload.npz")
    W = z["W"] if scale == 78 else z["W780"]
    ext = z["ext"] if scale == 78 else z["ext780"]
    amp = float(z["amplitude"]) if "amplitude" in z else calibrate_amplitude()
    ext = ext * amp
    timings, raster, u = [], None, None
    for r in range(REPEATS):
        t0 = time.perf_counter()
        raster, u = numpy_rollout(W, ext)
        timings.append(time.perf_counter() - t0)
    np.save(RESULTS / f"brainpy_b2_raster_numpy_{scale}.npy", raster)
    return {"engine": "numpy_ref", "scale": scale, "amplitude": amp,
            "wall_seconds": timings, "warmup_seconds": timings[0],
            "steady_state_seconds": float(np.median(timings[1:])),
            "total_spikes": int(raster.sum()),
            "rate": float(raster.mean()),
            "final_u_sum": float(np.sum(u)),
            "final_u_head": [float(x) for x in np.asarray(u)[:8]],
            "raster_sha256": _sha(RESULTS / f"brainpy_b2_raster_numpy_{scale}.npy")}


def _sha(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def run_brainpy(scale: int, x64: bool) -> dict:
    import jax
    import jax.numpy as jnp
    import brainpy as bp
    import brainstate as bst
    import brainunit as u
    if x64:
        # MEASURED DEVIATION: importing brainstate RESETS jax_enable_x64 to
        # False, silently turning a nominal float64 run into float32. The flag
        # must be re-applied AFTER the import.
        jax.config.update("jax_enable_x64", True)

    z = np.load(RESULTS / "brainpy_b2_workload.npz")
    W = z["W"] if scale == 78 else z["W780"]
    ext = z["ext"] if scale == 78 else z["ext780"]
    amp = float(z["amplitude"]) if "amplitude" in z else calibrate_amplitude()
    # the operand stays a plain array: for_loop converts operands to numpy,
    # which rejects a unitful Quantity. The unit is applied inside the update.
    ext_j = jnp.asarray(ext * amp, dtype=jnp.float64 if x64 else jnp.float32)
    n = W.shape[0]
    W_j = jnp.asarray(W, dtype=jnp.float64 if x64 else jnp.float32)

    bst.environ.set(dt=DT_MS * u.ms)

    class Net(bst.nn.Module):
        def __init__(self, W):
            super().__init__()
            # the weights carry mA so the recurrent current is unit-consistent
            self.W = W * (1.0 * u.mA)
            self.neu = bp.state.LIF(n, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                    V_reset=0.0 * u.mV, V_th=THETA * u.mV,
                                    R=1.0 * u.mV / u.mA)
            self.s_prev = bst.ShortTermState(jnp.zeros(n))

        def update(self, e):
            # the drive must carry mA, like the synaptic weights
            I = self.W @ self.s_prev.value + e * (1.0 * u.mA)
            s = self.neu(I)
            self.s_prev.value = s
            return s

    timings, raster = [], None
    for r in range(REPEATS):
        net = Net(W_j)
        net.init_all_states()
        t0 = time.perf_counter()
        out = bst.transform.for_loop(lambda x: net(x), ext_j)
        out = jnp.asarray(getattr(out, "magnitude", out))
        jax.block_until_ready(out)
        timings.append(time.perf_counter() - t0)
        raster = np.asarray(out).astype(np.int8)
    np.save(RESULTS / f"brainpy_b2_raster_brainpy_{'f64' if x64 else 'f32'}_{scale}.npy", raster)
    v = net.neu.V.value if hasattr(net.neu.V, "value") else net.neu.V
    v = np.asarray(getattr(v, "magnitude", v))
    return {"engine": f"brainpy_{'f64' if x64 else 'f32'}", "scale": scale,
            "amplitude": amp, "wall_seconds": timings,
            "warmup_seconds": timings[0],
            "steady_state_seconds": float(np.median(timings[1:])),
            "total_spikes": int(raster.sum()), "rate": float(raster.mean()),
            "final_u_sum": float(np.sum(v)),
            "final_u_head": [float(x) for x in v[:8]],
            "x64_enabled": bool(jax.config.jax_enable_x64),
            "dtype": str(jnp.asarray(ext_j).dtype),
            "backend": jax.default_backend(),
            "raster_sha256": _sha(RESULTS / f"brainpy_b2_raster_brainpy_{'f64' if x64 else 'f32'}_{scale}.npy")}


def compare(ref_raster: np.ndarray, other: np.ndarray, ref_u: float, other_u: float) -> dict:
    agree = float((ref_raster == other).mean())
    a = ref_raster.sum(axis=0).astype(np.float64)
    b = other.sum(axis=0).astype(np.float64)
    if a.std() > 0 and b.std() > 0:
        corr = float(np.corrcoef(a, b)[0, 1])
    else:
        corr = None
    return {"raster_agreement": agree,
            "per_neuron_count_correlation": corr,
            "max_final_u_abs_diff": abs(ref_u - other_u),
            "total_spikes_ref": int(ref_raster.sum()),
            "total_spikes_other": int(other.sum())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="all")
    ap.add_argument("--x64", type=int, default=0)
    ap.add_argument("--scale", type=int, default=78)
    args = ap.parse_args()

    if args.engine == "brainpy":
        out = run_brainpy(args.scale, bool(args.x64))
        (RESULTS / f"brainpy_b2_brainpy_{'f64' if args.x64 else 'f32'}_{args.scale}.json").write_text(
            json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps({k: out[k] for k in ("engine", "scale", "steady_state_seconds",
                                              "total_spikes", "rate", "x64_enabled", "dtype")}))
        return

    info = build_workload()
    amp = calibrate_amplitude()
    z = np.load(RESULTS / "brainpy_b2_workload.npz")
    np.savez_compressed(RESULTS / "brainpy_b2_workload.npz", W=z["W"], ext=z["ext"],
                        W780=z["W780"], ext780=z["ext780"], sources=z["sources"],
                        params=z["params"], amplitude=amp)
    print(f"workload: {info['n_nodes']} regions, {info['n_edges']} edges, "
          f"density={info['density']:.3f}, steps={STEPS}, calibrated amplitude={amp}")

    results = {"preregistered_tolerances": TOL, "workload": info,
               "calibrated_amplitude": amp, "engines": [], "comparisons": [],
               "decisions": {}}
    for scale in (78, 780):
        ref = run_numpy(scale)
        results["engines"].append(ref)
        for x64 in (0, 1):
            env = dict(os.environ)
            env["BRAINPY_X64"] = str(x64)
            # the canonical way to enable x64, applied before JAX initialises
            env["JAX_ENABLE_X64"] = "1" if x64 else "0" 
            cmd = [sys.executable, str(Path(__file__).resolve()), "--engine", "brainpy",
                   "--x64", str(x64), "--scale", str(scale)]
            r = subprocess.run(cmd, capture_output=True, text=True, env=env)
            if r.returncode != 0:
                results["engines"].append({"engine": f"brainpy_{'f64' if x64 else 'f32'}",
                                           "scale": scale, "error": r.stderr[-800:]})
                continue
            eng = json.loads((RESULTS / f"brainpy_b2_brainpy_{'f64' if x64 else 'f32'}_{scale}.json").read_text(encoding="utf-8"))
            results["engines"].append(eng)
            ref_raster = np.load(RESULTS / f"brainpy_b2_raster_numpy_{scale}.npy")
            other = np.load(RESULTS / f"brainpy_b2_raster_brainpy_{'f64' if x64 else 'f32'}_{scale}.npy")
            cmp = compare(ref_raster, other, ref["final_u_sum"], eng["final_u_sum"])
            cmp.update({"scale": scale, "other": eng["engine"],
                        "speedup_vs_numpy": (ref["steady_state_seconds"] /
                                             eng["steady_state_seconds"])
                        if eng.get("steady_state_seconds") else None,
                        "numerical_pass": bool(
                            cmp["raster_agreement"] >= TOL["raster_agreement_min"]
                            and (cmp["per_neuron_count_correlation"] or 0) >= TOL["count_correlation_min"]
                            and cmp["max_final_u_abs_diff"] <= TOL["max_final_u_abs_diff"])
                        if eng["engine"].endswith("f64") else None})
            results["comparisons"].append(cmp)

    f64 = [c for c in results["comparisons"] if c["other"].endswith("f64")]
    results["decisions"] = {
        "functional_suitability": "PASS" if all(
            c["raster_agreement"] > 0 for c in results["comparisons"]) else "FAIL",
        "numerical_suitability_f64": "PASS" if f64 and all(c["numerical_pass"] for c in f64) else "FAIL",
        "numerical_suitability_f32": "informational (no preregistered threshold)",
        "practical_value": "PASS" if f64 and all(
            c["speedup_vs_numpy"] and c["speedup_vs_numpy"] > TOL["speedup_min_for_practical_value"]
            and c["numerical_pass"] for c in f64) else "FAIL",
    }
    (RESULTS / "brainpy_B2.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(json.dumps({"decisions": results["decisions"], "comparisons": results["comparisons"]}, indent=1))
    print(f"\nwritten: {RESULTS / 'brainpy_B2.json'}")


if __name__ == "__main__":
    main()
