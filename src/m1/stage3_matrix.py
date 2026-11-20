"""M1 Stage 3 Gate 2 runner — PREPARED, NOT AUTHORIZED, NOT EXECUTED.

This module is the Gate 2 deliverable drafted against the FROZEN protocol
(`results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json`, protocol M1-STAGE3-GATE1
v1.0.0). It is deliberately NOT one of the freeze-pinned files; its own sha256
is pinned in the Gate 2 authorization record at authorization time.

Safety order, enforced in main():
  1. preflight(): recompute sha256 of every freeze-pinned file and compare with
     FROZEN_PROTOCOL_MANIFEST.json; verify --expect-prereg-sha256 and the seed
     manifest hash; verify the frozen authorization flag is still false.
     ANY failure -> exit 2, nothing acquired, no substrate module imported.
  2. --preflight-only: report and stop (no authorization needed, no execution).
  3. Execution requires --authorization <record.json> containing
     authorized: true plus the exact runner/prereg/seed-manifest sha256 values;
     all are verified against the frozen manifest and this file's own hash.
     ANY mismatch -> exit 3, nothing acquired.
  4. Only then are torch/fly/src.m1.real_* imported (lazily) and the matrix run.

Runtime safety inside execution:
  - fresh adapter instance per experimental unit (frozen independence rule);
  - _GuardedIcarus exposes ONLY the frozen allowed entry points
    (acquire_location / retrieve_location / probe / location_of / snapshot /
    restore); the full-drive `acquire` / `present_cue` / `erase` raise
    SafetyViolation;
  - guard events have absolute precedence in scoring;
  - results are written only under the --out directory.

Release-blocking fixes from docs/M1_STAGE3_GATE2_ADVERSARIAL_SAFETY_REVIEW.md:
  F1  authorization record must live OUTSIDE the frozen outdir, carry approval
      metadata (author/created/scope/statement) and match all pinned hashes;
  F2  runtime failures contained per unit: the Icarus guard RAISES
      (fly/api.py:399), so exceptions are classified into the frozen failure
      taxonomy (GUARD_FIRED precedence 1), recorded, matrix continues — never
      a silent abort;
  F3  atomic per-unit checkpoint log; state machine
      PENDING -> RUNNING -> COMPLETED | GUARD_FIRED | FAILED | INTERRUPTED | EXCLUDED.
      Restart refuses COMPLETED units (no duplicate acquisition); open units only
      re-attempted under explicit --resume with a NEW attempt id and a FRESH
      adapter (never an unknown/partially mutated substrate), max one resume
      attempt, then EXCLUDED;
  F4  every unit outcome carries full provenance (protocol/runner/seed-manifest
      sha256, unit+attempt id, seeds, adapter instance id, journal hash);
      results written atomically after every unit.

Remediation of the independent review 0058a09 (NOT YET SAFE TO AUTHORIZE):
  D1  an EXCLUSIVE cross-process lock (src/m1/stage3_lock.py) over one
      experimental namespace, taken before any substrate import, adapter
      construction or acquisition and held through checkpointing, aggregation
      and finalization. The namespace is derived from the frozen protocol
      identity, so an alternative --out path or authorization file cannot
      bypass it. A second process fails closed (exit 6) without importing a
      substrate. The OS releases the lock when the owner dies, so a leftover
      lock FILE is never assumed stale by age.
  D2  the authorization path must be ABSOLUTE and is rejected before resolve()
      — a relative path is never silently absolutized.
  D3  attempts are appended to an IMMUTABLE ledger (attempts.jsonl); each
      attempt is a distinct record with a unique id, a resumed attempt
      references the attempt it resumes, unit status is derived from the
      complete history, and duplicate ids / conflicting records / a torn
      ledger fail closed instead of being silently reconstructed.
  R1  exactly one permitted scope, derived from the frozen preregistration
      identity, is accepted; the authorization statement must name it.
      Authorization provenance remains a human governance decision — the runner
      can only verify that the record it is given is self-consistent.
  R3  every attempt persists the ACTUAL hash-chained journal entries (not only
      a digest) so the evidence is independently verifiable; altered, reordered,
      missing, truncated or inconsistent entries are detected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .attempt_ledger import (AttemptLedger, CorruptAttemptHistory, journal_block,
                             verify_journal_block)
from .stage3_lock import ExecutionLock, default_lock_dir, namespace_id

REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUTDIR = REPO / "results" / "m1_stage3"
DEFAULT_MANIFEST = DEFAULT_OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json"
DEFAULT_PREREG = DEFAULT_OUTDIR / "preregistration.json"
DEFAULT_SEEDS = DEFAULT_OUTDIR / "seed_manifest.json"

EXPECTED_ALLOWED_ENTRY_POINTS = [
    "RealIcarusAssociativeMemory.acquire_location",
    "RealIcarusAssociativeMemory.retrieve_location",
    "RealIcarusAssociativeMemory.probe",
]
ALLOWED_ICARUS_METHODS = {"acquire_location", "retrieve_location", "probe", "location_of", "snapshot", "restore"}
FORBIDDEN_ICARUS_METHODS = {"acquire", "present_cue", "erase"}

UNIT_FINAL = {"COMPLETED", "GUARD_FIRED", "FAILED", "EXCLUDED"}
UNIT_OPEN = {"RUNNING", "INTERRUPTED"}
MAX_ATTEMPTS_PER_UNIT = 2  # initial attempt + one explicit resume attempt, then EXCLUDED


class SafetyViolation(RuntimeError):
    """Raised when execution attempts anything outside the frozen protocol."""


class CorruptUnitLog(RuntimeError):
    """Raised when the unit checkpoint log cannot be parsed — fail closed."""


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def load_json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def atomic_write_json(path: Path, obj: Any) -> None:
    """tmp + os.replace: a killed process never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# Preflight — pure file/hash verification. No project or substrate imports.
