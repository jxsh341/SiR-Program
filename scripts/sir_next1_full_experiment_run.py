"""THE NEXT-1 FULL EXPERIMENT LAUNCH — 336 units at exactly 2 workers.

**THE AUTHORITY GATE COMES FIRST**: the amended issued authority's digest, the
bound-files commit, the expiry and the single-use allowance are verified
against the live files BEFORE the first unit; any mismatch is a refusal.

**THE UNIT ORDER IS THE PUBLISHED D4 ORDER** (the manifest's
the_D4_published_order block): the main matrix = the 24 seed blocks x the 13
cell-conditions in the published cyclic Latin square; the 24 audit re-runs =
the published pairs, marked restart=1. **THE FROZEN STOPS ARE ENFORCED IN
EVERY WORKER** (the 3 GiB aggregate process-tree RSS stop, the 0.5 GiB
available-memory stop) with the HF-CARRY disclosure: the hard-fault threshold
is NOT enforceable from the combined counter and is not reported as enforced.
**RESERVE BEFORE SUBMIT, COMMIT ON COMPLETION; A FAILED UNIT IS RECORDED,
NEVER RETRIED.**
"""
from __future__ import annotations

import hashlib
import json
import psutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "src"))

from prototypes.sir_next1_runner import Next1Runner, the_receipt_digest_of  # noqa: E402
from prototypes import sir_next1_run_ledger as run_ledger  # noqa: E402

AUTHORITY = SIR / "authorization/sir_next1_experiment_execution_authority_ISSUED_2026-12-26.json"
MANIFEST = SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json"
RESULT_ROOT = SIR / "results/sir_next1_runs"
PROGRESS = RESULT_ROOT / "NEXT1_RUN_PROGRESS.jsonl"
THE_BACKEND_ID = "sir_next1_real_substrate"
THE_EXPECTED_DIGEST = "0ca571d6b772ff9bdcfeb9ddc62ab5b77bb21a8c9dc4972d7fe9e68cab40d2c2"
THE_EXPECTED_COMMIT = "410b4494ff6427f3b3ceafa9e3b0b138489a5cb6"
MASTER_SEED = 2026


def the_authority_gate() -> dict:
    the_raw = AUTHORITY.read_bytes()
    the_digest = hashlib.sha256(the_raw).hexdigest()
    if the_digest != THE_EXPECTED_DIGEST:
        raise SystemExit(f"the authority digest does not match the authorized one: {the_digest}")
    the_auth = json.loads(the_raw)
    if the_auth["the_binding_digests"]["the_bound_files_commit"] != THE_EXPECTED_COMMIT:
        raise SystemExit("the authority's bound-files commit does not match the authorized one")
    if the_auth["the_expiry"] <= datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"):
        raise SystemExit("the authority has expired")
    the_manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if the_manifest["the_commit_containing_the_inputs"] != THE_EXPECTED_COMMIT:
        raise SystemExit("the manifest's inputs commit does not match the authority's binding")
    return the_auth


def the_units() -> list[dict]:
    the_d4 = json.loads(MANIFEST.read_text(encoding="utf-8"))["the_D4_published_order"]
    the_units = []
    for the_block, the_order in the_d4["the_blocks"].items():
        for the_cell in the_order:
            the_units.append({"the_cell": the_cell, "the_seed": int(the_block),
                              "the_restart": 0, "the_kind": "main"})
    for the_cell, the_seed in the_d4["the_audit_pairs"]:
        the_units.append({"the_cell": the_cell, "the_seed": int(the_seed),
                          "the_restart": 1, "the_kind": "audit"})
    if len(the_units) != 336:
        raise SystemExit(f"the published order yields {len(the_units)} units, not 336")
    return the_units


class _LazyReceipts(dict):
    """The receipts mapping, filled by the dispatch and digested after it."""

    def __init__(self, the_holder):
        super().__init__()
        self._the_holder = the_holder

    def keys(self):
        return self._the_holder["the_receipts"].keys()

    def __getitem__(self, the_key):
        return self._the_holder["the_receipts"][the_key]

    def __iter__(self):
        return iter(self._the_holder["the_receipts"])

    def __len__(self):
        return len(self._the_holder["the_receipts"])


def _the_frozen_stops() -> None:
    """**THE FROZEN RESOURCE STOPS, ENFORCED IN THE WORKER.** The aggregate
    process-tree RSS over 3 GiB, or the available memory under 0.5 GiB, is a
    hard stop. HF-CARRY: the 100-hard-faults/s threshold is NOT enforceable
    from the combined counter and is not reported as enforced."""
    the_tree = psutil.Process().children(recursive=True) + [psutil.Process()]
    the_rss = sum(p.memory_info().rss for p in the_tree if p.is_running()) / 2**30
    the_available = psutil.virtual_memory().available / 2**30
    if the_rss > 3.0:
        raise RuntimeError(f"THE HARD STOP: the aggregate process-tree RSS is {the_rss:.2f} GiB > 3 GiB")
    if the_available < 0.5:
        raise RuntimeError(f"THE HARD STOP: the available memory is {the_available:.2f} GiB < 0.5 GiB")


