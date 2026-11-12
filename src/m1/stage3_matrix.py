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
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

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


def verify_authorization(auth_path: Path, runner_sha: str, prereg_sha: str, seeds_sha: str,
                         manifest: Dict[str, Any], frozen_outdir: Path = DEFAULT_OUTDIR) -> Dict[str, Any]:
    """F1: the record must be external to the frozen output directory, carry
    approval metadata, and match every pinned hash. Any problem (including a
    missing/unreadable record) fails CLOSED."""
    p = Path(auth_path).resolve()
    pinned = {str((REPO / f).resolve()) for f in manifest.get("pinned_file_sha256", {})}
    try:
        rec = load_json(p)
        record_exists = True
    except Exception:
        rec = {}
        record_exists = False
    checks = [
        ("record_exists", record_exists),
        ("authorized_true", rec.get("authorized") is True),
        ("protocol_id", rec.get("protocol_id") == manifest.get("protocol_id")),
        ("runner_sha256", rec.get("runner_sha256") == runner_sha),
        ("prereg_sha256", rec.get("prereg_sha256") == prereg_sha),
        ("seed_manifest_sha256", rec.get("seed_manifest_sha256") == seeds_sha),
        ("record_outside_frozen_outdir", frozen_outdir.resolve() not in p.parents),
        ("record_not_a_pinned_file", str(p) not in pinned),
        ("has_author", bool(rec.get("author"))),
        ("has_created", bool(rec.get("created"))),
        ("has_scope", bool(rec.get("scope"))),
        ("has_statement", bool(rec.get("statement"))),
    ]
    return {"ok": all(ok for _, ok in checks), "record_path": str(p),
            "checks": [{"check": n, "ok": bool(ok)} for n, ok in checks]}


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
# F3 — atomic per-unit checkpoint log with explicit state machine
# --------------------------------------------------------------------------
class UnitLog:
    """Unit ledger with atomic (tmp + os.replace) writes on every transition,
    so a killed process never leaves a half-written log and never leaves a
    RUNNING unit that could be mistaken for COMPLETED."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.units: Dict[str, Dict[str, Any]] = {}

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.units = data.get("units", {})
        except Exception as e:
            raise CorruptUnitLog(f"unit log unreadable: {e}") from e

    def save(self) -> None:
        atomic_write_json(self.path, {"units": self.units})

    def begin(self, rec: Dict[str, Any]) -> None:
        rec = dict(rec)
        rec["status"] = "RUNNING"
        self.units[rec["unit_id"]] = rec
        self.save()

    def finish(self, unit_id: str, status: str, outcome: Dict[str, Any]) -> Dict[str, Any]:
        rec = self.units[unit_id]
        rec["status"] = status
        rec["outcome"] = outcome
        rec["finished"] = True
        self.save()
        return rec


def classify_exception(exc: BaseException) -> str:
    """F2: map an unexpected runtime exception to the frozen failure taxonomy.
    The Icarus stability guard RAISES LifecycleError('stability guard fired: ...')
    (fly/api.py:399) — that is GUARD_FIRED (precedence 1), never overridden."""
    if "stability guard fired" in str(exc) or type(exc).__name__ == "LifecycleError":
        return "GUARD_FIRED"
    return "FAILED"


# --------------------------------------------------------------------------
# Unit runners (called only post-authorization; factories injectable for tests)
# --------------------------------------------------------------------------
def run_acquisition_unit(unit: Dict[str, Any], adapter: Any, plan: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    guarded = _GuardedIcarus(adapter)
    acq = plan["acquisition"]
    loc = acq["location_id"]
    rps = plan["retrieval_probe_seeds"]
    wps = plan["wrongcue_innate_probe_seeds"]
    pre_seed = rps[unit["rep"] % len(rps)]
    post_seed = rps[(unit["rep"] + 1) % len(rps)]
    wrong_seed = wps[unit["rep"] % len(wps)]
    pre = guarded.retrieve_location(loc, seed=pre_seed)
    acquired = guarded.acquire_location(loc, n_trials=acq["n_trials"], seed_base=unit["trial_seeds"][0])
    post = guarded.retrieve_location(loc, seed=post_seed)
    wrong = guarded.retrieve_location("L_B", seed=wrong_seed)
    events = [{"event": e, "seed": s} for e, s in
              [("pre_probe", pre_seed), ("acquire", unit["trial_seeds"][0]),
               ("post_probe", post_seed), ("wrong_cue", wrong_seed)]]
    outcome = {
        "pre_readout_hz": pre.get("readout_hz"), "post_readout_hz": post.get("readout_hz"),
        "wrong_cue_readout_hz": wrong.get("readout_hz"), "threshold_hz": 41.5,
        "association_id": acquired.get("id"), "footprint_sha256": acquired.get("footprint_sha256"),
        "journal_hash": sha256_json(events),
    }
    if acquired.get("guard_fired"):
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
    score["journal_hash"] = sha256_json(coord.journal.as_dicts())
    ok = bool(score.get("objective_complete")) and not coord.env.reported_failure
    return ("COMPLETED" if ok else "FAILED"), score


# --------------------------------------------------------------------------
# F2/F3/F4 — execute with per-unit containment, atomic checkpoints, provenance
# --------------------------------------------------------------------------
def execute(plan: Dict[str, Any], prereg: Dict[str, Any], outdir: Path,
            provenance: Dict[str, str], resume: bool = False,
            factories: Optional[Dict[str, Any]] = None) -> int:
    """Reachable ONLY after preflight + authorization. Heavy imports are lazy."""
    outdir.mkdir(parents=True, exist_ok=True)
    log = UnitLog(outdir / "units.json")
    try:
        log.load()
    except CorruptUnitLog as e:
        print(f"CORRUPT_UNIT_LOG — refusing to run: {e}")
        return 5

    if factories is None:
        from .real_als import RealALSWorkingMemory  # noqa: E402  (imports torch — lazy)
        from .real_icarus import RealIcarusAssociativeMemory  # noqa: E402
        factories = {
            "icarus": RealIcarusAssociativeMemory,  # fresh instance per unit/attempt
            "als": lambda seed: RealALSWorkingMemory(seed=int(seed)),  # seed from the unit record
        }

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

    results: Dict[str, Any] = {"header": dict(provenance), "units": {}}
    adapter_counter = 0

    # F3: completed units are loaded into results and NEVER re-run
    for u in units:
        prior = log.units.get(u["unit_id"])
        if prior and prior.get("status") in UNIT_FINAL:
            results["units"][u["unit_id"]] = prior
    open_units = [u for u in units if (p := log.units.get(u["unit_id"])) and p.get("status") in UNIT_OPEN]
    if open_units and not resume:
        print("PARTIAL_RUN_DETECTED — open units present; re-run requires explicit --resume:")
        for u in open_units:
            print(f"  {u['unit_id']} status={log.units[u['unit_id']]['status']}")
        return 4

    for u in units:
        uid = u["unit_id"]
        prior = log.units.get(uid)
        if prior and prior.get("status") in UNIT_FINAL:
            continue  # already finished: skip — no duplicate acquisition
        attempts = prior["attempts"] if prior else 0
        if prior and prior.get("status") in UNIT_OPEN:
            # F3: resumed incomplete unit — fresh adapter, NEW attempt id,
            # never silently reacquired under the same identity
            if attempts + 1 >= MAX_ATTEMPTS_PER_UNIT:
                rec = log.finish(uid, "EXCLUDED", {"reason": "max resume attempts reached; substrate history uncertain"})
                results["units"][uid] = rec
                continue
            attempts += 1
        attempt_id = f"{uid}.r{attempts}"
        adapter_counter += 1
        adapter = factories["icarus"]()  # FRESH instance per attempt (frozen rule)
        base_rec = {"unit_id": uid, "attempt_id": attempt_id, "kind": u["kind"], "seeds": u["seeds"],
                    "attempts": attempts, "adapter_instance_id": f"icarus#{adapter_counter}@{id(adapter)}",
                    **provenance}
        if u["kind"] == "task":
            base_rec["condition"] = u["condition"]
            base_rec["env_seed"] = u["env_seed"]
        log.begin(base_rec)
        try:
            if u["kind"] == "acquisition":
                status, outcome = run_acquisition_unit(u, adapter, plan)
            else:
                status, outcome = run_task_unit(u, factories, u["condition"])
        except KeyboardInterrupt:
            log.finish(uid, "INTERRUPTED", {"attempt_id": attempt_id, "reason": "process interrupted"})
            results["units"][uid] = log.units[uid]
            atomic_write_json(outdir / "stage3_results.json", results)
            print(f"INTERRUPTED at {attempt_id}; unit marked INTERRUPTED (never COMPLETED); evidence flushed")
            return 130
        except Exception as e:
            status = classify_exception(e)  # F2: guard raise -> GUARD_FIRED, recorded
            outcome = {"attempt_id": attempt_id, "error": f"{type(e).__name__}: {e}",
                       "journal_hash": sha256_json([{"event": "exception", "error": str(e)}])}
        rec = log.finish(uid, status, outcome)
        results["units"][uid] = rec
        atomic_write_json(outdir / "stage3_results.json", results)  # F4: incremental + atomic

    n_ok = sum(1 for r in results["units"].values() if r.get("status") == "COMPLETED")
    n_guard = sum(1 for r in results["units"].values() if r.get("status") == "GUARD_FIRED")
    print(f"EXECUTION_COMPLETE units={len(results['units'])} completed={n_ok} guard_fired={n_guard}")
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
    print(f"AUTHORIZED — executing frozen protocol {pre['prereg']['protocol_id']} v{pre['prereg']['protocol_version']}")
    return execute(plan, pre["prereg"], Path(args.out), provenance, resume=args.resume)


if __name__ == "__main__":
    raise SystemExit(main())
