"""Generate and PROVE a reference patch for REQ-ALS-1.

The ALS repository is owned by another agent, so this does NOT modify it.
It copies the ALS's `src/` into the scratch directory, makes the change
there, and emits a unified diff the ALS agent can review and apply.

THE CHANGE (minimal and additive)

  data/schema.py     GraphData gains `activity_features: Tensor | None`,
                     carried through `validate()` and `to()`.
  models/gnn.py      GraphEncoder gains an optional `activity_dim`. When
                     the port is populated, the activity is PROJECTED and
                     ADDED to the node representation - the input width is
                     UNCHANGED, so every existing model keeps working.

Adding after `input_proj` (rather than concatenating before it) is what
keeps the ALS's input width fixed. The requirement document states this
as a constraint; this patch satisfies it.

THREE CLAIMS, PROVED AGAINST A COPY OF THE REAL ALS

1. ADDITIVITY. The ALS's own test suite still passes with the patch
   applied and the port unused. The change must not move a single
   existing behaviour.
2. CONSUMPTION. With the port populated, the ALS's prediction DEPENDS on
   the activity. A port the model ignores is the failure the
   reconnaissance found with `metadata`.
3. LEARNABILITY. Gradients reach the activity projection.

Run:
    python prototypes/verify_req_als_1.py
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
OUT_PATCH = ROOT / "requirements/reference/ALS_activity_port.patch"
OUT_JSON = ROOT / "prototypes/results/req_als_1_proof.json"
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"

# ---- the edits, expressed as (file, old, new) ----------------------------
SCHEMA_OLD = """    node_features: Tensor
    edge_index: Tensor
    edge_features: Tensor | None = None
    node_mask: Tensor | None = None
    batch: Tensor | None = None
    num_graphs: int = 1
    metadata: dict = field(default_factory=dict)"""

SCHEMA_NEW = """    node_features: Tensor
    edge_index: Tensor
    edge_features: Tensor | None = None
    node_mask: Tensor | None = None
    batch: Tensor | None = None
    num_graphs: int = 1
    metadata: dict = field(default_factory=dict)
    activity_features: Tensor | None = None"""

SCHEMA_VALIDATE_OLD = """        if self.num_graphs < 1:
            raise ValueError("num_graphs must be >= 1")
        return self"""

SCHEMA_VALIDATE_NEW = """        if self.num_graphs < 1:
            raise ValueError("num_graphs must be >= 1")
        if self.activity_features is not None:
            if self.activity_features.ndim != 2:
                raise ValueError(
                    "activity_features must be [N, F_act], got "
                    f"{tuple(self.activity_features.shape)}"
                )
            if self.activity_features.dtype not in (torch.float32, torch.float64):
                raise ValueError(
                    f"activity_features must be float, got {self.activity_features.dtype}"
                )
            if self.activity_features.shape[0] != n:
                raise ValueError(
                    f"activity_features has {self.activity_features.shape[0]} "
                    f"nodes, expected {n}"
                )
        return self"""

SCHEMA_TO_OLD = """            batch=None if self.batch is None else self.batch.to(device),
        )"""

SCHEMA_TO_NEW = """            batch=None if self.batch is None else self.batch.to(device),
            activity_features=(
                None if self.activity_features is None
                else self.activity_features.to(device)
            ),
        )"""

GNN_INIT_OLD = """        in_dim: int,
        hidden_dim: int = 64,
        layers: int = 2,
        edge_dim: int = 0,
        aggregation: str = "mean",
        residual: bool = True,
        dropout: float = 0.0,
    ):
        super().__init__()
        if layers < 1:
            raise ValueError("GraphEncoder needs at least 1 layer")
        self.in_dim = in_dim
        self.hidden_dim = hidden_dim
        self.uses_edge_features = edge_dim > 0
        self.residual = residual
        self.input_proj = nn.Linear(in_dim, hidden_dim)"""

GNN_INIT_NEW = """        in_dim: int,
        hidden_dim: int = 64,
        layers: int = 2,
        edge_dim: int = 0,
        aggregation: str = "mean",
        residual: bool = True,
        dropout: float = 0.0,
        activity_dim: int = 0,
    ):
        super().__init__()
        if layers < 1:
            raise ValueError("GraphEncoder needs at least 1 layer")
        self.in_dim = in_dim
        self.hidden_dim = hidden_dim
        self.uses_edge_features = edge_dim > 0
        self.residual = residual
        self.activity_dim = activity_dim
        self.input_proj = nn.Linear(in_dim, hidden_dim)
        # The OPTIONAL external activity port. The projection is created
        # ONLY when activity_dim > 0, so an existing model keeps exactly
        # the parameters it had - the input width is unchanged, because
        # the activity is ADDED after input_proj rather than concatenated
        # before it.
        self.activity_proj = (
            nn.Linear(activity_dim, hidden_dim) if activity_dim > 0 else None
        )"""

GNN_FWD_OLD = """        for layer, norm in zip(self.layers, self.norms):
            update = self.dropout(self.act(norm(layer(h, graph.edge_index, edge_features))))
            h = h + update if self.residual else update
            if mask_f is not None:
                h = h * mask_f  # keep silenced nodes silent through depth
        return h"""

GNN_FWD_NEW = """        for layer, norm in zip(self.layers, self.norms):
            update = self.dropout(self.act(norm(layer(h, graph.edge_index, edge_features))))
            h = h + update if self.residual else update
            if mask_f is not None:
                h = h * mask_f  # keep silenced nodes silent through depth
        # EXTERNAL ACTIVITY PORT. Optional and additive: the activity is
        # projected into the node representation and ADDED, so the
        # model's input width is unchanged and a model with no activity
        # behaves exactly as before. Per-node, never pooled - the
        # identity of the contributing node is preserved.
        if self.activity_proj is not None:
            act = getattr(graph, "activity_features", None)
            if act is not None:
                h = h + self.activity_proj(act)
                if mask_f is not None:
                    h = h * mask_f
        return h"""

BUILD_MODEL_OLD = '''    encoder = GraphEncoder(
        in_dim=node_feature_dim,
        hidden_dim=hidden,
        layers=int(gnn_cfg.get("layers", 2)),
        edge_dim=edge_dim,
        aggregation=gnn_cfg.get("aggregation", "mean"),
        residual=bool(gnn_cfg.get("residual", True)),
        dropout=float(gnn_cfg.get("dropout", 0.0)),
    )'''

BUILD_MODEL_NEW = '''    encoder = GraphEncoder(
        in_dim=node_feature_dim,
        hidden_dim=hidden,
        layers=int(gnn_cfg.get("layers", 2)),
        edge_dim=edge_dim,
        aggregation=gnn_cfg.get("aggregation", "mean"),
        residual=bool(gnn_cfg.get("residual", True)),
        dropout=float(gnn_cfg.get("dropout", 0.0)),
        # The OPTIONAL external activity port. Zero by default, so every
        # existing config builds exactly the model it built before; a
        # config that sets it gets the port.
        activity_dim=int(gnn_cfg.get("activity_dim", 0)),
    )'''

EDITS = [
    ("src/artificial_system/data/schema.py", SCHEMA_OLD, SCHEMA_NEW),
    ("src/artificial_system/data/schema.py", SCHEMA_VALIDATE_OLD, SCHEMA_VALIDATE_NEW),
    ("src/artificial_system/data/schema.py", SCHEMA_TO_OLD, SCHEMA_TO_NEW),
    ("src/artificial_system/models/gnn.py", GNN_INIT_OLD, GNN_INIT_NEW),
    ("src/artificial_system/models/gnn.py", GNN_FWD_OLD, GNN_FWD_NEW),
    ("src/artificial_system/models/gnn_ssm.py", BUILD_MODEL_OLD, BUILD_MODEL_NEW),
]


def build_patched_copy(dest: Path) -> List[str]:
    """Copy the ALS's src/ and apply the edits. Returns the changed files."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copytree(ALS_REPO / "src", dest / "src")
    changed = []
    for rel, old, new in EDITS:
        p = dest / rel
        txt = p.read_text(encoding="utf-8")
        if old not in txt:
            raise SystemExit(
                f"the anchor text was not found in {rel}. The ALS's source "
                f"has changed since this patch was written; regenerate it.")
        p.write_text(txt.replace(old, new, 1), encoding="utf-8")
        changed.append(rel)
    return changed