# --------------------------------------------------------------------------
def preflight(prereg_path: Path, expect_prereg_sha: Optional[str], seeds_path: Path,
              manifest_path: Path, root: Path = REPO) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    manifest = load_json(manifest_path)
    prereg = load_json(prereg_path)
    seeds = load_json(seeds_path)

    ck("manifest_is_frozen_record", manifest.get("record") == "FROZEN_PROTOCOL_MANIFEST")
    ck("protocol_id_matches", manifest.get("protocol_id") == prereg.get("protocol_id"))
    for f, expected in manifest.get("pinned_file_sha256", {}).items():
        actual = sha256_file(root / f)
        ck(f"pinned:{f}", actual == expected, f"expected={expected[:12]} actual={actual[:12]}")
    prereg_sha = sha256_file(prereg_path)
    seeds_sha = sha256_file(seeds_path)
    if expect_prereg_sha:
        ck("expect_prereg_sha_matches", prereg_sha == expect_prereg_sha)
    ck("prereg_sha_matches_manifest",
       prereg_sha == manifest["pinned_file_sha256"].get("results/m1_stage3/preregistration.json"))
    ck("seeds_sha_matches_manifest",
       seeds_sha == manifest["pinned_file_sha256"].get("results/m1_stage3/seed_manifest.json"))

    lm = prereg.get("location_mapping", {})
    acq = lm.get("acquisition", {})
    ck("frozen_threshold_41.5", lm.get("retrieval_threshold_hz") == 41.5 and lm.get("readout_body_id") == 10331)
    ck("mapping_pinned_8a757c7", lm.get("mapping_version") == "8a757c7")
    ck("allowed_entry_points_frozen", acq.get("allowed_entry_points") == EXPECTED_ALLOWED_ENTRY_POINTS)
    ck("full_drive_forbidden", "FORBIDDEN" in str(acq.get("full_drive_acquisition", "")))
    ck("guard_precedence_first", prereg.get("failure_taxonomy", [{}])[0].get("code") == "GUARD_FIRED")
    ck("frozen_authorization_false",
       manifest.get("authorization", {}).get("execution_authorized") is False
       and prereg.get("authorization", {}).get("execution_authorized") is False)
    ck("fresh_instance_rule_present",
       any("FRESH INSTANCE PER EXPERIMENTAL UNIT" in r for r in seeds.get("independence_rules", [])))
    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "prereg_sha256": prereg_sha, "seeds_sha256": seeds_sha,
            "prereg": prereg, "manifest": manifest, "seeds": seeds}


#: The single permitted scope suffix for Stage 3 matrix execution. The full
#: scope string is derived from the frozen preregistration identity, so it is
#: bound to the frozen protocol and cannot be broadened by a record.
PERMITTED_SCOPE_SUFFIX = "stage3-full-matrix"


def permitted_scope(manifest: Dict[str, Any]) -> str:
    """The one exact scope permitted for Stage 3 matrix execution."""
    return f"{manifest.get('protocol_id')}:{manifest.get('protocol_version')}:{PERMITTED_SCOPE_SUFFIX}"


