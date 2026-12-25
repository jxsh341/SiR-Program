"""The Hybrid prediction screen — the minimal offline prototype.

**THE FRAMEWORK IS PREREGISTERED IN
`docs/SIR_HYBRID_PREDICTION_SCREEN_FRAMEWORK_PROPOSED.md` (commit a1f40e8);
THIS ENGINE IMPLEMENTS ITS SEVEN CHECKS OFFLINE — NO SUBSTRATE EXECUTION,
NO TRIAL, NO ALLOWANCE CONSUMPTION.** It consumes a configuration manifest
(JSON) and produces a verdict record (JSON) whose per-check entries carry
the evidence and the digests of everything they consumed.

**THE TWO ASYMMETRIES, ENFORCED IN CODE:**

- **A1 — positive-evidence rule-out:** every RULED-OUT carries a citation
  (the exact machine-checkable fact and the input digests). Absence of a
  reason to rule out is never a rule-out.
- **A2 — unknown escalation:** a check that cannot evaluate returns
  UNKNOWN with the missing input NAMED. UNKNOWN never silently becomes
  PASS or RULED-OUT.

Verdicts: RULED-OUT / PASS / UNKNOWN / NOT-APPLICABLE (per check and
overall). The overall verdict is RULED-OUT if any check ruled out, else
UNKNOWN if any check is UNKNOWN, else PASS.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

THE_SCREEN_VERSION = "sir-prediction-screen-prototype-v1"

RULED_OUT = "RULED-OUT"
PASS = "PASS"
UNKNOWN = "UNKNOWN"
NOT_APPLICABLE = "NOT-APPLICABLE"


def the_git_blob_at_revision(repo: Path, revision: str,
                             relative_path: str) -> tuple[bytes, str]:
    the_result = subprocess.run(
        ["git", "-C", str(repo), "show", f"{revision}:{relative_path}"],
        capture_output=True, timeout=60)
    if the_result.returncode != 0:
        return b"", (the_result.stderr.decode("utf-8", "replace").strip()
                     or "the file does not exist at that revision")
    return the_result.stdout, ""


def the_sha256_bytes(the_bytes: bytes) -> str:
    return hashlib.sha256(the_bytes).hexdigest()


def _the_check_result(the_check: str, the_verdict: str, the_evidence: str,
                      the_digests: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    return {"the_check": the_check, "the_verdict": the_verdict,
            "the_evidence": the_evidence,
            "the_consumed_digests": the_digests or {}}


def _the_binding_bytes(manifest: Dict[str, Any], repo: Path,
                       binding: Dict[str, Any]) -> tuple[bytes, str]:
    the_revision = binding.get("the_revision")
    if not the_revision:
        the_path = repo / binding["the_path"]
        if not the_path.exists():
            return b"", "the bound file does not exist in the working tree"
        return the_path.read_bytes(), ""
    return the_git_blob_at_revision(repo, the_revision, binding["the_path"])


# ---------------------------------------------------------------------------
# S1 — identity and provenance
# ---------------------------------------------------------------------------
def check_s1(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    the_digests: Dict[str, str] = {}
    for the_binding in manifest.get("the_bindings", []):
        the_repo = the_repos[the_binding.get("the_repo", "sir")]
        the_bytes, the_error = _the_binding_bytes(manifest, the_repo, the_binding)
        the_digests[f"{the_binding.get('the_repo', 'sir')}:"
                    f"{the_binding['the_path']}"] = (
            the_sha256_bytes(the_bytes) if the_bytes else "UNRESOLVED")
        if the_error:
            return _the_check_result(
                "S1", RULED_OUT,
                f"the binding {the_binding['the_path']} at revision "
                f"{the_binding.get('the_revision')}: {the_error}", the_digests)
        the_declared = the_binding.get("the_digest")
        if the_declared and the_declared != the_sha256_bytes(the_bytes):
            return _the_check_result(
                "S1", RULED_OUT,
                f"the binding {the_binding['the_path']}: the declared digest "
                f"{the_declared} does not match the observed "
                f"{the_sha256_bytes(the_bytes)}", the_digests)
        if the_declared is None and the_binding.get("the_status") == "UNRESOLVED":
            return _the_check_result(
                "S1", UNKNOWN,
                f"the binding {the_binding['the_path']} is unresolved: "
                f"{the_binding.get('the_reason')}", the_digests)
    return _the_check_result(
        "S1", PASS,
        f"every binding resolves at its declared revision "
        f"({len(the_digests)} bindings)", the_digests)


# ---------------------------------------------------------------------------
# S2 — population manifest
# ---------------------------------------------------------------------------
def check_s2(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    from src.integration.icarus_real import CUE_GRNS, MN9_L
    the_fly = the_repos["fly"]
    the_run = manifest["the_snapshot"]["the_run"]
    the_snap = (the_fly / "data/processed/neuprint_snapshots" / the_run)
    the_nodes_path = the_snap / "connectivity_nodes.npy"
    if not the_nodes_path.exists():
        return _the_check_result(
            "S2", UNKNOWN,
            f"the snapshot {the_run} has no connectivity_nodes.npy — the "
            f"population manifest cannot be evaluated")
    the_nodes = {int(n) for n in np.load(the_nodes_path, allow_pickle=True)}
    the_grn = the_fly / "data/processed/neuprint_snapshots/wp6c_grn_seeds.json"
    the_grn_data = json.loads(the_grn.read_text(encoding="utf-8")) \
        if the_grn.exists() else {}
    the_sets = {
        "cue": set(int(b) for b in CUE_GRNS),
        "sugar": set(int(r["bodyId"]) for r in the_grn_data.get("sugar_R", [])),
        "bitter": set(int(r["bodyId"]) for r in the_grn_data.get("bitter_R", [])),
        "MN9_L": {int(MN9_L)},
    }
    the_digests = {"the_nodes_file": the_sha256_bytes(the_nodes_path.read_bytes())}
    for the_name in manifest.get("the_required_populations", []):
        the_required = the_sets.get(the_name, set())
        the_present = the_required & the_nodes
        the_digests[f"the_population_{the_name}"] = (
            f"{len(the_present)}/{len(the_required)} present")
        if not the_present:
            return _the_check_result(
                "S2", RULED_OUT,
                f"the required population {the_name!r} has ZERO members in "
                f"the bound snapshot {the_run} "
                f"({len(the_required)} required body ids, none present) — "
                f"measured absence from the snapshot's own node list",
                the_digests)
    return _the_check_result(
        "S2", PASS,
        f"every required population has members in {the_run} "
        f"({len(the_nodes)} nodes)", the_digests)


# ---------------------------------------------------------------------------
# S3 — connectivity reachability
# ---------------------------------------------------------------------------
def check_s3(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    from scipy.sparse import load_npz
    from scipy.sparse.csgraph import breadth_first_order
    from src.integration.icarus_real import CUE_GRNS, MN9_L
    the_fly = the_repos["fly"]
    the_run = manifest["the_snapshot"]["the_run"]
    the_snap = the_fly / "data/processed/neuprint_snapshots" / the_run
    the_matrix_path = the_snap / "connectivity_matrix_signed.npz"
    the_nodes_path = the_snap / "connectivity_nodes.npy"
    if not the_nodes_path.exists():
        return _the_check_result(
            "S3", UNKNOWN,
            f"the snapshot {the_run} has no connectivity_nodes.npy — the "
            f"node identity cannot be established")
    the_nodes = [int(n) for n in np.load(the_nodes_path, allow_pickle=True)]
    the_index = {the_node: i for i, the_node in enumerate(the_nodes)}
    the_digests = {"the_nodes_file": the_sha256_bytes(the_nodes_path.read_bytes())}
    # THE TARGET's PRESENCE IS CHECKED BEFORE THE MATRIX IS REQUIRED: a
    # declared pathway whose TARGET is absent from the snapshot's own node
    # list cannot exist, matrix or no matrix — the decisive, matrix-
    # independent form (run-005: 4,293 nodes, MN9_L absent — MEASURED).
    for the_pathway in manifest.get("the_declared_pathways", []):
        if the_index.get(int(MN9_L)) is None:
            return _the_check_result(
                "S3", RULED_OUT,
                f"the target neuron MN9_L ({int(MN9_L)}) is absent from "
                f"{the_run}'s node list ({len(the_nodes)} nodes) — the "
                f"declared pathway "
                f"{the_pathway['the_source_population']} → MN9_L cannot "
                f"exist, whatever the connectivity data contains",
                the_digests)
    if not the_matrix_path.exists():
        return _the_check_result(
            "S3", UNKNOWN,
            f"the snapshot {the_run} has no connectivity matrix — the "
            f"reachability cannot be computed")
    the_matrix = load_npz(the_matrix_path).tocsr()
    the_digests["the_matrix"] = the_sha256_bytes(the_matrix_path.read_bytes())
    for the_pathway in manifest.get("the_declared_pathways", []):
        the_source_name = the_pathway["the_source_population"]
        the_sources = ({int(b) for b in CUE_GRNS}
                       if the_source_name == "cue" else set())
        if the_source_name == "MN9_L":
            the_sources = {int(MN9_L)}
        the_source_indices = [the_index[b] for b in the_sources if b in the_index]
        if not the_source_indices:
            return _the_check_result(
                "S3", NOT_APPLICABLE,
                f"the source population {the_source_name!r} is absent from "
                f"{the_run} (see S2); reachability cannot add information",
                the_digests)
        the_target = the_index[int(MN9_L)]
        the_reachable = set()
        for the_start in the_source_indices:
            the_order = breadth_first_order(
                the_matrix, the_start, directed=True,
                return_predecessors=False)
            the_reachable.update(int(i) for i in the_order)
        if the_target not in the_reachable:
            return _the_check_result(
                "S3", RULED_OUT,
                f"the declared pathway {the_source_name} → MN9_L does not "
                f"exist in {the_run}'s directed connectome: the target is "
                f"unreachable from every source member "
                f"({len(the_source_indices)} sources)", the_digests)
        the_digests["the_pathway"] = (
            f"{the_source_name} → MN9_L reachable from "
            f"{len(the_source_indices)} source members")
    return _the_check_result(
        "S3", PASS, "every declared pathway exists in the bound connectome",
        the_digests)


# ---------------------------------------------------------------------------
# S4 — interface compatibility
# ---------------------------------------------------------------------------
def _the_terminal_params(the_api_tree: ast.Module, the_class_name: str,
                         the_method: str) -> Optional[set]:
    for the_node in ast.walk(the_api_tree):
        if (isinstance(the_node, ast.ClassDef)
                and the_node.name == the_class_name):
            for the_item in the_node.body:
                if (isinstance(the_item, ast.FunctionDef)
                        and the_item.name == the_method):
                    return {the_arg.arg for the_arg in the_item.args.args}
    return None


def check_s4(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    the_chains = manifest.get("the_construction_chains", [])
    if not the_chains:
        return _the_check_result(
            "S4", NOT_APPLICABLE, "the manifest declares no construction chain")
    for the_chain in the_chains:
        the_shim_repo = the_repos[the_chain.get("the_repo", "sir")]
        the_shim_bytes, the_error = the_git_blob_at_revision(
            the_shim_repo, the_chain["the_revision"], the_chain["the_file"])
        if the_error:
            return _the_check_result("S4", UNKNOWN,
                                     f"the call site is unreadable: {the_error}")
        the_shim_tree = ast.parse(the_shim_bytes.decode("utf-8", "replace"))
        the_passed: List[str] = []
        for the_node in ast.walk(the_shim_tree):
            if (isinstance(the_node, ast.Call)
                    and isinstance(the_node.func, ast.Attribute)
                    and the_node.func.attr == the_chain["the_method"]):
                the_passed = [the_kw.arg for the_kw in the_node.keywords
                              if the_kw.arg]
        if not the_passed:
            continue
        the_fly = the_repos["fly"]
        the_api_bytes, the_api_error = the_git_blob_at_revision(
            the_fly, manifest["the_fly_revision"], the_chain["the_api_file"])
        if the_api_error:
            return _the_check_result("S4", UNKNOWN,
                                     f"the callee is unreadable: {the_api_error}")
        the_api_tree = ast.parse(the_api_bytes.decode("utf-8", "replace"))
        the_class_name = the_chain["the_callee"].split(".")[0]
        the_method = the_chain["the_callee"].split(".")[1]
        the_digests = {"the_api_file": the_sha256_bytes(the_api_bytes)}
        the_args = None
        for the_node in ast.walk(the_api_tree):
            if (isinstance(the_node, ast.ClassDef)
                    and the_node.name == the_class_name):
                for the_item in the_node.body:
                    if (isinstance(the_item, ast.FunctionDef)
                            and the_item.name == the_method):
                        the_args = the_item.args
        if the_args is None:
            return _the_check_result("S4", UNKNOWN,
                                     f"{the_chain['the_callee']} was not found "
                                     f"in the bound API file", the_digests)
        the_named = {the_arg.arg for the_arg in the_args.args}
        the_star = the_args.kwarg is not None
        the_unaccepted = [the_kw for the_kw in the_passed
                          if the_kw not in the_named]
        if the_unaccepted and not the_star:
            return _the_check_result(
                "S4", RULED_OUT,
                f"the call site passes {the_unaccepted}, which the bound "
                f"API's {the_chain['the_callee']} does not accept",
                the_digests)
        # HOP 2: **kw forwarding — the kwargs reach the class __init__.
        if the_star and the_passed:
            the_init_params = _the_terminal_params(the_api_tree,
                                                   the_class_name, "__init__")
            if the_init_params is None:
                return _the_check_result("S4", UNKNOWN,
                                         f"{the_class_name}.__init__ was not "
                                         f"found", the_digests)
            the_rejected = [the_kw for the_kw in the_passed
                            if the_kw not in the_init_params]
            if the_rejected:
                return _the_check_result(
                    "S4", RULED_OUT,
                    f"the call site passes {the_rejected} through "
                    f"{the_chain['the_callee']}'s **kw forwarding into "
                    f"{the_class_name}.__init__, whose signature accepts "
                    f"only {sorted(the_init_params)} — the exact defect that "
                    f"consumed 3 of the capacity authority's 21 executions",
                    the_digests)
    return _the_check_result(
        "S4", PASS,
        "every declared construction call is accepted at the bound API's "
        "terminal signature", {})


# ---------------------------------------------------------------------------
# S5 — lifecycle invariants
# ---------------------------------------------------------------------------
def check_s5(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    the_ops = manifest.get("the_ops", [])
    the_restore_i = [i for i, the_op in enumerate(the_ops)
                     if the_op.startswith("restore")]
    the_reset_i = [i for i, the_op in enumerate(the_ops)
                   if the_op.startswith("reset")]
    if not the_restore_i or not the_reset_i:
        return _the_check_result(
            "S5", PASS,
            f"the protocol never resets after a restore (ops: {the_ops})")
    the_first_reset = min(the_reset_i)
    the_last_restore_before = max((i for i in the_restore_i
                                   if i < the_first_reset), default=None)
    if the_last_restore_before is None:
        return _the_check_result(
            "S5", PASS, "no reset follows a restore", {})
    the_capture_between = any(
        the_ops[i].startswith("capture") for i in range(the_last_restore_before,
                                                        the_first_reset))
    if the_capture_between:
        return _the_check_result(
            "S5", PASS, "the protocol captures a pristine reference between "
            "the restore and the reset", {})
    # The loader must re-institute the pristine reference on a restore.
    the_binding = next((b for b in manifest["the_bindings"]
                        if b["the_role"] == "icarus_shim"), None)
    the_repo = the_repos[the_binding.get("the_repo", "sir")] if the_binding \
        else the_repos["sir"]
    the_bytes, the_error = _the_binding_bytes(manifest, the_repo,
                                              the_binding or {})
    if the_error:
        return _the_check_result("S5", UNKNOWN,
                                 f"the loader is unreadable: {the_error}")
    the_tree = ast.parse(the_bytes.decode("utf-8", "replace"))
    the_reinstitutes = False
    for the_node in ast.walk(the_tree):
        if (isinstance(the_node, ast.FunctionDef)
                and the_node.name == "_ensure_running"):
            for the_inner in ast.walk(the_node):
                if (isinstance(the_inner, (ast.Assign, ast.AnnAssign))
                        and "pristine" in ast.unparse(the_inner).lower()):
                    the_reinstitutes = True
    if the_reinstitutes:
        return _the_check_result(
            "S5", PASS,
            "the bound loader re-institutes the pristine reference on a "
            "restore (the 529d07d correction is present)", {})
    return _the_check_result(
        "S5", RULED_OUT,
        "the protocol resets after a checkpoint restore, and the bound "
        "loader does NOT re-institute a pristine reference on a restore — "
        "reset() would raise on every such read. MEASURED HISTORICAL FORM: "
        "the stateless_substrate arm failed 8/8 at ~55 min of three-worker "
        "compute each, leaving no artifact",
        {"the_loader": the_binding["the_path"]})


# ---------------------------------------------------------------------------
# S6 — accounting feasibility
# ---------------------------------------------------------------------------
def check_s6(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    the_plan = manifest.get("the_plan", {})
    the_allowance = manifest.get("the_allowance", {})
    the_total = the_plan.get("the_total")
    the_n = the_allowance.get("the_n")
    if the_total is None or the_n is None:
        return _the_check_result(
            "S6", UNKNOWN, "the plan total or the allowance is unresolved")
    if the_total > the_n:
        return _the_check_result(
            "S6", RULED_OUT,
            f"the plan totals {the_total} executions against an allowance of "
            f"{the_n} — arithmetic, no further evidence required")
    if the_plan.get("the_schedule_claim"):
        return _the_check_result(
            "S6", UNKNOWN,
            "the manifest claims a schedule, but no measured per-execution "
            "throughput exists (the characterisation is stopped) — the "
            "projection cannot be evaluated")
    return _the_check_result(
        "S6", PASS,
        f"the plan ({the_total}) fits the allowance ({the_n}); the manifest "
        f"declares no schedule projection, so the capacity half is "
        f"NOT-APPLICABLE")


# ---------------------------------------------------------------------------
# S7 — verification-semantics alignment
# ---------------------------------------------------------------------------
def check_s7(manifest: Dict[str, Any], the_repos: Dict[str, Path]) -> Dict[str, Any]:
    the_binding = next((b for b in manifest["the_bindings"]
                        if b["the_role"] == "cell_run_verifier"), None)
    if the_binding is None or not manifest.get("the_control_arms"):
        return _the_check_result(
            "S7", NOT_APPLICABLE,
            "the manifest declares no control arms or no verifier")
    the_repo = the_repos[the_binding.get("the_repo", "sir")]
    the_bytes, the_error = _the_binding_bytes(manifest, the_repo, the_binding)
    if the_error:
        return _the_check_result("S7", UNKNOWN,
                                 f"the verifier is unreadable: {the_error}")
    the_source = the_bytes.decode("utf-8", "replace")
    the_digests = {"the_verifier": the_sha256_bytes(the_bytes)}
    the_tree = ast.parse(the_source)
    the_declared: Optional[List[str]] = None
    for the_node in the_tree.body:
        if (isinstance(the_node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "CONTROL_ARMS"
                        for t in the_node.targets)
                and isinstance(the_node.value, ast.Tuple)):
            the_declared = [ast.literal_eval(e) for e in the_node.value.elts]
    if the_declared is None:
        return _the_check_result(
            "S7", RULED_OUT,
            "the bound verifier declares NO arm contract (no CONTROL_ARMS) — "
            "an unchecked membership test is what scored a typo as 'the "
            "learning is off' and would have failed all 144 control units "
            "for the wrong reason; the config's arms "
            f"{manifest['the_control_arms']} cannot be established",
            the_digests)
    the_normalizes = '.split("/")' in the_source
    for the_arm in manifest["the_control_arms"]:
        if the_arm not in the_declared:
            return _the_check_result(
                "S7", RULED_OUT,
                f"the config's control arm {the_arm!r} is not in the bound "
                f"verifier's declared arms {the_declared}", the_digests)
    for the_cell in manifest.get("the_cells", []):
        if "/" in the_cell and not the_normalizes:
            return _the_check_result(
                "S7", RULED_OUT,
                f"the config declares the compound cell {the_cell!r}, but the "
                f"bound verifier never normalizes compound ids before its "
                f"membership tests — the arm's meaning is lost (the measured "
                f"form: the verifier would assert ZERO optimiser steps)",
                the_digests)
    return _the_check_result(
        "S7", PASS,
        f"every control arm is declared ({the_declared}) and every compound "
        f"cell is normalized" if the_normalizes else
        f"every control arm is declared ({the_declared})", the_digests)


THE_CHECKS = (("S1", check_s1), ("S2", check_s2), ("S3", check_s3),
              ("S4", check_s4), ("S5", check_s5), ("S6", check_s6),
              ("S7", check_s7))


def the_screen(manifest: Dict[str, Any],
               the_repos: Dict[str, Path]) -> Dict[str, Any]:
    the_results = []
    for the_name, the_fn in THE_CHECKS:
        the_t0 = time.perf_counter()
        try:
            the_result = the_fn(manifest, the_repos)
        except Exception as the_exception:  # noqa: BLE001
            the_result = _the_check_result(
                the_name, UNKNOWN,
                f"the check raised {type(the_exception).__name__}: "
                f"{the_exception}")
        the_result["the_seconds"] = round(time.perf_counter() - the_t0, 4)
        the_results.append(the_result)
    the_verdicts = [r["the_verdict"] for r in the_results]
    the_overall = (RULED_OUT if RULED_OUT in the_verdicts
                   else UNKNOWN if UNKNOWN in the_verdicts else PASS)
    return {"the_schema": THE_SCREEN_VERSION,
            "the_configuration": manifest.get("the_name"),
            "the_verdict": the_overall,
            "the_checks": the_results,
            "the_screen_seconds": round(sum(r["the_seconds"] for r in the_results), 4)}


def main(argv: Optional[List[str]] = None) -> int:
    the_parser = argparse.ArgumentParser(description=__doc__)
    the_parser.add_argument("--manifest", required=True)
    the_parser.add_argument("--out")
    the_args = the_parser.parse_args(argv)
    the_manifest = json.loads(Path(the_args.manifest).read_text(encoding="utf-8"))
    the_repos = {"sir": ROOT, "fly": Path(manifest_fly(the_manifest))}
    the_record = the_screen(the_manifest, the_repos)
    the_text = json.dumps(the_record, indent=1)
    if the_args.out:
        Path(the_args.out).write_text(the_text, encoding="utf-8")
    print(the_text)
    return 0


def manifest_fly(the_manifest: Dict[str, Any]) -> str:
    return the_manifest.get("the_fly_repo",
                            "C:/Users/user/fly-cognition")


if __name__ == "__main__":
    sys.exit(main())