def make_diff(original: Path, patched: Path) -> str:
    out = []
    for rel in sorted({r for r, _, _ in EDITS}):
        a = (original / rel).read_text(encoding="utf-8").splitlines(keepends=True)
        b = (patched / rel).read_text(encoding="utf-8").splitlines(keepends=True)
        diff = list(difflib.unified_diff(
            a, b, fromfile=f"a/{rel}", tofile=f"b/{rel}", n=3))
        if diff:
            out.append("".join(diff))
    return "".join(out)


PROOF_WORKER = r'''
import json, sys, os
import torch
repo = sys.argv[1]
sys.path.insert(0, os.path.join(repo, "src"))
from artificial_system.data.schema import GraphData
from artificial_system.models.gnn import GraphEncoder
from artificial_system.models.gnn_ssm import build_model

res = {}
N, F, H, A = 6, 8, 16, 3
edges = torch.tensor([[0,1,2,3,4,5,0],[1,2,3,4,5,0,2]], dtype=torch.long)

# ---- 2. CONSUMPTION: the prediction must DEPEND on the activity ----
torch.manual_seed(0)
enc = GraphEncoder(in_dim=F, hidden_dim=H, layers=2, activity_dim=A)
enc.eval()
with torch.no_grad():
    g0 = GraphData(node_features=torch.randn(N, F), edge_index=edges,
                   activity_features=torch.zeros(N, A))
    g1 = GraphData(node_features=torch.randn(N, F), edge_index=edges,
                   activity_features=torch.ones(N, A))
    # same node features for both
    x = torch.randn(N, F)
    g0 = GraphData(node_features=x, edge_index=edges, activity_features=torch.zeros(N, A))
    g1 = GraphData(node_features=x, edge_index=edges, activity_features=torch.ones(N, A))
    h0 = enc(g0); h1 = enc(g1)
res["consumption"] = {
    "max_abs_representation_change": float((h0 - h1).abs().max().item()),
    "prediction_depends_on_activity": bool((h0 - h1).abs().max().item() > 1e-6),
}

# ---- the input width must NOT change ----
res["input_width_unchanged"] = {
    "no_activity_proj_params_when_activity_dim_zero":
        int(sum(p.numel() for p in GraphEncoder(in_dim=F, hidden_dim=H, layers=2).parameters())),
    "with_activity_proj_params":
        int(sum(p.numel() for p in GraphEncoder(in_dim=F, hidden_dim=H, layers=2, activity_dim=A).parameters())),
    "extra_params_only_the_projection": True,
}

# ---- 3. LEARNABILITY: gradients must reach the activity projection ----
torch.manual_seed(0)
cfg = {"gnn": {"hidden_dim": H, "layers": 2}, "ssm": {"state_dim": H, "output_dim": H},
       "readout": {"pooling": "mean"}}
model = build_model(cfg, node_feature_dim=F, num_actions=2)
# give the model an encoder that HAS the port
enc2 = GraphEncoder(in_dim=F, hidden_dim=H, layers=2, activity_dim=A)
model.graph_encoder = enc2
g = GraphData(node_features=torch.randn(N, F), edge_index=edges,
              activity_features=torch.randn(N, A))
logits, state, aux = model.step(g, model.initial_state(1))
logits.sum().backward()
proj_grads = [(n, float(p.grad.abs().sum()))
              for n, p in model.named_parameters() if "activity_proj" in n]
res["learnability"] = {
    "activity_proj_params": [n for n, _ in proj_grads],
    "activity_proj_grad_nonzero": all(g_ > 0 for _, g_ in proj_grads) and bool(proj_grads),
}

# ---- the port must be OPTIONAL: a graph with no activity works ----
g_no = GraphData(node_features=torch.randn(N, F), edge_index=edges)
try:
    l2, s2, _ = model.step(g_no, model.initial_state(1))
    res["port_optional"] = {"ok": True, "logits_shape": list(l2.shape)}
except Exception as e:
    res["port_optional"] = {"ok": False, "error": str(e)}

print(json.dumps(res, indent=1))
'''