def verify_authorization(auth_path: Path, runner_sha: str, prereg_sha: str, seeds_sha: str,
                         manifest: Dict[str, Any], frozen_outdir: Path = DEFAULT_OUTDIR) -> Dict[str, Any]:
    """F1 + D2 + R1: the record must be external to the frozen output directory,
    addressed by an ABSOLUTE path, carry approval metadata, and match every
    pinned hash AND the one permitted scope. Any problem (missing, unreadable,
    malformed, relative, out-of-scope) fails CLOSED.

    Governance note: this function can verify that a record is *self-consistent*
    with the frozen protocol and that it names one permitted scope. It cannot
    establish that a human actually approved the operation — authorization
    provenance is a human governance decision recorded out of band. The runner
    only refuses to proceed when the record it is given does not match the
    frozen identity exactly.
    """
    raw = Path(auth_path)
    checks: List[Dict[str, Any]] = []

    def ck(name: str, ok: bool) -> None:
        checks.append({"check": name, "ok": bool(ok)})

    # D2: a relative path is rejected BEFORE resolve() — it is never silently
    # converted into an absolute path (which would make the check depend on
    # the current working directory).
    if not raw.is_absolute():
        ck("path_is_absolute", False)
        return {"ok": False, "checks": checks}
    ck("path_is_absolute", True)

    p = raw.resolve()
    pinned = {str((REPO / f).resolve()) for f in manifest.get("pinned_file_sha256", {})}
    try:
        rec = load_json(p)
        record_exists = True
    except Exception:
        rec = {}
        record_exists = False

    scope = permitted_scope(manifest)
    statement = str(rec.get("statement", ""))
    ck("record_exists", record_exists)
    ck("authorized_true", rec.get("authorized") is True)
    ck("protocol_id", rec.get("protocol_id") == manifest.get("protocol_id"))
    ck("protocol_version", rec.get("protocol_version") == manifest.get("protocol_version"))
    ck("runner_sha256", rec.get("runner_sha256") == runner_sha)
    ck("prereg_sha256", rec.get("prereg_sha256") == prereg_sha)
    ck("seed_manifest_sha256", rec.get("seed_manifest_sha256") == seeds_sha)
    ck("record_outside_frozen_outdir", frozen_outdir.resolve() not in p.parents)
    ck("record_not_a_pinned_file", str(p) not in pinned)
    ck("has_author", bool(rec.get("author")))
    ck("has_created", bool(rec.get("created")))
    ck("has_scope", bool(rec.get("scope")))
    ck("has_statement", bool(statement))
    # R1: exactly one scope, bound to the frozen preregistration identity.
    ck("scope_is_permitted_scope", rec.get("scope") == scope)
    # R1: the statement must explicitly identify the permitted operation.
    ck("statement_identifies_permitted_operation", scope in statement)
    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "permitted_scope": scope}