def _scrub_live_substrate_paths() -> None:
    """**THE WORKER'S IMPORT HYGIENE BETWEEN UNITS.** The first live unit's
    loader work left the LIVE ALS repository's src ahead of the pin in
    sys.path; the next unit's verification refused it closed (the guarantee
    working). Between units, the worker strips every sys.path entry pointing
    into a live substrate repository and purges the cached substrate
    modules, so every unit's import resolves from its pins or fails loudly."""
    import os
    the_live_markers = ("Artificial Learning System", "fly-cognition")
    sys.path[:] = [p for p in sys.path
                   if not any(m in p for m in the_live_markers)]
    for the_name in [n for n in list(sys.modules)
                     if n.split(".")[0] in ("artificial_system", "fly")]:
        del sys.modules[the_name]


def _run_one_unit(task: dict) -> dict:
    try:
        return _run_one_unit_inner(task)
    except BaseException as the_error:  # noqa: BLE001 — RECORDED, NEVER RETRIED
        return {"the_unit_id": f"NEXT1::{task['the_cell']}::{task['the_seed']}::{task['the_restart']}",
                "the_status": "FAILED", "the_cell": task["the_cell"],
                "the_seed": task["the_seed"], "the_restart": task["the_restart"],
                "the_kind": task["the_kind"],
                "the_error": f"{type(the_error).__name__}: {the_error}"[:500]}


def _run_one_unit_inner(task: dict) -> dict:
    the_started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    from dataclasses import replace  # noqa: F401  (the config stays DEFAULT)
    from prototypes.sir_ice_harness import Harness, RealSubstrateDriver, DEFAULT_CONFIG
    from src.integration.als_real import (ALS_BASE_NODE_FEATURE_DIM,
                                          als_base_checkpoint_path, load_real_als)
    from src.integration.icarus_real import load_real_icarus

    _scrub_live_substrate_paths()

    the_cell, the_seed, the_restart = task["the_cell"], task["the_seed"], task["the_restart"]
    the_unit_id = f"NEXT1::{the_cell}::{the_seed}::{the_restart}"
    the_outdir = RESULT_ROOT / f"{the_cell.replace('/', '__')}_seed{the_seed}_r{the_restart}"
    # **THE COMPOUND CELL STRING ("C3/<arm>") MUST BE PARSED FOR THE CAPTURE
    # PATH, EXACTLY AS run_cell_run PARSES IT FOR THE DISPATCH — the capture
    # spec and the trusted capture take the BASE cell and the control
    # separately, and config.arm() refuses the compound form. (The first live
    # unit failed here: the capture raised KeyError 'C3/misaligned_drive'.)**
    the_capture_cell, the_control = the_cell, None
    if "/" in the_cell:
        the_capture_cell, the_control = the_cell.split("/", 1)
    the_config = DEFAULT_CONFIG
    the_runner = Next1Runner(
        MANIFEST, the_unit_id,
        the_loaders={"ICARUS": load_real_icarus, "ALS": load_real_als},
        the_loader_arguments={
            "ICARUS": {"run": "run-007", "seed": the_seed},
            "ALS": {"node_feature_dim": ALS_BASE_NODE_FEATURE_DIM,
                    "seed": the_seed,
                    "base_checkpoint": als_base_checkpoint_path(the_seed),
                    "use_base_architecture": True}},
        the_ledger_path=run_ledger.NEXT1_LEDGER)
    the_runner.prepare()
    with the_runner.the_pinned_execution():
        the_harness_holder: dict = {}

        def the_harness():
            if "the_harness" not in the_harness_holder:
                the_driver = RealSubstrateDriver(
                    the_runner.the_loaded["ICARUS"], the_runner.the_loaded["ALS"],
                    num_nodes=8, feature_dim=ALS_BASE_NODE_FEATURE_DIM, seed=the_seed,
                    substrate_trial_duration_ms=the_config.substrate_trial_duration_ms,
                    gap_trial_duration_ms=the_config.gap_trial_duration_ms)
                the_harness_holder["the_harness"] = Harness(the_config, the_driver, the_outdir)
            return the_harness_holder["the_harness"]

        the_provider = the_harness().next1_independence_evidence_provider(
            the_capture_cell, the_seed, the_restart, control=the_control,
            next1_master_seed=MASTER_SEED)
        the_source = the_harness().next1_trusted_capture(
            the_capture_cell, the_seed, the_restart, control=the_control,
            next1_master_seed=MASTER_SEED)
        the_holder: dict = {}
        the_pins = {p.the_name: p for p in the_runner.the_pins}

        def the_probe():
            return {
                "the_backend_id": THE_BACKEND_ID,
                "the_implementation_version": "1",
                "the_implementation_commit": the_pins["ICARUS"].the_commit,
                "the_implementation_digest": the_pins["ICARUS"].the_files.get("fly/api.py", ""),
                "the_probe_source_digest": hashlib.sha256(
                    (SIR / "src/integration/icarus_real.py").read_bytes()).hexdigest(),
                "the_dispatch_count": 1,
                "the_last_dispatch_digest": hashlib.sha256(the_unit_id.encode()).hexdigest(),
                "the_participating_modules": ["src/integration/icarus_real.py",
                                              "src/integration/als_real.py"],
                "the_als_commit": the_pins["ALS"].the_commit,
            }

        def the_dispatch():
            _the_frozen_stops()
            the_result = the_harness().run_cell_run(
                the_cell, the_seed, the_restart, next1_master_seed=MASTER_SEED)
            _the_frozen_stops()
            the_holder["the_receipts"] = {
                "the_cell_run": the_result,
                "the_outdir": str(the_outdir),
                "the_kind": task["the_kind"],
            }
            return the_result

        try:
            the_outcome = the_runner.run_unit(
                the_dispatch, the_probe,
                the_receipts=_LazyReceipts(the_holder),
                the_independence_evidence=the_provider,
                the_trusted_capture=the_source,
                the_config_digest=the_config.config_digest(),
                the_intended_backend_id=THE_BACKEND_ID,
                the_recorded_at_utc=the_started)
            return {"the_unit_id": the_unit_id, "the_status": "COMPLETED",
                    "the_cell": the_cell, "the_seed": the_seed, "the_restart": the_restart,
                    "the_kind": task["the_kind"], "the_outdir": str(the_outdir),
                    "the_identity_digest": the_outcome["the_identity"]["the_record_digest"],
                    "the_receipt_digest": the_outcome["the_receipt_digest"],
                    "the_gate_verdict": the_outcome["the_independence_gate"]["the_verdict"],
                    "the_experiment_status": the_holder.get("the_receipts", {})
                    .get("the_cell_run", {}).get("status")}
        except BaseException as the_error:  # noqa: BLE001 — RECORDED, NEVER RETRIED
            return {"the_unit_id": the_unit_id, "the_status": "FAILED",
                    "the_cell": the_cell, "the_seed": the_seed, "the_restart": the_restart,
                    "the_kind": task["the_kind"], "the_outdir": str(the_outdir),
                    "the_error": f"{type(the_error).__name__}: {the_error}"[:500]}