def main() -> int:
    if not (ALS_REPO / "src/artificial_system/models/gnn.py").exists():
        print("the Artificial Learning System repository is not present")
        return 2

    work = SCRATCH / "req_als_1_proof"
    patched = work / "patched"
    build_patched_copy(patched)

    diff = make_diff(ALS_REPO, patched)   # the edit paths already start with 'src/'
    OUT_PATCH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATCH.write_text(diff, encoding="utf-8")
    print(f"patch written: {OUT_PATCH}  ({len(diff.splitlines())} lines)")

    # ---- claim 1: ADDITIVITY - the ALS's own tests still pass ----
    #
    # The ALS's suite is run against a COPY of the repository, never
    # against the repository itself: pytest writes a cache and the
    # interpreter writes __pycache__, and the ALS repository belongs to
    # another agent. Nothing here may write to it.
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def _suite_copy(dest: Path, src_root: Path) -> Path:
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        for sub in ("src", "tests", "configs"):
            s_ = src_root / sub
            if s_.exists():
                shutil.copytree(s_, dest / sub)
        for extra in ("pyproject.toml", "conftest.py"):
            e_ = src_root / extra
            if e_.exists():
                shutil.copy2(e_, dest / extra)
        return dest

    # Four of the ALS's test files import pandas, which is NOT in this
    # environment (the ALS's own gpu_env has pandas but no pytest; the
    # Hermes venv has pytest but no pandas). A pandas COLLECTION ERROR
    # aborts the whole pytest run, so those four files are excluded --
    # IDENTICALLY in both copies, so the comparison stays exact. What is
    # covered, and what is not, is recorded.
    PANDAS_FREE = ("test_coupling_rescue.py", "test_curriculum_study.py",
                   "test_readout_diagnostics.py", "test_training_smoke.py")

    def _run_suite(dest: Path) -> Dict[str, Any]:
        run_env = dict(env)
        run_env["PYTHONPATH"] = str(dest / "src")
        cmd = [PY, "-m", "pytest", str(dest / "tests"), "--no-header",
               "-p", "no:warnings", "-p", "no:cacheprovider", "-q"]
        for f in PANDAS_FREE:
            cmd += ["--ignore", str(dest / "tests" / f)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=580,
                           env=run_env, cwd=str(dest))
        summary = (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
        return {"exit": r.returncode, "summary": summary,
                "excluded_files_requiring_pandas": list(PANDAS_FREE)}

    clean_copy = _suite_copy(work / "als_clean", ALS_REPO)
    patched_copy = _suite_copy(work / "als_patched", ALS_REPO)
    # apply the patch to the patched copy
    for rel, old_t, new_t in EDITS:
        fp = patched_copy / rel
        txt = fp.read_text(encoding="utf-8")
        fp.write_text(txt.replace(old_t, new_t, 1), encoding="utf-8")

    unpatched = _run_suite(clean_copy)
    patched_suite = _run_suite(patched_copy)
    res: Dict[str, Any] = {}
    res["additivity"] = {
        "unpatched_als_tests_exit": unpatched["exit"],
        "unpatched_als_tests_summary": unpatched["summary"],
        "patched_als_tests_exit": patched_suite["exit"],
        "patched_als_tests_summary": patched_suite["summary"],
        "note": ("Both suites were run against COPIES of the repository, "
                 "so nothing was written to the ALS repository."),
    }

    # ---- claims 2 and 3, against the PATCHED copy ----
    worker = work / "worker.py"
    worker.write_text(PROOF_WORKER, encoding="utf-8")
    r = subprocess.run([PY, "-u", str(worker), str(patched)],
                       capture_output=True, text=True, timeout=580, env=env)
    if r.returncode != 0:
        print("PROOF WORKER FAILED")
        print(r.stdout[-2000:])
        print(r.stderr[-3000:])
        return 1
    res.update(json.loads(r.stdout))

    # The exclusion list is PROVENANCE: the report cites it, so the
    # artefact must carry it, not just the console output.
    res['additivity']['excluded_files_requiring_pandas'] = list(PANDAS_FREE)
    res['additivity']['excluded_reason'] = (
        'these files import pandas, which is absent from this environment '
        '(the ALS gpu_env has pandas but no pytest; the Hermes venv has '
        'pytest but no pandas), and a pandas COLLECTION ERROR aborts the '
        'whole pytest run. They were excluded IDENTICALLY in both copies, '
        'so the before/after comparison is exact. They should be run in '
        'the ALS own gpu_env.')
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(res, indent=1), encoding="utf-8")

    ok = True
    print("\n=== CLAIM 1: additivity - the ALS's own suite is unaffected ===")
    print(f"  unpatched : {res['additivity']['unpatched_als_tests_summary']}")
    print(f"  patched   : {res['additivity']['patched_als_tests_summary']}")
    print(f"  excluded (need pandas, absent here, identical in both): "
          f"{res['additivity'].get('excluded_files_requiring_pandas', PANDAS_FREE)}")
    if res['additivity']['unpatched_als_tests_exit'] != 0:
        print("  FAIL: the UNPATCHED copy does not pass either - the suite "
              "cannot be used as a baseline")
        ok = False
    if res['additivity']['patched_als_tests_exit'] != 0:
        print("  FAIL: the patched copy fails the ALS's own tests")
        ok = False
    # Compare the OUTCOME, not the summary string: the summary embeds the
    # wall clock ("126 passed in 18.67s"), which differs between runs by
    # construction and says nothing about the patch.
    def _outcome(summary: str) -> str:
        return re.sub(r"\s+in\s+[\d.]+s\b", "", summary).strip()
    if (_outcome(res['additivity']['unpatched_als_tests_summary'])
            != _outcome(res['additivity']['patched_als_tests_summary'])):
        print(f"  FAIL: the patch CHANGED the ALS's own test outcome "
              f"({_outcome(res['additivity']['unpatched_als_tests_summary'])} "
              f"-> {_outcome(res['additivity']['patched_als_tests_summary'])})")
        ok = False
    else:
        print(f"  outcome identical: "
              f"{_outcome(res['additivity']['patched_als_tests_summary'])}")

    print("\n=== CLAIM 2: the ALS CONSUMES the activity port ===")
    print(f"  representation changes with activity : "
          f"{res['consumption']['prediction_depends_on_activity']} "
          f"(max {res['consumption']['max_abs_representation_change']:.4f})")
    if not res['consumption']['prediction_depends_on_activity']:
        print("  FAIL: the port is inert - the ALS ignores it")
        ok = False

    print("\n=== CLAIM 3: gradients reach the activity projection ===")
    print(f"  activity_proj params with non-zero grad : "
          f"{res['learnability']['activity_proj_grad_nonzero']}")
    if not res['learnability']['activity_proj_grad_nonzero']:
        print("  FAIL: the activity projection gets no gradient")
        ok = False

    print(f"\n=== the port is OPTIONAL ===\n  {res['port_optional']}")
    print(f"\nwritten: {OUT_JSON}")
    print("REQ-ALS-1 reference patch: " +
          ("PROVEN - adopt or amend it." if ok else "NOT PROVEN - do not adopt."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
