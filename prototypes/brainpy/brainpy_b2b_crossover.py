"""B2b: measure the crossover, don't assume it.

78 -> 780 -> 7800 nodes, both engines using SPARSE matmuls at every scale (so
the comparison is like-for-like), with the timing decomposed into:

  cold_start_seconds      process start -> framework imported
  jit_compile_seconds     framework imported -> first rollout finished
  warm_steady_seconds     median of the rollouts after the first
  total_run_seconds       the whole process, i.e. what one experimental run costs

The last one is the number that matters for SiR: a simulator that is faster per
step but expensive to initialise still loses on short experiments.

Precision is asserted by precision_guard AFTER all imports and immediately
before execution.

Usage:
  .venvs/brainpy-recon/Scripts/python.exe prototypes/brainpy/brainpy_b2b_crossover.py
  .venvs/brainpy-recon/Scripts/python.exe prototypes/brainpy/brainpy_b2b_crossover.py \
      --engine brainpy --x64 1 --scale 7800
"""

from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

T_PROCESS_START = time.perf_counter()
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "prototypes" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from precision_guard import guard_precision  # noqa: E402

CONNECTOME = ROOT / "ds007739-main" / "sub-02" / "dwi" / "connectome.npy"
DT_MS, TAU_MS, THETA, RESET = 0.1, 20.0, 1.0, 0.0
STEPS, N_SOURCES, DRIVE_PROB, REPEATS, SEED = 2000, 10, 0.05, 3, 20261109
RECURRENT_GAIN = 50.0
SCALES = (78, 780, 7800)


def peak_rss_bytes() -> int:
    """Peak working set of this process, Windows-native (no new dependency)."""
    try:
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PROCESS_MEMORY_COUNTERS()
        c.cb = ctypes.sizeof(c)
        psapi = ctypes.windll.psapi
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p,
                                                ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                                                ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        handle = kernel32.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb):
            return int(c.PeakWorkingSetSize)
    except Exception:
        pass
    return -1


def build_sparse(scale: int):
    """Sparse recurrent graph: block-diagonal copies of the real connectome."""
    import scipy.sparse as sp
    adj = np.load(CONNECTOME).astype(np.float64)
    n = adj.shape[0]
    mask = (adj > 0).astype(np.float64)
    W = mask * (adj / max(adj.max(), 1e-12))
    W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12) * RECURRENT_GAIN
    blocks = scale // n
    # scipy's block_diag keeps explicit zeros for DENSE blocks; convert each
    # block to CSR first so the stored edge count is the real one
    big = sp.block_diag([sp.csr_matrix(W)] * blocks, format="csr")
    rng = np.random.default_rng(SEED)
    sources = np.sort(rng.choice(n, size=N_SOURCES, replace=False))
    drive = (rng.random((STEPS, n)) < DRIVE_PROB)
    drive[:, ~np.isin(np.arange(n), sources)] = False
    ext = np.tile(drive, (1, blocks))
    return big, ext


def numpy_sparse_rollout(W, ext):
    import scipy.sparse as sp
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


def run_numpy(scale: int) -> dict:
    t_start = time.perf_counter()
    W, ext = build_sparse(scale)
    amp = calibrate(W, ext)
    ext = ext * amp
    timings = []
    raster = u = None
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        raster, u = numpy_sparse_rollout(W, ext)
        timings.append(time.perf_counter() - t0)
    np.save(RESULTS / f"brainpy_b2b_raster_numpy_{scale}.npy", raster)
    return {"engine": "numpy_ref", "scale": scale, "n_edges": int(W.nnz),
            "amplitude": amp, "wall_seconds": timings,
            "cold_start_seconds": t_start - T_PROCESS_START,
            "jit_compile_seconds": 0.0,
            "warm_steady_seconds": float(np.median(timings[1:])),
            # the WHOLE process, including the shared calibration work: the
            # apples-to-apples cost of one complete experimental run
            "total_run_seconds": time.perf_counter() - T_PROCESS_START,
            "total_spikes": int(raster.sum()), "rate": float(raster.mean()),
            "final_u_sum": float(np.sum(u)),
            "peak_rss_bytes": peak_rss_bytes()}


def calibrate(W, ext) -> float:
    amp = 1.0
    for _ in range(12):
        raster, _ = numpy_sparse_rollout(W, ext * amp)
        if raster.sum() >= 200:
            return amp
        amp *= 2.0
    return amp