# --------------------------------------------------------------------------
# Plan construction (pure data; from the frozen prereg + seed manifest)
# --------------------------------------------------------------------------
def build_plan(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> Dict[str, Any]:
    alloc = seeds["stage3_allocations"]
    env_seeds: List[int] = alloc["env_seeds"]
    als_seeds: List[int] = alloc["als_torch_seeds"]
    acq = alloc["icarus_acquisition_reps"]
    return {
        "acquisition": {
            "n_reps": len(acq),
            "location_id": prereg["location_mapping"]["acquisition"]["cue"]["location_id"],
            "n_trials": prereg["location_mapping"]["acquisition"]["n_trials"],
            "reps": [{"rep": r["rep"], "trial_seeds": r["trial_seeds"]} for r in acq],
            "retention_blank_reps": alloc["icarus_retention_blank_reps"],
        },
        "task": {
            "env_seeds": env_seeds,
            "als_seeds": als_seeds,
            "conditions": ["full", "memory_disabled", "learning_disabled", "planning_disabled",
                           "random_policy", "als_only", "icarus_only", "stateless"],
            "t2_variants": ["plain", "shuffled_cue"],
            "resume": {"interrupt_after": 6},
            "perturbation": True,
            "impossible": True,
        },
        "retrieval_probe_seeds": alloc["icarus_retrieval_probe_seeds"],
        "wrongcue_innate_probe_seeds": alloc["icarus_wrongcue_innate_probe_seeds"],
    }


# --------------------------------------------------------------------------
# Runtime guards (used only inside execute, after authorization)
# --------------------------------------------------------------------------
class _GuardedIcarus:
    """Exposes only the frozen allowed entry points of the Icarus adapter."""

    def __init__(self, adapter: Any):
        self._adapter = adapter

    def __getattr__(self, name: str) -> Any:
        if name in FORBIDDEN_ICARUS_METHODS:
            raise SafetyViolation(
                f"entry point '{name}' is forbidden by the frozen protocol "
                f"(full-drive path); allowed: {sorted(ALLOWED_ICARUS_METHODS)}")
        if name not in ALLOWED_ICARUS_METHODS:
            raise SafetyViolation(f"entry point '{name}' is not in the frozen allowlist")
        return getattr(self._adapter, name)


def clopper_pearson(k: int, n: int, alpha: float = 0.05):
    def cdf(k_: int, n_: int, p: float) -> float:
        return sum(math.comb(n_, i) * p ** i * (1 - p) ** (n_ - i) for i in range(k_ + 1))
    if not (0 <= k <= n and n > 0):
        raise ValueError("require 0 <= k <= n, n > 0")
    if k == 0:
        lower = 0.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if cdf(k - 1, n, mid) > 1 - alpha / 2:
                lo = mid
            else:
                hi = mid
        lower = (lo + hi) / 2
    if k == n:
        upper = 1.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if cdf(k, n, mid) > alpha / 2:
                lo = mid
            else:
                hi = mid
        upper = (lo + hi) / 2
    return lower, upper


# --------------------------------------------------------------------------
# D1/D3/R3 — attempt construction, append-only ledger, journal evidence
# --------------------------------------------------------------------------
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_units(plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The frozen experimental units of the Stage 3 matrix."""
    units: List[Dict[str, Any]] = []
    for rep in plan["acquisition"]["reps"]:
        units.append({"kind": "acquisition", "unit_id": f"acq-rep{rep['rep']}", "rep": rep["rep"],
                      "trial_seeds": list(rep["trial_seeds"]),
                      "seeds": list(rep["trial_seeds"])})
    for condition in plan["task"]["conditions"]:
        for i, env_seed in enumerate(plan["task"]["env_seeds"]):
            units.append({"kind": "task", "unit_id": f"task-{condition}-seed{env_seed}",
                          "condition": condition, "env_seed": env_seed,
                          "seeds": [env_seed, plan["task"]["als_seeds"][i]]})
    return units


def write_views(ledger: AttemptLedger, outdir: Path, results: Dict[str, Any],
                lock: Optional[ExecutionLock] = None) -> None:
    """Write the DERIVED views (never authoritative) atomically."""
    derived = ledger.derived_units()
    atomic_write_json(outdir / "units.json", {"units": derived})
    results["units"] = derived
    results["attempts"] = {uid: ledger.attempts(uid) for uid in ledger.unit_ids()}
    if lock is not None:
        results["lock"] = lock.evidence()
    atomic_write_json(outdir / "stage3_results.json", results)


def classify_exception(exc: BaseException) -> str:
    """F2: map an unexpected runtime exception to the frozen failure taxonomy.

    The Icarus stability guard RAISES LifecycleError('stability guard fired: ...')
    (fly/api.py:399) — that is GUARD_FIRED (precedence 1), never overridden.

    R1: the classification is MESSAGE-based, not TYPE-based. A LifecycleError is
    the substrate's generic lifecycle-exception type and is raised for several
    distinct reasons (fly/api.py:268,276,278,300,399,413,607). Only the
    stability guard is a guard event; the others are lifecycle-contract
    violations — an INTEGRATION fault, not a safety-guard event. Labelling every
    LifecycleError GUARD_FIRED misreports the failure cause and corrupts the
    guard-event count, which is why the V3 execution recorded the
    'initialize() from running' restore defect as a guard event.

    The guard message is the ONLY discriminator because the raise site
    'stability guard fired' is the single source of that string in the Icarus
    repository: guard detection is therefore preserved exactly, while a
    non-guard LifecycleError is now correctly FAILED.
    """
    if "stability guard fired" in str(exc):
        return "GUARD_FIRED"
    return "FAILED"


# --------------------------------------------------------------------------
# Unit runners (called only post-authorization; factories injectable for tests)
# --------------------------------------------------------------------------
def run_acquisition_unit(unit: Dict[str, Any], adapter: Any, plan: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    """One acquisition repetition.

    R3: the steps of this unit are recorded in a real hash-chained journal
    (``journal_entries``), so the evidence can be independently verified
    against ``journal_hash`` instead of being regenerated from a bare digest.
    """
    from .journal import ExecutionJournal  # noqa: E402  (stdlib-only, lazy)
    guarded = _GuardedIcarus(adapter)
    acq = plan["acquisition"]
    loc = acq["location_id"]
    rps = plan["retrieval_probe_seeds"]
    wps = plan["wrongcue_innate_probe_seeds"]
    pre_seed = rps[unit["rep"] % len(rps)]
    post_seed = rps[(unit["rep"] + 1) % len(rps)]
    wrong_seed = wps[unit["rep"] % len(wps)]
    j = ExecutionJournal()
    j.append("icarus", "pre_probe", location=loc, seed=pre_seed)
    pre = guarded.retrieve_location(loc, seed=pre_seed)
    j.append("icarus", "acquire", location=loc, n_trials=acq["n_trials"],
             seed_base=unit["trial_seeds"][0])
    acquired = guarded.acquire_location(loc, n_trials=acq["n_trials"], seed_base=unit["trial_seeds"][0])
    j.append("icarus", "post_probe", location=loc, seed=post_seed)
    post = guarded.retrieve_location(loc, seed=post_seed)
    j.append("icarus", "wrong_cue_probe", location="L_B", seed=wrong_seed)
    wrong = guarded.retrieve_location("L_B", seed=wrong_seed)
    outcome = {
        "pre_readout_hz": pre.get("readout_hz"), "post_readout_hz": post.get("readout_hz"),
        "wrong_cue_readout_hz": wrong.get("readout_hz"), "threshold_hz": 41.5,
        "association_id": acquired.get("id"), "footprint_sha256": acquired.get("footprint_sha256"),
        "journal_entries": j.as_dicts(), "journal_hash": j.head_hash(),
    }
    if acquired.get("guard_fired"):
        j.append("icarus", "guard_fired", location=loc)
        outcome["journal_entries"] = j.as_dicts()
        outcome["journal_hash"] = j.head_hash()
        return "GUARD_FIRED", outcome
    ok = bool(post.get("retrieved")) and pre.get("readout_hz", 0) == 0.0 and not wrong.get("retrieved")
    return ("COMPLETED" if ok else "FAILED"), outcome


def run_task_unit(unit: Dict[str, Any], factories: Dict[str, Any], condition: str) -> tuple[str, Dict[str, Any]]:
    from .coordinator import Coordinator, LoopConfig  # noqa: E402  (lazy, post-authorization)
    from .environment import GridFetchEnv  # noqa: E402
    from .evaluation import score_episode  # noqa: E402
    from .experiment import RandomPolicyCoordinator  # noqa: E402

    env = GridFetchEnv(seed=unit["env_seed"])
    # the ALS seed comes from the UNIT RECORD (seeds[1]), never from iterator
    # order — a resumed unit in a new process must get exactly its recorded seed
    wm = factories["als"](seed=unit["seeds"][1]) if condition != "stateless" else None
    am = _GuardedIcarus(factories["icarus"]()) if condition not in ("stateless", "memory_disabled") else None
    config = LoopConfig(
        als_enabled=condition not in ("stateless", "icarus_only"),
        icarus_enabled=condition not in ("stateless", "als_only"),
        memory_enabled=condition != "memory_disabled",
        learning_enabled=condition != "learning_disabled",
        planning_enabled=condition != "planning_disabled",
    )
    cls = RandomPolicyCoordinator if condition == "random_policy" else Coordinator
    coord = cls(env=env, working_memory=wm, associative_memory=am, config=config,
                episode_id=unit["unit_id"])
    coord.run()
    score = score_episode(coord.env, coord.journal)
    score["replans"] = coord.state.replans
    # R3: persist the coordinator's actual hash-chained journal entries, not
    # only a digest, so the evidence is independently verifiable.
    score["journal_entries"] = coord.journal.as_dicts()
    score["journal_hash"] = coord.journal.head_hash()
    ok = bool(score.get("objective_complete")) and not coord.env.reported_failure
    return ("COMPLETED" if ok else "FAILED"), score


# --------------------------------------------------------------------------
# F2/F3/F4 — execute with per-unit containment, atomic checkpoints, provenance
# --------------------------------------------------------------------------
def _attempt_journal(attempt_id: str, unit_id: str, u: Dict[str, Any],
                     attempt_index: int, adapter_instance_id: str,
                     resumes_attempt_id: Optional[str], provenance: Dict[str, str]):
    """A real hash-chained journal for one attempt (R3)."""
    from .journal import ExecutionJournal
    j = ExecutionJournal()
    j.append("runner", "attempt_start", attempt_id=attempt_id, unit_id=unit_id,
             unit_kind=u["kind"], attempt_index=attempt_index, seeds=u["seeds"],
             adapter_instance_id=adapter_instance_id,
             resumes_attempt_id=resumes_attempt_id,
             protocol_sha256=provenance.get("protocol_sha256"),
             runner_sha256=provenance.get("runner_sha256"),
             seed_manifest_sha256=provenance.get("seed_manifest_sha256"))
    return j


def _subsystem_journal(outcome: Dict[str, Any], attempt_id: str) -> Optional[Dict[str, Any]]:
    """Extract + verify the subsystem's own journal entries, if it reported any."""
    entries = outcome.get("journal_entries")
    if not entries:
        return None
    block = journal_block(entries)
    if not verify_journal_block(block):
        raise ValueError("subsystem journal entries failed chain verification")
    return block


def execute(plan: Dict[str, Any], prereg: Dict[str, Any], outdir: Path,
            provenance: Dict[str, str], resume: bool = False,
            factories: Optional[Dict[str, Any]] = None,
            lock: Optional[ExecutionLock] = None,
            lock_dir: Optional[Path] = None) -> int:
    """Reachable ONLY after preflight + authorization + the exclusive namespace
    lock. Heavy imports are lazy and happen after the lock is held.

    D1: the lock is taken before any substrate import, adapter construction or
        acquisition, and is held through checkpointing, aggregation and
        finalization. A second process for the same namespace fails closed.
    D3: attempts are appended to an immutable ledger; unit status is derived
        from the complete attempt history; resumed attempts are new attempts
        with fresh adapters and preserved seeds.
    R3: every attempt carries verifiable, persisted journal evidence.
    """
    outdir = Path(outdir)
    ns = namespace_id(provenance.get("protocol_id", ""),
                      provenance.get("protocol_sha256", ""),
                      provenance.get("seed_manifest_sha256", ""))
    owns_lock = lock is None
    if lock is None:
        lock = ExecutionLock(Path(lock_dir) if lock_dir else default_lock_dir(REPO), ns)
        if not lock.acquire(provenance.get("runner_sha256", "")):
            print(f"LOCK_REFUSED — execution namespace {ns} is owned by another process "
                  f"({lock.last_error}); refusing to execute before any substrate import")
            return 6
    try:
        rc = _execute_locked(plan, prereg, outdir, provenance, resume, factories, lock)
    finally:
        if owns_lock:
            lock.release()
            _finalize_lock_evidence(outdir, lock)
    return rc


def _finalize_lock_evidence(outdir: Path, lock: ExecutionLock) -> None:
    """Record the release event in the execution evidence (best effort)."""
    results_path = Path(outdir) / "stage3_results.json"
    if not results_path.exists():
        return
    try:
        data = load_json(results_path)
        data["lock"] = lock.evidence()
        atomic_write_json(results_path, data)
    except Exception as exc:
        print(f"LOCK_EVIDENCE_WRITE_FAILED — {type(exc).__name__}: {exc}")


def _execute_locked(plan: Dict[str, Any], prereg: Dict[str, Any], outdir: Path,
                    provenance: Dict[str, str], resume: bool,
                    factories: Optional[Dict[str, Any]], lock: ExecutionLock) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    ledger = AttemptLedger(outdir / "attempts.jsonl")
    try:
        ledger.load()
    except CorruptAttemptHistory as e:
        print(f"CORRUPT_ATTEMPT_HISTORY — refusing to run: {e}")
        return 5

    if factories is None:
        from .real_als import RealALSWorkingMemory  # noqa: E402  (imports torch — lazy)
        from .real_icarus import RealIcarusAssociativeMemory  # noqa: E402
        factories = {
            "icarus": RealIcarusAssociativeMemory,  # fresh instance per unit/attempt
            "als": lambda seed: RealALSWorkingMemory(seed=int(seed)),  # seed from the unit record
        }

    units = build_units(plan)
    results: Dict[str, Any] = {"header": dict(provenance), "units": {}, "attempts": {},
                                "lock": lock.evidence()}
    derived = ledger.derived_units()

    # F3/D3: units already finished are derived from the history and NEVER re-run
    for u in units:
        st = ledger.unit_status(u["unit_id"])
        if st in ("COMPLETED", "GUARD_FIRED", "FAILED", "EXCLUDED"):
            results["units"][u["unit_id"]] = derived.get(u["unit_id"], {})
    open_units = [u for u in units
                  if (st := ledger.unit_status(u["unit_id"])) in ("RUNNING", "INTERRUPTED")]
    if open_units and not resume:
        print("PARTIAL_RUN_DETECTED — open units present; re-run requires explicit --resume:")
        for u in open_units:
            print(f"  {u['unit_id']} status={ledger.unit_status(u['unit_id'])}")
        return 4

    adapter_counter = 0
    for u in units:
        uid = u["unit_id"]
        st = ledger.unit_status(uid)
        if st in ("COMPLETED", "GUARD_FIRED", "FAILED", "EXCLUDED"):
            continue  # already finished: skip — no duplicate acquisition
        existing = ledger.attempts(uid)
        if existing and st in ("RUNNING", "INTERRUPTED"):
            # F3/D3: resumed incomplete unit — a NEW attempt with a fresh
            # adapter, never a silent reacquisition under the same identity.
            if len(existing) >= MAX_ATTEMPTS_PER_UNIT:
                excl_journal = _attempt_journal(existing[-1]["attempt_id"], uid, u,
                                                len(existing), "none", existing[-1]["attempt_id"],
                                                provenance)
                excl_journal.append("runner", "attempt_excluded", attempt_id=existing[-1]["attempt_id"],
                                     unit_id=uid,
                                     reason="max resume attempts reached; substrate history uncertain")
                ledger.append({
                    "event": "attempt_excluded", "attempt_id": existing[-1]["attempt_id"],
                    "unit_id": uid, "status": "EXCLUDED", "attempt_index": len(existing),
                    "reason": "max resume attempts reached; substrate history uncertain",
                    "journal": journal_block(excl_journal.as_dicts()),
                    "excluded_at": _now_iso()})
                write_views(ledger, outdir, results, lock)
                continue
        attempt_index = len(existing)
        attempt_id = f"{uid}.r{attempt_index}"
        resumes_attempt_id = existing[-1]["attempt_id"] if existing else None
        adapter_counter += 1
        adapter = factories["icarus"]()  # FRESH instance per attempt (frozen rule)
        adapter_instance_id = f"icarus#{adapter_counter}@{id(adapter)}"

        journal = _attempt_journal(attempt_id, uid, u, attempt_index,
                                   adapter_instance_id, resumes_attempt_id, provenance)
        begin = {"event": "attempt_begin", "attempt_id": attempt_id, "unit_id": uid,
                 "kind": u["kind"], "attempt_index": attempt_index, "seeds": u["seeds"],
                 "adapter_instance_id": adapter_instance_id,
                 "resumes_attempt_id": resumes_attempt_id,
                 "started_at": _now_iso(), "status": "RUNNING"}
        begin.update(provenance)
        ledger.append(begin)

        try:
            if u["kind"] == "acquisition":
                status, outcome = run_acquisition_unit(u, adapter, plan)
            else:
                status, outcome = run_task_unit(u, factories, u["condition"])
        except KeyboardInterrupt:
            journal.append("runner", "attempt_interrupted", attempt_id=attempt_id, unit_id=uid)
            outcome = {"attempt_id": attempt_id, "reason": "process interrupted"}
            outcome["journal_hash"] = journal.head_hash()
            ledger.append({
                "event": "attempt_end", "attempt_id": attempt_id, "unit_id": uid,
                "status": "INTERRUPTED", "outcome": outcome,
                "journal": journal_block(journal.as_dicts(), complete=False),
                "finished_at": _now_iso()})
            write_views(ledger, outdir, results, lock)
            print(f"INTERRUPTED at {attempt_id}; unit marked INTERRUPTED (never COMPLETED); "
                  f"evidence flushed")
            return 130
        except Exception as e:
            status = classify_exception(e)  # F2: guard raise -> GUARD_FIRED, recorded
            journal.append("runner", "attempt_exception", attempt_id=attempt_id, unit_id=uid,
                           error=f"{type(e).__name__}: {e}")
            outcome = {"attempt_id": attempt_id, "error": f"{type(e).__name__}: {e}"}

        subsystem = None
        try:
            subsystem = _subsystem_journal(outcome, attempt_id)
        except ValueError as exc:
            status = "FAILED"
            outcome = {"attempt_id": attempt_id,
                       "error": f"journal integrity failure: {exc}"}
            journal.append("runner", "journal_integrity_failure", attempt_id=attempt_id,
                           unit_id=uid, error=str(exc))
        journal.append("runner", "attempt_end", attempt_id=attempt_id, unit_id=uid, status=status)
        outcome = dict(outcome)
        outcome["journal_hash"] = journal.head_hash()
        end = {"event": "attempt_end", "attempt_id": attempt_id, "unit_id": uid,
               "status": status, "outcome": outcome,
               "journal": journal_block(journal.as_dicts()),
               "finished_at": _now_iso()}
        if subsystem is not None:
            end["subsystem_journal"] = subsystem
        ledger.append(end)
        write_views(ledger, outdir, results, lock)  # F4: incremental + atomic

    derived = ledger.derived_units()
    n_ok = sum(1 for r in derived.values() if r.get("status") == "COMPLETED")
    n_guard = sum(1 for r in derived.values() if r.get("status") == "GUARD_FIRED")
    print(f"EXECUTION_COMPLETE units={len(derived)} completed={n_ok} guard_fired={n_guard}")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="M1 Stage 3 Gate 2 runner (frozen protocol; execution requires authorization)")
    ap.add_argument("--prereg", default=str(DEFAULT_PREREG))
    ap.add_argument("--expect-prereg-sha256", default=None)
    ap.add_argument("--seeds", default=str(DEFAULT_SEEDS))
    ap.add_argument("--out", default=str(DEFAULT_OUTDIR / "execution"))
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--authorization", default=None,
                    help="Gate 2 authorization record (external to the frozen outdir, hash-pinned, with approval metadata); required for execution")
    ap.add_argument("--resume", action="store_true",
                    help="explicitly re-attempt units logged INTERRUPTED (fresh adapter, new attempt id)")
    ap.add_argument("--preflight-only", action="store_true",
                    help="verify hashes and report; never loads substrates, never executes")
    args = ap.parse_args(argv)

    pre = preflight(Path(args.prereg), args.expect_prereg_sha256, Path(args.seeds), Path(args.manifest))
    for c in pre["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (f" [{c['detail']}]" if c["detail"] and not c["ok"] else ""))
    if not pre["ok"]:
        print("PREFLIGHT_FAILED — terminating before any substrate load or acquisition")
        return 2

    runner_sha = sha256_file(Path(__file__))
    if args.preflight_only:
        auth_note = "authorization record not required for preflight-only"
        if args.authorization:
            a = verify_authorization(Path(args.authorization), runner_sha, pre["prereg_sha256"],
                                     pre["seeds_sha256"], pre["manifest"])
            auth_note = f"authorization record verified ok={a['ok']}"
        print(f"PREFLIGHT_OK prereg_sha256={pre['prereg_sha256']} runner_sha256={runner_sha} ({auth_note}); no execution performed")
        return 0

    if not args.authorization:
        print("NOT_AUTHORIZED — no Gate 2 authorization record supplied; terminating before any substrate load or acquisition")
        return 3
    auth = verify_authorization(Path(args.authorization), runner_sha, pre["prereg_sha256"],
                                pre["seeds_sha256"], pre["manifest"])
    for c in auth["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + "auth:" + c["check"])
    if not auth["ok"]:
        print("AUTHORIZATION_VERIFICATION_FAILED — terminating before any acquisition")
        return 3

    plan = build_plan(pre["prereg"], pre["seeds"])
    provenance = {"protocol_id": pre["prereg"]["protocol_id"],
                  "protocol_sha256": pre["prereg_sha256"],
                  "seed_manifest_sha256": pre["seeds_sha256"],
                  "runner_sha256": runner_sha}
    # D1: the exclusive namespace lock is taken BEFORE any substrate import,
    # adapter construction or acquisition, and is held through checkpointing,
    # aggregation and finalization. The namespace is derived from the frozen
    # protocol identity, so an alternative --out path or authorization file
    # cannot bypass protection for the same experimental namespace.
    ns = namespace_id(provenance["protocol_id"], provenance["protocol_sha256"],
                      provenance["seed_manifest_sha256"])
    lock = ExecutionLock(default_lock_dir(REPO), ns)
    if not lock.acquire(runner_sha):
        print(f"LOCK_REFUSED — execution namespace {ns} is owned by another process "
              f"({lock.last_error}); no substrate was imported and no acquisition was performed")
        return 6
    try:
        print(f"AUTHORIZED — executing frozen protocol {pre['prereg']['protocol_id']} "
              f"v{pre['prereg']['protocol_version']} (lock namespace {ns})")
        return execute(plan, pre["prereg"], Path(args.out), provenance, resume=args.resume,
                       lock=lock)
    finally:
        lock.release()
        _finalize_lock_evidence(Path(args.out), lock)


if __name__ == "__main__":
    raise SystemExit(main())
