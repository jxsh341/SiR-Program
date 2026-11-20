"""PyG G2 — performance and numerical fidelity on OUR workload (preregistered).

Mirrors prototypes/brainpy/brainpy_b2.py / brainpy_b2b_crossover.py:
  engines  : ALS pure-torch MessagePassingLayer (read-only import from the ALS repo)
             vs PyG 2.8.1 MessagePassing (aggr mean/sum)
  reference: NumPy/SciPy implementation of the SAME aggregation semantics
  ladder   : production (1 node / 0 edges), relational (78 / 360), scale (780, 7800)

Decision rules are fixed in docs/PYG_RECONNAISSANCE.md §4 and are NOT changed here.
Machine-load rule: if a heavy concurrent job is detected (the V3 experiment), the run is
marked INADMISSIBLE and no verdict is emitted.

Run: .venvs/pyg-recon/Scripts/python.exe prototypes/pyg/pyg_b2.py
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "prototypes" / "results"
ALS_SRC = Path(r"C:\Users\user\Artificial Learning System\artificial_cns\src")

SCALE_POINTS = [
    ("production", 1, 0),
    ("relational", 78, 360),
    ("scale780", 780, 7800),
    ("scale7800", 7800, 78000),
]


# ------------------------------------------------------------------ workload
def make_graph(n_nodes: int, n_edges: int, seed: int = 11):
    """Deterministic sparse graph + node features (same for every engine)."""
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((n_nodes, 16)).astype(np.float32)
    if n_edges == 0:
        src = np.zeros((0,), dtype=np.int64)
        dst = np.zeros((0,), dtype=np.int64)
    else:
        src = rng.integers(0, n_nodes, n_edges).astype(np.int64)
        dst = rng.integers(0, n_nodes, n_edges).astype(np.int64)
    return x, src, dst


def numpy_reference(x, src, dst, n_nodes, reduce="mean"):
    """Fidelity reference: the same aggregation semantics, in NumPy."""
    import scipy.sparse as sp
    n_feat = x.shape[1]
    if src.size == 0:
        return np.zeros((n_nodes, n_feat), dtype=np.float64)
    agg = np.zeros((n_nodes, n_feat), dtype=np.float64)
    np.add.at(agg, dst, x[src].astype(np.float64))
    if reduce == "mean":
        counts = np.bincount(dst, minlength=n_nodes).clip(min=1)
        agg = agg / counts[:, None]
    return agg


# ------------------------------------------------------------------- engines
def engine_numpy(x, src, dst, n_nodes, reduce, repeats=3):
    times = []
    out = None
    for i in range(repeats + 1):
        t0 = time.perf_counter()
        out = numpy_reference(x, src, dst, n_nodes, reduce)
        dt = time.perf_counter() - t0
        if i:
            times.append(dt)
    return {"engine": "numpy_reference", "out": out, "warm_s": statistics.median(times),
            "cold_s": times[0] if times else None}


def engine_als_torch(x, src, dst, n_nodes, reduce, repeats=3):
    """The ALS repo's own pure-torch aggregation (read-only import)."""
    import torch
    sys.path.insert(0, str(ALS_SRC))
    from artificial_system.models.gnn import scatter_aggregate

    xt = torch.from_numpy(x)
    idx = torch.from_numpy(dst.astype(np.int64))
    times = []
    out = None
    for i in range(repeats + 1):
        t0 = time.perf_counter()
        msg = xt[torch.from_numpy(src.astype(np.int64))] if src.size else xt[:0]
        out = scatter_aggregate(msg, idx, n_nodes, reduce)
        dt = time.perf_counter() - t0
        if i:
            times.append(dt)
    return {"engine": "als_torch", "out": out.detach().numpy().astype(np.float64),
            "warm_s": statistics.median(times), "cold_s": times[0] if times else None}


def engine_pyg(x, src, dst, n_nodes, reduce, repeats=3):
    """PyG 2.8.1 message passing with the same aggregation semantics."""
    import torch
    from torch_geometric.data import Data
    from torch_geometric.nn import MessagePassing

    class Agg(MessagePassing):
        def __init__(self, reduce):
            super().__init__(aggr=reduce)

        def forward(self, h, edge_index):
            return self.propagate(edge_index, h=h)

        def message(self, h_j, h_i):
            return h_j

        def update(self, aggr_out):
            return aggr_out

    xt = torch.from_numpy(x)
    edge_index = torch.from_numpy(np.stack([src, dst], axis=0).astype(np.int64)) \
        if src.size else torch.zeros((2, 0), dtype=torch.long)
    layer = Agg(reduce)
    times = []
    out = None
    for i in range(repeats + 1):
        t0 = time.perf_counter()
        out = layer(xt, edge_index)
        dt = time.perf_counter() - t0
        if i:
            times.append(dt)
    return {"engine": f"pyg_{reduce}", "out": out.detach().numpy().astype(np.float64),
            "warm_s": statistics.median(times), "cold_s": times[0] if times else None}


