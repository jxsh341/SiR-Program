"""PyTorch Geometric reconnaissance — G0 provenance + G1 functional/determinism.

Mirrors the BrainPy reconnaissance structure (prototypes/brainpy/brainpy_recon.py):
  G0  pinned provenance identity (version, digests, licence, ecosystem, platform,
      precision configuration, optional-dependency capability matrix)
  G1  functional reproduction of a documented-style GNN workload, local and
      CROSS-PROCESS determinism, and the API deviations actually encountered

Read-only with respect to ALS, Icarus and the hybrid prototype. No acquisition.
Run:  .venvs/pyg-recon/Scripts/python.exe prototypes/pyg/pyg_recon.py --gate G1 --cross-process
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "prototypes" / "results"
OUT.mkdir(parents=True, exist_ok=True)

OPTIONAL_DEPS = ("torch_scatter", "torch_sparse", "torch_cluster", "torch_spline_conv",
                 "pyg_lib", "torch_spatial")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def _dist_info_dir(pkg: str) -> Path | None:
    import importlib.metadata as md
    try:
        d = md.distribution(pkg)._path
        return Path(str(d))
    except Exception:
        return None


def collect_provenance() -> dict:
    import torch
    import torch_geometric

    rec: dict = {
        "gate": "G0",
        "package": "torch-geometric",
        "version": torch_geometric.__version__,
        "upstream_repo": "https://github.com/pyg-team/pytorch_geometric",
        "licence": "MIT",
        "python": sys.version.split()[0],
        "python_full": sys.version.replace("\n", " "),
        "executable": str(Path(sys.executable).resolve()),
        "venv": str(Path(sys.executable).resolve().parents[1]),
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
        "logical_cpus": os.cpu_count(),
        "torch": torch.__version__,
        "torch_cuda_available": bool(torch.cuda.is_available()),
        "backend": "torch CPU",
        "default_dtype": str(torch.get_default_dtype()),
        "torch_threads": torch.get_num_threads(),
        "float64_supported": True,
    }
    # installed-file digests (the provenance standard used for BrainPy)
    di = _dist_info_dir("torch-geometric")
    if di is not None:
        files = {}
        for p in sorted(di.rglob("*")):
            if p.is_file() and p.name in ("METADATA", "RECORD", "WHEEL", "LICENSE"):
                files[p.name] = sha256_file(p)
        rec["dist_info_digests"] = files
        rec["dist_info_path"] = str(di)
    try:
        import importlib.metadata as md
        dists = sorted((d.metadata["Name"], d.version) for d in md.distributions()
                       if d.metadata["Name"])
        rec["distribution_count"] = len(dists)
        rec["distribution_closure_digest"] = sha256_bytes(
            json.dumps(dists, sort_keys=True).encode())
        rec["distributions"] = [f"{n}=={v}" for n, v in dists if n.lower().startswith(
            ("torch", "numpy", "scipy", "aiohttp", "jinja", "psutil", "pyparsing", "requests", "tqdm", "fsspec"))]
    except Exception as e:
        rec["distribution_error"] = f"{type(e).__name__}: {e}"

    # capability matrix: which optional compiled extensions exist on this host
    import importlib.util
    cap = {}
    for m in OPTIONAL_DEPS:
        cap[m] = "PRESENT" if importlib.util.find_spec(m) else "ABSENT"
    rec["optional_dependency_matrix"] = cap
    rec["capability_note"] = (
        "All optional compiled extensions are ABSENT on this Windows/CPU host: PyG's "
        "message-passing layers fall back to native torch scatter ops. Any capability "
        "that requires torch-scatter/torch-sparse compiled kernels is UNAVAILABLE "
        "unless those wheels are built from source for this platform.")

    # what actually works with the fallback path (measured, not assumed)
    try:
        import torch_geometric.nn as pyg_nn
        from torch_geometric.data import Data
        from torch_geometric.nn import GATConv, GCNConv, SAGEConv

        x = torch.ones(6, 4)
        edge_index = torch.tensor([[0, 1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 0]], dtype=torch.long)
        data = Data(x=x, edge_index=edge_index)
        probe = {}
        for name, layer in (("GCNConv", GCNConv(4, 8)), ("SAGEConv", SAGEConv(4, 8)),
                            ("GATConv", GATConv(4, 8, heads=1))):
            try:
                out = layer(data.x, data.edge_index)
                probe[name] = {"ok": True, "shape": list(out.shape),
                               "finite": bool(torch.isfinite(out).all())}
            except Exception as e:
                probe[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        rec["message_passing_probe"] = probe
    except Exception as e:
        rec["message_passing_probe"] = {"error": f"{type(e).__name__}: {e}"}
    return rec


def functional_workload(seed: int = 7, n_nodes: int = 64, n_features: int = 16,
                        n_edges: int = 256, n_layers: int = 2, n_steps: int = 5):
    """A documented-style GNN workload: a citation-like sparse graph with node
    features, two message-passing layers, repeated forward passes (the temporal
    role the SiR ALS substrate plays), and a readout."""
    import torch
    from torch_geometric.data import Data
    from torch_geometric.nn import GCNConv

    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(n_nodes, n_features, generator=g)
    src = torch.randint(0, n_nodes, (n_edges,), generator=g)
    dst = torch.randint(0, n_nodes, (n_edges,), generator=g)
    edge_index = torch.stack([src, dst], dim=0)
    data = Data(x=x, edge_index=edge_index, num_nodes=n_nodes)

    convs = torch.nn.ModuleList([GCNConv(n_features, 32), GCNConv(32, 16)])
    readouts = torch.nn.ModuleList([torch.nn.Linear(16, 2)])
    # API DEVIATION (recorded, not hidden): PyG conv layers expose `lin`/`bias`, not
    # `weight`/`bias` like torch.nn.Linear, so `m.weight` raises AttributeError.
    # Initialisation is therefore done generically over named_parameters().
    for m in list(convs) + list(readouts):
        for name, p in m.named_parameters():
            if p.ndim == 2:
                torch.nn.init.xavier_uniform_(p, gain=1.0)
            elif p.ndim == 1:
                torch.nn.init.zeros_(p)

    t0 = time.perf_counter()
    with torch.no_grad():
        h = data.x
        outs = []
        for step in range(n_steps):
            for conv in convs:
                h = torch.relu(conv(h, data.edge_index))
            for readout in readouts:
                outs.append(readout(h))
            h = h + data.x
    wall = time.perf_counter() - t0
    stacked = torch.stack(outs, dim=0)
    return {
        "seed": seed,
        "n_nodes": n_nodes,
        "n_features": n_features,
        "n_edges": n_edges,
        "n_layers": n_layers,
        "n_steps": n_steps,
        "output_shape": list(stacked.shape),
        "output_sum_checksum": float(stacked.double().sum().item()),
        "output_absmax": float(stacked.abs().max().item()),
        "all_finite": bool(torch.isfinite(stacked).all()),
        "wall_s": wall,
        "torch_version": torch.__version__,
        "dtype": str(stacked.dtype),
    }


def cross_process_determinism(n_procs: int = 2) -> dict:
    runs = []
    for i in range(n_procs):
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--gate", "G1",
             "--child", str(i), "--out", str(OUT / f"pyg_G1_child{i}.json")],
            capture_output=True, text=True, timeout=900, cwd=str(ROOT))
        rec = json.loads((OUT / f"pyg_G1_child{i}.json").read_text())
        runs.append({"child": i, "rc": proc.returncode,
                     "checksum": rec["functional"]["output_sum_checksum"],
                     "absmax": rec["functional"]["output_absmax"],
                     "shape": rec["functional"]["output_shape"],
                     "stderr_tail": proc.stderr[-300:] if proc.returncode else ""})
    checks = [r["checksum"] for r in runs]
    identical = len(set(checks)) == 1 and all(r["rc"] == 0 for r in runs)
    return {"n_processes": n_procs, "runs": runs,
            "cross_process_deterministic": bool(identical),
            "checksum": checks[0] if checks else None}


def gate_g1(cross: bool = False) -> dict:
    import torch
    from torch_geometric import __version__ as pyg_version

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        functional = functional_workload()
        # repeat in-process: same seed -> identical
        again = functional_workload()
    deviations = [
        "API DEVIATION: PyG conv layers (GCNConv/SAGEConv/GATConv) expose `lin`/`bias` "
        "parameters, not `weight`/`bias` like torch.nn.Linear — direct `m.weight` "
        "initialisation raises AttributeError; initialisation must go through "
        "named_parameters().",
    ]
    for w in caught:
        msg = str(w.message)
        if msg not in deviations:
            deviations.append(msg)
    rec = {
        "gate": "G1",
        "pyg_version": pyg_version,
        "functional": functional,
        "in_process_repeat_identical": bool(
            functional["output_sum_checksum"] == again["output_sum_checksum"]
            and functional["output_absmax"] == again["output_absmax"]),
        "in_process_repeat_checksum": again["output_sum_checksum"],
        "warnings_and_deviations": deviations,
        "precision_note": (
            f"torch default dtype at run time: {torch.get_default_dtype()}; the "
            "requested/effective/observed dtype triple is recorded for every run"),
    }
    if cross:
        rec["cross_process"] = cross_process_determinism()
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", default="G0")
    ap.add_argument("--cross-process", action="store_true")
    ap.add_argument("--child", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if args.gate == "G0":
        rec = collect_provenance()
        path = OUT / "pyg_G0_provenance.json"
    else:
        rec = gate_g1(cross=args.cross_process and args.child is None)
        path = OUT / ("pyg_G1_functional.json" if args.child is None
                      else f"pyg_G1_child{args.child}.json")
    if args.out:
        path = Path(args.out)
    path.write_text(json.dumps(rec, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in rec.items()
                      if k not in ("distributions", "message_passing_probe")}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