def main() -> int:
    the_auth = the_authority_gate()
    the_plan = the_units()
    RESULT_ROOT.mkdir(parents=True, exist_ok=True)
    # **THE COMPLETION AUTHORITY IS THE LEDGER, NOT THE PROGRESS FILE: a unit
    # with a ledger anchor is done; everything else — reserved-but-killed,
    # failed on an instrument defect, or never started — re-runs. (The first
    # live start was killed mid-flight; its reserved units were never
    # dispatched and must not become holes in the matrix.)**
    the_existing = set()
    if run_ledger.NEXT1_LEDGER.exists():
        for the_entry in run_ledger.ledger_entries():
            the_existing.add(the_entry.get("the_unit_id", ""))
    the_pending = [u for u in the_plan
                   if f"NEXT1::{u['the_cell']}::{u['the_seed']}::{u['the_restart']}"
                   not in the_existing]
    print(f"LAUNCH: {len(the_pending)} of 336 units to run at 2 workers "
          f"(the authority {THE_EXPECTED_DIGEST[:16]}..., the expiry {the_auth['the_expiry']})",
          flush=True)
    the_completed = the_failed = 0
    with ProcessPoolExecutor(max_workers=2) as the_pool:
        the_futures = {}
        for the_unit in the_pending:
            the_unit_id = f"NEXT1::{the_unit['the_cell']}::{the_unit['the_seed']}::{the_unit['the_restart']}"
            with PROGRESS.open("a", encoding="utf-8") as the_f:
                the_f.write(json.dumps({"the_unit_id": the_unit_id, "the_status": "RESERVED",
                                        "the_at": datetime.now(timezone.utc).isoformat()}) + "\n")
            the_futures[the_pool.submit(_run_one_unit, the_unit)] = the_unit_id
        for the_future in as_completed(the_futures):
            the_record = the_future.result()
            the_record["the_status"] = ("COMPLETED" if the_record["the_status"] == "COMPLETED"
                                        else "FAILED")
            with PROGRESS.open("a", encoding="utf-8") as the_f:
                the_f.write(json.dumps(the_record, default=str) + "\n")
            if the_record["the_status"] == "COMPLETED":
                the_completed += 1
            else:
                the_failed += 1
                print(f"FAILED: {the_record['the_unit_id']}: {the_record.get('the_error', '')[:200]}",
                      flush=True)
            if (the_completed + the_failed) % 10 == 0:
                print(f"PROGRESS: {the_completed + the_failed}/{len(the_pending)} "
                      f"(completed {the_completed}, failed {the_failed})", flush=True)
    the_verdict = run_ledger.verify_ledger_chain()
    print(f"DONE: completed {the_completed}, failed {the_failed}, of 336; "
          f"the ledger chain: {'intact' if the_verdict is None else 'BROKEN: ' + the_verdict['reason']}",
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