def run_brainpy(scale: int, x64: bool) -> dict:
    import jax
    import jax.numpy as jnp
    from jax.experimental import sparse
    import brainpy as bp
    import brainstate as bst
    import brainunit as u

    # ASSERT the effective precision after every framework import, before any work
    precision = guard_precision("float64" if x64 else "float32")

    W, ext = build_sparse(scale)
    amp = calibrate(W, ext)
    ext = ext * amp          # the shared, calibrated amplitude, applied ONCE
    n = W.shape[0]
    dt = jnp.float64 if x64 else jnp.float32
    W_sp = sparse.CSR((jnp.asarray(W.data, dtype=dt),
                       jnp.asarray(W.indices, dtype=jnp.int32),
                       jnp.asarray(W.indptr, dtype=jnp.int32)), shape=W.shape)
    ext_j = jnp.asarray(ext, dtype=dt)

    bst.environ.set(dt=DT_MS * u.ms)

    class Net(bst.nn.Module):
        def __init__(self, Wsp):
            super().__init__()
            # the sparse matrix stays dimensionless; the unit is applied to the
            # matmul RESULT (a CSR cannot be multiplied by a unitful Quantity)
            self.W = Wsp
            self.neu = bp.state.LIF(n, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                    V_reset=0.0 * u.mV, V_th=THETA * u.mV,
                                    R=1.0 * u.mV / u.mA)
            self.s_prev = bst.ShortTermState(jnp.zeros(n))

        def update(self, e):
            I = (self.W @ self.s_prev.value) * (1.0 * u.mA) + e * (1.0 * u.mA)
            s = self.neu(I)
            self.s_prev.value = s
            return s

    t_imports = time.perf_counter()
    timings, raster = [], None
    for _ in range(REPEATS):
        net = Net(W_sp)
        net.init_all_states()
        t0 = time.perf_counter()
        out = bst.transform.for_loop(lambda x: net(x), ext_j)
        out = jnp.asarray(getattr(out, "magnitude", out))
        jax.block_until_ready(out)
        timings.append(time.perf_counter() - t0)
        raster = np.asarray(out).astype(np.int8)
    np.save(RESULTS / f"brainpy_b2b_raster_brainpy_{'f64' if x64 else 'f32'}_{scale}.npy", raster)
    v = net.neu.V.value if hasattr(net.neu.V, "value") else net.neu.V
    v = np.asarray(getattr(v, "magnitude", v))
    return {"engine": f"brainpy_{'f64' if x64 else 'f32'}", "scale": scale,
            "n_edges": int(W.nnz), "amplitude": amp, "wall_seconds": timings,
            "cold_start_seconds": t_imports - T_PROCESS_START,
            "jit_compile_seconds": timings[0],
            "warm_steady_seconds": float(np.median(timings[1:])),
            "total_run_seconds": time.perf_counter() - T_PROCESS_START,
            "total_spikes": int(raster.sum()), "rate": float(raster.mean()),
            "final_u_sum": float(np.sum(v)),
            "peak_rss_bytes": peak_rss_bytes(),
            "precision": precision}


def compare(ref_raster, other, ref_u, other_u) -> dict:
    a = ref_raster.sum(axis=0).astype(np.float64)
    b = other.sum(axis=0).astype(np.float64)
    corr = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else None
    return {"raster_agreement": float((ref_raster == other).mean()),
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

    if args.engine == "numpy":
        out = run_numpy(args.scale)
        (RESULTS / f"brainpy_b2b_numpy_{args.scale}.json").write_text(
            json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps({k: out.get(k) for k in ("engine", "scale", "warm_steady_seconds",
                                                  "total_run_seconds", "total_spikes")}))
        return

    if args.engine == "brainpy":
        out = run_brainpy(args.scale, bool(args.x64))
        (RESULTS / f"brainpy_b2b_brainpy_{'f64' if args.x64 else 'f32'}_{args.scale}.json").write_text(
            json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps({k: out[k] for k in ("engine", "scale", "warm_steady_seconds",
                                              "total_run_seconds", "total_spikes",
                                              "peak_rss_bytes")}))
        return

    results = {"scales": list(SCALES), "engines": [], "comparisons": [],
               "notes": ["both engines use SPARSE matmuls at every scale",
                         "precision is asserted after all imports, before execution"]}
    for scale in SCALES:
        # the NumPy engine runs in its OWN process too, so its cold start and
        # total-run figures are process-local and comparable with BrainPy's
        cmd = [sys.executable, str(Path(__file__).resolve()), "--engine", "numpy",
               "--scale", str(scale)]
        rn = subprocess.run(cmd, capture_output=True, text=True)
        if rn.returncode != 0:
            results["engines"].append({"engine": "numpy_ref", "scale": scale,
                                       "error": rn.stderr[-600:]})
            continue
        ref = json.loads((RESULTS / f"brainpy_b2b_numpy_{scale}.json").read_text(encoding="utf-8"))
        results["engines"].append(ref)
        for x64 in (0, 1):
            env = dict(os.environ)
            env["JAX_ENABLE_X64"] = "1" if x64 else "0"
            cmd = [sys.executable, str(Path(__file__).resolve()), "--engine", "brainpy",
                   "--x64", str(x64), "--scale", str(scale)]
            r = subprocess.run(cmd, capture_output=True, text=True, env=env)
            if r.returncode != 0:
                results["engines"].append({"engine": f"brainpy_{'f64' if x64 else 'f32'}",
                                           "scale": scale, "error": r.stderr[-600:]})
                continue
            tag = "f64" if x64 else "f32"
            eng = json.loads((RESULTS / f"brainpy_b2b_brainpy_{tag}_{scale}.json").read_text(encoding="utf-8"))
            results["engines"].append(eng)
            ref_raster = np.load(RESULTS / f"brainpy_b2b_raster_numpy_{scale}.npy")
            other = np.load(RESULTS / f"brainpy_b2b_raster_brainpy_{tag}_{scale}.npy")
            cmp = compare(ref_raster, other, ref["final_u_sum"], eng["final_u_sum"])
            cmp.update({"scale": scale, "other": eng["engine"],
                        "warm_speedup": (ref["warm_steady_seconds"] / eng["warm_steady_seconds"]),
                        # whole-process against whole-process: cold start,
                        # compilation, calibration and the rollouts, for both
                        "total_run_speedup": (ref["total_run_seconds"] /
                                              eng["total_run_seconds"])
                        if eng.get("total_run_seconds") and ref.get("total_run_seconds") else None})
            results["comparisons"].append(cmp)
    (RESULTS / "brainpy_B2b_crossover.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    for c in results["comparisons"]:
        print(f"scale={c['scale']:5d} {c['other']:12s} agree={c['raster_agreement']:.6f} "
              f"warm_speedup={c['warm_speedup']:.3f} total_run_speedup={c['total_run_speedup']}")
    print(f"\nwritten: {RESULTS / 'brainpy_B2b_crossover.json'}")


if __name__ == "__main__":
    main()