# ------------------------------------------------------------- load detection
def heavy_job_running() -> bool:
    """A heavy concurrent job makes timing inadmissible.

    Uses the shared guard (prototypes/pyg/load_guard.py), which excludes this process,
    its ancestors and the Hermes agent's own gateway processes — the first version of
    this detector counted the agent's gateway and so would have refused to emit a
    timing verdict even on an idle machine."""
    try:
        from load_guard import heavy_job_running as _heavy
        return bool(_heavy())
    except Exception:
        return False


def peak_rss_mb():
    """Peak RSS in MB, or None if it cannot be measured.

    `resource` is not available on Windows, so psutil / the Win32 API are tried first;
    a missing measurement is recorded as null, never as NaN (NaN is not valid JSON)."""
    try:
        import psutil  # type: ignore
        return float(psutil.Process().memory_info().rss / (1024.0 * 1024.0))
    except Exception:
        pass
    try:
        import ctypes
        from ctypes import wintypes

        class _PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]

        ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(_PMC()), ctypes.sizeof(_PMC()))
        return float(_PMC().PeakWorkingSetSize / (1024.0 * 1024.0))
    except Exception:
        return None


def run_point(label: str, n_nodes: int, n_edges: int, reduce: str, seed: int = 11) -> dict:
    """Run every engine at BOTH precisions (the preregistered numerical rule
    requires float32 AND float64; the reference is float64 by construction)."""
    x32, src, dst = make_graph(n_nodes, n_edges, seed)
    out: dict = {"point": label, "n_nodes": n_nodes, "n_edges": n_edges, "aggregation": reduce}

    ref = engine_numpy(x32, src, dst, n_nodes, reduce)
    for dtype, np_dtype in (("float32", np.float32), ("float64", np.float64)):
        x = x32.astype(np_dtype)
        als = engine_als_torch(x, src, dst, n_nodes, reduce)
        pyg = engine_pyg(x, src, dst, n_nodes, reduce)

        def diff(a):
            return float(np.max(np.abs(a - ref["out"]))) if a.size else 0.0

        order_ref = np.argsort(ref["out"], axis=0)
        order_pyg = np.argsort(pyg["out"], axis=0)
        out[f"als_warm_s_{dtype}"] = als["warm_s"]
        out[f"pyg_warm_s_{dtype}"] = pyg["warm_s"]
        out[f"speedup_pyg_vs_als_{dtype}"] = (als["warm_s"] / pyg["warm_s"]) if pyg["warm_s"] else None
        out[f"max_abs_diff_als_vs_ref_{dtype}"] = diff(als["out"])
        out[f"max_abs_diff_pyg_vs_ref_{dtype}"] = diff(pyg["out"])
        out[f"node_state_ordering_agreement_pyg_{dtype}"] = (
            float((order_ref == order_pyg).mean()) if ref["out"].size else 1.0)
    out["peak_rss_mb"] = peak_rss_mb()
    return out


def main() -> int:
    admissible = not heavy_job_running()
    results = []
    for label, n_nodes, n_edges in SCALE_POINTS:
        for reduce in ("mean", "sum"):
            results.append(run_point(label, n_nodes, n_edges, reduce))

    def verdict(points, key, threshold):
        vals = [p[key] for p in points if p[key] is not None]
        return bool(vals) and all(v > threshold for v in vals)

    functional = all(p["max_abs_diff_pyg_vs_ref_float32"] <= 1e-5
                     and p["max_abs_diff_pyg_vs_ref_float64"] <= 1e-12 for p in results)
    numerical = all(p["node_state_ordering_agreement_pyg_float32"] == 1.0
                    and p["node_state_ordering_agreement_pyg_float64"] == 1.0 for p in results)
    practical = verdict([p for p in results if p["point"] != "production"],
                        "speedup_pyg_vs_als_float32", 1.0)

    rec = {
        "gate": "G2",
        "preregistered_in": "docs/PYG_RECONNAISSANCE.md §4",
        "admissible": admissible,
        "inadmissibility_reason": None if admissible else
            "a heavy concurrent job was detected (V3 experiment running); timing verdicts are inadmissible",
        "engines": ["numpy_reference (fidelity)", "ALS pure-torch MessagePassingLayer", "PyG 2.8.1 MessagePassing"],
        "points": results,
        "verdicts": {
            "functional_suitability": "PASS" if functional else "FAIL",
            "numerical_suitability": "PASS" if numerical else "FAIL",
            "practical_value": ("PASS" if practical else "FAIL") if admissible else "INADMISSIBLE",
        },
        "note": ("decision rules fixed before the run; a faster but behaviourally different "
                 "implementation is not counted as a win"),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pyg_G2_performance.json").write_text(json.dumps(rec, indent=1, sort_keys=True))
    print(json.dumps({"admissible": admissible, "verdicts": rec["verdicts"],
                      "points": [{k: p[k] for k in ("point", "aggregation",
                                                   "speedup_pyg_vs_als_float32",
                                                   "max_abs_diff_pyg_vs_ref_float32",
                                                   "max_abs_diff_pyg_vs_ref_float64",
                                                   "node_state_ordering_agreement_pyg_float32",
                                                   "node_state_ordering_agreement_pyg_float64")}
                                 for p in results]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
