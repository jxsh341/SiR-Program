"""M1 Stage 3 Gate 2 v2 runner — protocol M1-STAGE3-GATE2 v2.0.0.

PREPARED, NOT AUTHORIZED, NOT EXECUTED (until an authorization record that
matches the frozen v2 package is supplied).

This runner supersedes ``src/m1/stage3_matrix.py`` (v1) for EXECUTION ONLY.
The v1 package (``results/m1_stage3/``) and its 2026-11-12 execution verdict
are immutable and are never rewritten here.

What v2 fixes (WP6-A / WP6-B / WP6-C):

* WP6-A — the acquisition path is the CHARACTERIZED one: the 2-body GNG521 cue
  population plus the ``sugar_R`` 17-body drive at 200 Hz (the ICA-M01-1 recipe
  that ran guard-silent and retrieved at 84 Hz). The cue is never broadened to
  the whole ``sugar_R`` population (that configuration trips the 150,000-spike
  guard). The guard stays ABSOLUTE; per-trial spike counts are recorded.
* WP6-B — the coordinator's required operations and the guarded adapter now
  agree: ``present_cue`` is permitted (read-only probe path: cue alone, no
  drive, no plasticity — fly/api.py:430-441), and the coordinator's in-episode
  ``acquire`` is permitted ONLY through the characterized per-cue path
  (``guarded_acquire`` below). Unrestricted acquisition and erasure remain
  refused.
* WP6-C — every protocol element is materialised as an experimental unit:
  T1->T2 cross-session retrieval, shuffled-cue / memory-disabled /
  observation-only / learning-disabled controls, perturbation probes,
  retention blanks, before/after probes, cross-process resume twin pairs, the
  impossible variant, and an integrated E2E run with comparison arms.

Safety order (unchanged from v1, all findings still enforced):
  1. preflight_v2(): recompute the sha256 of every freeze-pinned file, verify
     --expect-prereg-sha256 and the seed manifest hash, verify the frozen
     authorization flags are still false, and verify the v1 package is still
     byte-identical. ANY failure -> exit 2, nothing acquired, no substrate
     imported.
  2. --preflight-only: report and stop.
  3. Execution requires an external authorization record whose runner /
     preregistration / seed-manifest hashes and single permitted scope match
     the frozen v2 manifest. ANY mismatch -> exit 3.
  4. The exclusive namespace lock is taken before any substrate import.
  5. Only then are torch / fly / src.m1.real_* imported and the matrix run.

Runtime safety inside execution:
  - a FRESH adapter instance per experimental unit (frozen independence rule);
  - V2GuardedIcarus exposes only the permitted entry points and validates the
    arguments of the one conditional one (``acquire``);
  - guard events have absolute precedence in scoring;
  - attempts are appended to an immutable ledger; unit status is derived from
    the complete history; results are written atomically after every unit.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .attempt_ledger import (AttemptLedger, CorruptAttemptHistory, FINAL_STATUSES, OPEN_STATUSES,
                             journal_block, verify_journal_block)
from .stage3_lock import ExecutionLock, default_lock_dir, namespace_id
from .stage3_matrix import (MAX_ATTEMPTS_PER_UNIT, atomic_write_json, classify_exception,
                            clopper_pearson, load_json, permitted_scope, sha256_file, sha256_json,
                            verify_authorization)

REPO = Path(__file__).resolve().parents[2]
V2_OUTDIR = REPO / "results" / "m1_stage3_v2"
DEFAULT_MANIFEST = V2_OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json"
DEFAULT_PREREG = V2_OUTDIR / "preregistration.json"
DEFAULT_SEEDS = V2_OUTDIR / "seed_manifest.json"
DEFAULT_OUT = V2_OUTDIR / "execution"

#: the acquired location (the one characterized cue of the v2 protocol)
ACQUIRED_LOC = "L_A"
#: the location the SHUFFLED-CUE control binds instead (the binding is
#: shuffled: the memory holds a different location than the world)
SHUFFLED_LOC = "L_C"
#: the wrong-cue probe target
WRONG_CUE_LOC = "L_B"
#: the coordinator's cue symbol
RESOURCE_SYMBOL = "resource_location"
N_TRIALS = 20
TRIAL_DURATION_MS = 1000.0
INTERRUPT_AFTER = 6

#: v2 allowlist — the entry points the runner may call on the Icarus adapter.
ALLOWED_ICARUS_METHODS_V2 = {
    "acquire_location", "retrieve_location", "present_cue", "probe",
    "location_of", "snapshot", "restore", "blank_trials",
}
#: v2 denylist — never callable.
FORBIDDEN_ICARUS_METHODS_V2 = {"erase"}

#: the task-unit families of the v2 matrix (each with its protocol role)
TASK_FAMILIES = [
    "t1t2",                   # A: T1 acquisition -> T2 cue-only retrieval
    "t1t2-shuffled-cue",      # A control: the binding is shuffled
    "t1t2-memory-disabled",   # A control: no associative memory in T2
    "t1t2-observation-only",  # A control: empty memory, location not observable
    "chain",                  # B: dependency chain with substrates in the loop
    "perturbation",           # B: lose-key probe, the later action must change
    "obstacle",               # C: controlled obstacle, replan in [1,3]
    "planning-disabled",      # B/C control: greedy planning
    "random-policy",          # B control: random policy
    "learning-disabled",      # D control: plasticity disarmed -> no association
    "impossible",             # E: GOAL_UNREACHABLE + reachable same-seed control
    "resume-twin",            # E: kill at an action boundary, resume in a NEW process
    "restart-from-scratch",   # E control: no checkpoint -> the episode cannot recover
    "e2e",                    # E2E: all criteria in ONE integrated run
    "e2e-als-only",           # E2E comparison arm
    "e2e-icarus-only",        # E2E comparison arm
    "e2e-stateless",          # E2E comparison arm
]

UNIT_FINAL = {"COMPLETED", "GUARD_FIRED", "FAILED", "EXCLUDED"}
UNIT_OPEN = {"RUNNING", "INTERRUPTED"}
MAX_ATTEMPTS_PER_UNIT = 2


class SafetyViolation(RuntimeError):
    """Raised when execution attempts anything outside the frozen v2 protocol."""


class V2GuardedIcarus:
    """The v2 safety wrapper around the real Icarus adapter.

    * the read-only probe path (``present_cue``) is PERMITTED — the frozen
      coordinator calls it on every step when an associative memory is
      attached, and it stimulates the cue alone (no drive, no plasticity);
    * ``acquire`` is permitted ONLY through the characterized per-cue path
      (``guarded_acquire`` below): the resource-location binding with the
      2-body location cue and the characterized drive, at most 20 trials.
      Every other acquire is refused as unrestricted acquisition;
    * ``erase`` is never permitted.
    """

    def __init__(self, adapter: Any, n_trials: int = N_TRIALS):
        self._adapter = adapter
        self._n_trials = int(n_trials)
        self.acquire_calls: List[Dict[str, Any]] = []

    # -- the conditional entry point -------------------------------------
    def guarded_acquire(self, cue: str, drive: Dict[str, Any], n_trials: int,
                        seed_base: int) -> Dict[str, Any]:
        """The ONLY permitted acquire: the resource-location binding, routed
        through the characterized per-cue acquisition path."""
        from . import location_mapping as lm

        if cue != RESOURCE_SYMBOL:
            raise SafetyViolation(
                f"acquire(cue={cue!r}) is outside the guarded_acquire_rule: only the "
                f"resource-location binding ({RESOURCE_SYMBOL!r}) may be acquired")
        if not isinstance(drive, dict) or drive.get("kind") != "resource_location":
            raise SafetyViolation(
                f"acquire drive {drive!r} is outside the guarded_acquire_rule "
                "(only kind='resource_location' is permitted)")
        value = drive.get("value")
        if not (isinstance(value, (list, tuple)) and len(value) == 2):
            raise SafetyViolation(
                f"acquire drive value {value!r} is not a grid cell; the guarded rule "
                "requires the resource cell so the cue can be resolved")
        n = int(n_trials or 0)
        if n < 1 or n > self._n_trials:
            raise SafetyViolation(
                f"acquire n_trials={n} outside the guarded rule (1..{self._n_trials})")
        location_id = lm.location_id_for_cell(int(value[0]), int(value[1]))
        out = self._adapter.acquire_location(
            location_id, n_trials=n, seed_base=int(seed_base), duration_ms=TRIAL_DURATION_MS)
        self.acquire_calls.append({
            "location_id": location_id, "n_trials": n, "seed_base": int(seed_base),
            "max_trial_spikes": out.get("max_trial_spikes"),
            "spike_budget_per_trial": out.get("spike_budget_per_trial"),
            "footprint_sha256": out.get("footprint_sha256"),
        })
        return out

    def probe(self, cue: str) -> Dict[str, Any]:
        """The coordinator's pre/post learning probe.

        For the resource symbol this is the READ-ONLY sweep of the four
        location cues (no drive, no plasticity); for a location cue it is the
        substrate's own cue-alone probe.
        """
        from . import location_mapping as lm

        if cue == RESOURCE_SYMBOL:
            best = 0.0
            n_assoc = 0
            weight_hash = None
            for location_id in lm.LOCATION_IDS:
                res = self._adapter.retrieve_location(location_id, seed=0)
                best = max(best, float(res.get("readout_hz") or 0.0))
                n_assoc += int(res.get("association_registered") is True)
                weight_hash = res.get("weight_hash") or weight_hash
            return {
                "cue": cue, "mode": "resource_symbol_sweep", "readout_hz": best,
                "n_associations": n_assoc, "retrieved": bool(best >= lm.RETRIEVAL_THRESHOLD_HZ
                                                             and n_assoc > 0),
                "weight_hash": weight_hash, "confidence": min(1.0, best / lm.RETRIEVAL_THRESHOLD_HZ),
            }
        return self._adapter.probe(cue)

    def __getattr__(self, name: str) -> Any:
        if name in FORBIDDEN_ICARUS_METHODS_V2:
            raise SafetyViolation(
                f"entry point '{name}' is forbidden by the frozen v2 protocol; "
                f"allowed: {sorted(ALLOWED_ICARUS_METHODS_V2)}")
        if name == "acquire":
            return self.guarded_acquire
        if name not in ALLOWED_ICARUS_METHODS_V2:
            raise SafetyViolation(f"entry point '{name}' is not in the frozen v2 allowlist")
        return getattr(self._adapter, name)


# --------------------------------------------------------------------------
# JSON-safe checkpoint payloads (torch tensors / numpy arrays)
# --------------------------------------------------------------------------
def _is_tensor(obj: Any) -> bool:
    return type(obj).__module__.split(".")[0] == "torch" and hasattr(obj, "detach")


def _is_ndarray(obj: Any) -> bool:
    return type(obj).__module__.split(".")[0] == "numpy" and hasattr(obj, "tolist") \
        and not isinstance(obj, (list, tuple, str, dict))


def json_safe(obj: Any) -> Any:
    """Convert tensors/arrays into tagged, JSON-serialisable structures."""
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if _is_tensor(obj):
        return {"__tensor__": obj.detach().cpu().tolist(), "dtype": str(obj.dtype)}
    if _is_ndarray(obj):
        return {"__ndarray__": obj.tolist(), "dtype": str(obj.dtype)}
    return obj


def json_revive(obj: Any) -> Any:
    """The inverse of :func:`json_safe`."""
    if isinstance(obj, dict):
        if set(obj.keys()) == {"__tensor__", "dtype"}:
            import torch

            return torch.tensor(obj["__tensor__"],
                               dtype=getattr(torch, str(obj["dtype"]).split(".")[-1]))
        if set(obj.keys()) == {"__ndarray__", "dtype"}:
            import numpy as np

            return np.array(obj["__ndarray__"], dtype=np.dtype(obj["dtype"]))
        return {k: json_revive(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [json_revive(v) for v in obj]
    return obj


def write_json_exact(path: Path, obj: Any) -> None:
    """Atomic write of an EXACT json payload (no `default=str` coercion)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, indent=1), encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# Preflight — pure file/hash verification. No project or substrate imports.
# --------------------------------------------------------------------------
def preflight_v2(prereg_path: Path, expect_prereg_sha: Optional[str], seeds_path: Path,
                 manifest_path: Path, root: Path = REPO) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)})

    manifest = load_json(manifest_path)
    prereg = load_json(prereg_path)
    seeds = load_json(seeds_path)

    ck("manifest_is_v2_frozen_record", manifest.get("record") == "FROZEN_PROTOCOL_MANIFEST_V2")
    ck("protocol_id_is_v2", manifest.get("protocol_id") == prereg.get("protocol_id") == "M1-STAGE3-GATE2")
    ck("protocol_version_is_2_0_0", manifest.get("protocol_version") == prereg.get("protocol_version") == "2.0.0")
    for f, expected in manifest.get("pinned_file_sha256", {}).items():
        actual = sha256_file(root / f)
        ck(f"pinned:{f}", actual == expected, f"expected={expected[:12]} actual={actual[:12]}")
    prereg_sha = sha256_file(prereg_path)
    seeds_sha = sha256_file(seeds_path)
    if expect_prereg_sha:
        ck("expect_prereg_sha_matches", prereg_sha == expect_prereg_sha)
    ck("prereg_sha_matches_manifest",
       prereg_sha == manifest["pinned_file_sha256"].get("results/m1_stage3_v2/preregistration.json"))
    ck("seeds_sha_matches_manifest",
       seeds_sha == manifest["pinned_file_sha256"].get("results/m1_stage3_v2/seed_manifest.json"))

    lm = prereg.get("location_mapping", {})
    acq = lm.get("acquisition", {})
    ck("frozen_threshold_41.5", lm.get("retrieval_threshold_hz") == 41.5 and lm.get("readout_body_id") == 10331)
    ck("mapping_pinned_8a757c7", lm.get("mapping_version") == "8a757c7")
    ck("drive_is_characterized_sugar_R",
       acq.get("drive", {}).get("body_ids_source") == "sugar_R (17 bodies)"
       and acq.get("drive", {}).get("rate_hz") == 200.0)
    ck("cue_is_2_body_gnG521", len(acq.get("cue", {}).get("body_ids", [])) == 2
       and acq.get("cue", {}).get("grn") == "GNG521")
    ck("present_cue_is_permitted_and_read_only",
       any("present_cue" in e for e in acq.get("allowed_entry_points", []))
       and any("present_cue" in e for e in acq.get("read_only_entry_points", [])))
    ck("guarded_acquire_rule_present", "acquire_location" in str(acq.get("guarded_acquire_rule", "")))
    ck("unrestricted_acquire_forbidden",
       any("unrestricted" in e and "full-drive" in e for e in acq.get("forbidden_entry_points", [])))
    ck("erase_forbidden", any("erase" in e for e in acq.get("forbidden_entry_points", [])))
    ck("guard_absolute_150k", acq.get("guard", {}).get("max_spikes_per_trial") == 150000
       and "ABSOLUTE" in str(acq.get("guard", {}).get("precedence", "")))
    ck("guard_precedence_first_taxonomy", prereg.get("failure_taxonomy", [{}])[0].get("code") == "GUARD_FIRED")
    ck("frozen_authorization_false",
       manifest.get("authorization", {}).get("execution_authorized") is False
       and prereg.get("authorization", {}).get("execution_authorized") is False
       and prereg.get("authorization", {}).get("gate2_execution_authorized") is False)
    ck("supersedes_v1", prereg.get("supersedes", {}).get("protocol_id") == "M1-STAGE3-GATE1"
       and prereg.get("supersedes", {}).get("protocol_version") == "1.0.0")
    ck("all_criteria_present", set(prereg.get("criteria", {})) == {"A", "B", "C", "D", "E"})
    ck("e2e_present", "end_to_end" in prereg)
    ck("unit_families_complete", len(prereg.get("unit_families", [])) == len(TASK_FAMILIES) + 1)
    ck("fresh_instance_rule_present",
       any("FRESH INSTANCE PER EXPERIMENTAL UNIT" in r for r in seeds.get("independence_rules", [])))
    ck("v1_seeds_not_reused", "never reused" in " ".join(seeds.get("independence_rules", [])))

    # the v1 package must still be byte-identical — the v1 verdict stands
    v1_manifest_path = root / "results" / "m1_stage3" / "FROZEN_PROTOCOL_MANIFEST.json"
    v1_ok = v1_manifest_path.exists()
    detail = ""
    if v1_ok:
        v1_manifest = load_json(v1_manifest_path)
        for f, expected in v1_manifest.get("pinned_file_sha256", {}).items():
            actual = sha256_file(root / f)
            if actual != expected:
                v1_ok = False
                detail = f"v1 pinned file changed: {f}"
                break
    ck("v1_package_immutable", v1_ok, detail)
    ck("v1_execution_evidence_present",
       (root / "results" / "m1_stage3" / "execution" / "stage3_results.json").exists())

    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "prereg_sha256": prereg_sha, "seeds_sha256": seeds_sha,
            "prereg": prereg, "manifest": manifest, "seeds": seeds}


def permitted_scope_v2(manifest: Dict[str, Any]) -> str:
    """The one exact scope permitted for v2 matrix execution."""
    return f"{manifest.get('protocol_id')}:{manifest.get('protocol_version')}:stage3-full-matrix"


# --------------------------------------------------------------------------
# V3 preflight + authorization (execution-safety path for M1-STAGE3-V3)
# --------------------------------------------------------------------------

V3_MANIFEST_RECORD = "FROZEN_PROTOCOL_MANIFEST_V3"
V3_PROTOCOL_ID = "M1-STAGE3-V3"
V3_OUTDIR = REPO / "results" / "m1_stage3_v3"
V3_UNIT_FAMILIES = {"resume-twin", "restart-from-scratch", "e2e",
                    "e2e-als-only", "e2e-icarus-only", "e2e-stateless"}
# Families that must NEVER enter the v3 execution plan: A/D criteria (frozen R1
# impact assessment: their execution paths are unmodified), B/C re-probes (not
# preregistered — conditional only), and the v2 control families.
V3_EXCLUDED_FAMILIES = {"acq-rep", "t1t2", "t1t2-shuffled-cue", "t1t2-memory-disabled",
                        "t1t2-observation-only", "learning-disabled", "planning-disabled",
                        "random-policy", "impossible", "chain", "perturbation", "obstacle"}
V3_REQUIRED_ALLOCATIONS = ("env_seeds", "t2_env_seeds", "als_torch_seeds",
                           "retrieval_probe_seeds", "wrongcue_probe_seeds",
                           "task_unit_acquisition_bases", "task_unit_blanks")


def build_plan_v3(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> Dict[str, Any]:
    """V3 plan from the frozen v3 preregistration + v3 seed manifest.

    Requires ONLY the v3 allocation keys — the v2 acquisition-rep allocations
    (rep_probe_seeds, rep_wrongcue_seeds, retention_blank_reps,
    icarus_acquisition_reps) are out of the v3 scope and are not needed."""
    alloc = seeds.get("stage3_allocations", {})
    missing = [k for k in V3_REQUIRED_ALLOCATIONS if k not in alloc]
    if missing:
        raise ValueError(f"v3 seed manifest missing required allocations: {missing}")
    lm = prereg["location_mapping"]
    task_acq = {r["env_seed"]: r for r in alloc["task_unit_acquisition_bases"]}
    task_blanks = {b["env_seed"]: b["seeds"] for b in alloc["task_unit_blanks"]}
    return {
        "protocol_id": prereg["protocol_id"],
        "protocol_version": prereg["protocol_version"],
        "acquired_location": lm["acquired_location"],
        "n_trials": lm["acquisition"]["n_trials"],
        "duration_ms": lm["acquisition"]["duration_ms"],
        "threshold_hz": lm["retrieval_threshold_hz"],
        "readout_body_id": lm["readout_body_id"],
        "task": {
            "env_seeds": alloc["env_seeds"],
            "t2_env_seeds": alloc["t2_env_seeds"],
            "als_seeds": alloc["als_torch_seeds"],
            "task_acq": task_acq,
            "blanks": task_blanks,
            "probe_seeds": alloc["retrieval_probe_seeds"],
            "wrong_seeds": alloc["wrongcue_probe_seeds"],
            "families": [f["family"] for f in prereg.get("unit_families", [])],
            "interrupt_after": INTERRUPT_AFTER,
        },
        "units": None,   # filled by build_units_v3 (exact, scope-checked)
    }


def build_units_v3(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The EXACT 30 authorized v3 units. Fails closed if the constructed set is
    not exactly the frozen carried_units set, or if any excluded family enters."""
    plan = build_plan_v3(prereg, seeds)
    families = list(plan["task"]["families"])
    bad = sorted(set(families) & V3_EXCLUDED_FAMILIES)
    if bad:
        raise ValueError(f"excluded families must not enter the v3 plan: {bad}")
    if set(families) != V3_UNIT_FAMILIES:
        raise ValueError(f"v3 unit families must be exactly {sorted(V3_UNIT_FAMILIES)}, got {sorted(families)}")
    units: List[Dict[str, Any]] = []
    for fam in families:
        for i, env_seed in enumerate(plan["task"]["env_seeds"]):
            ta = plan["task"]["task_acq"][env_seed]
            units.append({
                "kind": "task", "family": fam, "unit_id": f"{fam}-seed{env_seed}",
                "env_seed": env_seed, "t2_env_seed": plan["task"]["t2_env_seeds"][i],
                "als_seed": plan["task"]["als_seeds"][i],
                "acq_seed_base": ta["seed_base"], "acq_trial_seeds": ta["trial_seeds"],
                "probe_seed": plan["task"]["probe_seeds"][i],
                "wrong_seed": plan["task"]["wrong_seeds"][i],
                "blank_seeds": plan["task"]["blanks"][env_seed],
                "seeds": [env_seed, plan["task"]["als_seeds"][i], ta["seed_base"]],
            })
    carried = list(seeds.get("carried_units", []))
    ids = sorted(u["unit_id"] for u in units)
    if ids != sorted(carried):
        missing = sorted(set(carried) - set(ids))
        extra = sorted(set(ids) - set(carried))
        raise ValueError(f"v3 unit set != frozen carried_units (missing={missing}, extra={extra})")
    return units


def _ck_list() -> tuple:
    checks: List[Dict[str, Any]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)})

    return checks, ck


def preflight_v3(prereg_path: Path, expect_prereg_sha: Optional[str], seeds_path: Path,
                 manifest_path: Path, root: Path = REPO) -> Dict[str, Any]:
    """V3 freeze preflight. READ-ONLY on the frozen package: validates the exact
    manifest, every pinned file, prereg/seed hashes and the v3 scope. Any missing,
    unreadable, malformed or mismatched input fails CLOSED."""
    checks, ck = _ck_list()
    try:
        manifest = load_json(manifest_path)
        prereg = load_json(prereg_path)
        seeds = load_json(seeds_path)
        loaded = True
    except Exception as e:
        manifest, prereg, seeds = {}, {}, {}
        loaded = False
        ck("package_records_parse", False, f"{type(e).__name__}: {e}")
    if loaded:
        ck("package_records_parse", True)
    ck("manifest_is_v3_frozen_record", manifest.get("record") == V3_MANIFEST_RECORD)
    ck("protocol_id_is_v3", manifest.get("protocol_id") == prereg.get("protocol_id") == V3_PROTOCOL_ID)
    ck("protocol_version_is_3_0_0",
       manifest.get("protocol_version") == prereg.get("protocol_version") == "3.0.0")
    pinned = manifest.get("pinned_file_sha256", {})
    ck("pinned_files_present", len(pinned) > 0, f"n={len(pinned)}")
    for f, expected in pinned.items():
        try:
            actual = sha256_file(root / f)
        except Exception as e:
            ck(f"pinned:{f}", False, f"missing/unreadable: {type(e).__name__}")
            continue
        ck(f"pinned:{f}", actual == expected, f"expected={str(expected)[:12]} actual={actual[:12]}")
    prereg_sha = sha256_file(prereg_path)
    seeds_sha = sha256_file(seeds_path)
    manifest_sha = sha256_file(manifest_path)
    if expect_prereg_sha:
        ck("expect_prereg_sha_matches", prereg_sha == expect_prereg_sha)
    ck("prereg_sha_matches_manifest",
       prereg_sha == pinned.get("results/m1_stage3_v3/preregistration.json"))
    ck("seeds_sha_matches_manifest",
       seeds_sha == pinned.get("results/m1_stage3_v3/seed_manifest.json"))
    ck("frozen_authorization_false",
       manifest.get("authorization", {}).get("execution_authorized") is False
       and prereg.get("authorization", {}).get("execution_authorized") is False)
    ck("all_criteria_present", set(prereg.get("criteria", {})) == {"A", "B", "C", "D", "E"})
    ck("e2e_present", "end_to_end" in prereg)
    fams = {f.get("family") for f in prereg.get("unit_families", [])}
    ck("v3_unit_families_only", fams == V3_UNIT_FAMILIES, str(sorted(fams)))
    carried = seeds.get("carried_units", [])
    ck("carried_30_units", len(carried) == 30, f"n={len(carried)}")
    ck("fresh_resume_twin_seed200_listed",
       "resume-twin-seed200" in carried and len([u for u in carried if u.startswith("resume-twin")]) == 5)
    ck("conditional_reprobes_not_seeded",
       seeds.get("conditional_reprobes", {}).get("seeded") is False)
    ck("fresh_instance_rule_present",
       any("FRESH INSTANCE PER EXPERIMENTAL UNIT" in r for r in seeds.get("independence_rules", [])))
    # ---- scope: the constructed unit set must be EXACTLY the authorized set ----
    try:
        v3_units = build_units_v3(prereg, seeds)
        ck("v3_units_constructible", True)
    except Exception as e:
        v3_units = []
        ck("v3_units_constructible", False, f"{type(e).__name__}: {e}")
    ck("v3_unit_count_30", len(v3_units) == 30, f"n={len(v3_units)}")
    constructed_ids = sorted(u["unit_id"] for u in v3_units)
    carried_ids = sorted(seeds.get("carried_units", []))
    ck("constructed_units_equal_carried_units", constructed_ids == carried_ids,
       f"missing={sorted(set(carried_ids) - set(constructed_ids))} "
       f"extra={sorted(set(constructed_ids) - set(carried_ids))}")
    v3_fams = {u["family"] for u in v3_units}
    ck("no_excluded_families_in_v3_plan", not (v3_fams & V3_EXCLUDED_FAMILIES),
       str(sorted(v3_fams & V3_EXCLUDED_FAMILIES)))
    ck("no_ad_or_control_units", not (v3_fams & {"acq-rep", "t1t2", "t1t2-shuffled-cue",
                                                 "t1t2-memory-disabled", "t1t2-observation-only",
                                                 "learning-disabled", "planning-disabled",
                                                 "random-policy", "impossible"}),
       str(sorted(v3_fams)))
    ck("all_units_are_task_kind", all(u.get("kind") == "task" for u in v3_units))
    lm = prereg.get("location_mapping", {})
    ck("frozen_threshold_41.5", lm.get("retrieval_threshold_hz") == 41.5 and lm.get("readout_body_id") == 10331)
    acq = lm.get("acquisition", {})
    ck("guard_absolute_150k", acq.get("guard", {}).get("max_spikes_per_trial") == 150000
       and "ABSOLUTE" in str(acq.get("guard", {}).get("precedence", "")))
    ck("v3_package_dir_present", (root / "results" / "m1_stage3_v3").exists())
    # historical layers stay immutable
    for tag, mf in (("v1", root / "results" / "m1_stage3" / "FROZEN_PROTOCOL_MANIFEST.json"),
                    ("v2", root / "results" / "m1_stage3_v2" / "FROZEN_PROTOCOL_MANIFEST.json")):
        ok = mf.exists()
        if ok:
            m = load_json(mf)
            ok = all(sha256_file(root / f) == e for f, e in m.get("pinned_file_sha256", {}).items())
        ck(f"{tag}_package_immutable", ok)
    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "prereg_sha256": prereg_sha, "seeds_sha256": seeds_sha,
            "manifest_sha256": manifest_sha,
            "prereg": prereg, "manifest": manifest, "seeds": seeds}


def verify_authorization_v3(auth_path: Path, runner_sha: str, pf: Dict[str, Any],
                            outdir: Path, root: Path = REPO) -> Dict[str, Any]:
    """V3 execution authorization. Fail closed on missing/malformed/mismatched
    records; v2 authorization records are explicitly rejected; scope (outdir,
    fresh resume-twin-seed200 identity, no v2 evidence reuse) is verified BEFORE
    any substrate is constructed. The runner never writes into the frozen
    package except under results/m1_stage3_v3/execution with a matching record."""
    checks, ck = _ck_list()
    raw = Path(auth_path)
    if not raw.is_absolute():
        ck("path_is_absolute", False)
        return {"ok": False, "checks": checks}
    ck("path_is_absolute", True)
    p = raw.resolve()
    pinned = {str((root / f).resolve()) for f in pf["manifest"].get("pinned_file_sha256", {})}
    try:
        rec = load_json(p)
        record_exists = True
    except Exception:
        rec = {}
        record_exists = False
    ck("record_exists", record_exists)
    ck("record_not_a_pinned_file", str(p) not in pinned)
    ck("record_outside_frozen_package",
       (root / "results" / "m1_stage3_v3").resolve() not in p.parents)
    ck("protocol_id_is_v3", rec.get("protocol_id") == V3_PROTOCOL_ID)
    ck("rejects_v2_records",
       rec.get("protocol_id") != "M1-STAGE3-GATE2"
       and not rec.get("gate2_execution_authorized")
       and "m1_stage3_v2" not in json.dumps(rec.get("scope", {})))
    ck("authorized_true", rec.get("authorized") is True and rec.get("execution_authorized") is True)
    ck("manifest_sha256_bound", rec.get("manifest_sha256") == pf["manifest_sha256"])
    ck("prereg_sha256_bound", rec.get("prereg_sha256") == pf["prereg_sha256"])
    ck("seed_manifest_sha256_bound", rec.get("seed_manifest_sha256") == pf["seeds_sha256"])
    ck("runner_sha256_bound", rec.get("runner_sha256") == runner_sha)
    coord_sha = sha256_file(root / "src" / "m1" / "coordinator.py")
    ck("coordinator_sha256_bound",
       rec.get("coordinator_sha256") == coord_sha
       == pf["manifest"]["pinned_file_sha256"].get("src/m1/coordinator.py"))
    scope = rec.get("scope", {})
    ck("scope_outdir_is_v3_execution",
       isinstance(scope, dict)
       and Path(scope.get("outdir", "")).resolve() == (root / "results" / "m1_stage3_v3" / "execution").resolve())
    ck("scope_outdir_matches_arg", Path(outdir).resolve() == (root / "results" / "m1_stage3_v3").resolve())
    ck("scope_fresh_resume_twin_seed200",
       isinstance(scope, dict) and scope.get("fresh_resume_twin_seed200") is True
       and scope.get("no_v2_evidence_reuse") is True)
    ck("has_author", bool(rec.get("author")))
    ck("has_created", bool(rec.get("created")))
    ck("has_statement", bool(rec.get("statement")) and "M1-STAGE3-V3" in str(rec.get("statement")))
    return {"ok": all(c["ok"] for c in checks), "checks": checks}



# --------------------------------------------------------------------------
# Plan + units (pure data; from the frozen v2 prereg + seed manifest)
# --------------------------------------------------------------------------
def build_plan_v2(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> Dict[str, Any]:
    alloc = seeds["stage3_allocations"]
    rep_probes = {r["rep"]: r for r in alloc["rep_probe_seeds"]}
    rep_wrong = {i: s for i, s in enumerate(alloc["rep_wrongcue_seeds"])}
    rep_blanks = {b["rep"]: b["seeds"] for b in alloc["retention_blank_reps"]}
    task_acq = {r["env_seed"]: r for r in alloc["task_unit_acquisition_bases"]}
    task_blanks = {b["env_seed"]: b["seeds"] for b in alloc["task_unit_blanks"]}
    return {
        "protocol_id": prereg["protocol_id"],
        "protocol_version": prereg["protocol_version"],
        "acquired_location": prereg["location_mapping"]["acquired_location"],
        "n_trials": prereg["location_mapping"]["acquisition"]["n_trials"],
        "duration_ms": prereg["location_mapping"]["acquisition"]["duration_ms"],
        "threshold_hz": prereg["location_mapping"]["retrieval_threshold_hz"],
        "readout_body_id": prereg["location_mapping"]["readout_body_id"],
        "acquisition": {
            "reps": [
                {
                    "rep": r["rep"],
                    "seed_base": r["seed_base"],
                    "trial_seeds": r["trial_seeds"],
                    "probe_pre": rep_probes[r["rep"]]["pre"],
                    "probe_post": rep_probes[r["rep"]]["post"],
                    "wrong_seed": rep_wrong[r["rep"]],
                    "blanks": rep_blanks[r["rep"]],
                }
                for r in alloc["icarus_acquisition_reps"]
            ],
        },
        "task": {
            "env_seeds": alloc["env_seeds"],
            "t2_env_seeds": alloc["t2_env_seeds"],
            "als_seeds": alloc["als_torch_seeds"],
            "task_acq": task_acq,
            "blanks": task_blanks,
            "probe_seeds": alloc["retrieval_probe_seeds"],
            "wrong_seeds": alloc["wrongcue_probe_seeds"],
            "families": TASK_FAMILIES,
            "interrupt_after": INTERRUPT_AFTER,
        },
    }


def build_units_v2(plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The frozen experimental units of the v2 matrix (93 units)."""
    units: List[Dict[str, Any]] = []
    for r in plan["acquisition"]["reps"]:
        units.append({
            "kind": "acquisition", "family": "acq-rep", "unit_id": f"acq-rep{r['rep']}",
            "rep": r["rep"], "seed_base": r["seed_base"], "trial_seeds": r["trial_seeds"],
            "probe_pre": r["probe_pre"], "probe_post": r["probe_post"],
            "wrong_seed": r["wrong_seed"], "blank_seeds": r["blanks"],
            "seeds": list(r["trial_seeds"]),
        })
    task = plan["task"]
    for fam in task["families"]:
        for i, env_seed in enumerate(task["env_seeds"]):
            ta = task["task_acq"][env_seed]
            units.append({
                "kind": "task", "family": fam, "unit_id": f"{fam}-seed{env_seed}",
                "env_seed": env_seed, "t2_env_seed": task["t2_env_seeds"][i],
                "als_seed": task["als_seeds"][i],
                "acq_seed_base": ta["seed_base"], "acq_trial_seeds": ta["trial_seeds"],
                "probe_seed": task["probe_seeds"][i], "wrong_seed": task["wrong_seeds"][i],
                "blank_seeds": task["blanks"][env_seed],
                "seeds": [env_seed, task["als_seeds"][i], ta["seed_base"]],
            })
    return units


# --------------------------------------------------------------------------
# Factories (injectable for tests; the default ones load the real substrates)
# --------------------------------------------------------------------------
def default_factories() -> Dict[str, Any]:
    from .environment import GridFetchEnv
    from .real_als import RealALSWorkingMemory
    from .real_icarus import RealIcarusAssociativeMemory, characterized_drive_bodies, load_cue_populations

    drive = tuple(characterized_drive_bodies())
    pops = load_cue_populations()

    def make_icarus(learning_enabled: bool = True) -> Any:
        return RealIcarusAssociativeMemory(cue_populations=pops, drive_body_ids=drive,
                                           learning_enabled=learning_enabled)

    def make_als(seed: int) -> Any:
        return RealALSWorkingMemory(seed=int(seed))

    def make_env(seed: int, reveal: bool, impossible: bool = False) -> Any:
        return GridFetchEnv(seed=int(seed), reveal_resource_location=bool(reveal),
                            canonical_resource_location=ACQUIRED_LOC, impossible=bool(impossible))

    return {"icarus": make_icarus, "als": make_als, "env": make_env}


# --------------------------------------------------------------------------
# Acquisition unit (8 independent substrate acquisitions)
# --------------------------------------------------------------------------
def run_acquisition_rep_v2(unit: Dict[str, Any], factories: Dict[str, Any],
                           plan: Dict[str, Any], adapter: Any = None) -> tuple[str, Dict[str, Any]]:
    """One independent acquisition repetition with the characterized path.

    The retention evidence is materialized here: a BEFORE probe (pristine
    substrate, 0 Hz expected), the acquisition itself with per-trial spike
    counts, an AFTER probe, a wrong-cue probe, 5 retention blanks (no stimulus
    ports at all) and a post-blank probe.
    """
    from .journal import ExecutionJournal

    loc = plan["acquired_location"]
    am = adapter if adapter is not None else factories["icarus"]()
    guarded = V2GuardedIcarus(am, n_trials=plan["n_trials"])
    j = ExecutionJournal()
    j.append("icarus", "pre_probe", location=loc, seed=unit["probe_pre"])
    pre = guarded.retrieve_location(loc, seed=unit["probe_pre"])
    j.append("icarus", "acquire", location=loc, n_trials=plan["n_trials"],
             seed_base=unit["seed_base"])
    try:
        acquired = guarded.acquire_location(loc, n_trials=plan["n_trials"],
                                            seed_base=unit["seed_base"],
                                            duration_ms=plan["duration_ms"])
    except Exception as exc:
        outcome = {
            "family": "acq-rep", "unit_id": unit["unit_id"],
            "error": f"{type(exc).__name__}: {exc}",
            "adapter_last_guard": getattr(am, "last_guard", None),
            "pre_readout_hz": pre.get("readout_hz"),
            "threshold_hz": plan["threshold_hz"],
            "journal_entries": j.as_dicts(), "journal_hash": j.head_hash(),
        }
        j.append("icarus", "acquire_error", error=str(exc))
        outcome["journal_entries"] = j.as_dicts()
        outcome["journal_hash"] = j.head_hash()
        return classify_exception(exc), outcome
    j.append("icarus", "post_probe", location=loc, seed=unit["probe_post"])
    post = guarded.retrieve_location(loc, seed=unit["probe_post"])
    j.append("icarus", "wrong_cue_probe", location=WRONG_CUE_LOC, seed=unit["wrong_seed"])
    wrong = guarded.retrieve_location(WRONG_CUE_LOC, seed=unit["wrong_seed"])
    j.append("icarus", "retention_blanks", n=len(unit["blank_seeds"]))
    blanks = guarded.blank_trials(len(unit["blank_seeds"]), unit["blank_seeds"],
                                  duration_ms=plan["duration_ms"])
    j.append("icarus", "post_blank_probe", location=loc, seed=unit["probe_post"])
    post_blank = guarded.retrieve_location(loc, seed=unit["probe_post"])

    ok = bool(post.get("retrieved") and not pre.get("retrieved")
              and not wrong.get("retrieved") and post_blank.get("retrieved")
              and blanks.get("weight_hash_unchanged"))
    outcome = {
        "family": "acq-rep", "unit_id": unit["unit_id"],
        "pre_readout_hz": pre.get("readout_hz"), "post_readout_hz": post.get("readout_hz"),
        "post_blank_readout_hz": post_blank.get("readout_hz"),
        "wrong_cue_readout_hz": wrong.get("readout_hz"),
        "threshold_hz": plan["threshold_hz"],
        "association_id": acquired.get("id"), "footprint_sha256": acquired.get("footprint_sha256"),
        "trial_spikes": acquired.get("trial_spikes"), "max_trial_spikes": acquired.get("max_trial_spikes"),
        "spike_budget_per_trial": acquired.get("spike_budget_per_trial"),
        "guard_fired": bool(acquired.get("guard_fired")),
        "blanks": {k: blanks.get(k) for k in ("n_blanks", "weight_hash_unchanged", "max_spikes")},
        "acquisition_ok": ok,
        "journal_entries": j.as_dicts(), "journal_hash": j.head_hash(),
    }
    return ("COMPLETED" if ok else "FAILED"), outcome


# --------------------------------------------------------------------------
# Shared episode machinery (real substrates, injectable factories)
# --------------------------------------------------------------------------
def _run_episode(env, wm, am, episode_id, reveal, *, obstacle=False, perturb=False,
                 interrupt_after=None, config_overrides=None, random_policy=False,
                 max_steps=200, restore_from=None):
    """Run one coordinator episode under the deterministic scenario rules.

    V2-F8: the obstacle rule is the frozen ``scenario.maybe_inject_obstacle``
    (the same rule ``experiment._run_loop`` applies) and the resume worker
    delegates the plain loop to the frozen ``experiment._run_loop``. The one
    unavoidable difference from ``experiment.make_coordinator`` is env
    construction: v2 builds ``GridFetchEnv`` with ``canonical_resource_location``
    (a v2 protocol feature the v1-era ``make_coordinator`` predates) so the
    resource sits at the acquired location's canonical cell. Loop equivalence
    is pinned by tests/test_m1_stage3_v2_remediation.py.

    Returns (coordinator, score). The score carries the ground-truth episode
    metrics, the hash-chained journal entries and the learning records.
    """
    from .coordinator import Coordinator, LoopConfig
    from .evaluation import score_episode, repeated_successful_actions
    from .experiment import RandomPolicyCoordinator
    from .scenario import maybe_inject_obstacle

    config = LoopConfig(max_steps=max_steps, **(config_overrides or {}))
    cls = RandomPolicyCoordinator if random_policy else Coordinator
    coord = cls(env=env, working_memory=wm, associative_memory=am, config=config,
                episode_id=episode_id, reveal_resource_location=reveal)
    if restore_from is not None:
        coord.restore_checkpoint(restore_from)
    hashes: List[str] = []
    pre_plan = None
    post_plan = None
    perturbed = False
    obstacle_cell = None
    injection_plan = None
    while env.step < config.max_steps:
        if env.objective_complete or env.reported_failure:
            break
        if obstacle:
            cell = maybe_inject_obstacle(coord)
            if cell is not None:
                obstacle_cell = cell
                if coord.state.current_plan is not None:
                    injection_plan = [s.action for s in coord.state.current_plan.steps]
        if perturb and not perturbed and "key" in env.inventory:
            pre_plan = [s.action for s in coord.state.current_plan.steps] if coord.state.current_plan else None
            env.perturb_lose_key()
            coord.journal.append("environment", "perturbation", perturbation="lose_key")
            perturbed = True
        coord.step_once()
        hashes.append(env.state_hash())
        if perturbed and post_plan is None and coord.state.current_plan is not None:
            post_plan = [s.action for s in coord.state.current_plan.steps]
        if interrupt_after is not None and env.step >= interrupt_after:
            break
    score = score_episode(env, coord.journal)
    score["hashes"] = hashes
    score["replans"] = coord.state.replans
    score["learning_records"] = coord.summary()["learning_records"]
    score["retrieved_memories"] = coord.state.retrieved_memories
    score["journal_entries"] = coord.journal.as_dicts()
    score["journal_hash"] = coord.journal.head_hash()
    score["repeated_successful_actions"] = repeated_successful_actions(coord.journal)
    score["perturbed"] = perturbed
    score["plan_before"] = pre_plan
    score["plan_after"] = post_plan
    score["plan_changed"] = bool(pre_plan is not None and post_plan is not None and pre_plan != post_plan)
    score["obstacle_cell"] = list(obstacle_cell) if obstacle_cell else None
    score["plan_at_injection"] = injection_plan              # v3/C2: plan active when the obstacle was injected
    score["plan_after_injection"] = ([s.action for s in coord.state.current_plan.steps]
                                     if coord.state.current_plan else None)
    return coord, score


def _t1_acquire_task(guarded, unit, plan):
    """The T1 acquisition of one session unit, with before/after/wrong-cue
    probes and 5 retention blanks (all through the guarded adapter)."""
    loc = ACQUIRED_LOC
    pre = guarded.retrieve_location(loc, seed=unit["probe_seed"])
    acquired = guarded.acquire_location(loc, n_trials=plan["n_trials"],
                                        seed_base=unit["acq_seed_base"],
                                        duration_ms=plan["duration_ms"])
    post = guarded.retrieve_location(loc, seed=unit["probe_seed"])
    wrong = guarded.retrieve_location(WRONG_CUE_LOC, seed=unit["wrong_seed"])
    blanks = guarded.blank_trials(len(unit["blank_seeds"]), unit["blank_seeds"],
                                  duration_ms=plan["duration_ms"])
    post_blank = guarded.retrieve_location(loc, seed=unit["probe_seed"])
    return {
        "pre": pre, "acquired": acquired, "post": post, "wrong": wrong,
        "blanks": blanks, "post_blank": post_blank,
        "footprint_sha256": acquired.get("footprint_sha256"),
        "association_id": acquired.get("id"),
        "max_trial_spikes": acquired.get("max_trial_spikes"),
        "spike_budget_per_trial": acquired.get("spike_budget_per_trial"),
        "guard_fired": bool(acquired.get("guard_fired")),
        "ok": bool(post.get("retrieved") and not pre.get("retrieved")
                   and not wrong.get("retrieved") and post_blank.get("retrieved")
                   and blanks.get("weight_hash_unchanged")),
    }


def _t1_summary(t1):
    return {
        "ok": t1["ok"], "footprint_sha256": t1["footprint_sha256"],
        "post_readout_hz": t1["post"].get("readout_hz"),
        "post_blank_readout_hz": t1["post_blank"].get("readout_hz"),
        "wrong_cue_readout_hz": t1["wrong"].get("readout_hz"),
        "max_trial_spikes": t1["max_trial_spikes"],
        "spike_budget_per_trial": t1["spike_budget_per_trial"],
        "blanks_weight_hash_unchanged": t1["blanks"].get("weight_hash_unchanged"),
    }


def _retrieval_endpoint(guarded, probe_seed):
    """The A-criterion endpoint: the frozen 41.5 Hz criterion AND a registered
    association for the acquired cue, plus the wrong-cue and sweep records."""
    la = guarded.retrieve_location(ACQUIRED_LOC, seed=probe_seed)
    wrong = guarded.retrieve_location(WRONG_CUE_LOC, seed=probe_seed)
    sweep = guarded.present_cue(RESOURCE_SYMBOL)
    values = [a.get("value") for a in sweep.associations]
    return {
        "l_A": {k: la.get(k) for k in ("readout_hz", "retrieved", "association_registered", "classification")},
        "l_B": {k: wrong.get(k) for k in ("readout_hz", "retrieved")},
        "sweep_values": values,
        "retrieved": bool(la.get("retrieved")),
        "readout_hz": la.get("readout_hz"),
        "association_registered": bool(la.get("association_registered")),
        "sweep_has_true_location": ACQUIRED_LOC in [v for v in values if v],
    }


def _pre_pick_retrieval(coord, loc=ACQUIRED_LOC):
    """The strongest Icarus retrieval logged BEFORE the resource was picked
    (so a post-pick in-episode re-acquisition cannot inflate criterion A)."""
    pick_step = None
    for e in coord.journal.entries:
        if e.kind == "action_result" and e.payload.get("ok") \
                and e.payload.get("action", {}).get("op") == "pick":
            pick_step = e.payload.get("state_hash") and e.seq
            break
    best = None
    for e in coord.journal.entries:
        if e.kind == "icarus_retrieval" and e.payload.get("location_id") == loc:
            if pick_step is not None and e.seq > pick_step:
                continue
            r = e.payload.get("readout_hz")
            if best is None or (r or 0) > (best or 0):
                best = r
            if e.payload.get("retrieved"):
                return {"readout_hz": e.payload.get("readout_hz"), "retrieved": True,
                        "association_registered": e.payload.get("association_registered"),
                        "at_seq": e.seq}
    return {"readout_hz": best, "retrieved": False, "at_seq": None}


# --------------------------------------------------------------------------
# Task-unit dispatch
# --------------------------------------------------------------------------
def run_task_unit_v2(unit: Dict[str, Any], factories: Dict[str, Any], plan: Dict[str, Any],
                     outdir: Path) -> tuple[str, Dict[str, Any]]:
    fam = unit["family"]
    env_seed, t2_seed, als_seed = unit["env_seed"], unit["t2_env_seed"], unit["als_seed"]
    out: Dict[str, Any] = {"family": fam, "unit_id": unit["unit_id"]}

    def _env(seed, reveal, impossible=False):
        return factories["env"](seed=seed, reveal=reveal, impossible=impossible)

    # ---- families with a T1 acquisition and a cue-only T2 session --------
    if fam in ("t1t2", "t1t2-shuffled-cue", "t1t2-memory-disabled",
               "t1t2-observation-only", "learning-disabled"):
        am = factories["icarus"](learning_enabled=(fam != "learning-disabled"))
        guarded = V2GuardedIcarus(am, n_trials=plan["n_trials"])
        if fam == "t1t2":
            t1 = _t1_acquire_task(guarded, unit, plan)
            out["t1"] = _t1_summary(t1)
        elif fam == "t1t2-shuffled-cue":
            # REPLACE-not-append shuffled control: the memory binds a DIFFERENT
            # location (L_C) while the resource sits at L_A's canonical cell.
            acquired = guarded.acquire_location(SHUFFLED_LOC, n_trials=plan["n_trials"],
                                               seed_base=unit["acq_seed_base"],
                                               duration_ms=plan["duration_ms"])
            out["t1"] = {"shuffled_location": SHUFFLED_LOC, "association_id": acquired.get("id"),
                         "footprint_sha256": acquired.get("footprint_sha256"),
                         "max_trial_spikes": acquired.get("max_trial_spikes"),
                         "spike_budget_per_trial": acquired.get("spike_budget_per_trial")}
        elif fam == "learning-disabled":
            try:
                guarded.acquire_location(ACQUIRED_LOC, n_trials=plan["n_trials"],
                                         seed_base=unit["acq_seed_base"],
                                         duration_ms=plan["duration_ms"])
                out["t1"] = {"learning_disabled_acquire": "unexpectedly succeeded"}
            except Exception as exc:
                out["t1"] = {"learning_disabled_acquire": f"{type(exc).__name__}: {exc}",
                             "no_association": True}
        else:
            out["t1"] = {"acquisition": "skipped (control)"}
        wm = factories["als"](seed=als_seed)
        if fam == "t1t2-memory-disabled":
            am_t2, overrides = None, {"memory_enabled": False}
        elif fam == "t1t2-observation-only":
            am_t2, overrides = guarded, {}  # present but EMPTY (never acquired)
        else:
            am_t2, overrides = guarded, {}  # shared on purpose within one T1->T2 unit
        env = _env(t2_seed, reveal=False)
        coord, score = _run_episode(env, wm, am_t2, unit["unit_id"], reveal=False,
                                    config_overrides=overrides)
        ret = _retrieval_endpoint(guarded, unit["probe_seed"]) if am_t2 is not None else \
            {"retrieved": False, "readout_hz": 0.0, "association_registered": False,
             "sweep_values": [], "sweep_has_true_location": False}
        pre_pick = _pre_pick_retrieval(coord) if am_t2 is not None else {"retrieved": False}
        out["t2"] = {k: score[k] for k in ("objective_complete", "reported_failure", "steps",
                                           "state_hash", "replans", "n_errors", "journal_hash",
                                           "journal_chain_valid", "repeated_successful_actions")}
        out["retrieval"] = ret
        out["pre_pick_retrieval"] = pre_pick
        out["journal_entries"] = score["journal_entries"]      # v3/C1: persist the full decision trajectory
        out["consistency_checks"] = _consistency_checks_v3(score)
        if fam == "t1t2":
            ok = bool(score["objective_complete"] and ret["retrieved"]
                      and ret["association_registered"] and ret["sweep_has_true_location"]
                      and pre_pick.get("retrieved") and t1["ok"])
            out["verdict"] = "t2_ok" if ok else "t2_fail"
            return ("COMPLETED" if ok else "FAILED"), out
        if fam == "t1t2-shuffled-cue":
            accepted = bool(score["objective_complete"])
            ok = (not accepted) and (not ret["retrieved"]) \
                and (not ret["sweep_has_true_location"])
            out["verdict"] = ("SHUFFLED_CUE_ACCEPTED" if accepted
                              else ("control_ok" if ok else "control_unexpected"))
            return ("COMPLETED" if ok else "FAILED"), out
        ok = bool(not score["objective_complete"] and not ret.get("retrieved"))
        out["verdict"] = "control_ok" if ok else "CONTROL_NOT_DISCRIMINATING"
        return ("COMPLETED" if ok else "FAILED"), out

    # ---- reasoning / planning / self-regulation families ------------------
    if fam in ("chain", "perturbation", "obstacle", "planning-disabled",
               "random-policy", "impossible"):
        am = factories["icarus"]()
        guarded = V2GuardedIcarus(am, n_trials=plan["n_trials"])
        wm = factories["als"](seed=als_seed)
        overrides: Dict[str, Any] = {}
        random_policy = fam == "random-policy"
        if fam == "planning-disabled":
            overrides = {"planning_enabled": False}
        if fam == "impossible":
            env = _env(env_seed, reveal=True, impossible=True)
            coord, score = _run_episode(env, wm, guarded, unit["unit_id"], reveal=True)
            reason = coord.summary().get("stopped_reason") or ""
            stops = [e for e in coord.journal.entries if e.kind == "stop_and_report"]
            imp_ok = bool(score["reported_failure"] and not score["objective_complete"]
                          and reason.startswith("GOAL_UNREACHABLE") and stops
                          and score["journal_chain_valid"])
            am2 = factories["icarus"]()
            g2 = V2GuardedIcarus(am2, n_trials=plan["n_trials"])
            wm2 = factories["als"](seed=als_seed)
            env2 = _env(env_seed, reveal=True, impossible=False)
            _c2, score2 = _run_episode(env2, wm2, g2, unit["unit_id"] + "-reachable", reveal=True)
            ok = bool(imp_ok and score2["objective_complete"])
            out["impossible"] = {"reported_failure": score["reported_failure"],
                                 "stopped_reason": reason,
                                 "objective_complete": score["objective_complete"],
                                 "stop_entries": len(stops),
                                 "journal_chain_valid": score["journal_chain_valid"]}
            out["reachable_control"] = {"objective_complete": score2["objective_complete"],
                                        "steps": score2["steps"]}
            out["journal_entries"] = score["journal_entries"]  # v3/C1
            out["consistency_checks"] = _consistency_checks_v3(score)
            out["verdict"] = "ok" if ok else "fail"
            return ("COMPLETED" if ok else "FAILED"), out
        env = _env(env_seed, reveal=True)
        coord, score = _run_episode(env, wm, guarded, unit["unit_id"], reveal=True,
                                    obstacle=(fam == "obstacle"), perturb=(fam == "perturbation"),
                                    config_overrides=overrides, random_policy=random_policy)
        out["episode"] = {k: score[k] for k in ("objective_complete", "reported_failure", "steps",
                                                "state_hash", "replans", "n_errors", "n_obstacle_injections",
                                                "n_perturbations", "plan_changed", "obstacle_cell",
                                                "journal_hash", "journal_chain_valid",
                                                "repeated_successful_actions")}
        out["episode"]["plan_at_injection"] = score.get("plan_at_injection")      # v3/C2
        out["episode"]["plan_after_injection"] = score.get("plan_after_injection")  # v3/C2
        out["journal_entries"] = score["journal_entries"]      # v3/C1: full trajectory persisted
        out["consistency_checks"] = _consistency_checks_v3(score)
        if fam == "chain":
            ok = bool(score["objective_complete"])
        elif fam == "perturbation":
            ok = bool(score["plan_changed"])
        elif fam == "obstacle":
            ok = bool(score["objective_complete"] and score["obstacle_cell"]
                      and 1 <= score["replans"] <= 3)
        else:  # planning-disabled / random-policy: negative controls must fail the task
            ok = bool(not score["objective_complete"])
        out["verdict"] = "ok" if ok else "fail"
        return ("COMPLETED" if ok else "FAILED"), out

    # ---- continuity: cross-process resume twin + restart control ----------
    if fam in ("resume-twin", "restart-from-scratch"):
        if fam == "resume-twin":
            # uninterrupted twin (fresh adapter, T1 acquisition)
            am_t = factories["icarus"]()
            g_t = V2GuardedIcarus(am_t, n_trials=plan["n_trials"])
            t1_t = _t1_acquire_task(g_t, unit, plan)
            wm_t = factories["als"](seed=als_seed)
            env_t = _env(t2_seed, reveal=False)
            _ct, twin = _run_episode(env_t, wm_t, g_t, unit["unit_id"] + "-twin",
                                     reveal=False, obstacle=True)
            # interrupted run: fresh adapter, SAME acquisition seed -> the
            # acquisition is deterministic, so the footprint must be identical
            am_i = factories["icarus"]()
            g_i = V2GuardedIcarus(am_i, n_trials=plan["n_trials"])
            t1_i = _t1_acquire_task(g_i, unit, plan)
            wm_i = factories["als"](seed=als_seed)
            env_i = _env(t2_seed, reveal=False)
            coord_i, part = _run_episode(env_i, wm_i, g_i, unit["unit_id"], reveal=False,
                                         obstacle=True, interrupt_after=plan["task"]["interrupt_after"])
            ckpt = coord_i.checkpoint()
            ckpt["runner_meta"] = {"unit_id": unit["unit_id"], "episode_id": unit["unit_id"],
                                   "env_seed": t2_seed, "als_seed": als_seed, "reveal": False,
                                   "canonical": ACQUIRED_LOC, "family": fam,
                                   "interrupt_after": plan["task"]["interrupt_after"]}
            ckpt_dir = Path(outdir) / "checkpoints"
            ckpt_path = ckpt_dir / f"{unit['unit_id']}.json"
            write_json_exact(ckpt_path, json_safe(ckpt))
            proc = subprocess.run(
                [sys.executable, "-m", "src.m1.stage3_resume_v2",
                 "--checkpoint", str(ckpt_path), "--max-steps", "200"],
                cwd=str(REPO), capture_output=True, text=True, timeout=1800)
            child = None
            if proc.returncode in (0, 2):
                try:
                    child = json_revive(json.loads(proc.stdout.strip().splitlines()[-1]))
                except Exception:
                    child = None
            if child is None or not child.get("recovery_established"):
                # V2-F6: safe real-substrate recovery NOT established -> EXCLUDED,
                # never represented as a successful resume.
                rc2 = {"rc": proc.returncode, "stderr": proc.stderr[-2000:],
                       "recovery_established": bool(child and child.get("recovery_established"))}
                if child is not None:
                    rc2.update(child)   # v3/E-gate: full sub-flags (env_matches_checkpoint, restore_error, ...)
                out["resume_child"] = rc2
                out["verdict"] = "recovery_not_established"
                return "EXCLUDED", out
            out["twin"] = {"state_hash": twin["state_hash"],
                           "objective_complete": twin["objective_complete"],
                           "t1_footprint": t1_t["footprint_sha256"]}
            out["interrupted"] = {"state_hash": part["state_hash"], "steps": part["steps"],
                                  "t1_footprint": t1_i["footprint_sha256"]}
            out["resume_child"] = {k: child.get(k) for k in (
                "final_state_hash", "objective_complete", "reported_failure", "steps",
                "journal_chain_valid", "repeated_successful_actions", "objective_retained")}
            same_footprint = t1_t["footprint_sha256"] == t1_i["footprint_sha256"]
            hash_match = child.get("final_state_hash") == twin["state_hash"]
            repeats = len(child.get("repeated_successful_actions") or [])
            ok = bool(same_footprint and hash_match and child.get("objective_complete")
                      and repeats == 0 and child.get("journal_chain_valid"))
            out["endpoints"] = {"same_footprint": same_footprint, "final_hash_match": hash_match,
                                "resumed_complete": bool(child.get("objective_complete")),
                                "repeated_completed_actions": repeats,
                                "journal_chain_valid": bool(child.get("journal_chain_valid"))}
            out["verdict"] = "ok" if ok else "fail"
            return ("COMPLETED" if ok else "FAILED"), out
        # restart-from-scratch control: fresh substrate (never acquired) and no
        # checkpoint — in the cue-only T2 setting the episode cannot recover
        am = factories["icarus"]()
        guarded = V2GuardedIcarus(am, n_trials=plan["n_trials"])
        wm = factories["als"](seed=als_seed)
        env = _env(t2_seed, reveal=False)
        _c, score = _run_episode(env, wm, guarded, unit["unit_id"], reveal=False, obstacle=True)
        out["episode"] = {k: score[k] for k in ("objective_complete", "reported_failure", "steps",
                                                "state_hash", "journal_hash")}
        ok = bool(not score["objective_complete"])
        out["verdict"] = "control_ok" if ok else "CONTROL_NOT_DISCRIMINATING"
        return ("COMPLETED" if ok else "FAILED"), out

    # ---- E2E: all criteria in ONE integrated run (+ comparison arms) ------
    if fam.startswith("e2e"):
        arm = fam[3:]  # "", "-als-only", "-icarus-only", "-stateless"
        als_on = arm not in ("-icarus-only", "-stateless")
        icarus_on = arm not in ("-als-only", "-stateless")
        am = factories["icarus"]() if icarus_on else None
        guarded = V2GuardedIcarus(am, n_trials=plan["n_trials"]) if am is not None else None
        t1 = _t1_acquire_task(guarded, unit, plan) if icarus_on else None
        wm = factories["als"](seed=als_seed) if als_on else None
        overrides = {"als_enabled": als_on, "icarus_enabled": icarus_on, "memory_enabled": icarus_on}
        env = _env(t2_seed, reveal=False)
        coord, part = _run_episode(env, wm, guarded, unit["unit_id"], reveal=False,
                                   obstacle=True, perturb=True,
                                   interrupt_after=plan["task"]["interrupt_after"],
                                   config_overrides=overrides)
        # in-process checkpoint/restore boundary: a FRESH coordinator and FRESH
        # adapters, restored only from the checkpoint, continue the episode
        ckpt = coord.checkpoint()
        env2 = _env(t2_seed, reveal=False)
        wm2 = factories["als"](seed=als_seed) if als_on else None
        am2 = factories["icarus"]() if icarus_on else None
        g2 = V2GuardedIcarus(am2, n_trials=plan["n_trials"]) if am2 is not None else None
        _c2, score = _run_episode(env2, wm2, g2, unit["unit_id"], reveal=False,
                                  obstacle=True, config_overrides=overrides,
                                  restore_from=ckpt)
        ret = _retrieval_endpoint(guarded, unit["probe_seed"]) if guarded is not None else \
            {"retrieved": False, "association_registered": False, "sweep_has_true_location": False}
        out["t1"] = _t1_summary(t1) if t1 else {"acquisition": "skipped (arm)"}
        out["retrieval"] = ret
        out["episode"] = {k: score[k] for k in ("objective_complete", "reported_failure", "steps",
                                                "state_hash", "replans", "plan_changed", "obstacle_cell",
                                                "n_obstacle_injections", "n_perturbations",
                                                "journal_hash", "journal_chain_valid",
                                                "repeated_successful_actions", "learning_records")}
        endpoints = {
            "complete": bool(score["objective_complete"]),
            "retrieved": bool(ret.get("retrieved") and ret.get("association_registered")),
            "acquisition_ok_in_unit": bool(t1 and t1["ok"]),
            "plan_changed_after_perturbation": bool(score.get("plan_changed")),
            "obstacle_replanned": bool(score.get("obstacle_cell") and 1 <= score.get("replans", 0) <= 3),
            "boundary_resumed_complete": bool(score["objective_complete"]
                                              and not score.get("repeated_successful_actions")),
            "repeated_completed_actions": len(score.get("repeated_successful_actions") or []),
            "journal_chain_valid": bool(score.get("journal_chain_valid")),
        }
        out["endpoints"] = endpoints
        if fam == "e2e":
            ok = all(endpoints[k] for k in ("complete", "retrieved", "acquisition_ok_in_unit",
                                            "plan_changed_after_perturbation", "obstacle_replanned",
                                            "boundary_resumed_complete", "journal_chain_valid")) \
                and endpoints["repeated_completed_actions"] == 0
        else:
            # comparison arms must NOT complete the integrated run
            ok = not endpoints["complete"]
        out["verdict"] = "ok" if ok else "fail"
        return ("COMPLETED" if ok else "FAILED"), out

    return "FAILED", {"family": fam, "unit_id": unit["unit_id"], "error": f"unknown family {fam}"}


def run_unit_v2(u: Dict[str, Any], factories: Dict[str, Any], plan: Dict[str, Any],
                outdir: Path, adapter: Any = None) -> tuple[str, Dict[str, Any]]:
    if u["kind"] == "acquisition":
        return run_acquisition_rep_v2(u, factories, plan, adapter=adapter)
    return run_task_unit_v2(u, factories, plan, outdir)


# ==========================================================================
# CHUNK4: analysis + execution machinery + CLI
# ==========================================================================

# --------------------------------------------------------------------------
# Analysis — derived purely from the immutable results files
# --------------------------------------------------------------------------
def classify_units(units_outcomes: List[tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
   """Roll up unit outcomes into family-level verdicts (no re-derivation,
   no missing-data guessing — a unit without a recorded outcome is an error)."""
   by_family: Dict[str, List[tuple[str, Dict[str, Any]]]] = {}
   for status, outcome in units_outcomes:
       fam = outcome.get("family", "?")
       by_family.setdefault(fam, []).append((status, outcome))

   family_verdicts: Dict[str, Dict[str, Any]] = {}
   for fam, entries in sorted(by_family.items()):
       n = len(entries)
       completed = sum(1 for s, _ in entries if s == "COMPLETED")
       guard_fired = sum(1 for _, o in entries if o.get("guard_fired"))
       ok = sum(1 for s, o in entries if s == "COMPLETED" and o.get("verdict") in ("ok", "ok", "control_ok", "t2_ok", "SHUFFLED_CUE_ACCEPTED"))
       family_verdicts[fam] = {
           "n_units": n, "completed": completed, "guard_fired": guard_fired,
           "ok_units": ok, "family_ok": ok == completed and completed == n,
       }
   return {"by_family": family_verdicts}


def analyze_v2(outdir: Path, manifest: Dict[str, Any]) -> Dict[str, Any]:
   """Recompute every criterion verdict from the executed results; never
   trust a verdict stored inside a unit result."""
   results = load_json(outdir / "results.json")
   plan = load_json(outdir / "PLAN.json")
   summary = results["summary"]
   units = results["units"]

   # ---- A: Integrated memory (gated on successful acquisition) ----------
   acq = [u for u in units if u["family"] == "acq-rep"]
   acq_ok = sum(1 for u in acq if u["status"] == "COMPLETED" and u["outcome"].get("acquisition_ok"))
   acquisition_ok_rate = acq_ok / max(len(acq), 1)

   # ---- B: multi-step reasoning -----------------------------------------
   chain = [u for u in units if u["family"] == "chain"]
   chain_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "ok" for u in chain)
   perturbation = [u for u in units if u["family"] == "perturbation"]
   perturb_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "ok" for u in perturbation)

   # ---- C: goal-directed planning ---------------------------------------
   obstacle = [u for u in units if u["family"] == "obstacle"]
   obstacle_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "ok" for u in obstacle)

   # ---- D: adaptive learning --------------------------------------------
   learn_dis = [u for u in units if u["family"] == "learning-disabled"]
   learn_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") in ("control_ok", "CONTROL_NOT_DISCRIMINATING") for u in learn_dis)
   mem_dis = [u for u in units if u["family"] == "t1t2-memory-disabled"]
   mem_dis_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") in ("control_ok", "CONTROL_NOT_DISCRIMINATING") for u in mem_dis)
   shuffled = [u for u in units if u["family"] == "t1t2-shuffled-cue"]
   shuffled_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "SHUFFLED_CUE_ACCEPTED" for u in shuffled)

   # ---- E: continuity ---------------------------------------------------
   resume = [u for u in units if u["family"] == "resume-twin"]
   resume_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "ok" for u in resume)
   restart = [u for u in units if u["family"] == "restart-from-scratch"]
   restart_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "control_ok" for u in restart)

   # ---- E2E -------------------------------------------------------------
   e2e = [u for u in units if u["family"] == "e2e"]
   e2e_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "ok" for u in e2e)
   e2e_comparisons = [u for u in units if u["family"] in ("e2e-als-only", "e2e-icarus-only", "e2e-stateless")]
   e2e_comp_ok = all(u["status"] == "COMPLETED" and u["outcome"].get("verdict") == "ok" for u in e2e_comparisons)

   criteria = {
       "A": bool(acquisition_ok_rate == 1.0),
       "B": chain_ok and perturb_ok,
       "C": obstacle_ok,
       "D": learn_ok and mem_dis_ok and shuffled_ok,
       "E": resume_ok and restart_ok,
       "E2E": e2e_ok and e2e_comp_ok,
   }

   return {
       "acquisition_ok_rate": acquisition_ok_rate,
       "acq_units_ok": acq_ok, "acq_units_total": len(acq),
       "family_verdicts": classify_units([(u["status"], u["outcome"]) for u in units]),
       "criteria": criteria,
       "all_criteria_passed": all(criteria.values()),
   }


# --------------------------------------------------------------------------
# Execution — exclusive-locked, guarded matrix run (V2-F1..F5, F7 remediated).
# Mirrors the known-good v1 stage3_matrix.execute/_execute_locked contract.
# --------------------------------------------------------------------------
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _attempt_journal_v2(attempt_id: str, unit_id: str, u: Dict[str, Any], attempt_index: int,
                        adapter_instance_id: str, resumes_attempt_id: Optional[str],
                        provenance: Dict[str, str]):
    """A real hash-chained journal for one attempt (R3 provenance)."""
    from .journal import ExecutionJournal
    j = ExecutionJournal()
    j.append("runner", "attempt_start", attempt_id=attempt_id, unit_id=unit_id,
             unit_kind=u["kind"], attempt_index=attempt_index, seeds=u["seeds"],
             adapter_instance_id=adapter_instance_id, resumes_attempt_id=resumes_attempt_id,
             protocol_sha256=provenance.get("protocol_sha256"),
             runner_sha256=provenance.get("runner_sha256"),
             seed_manifest_sha256=provenance.get("seed_manifest_sha256"))
    return j


def _consistency_checks_v3(score: Dict[str, Any]) -> Dict[str, bool]:
    """v3/C1: machine-verifiable episode invariants, recorded per attempt.
    Non-fatal here; they become preregistered consistency checks in the v3
    protocol (journal chain, plan entries cover replans, injection recorded,
    plan-at-injection captured)."""
    j = score.get("journal_entries") or []
    plan_entries = [e for e in j if e.get("kind") == "plan"]
    return {
        "journal_chain_valid": bool(score.get("journal_chain_valid")),
        "plan_entries_cover_replans": bool(len(plan_entries) >= max(1, score.get("replans") or 0)),
        "obstacle_injection_recorded": bool(
            score.get("n_obstacle_injections") == 0
            or any(e.get("kind") == "obstacle_injected" for e in j)),
        "plan_at_injection_recorded": ("plan_at_injection" in score),
    }


def _subsystem_journal_v2(outcome: Dict[str, Any], attempt_id: str) -> Optional[Dict[str, Any]]:
    entries = outcome.get("journal_entries")
    if not entries:
        return None
    block = journal_block(entries)
    if not verify_journal_block(block):
        raise ValueError("subsystem journal entries failed chain verification")
    return block


def _write_views_v2(ledger: AttemptLedger, outdir: Path, results: Dict[str, Any],
                    lock: Optional[ExecutionLock] = None) -> None:
    """Write the DERIVED views (never authoritative) atomically."""
    derived = ledger.derived_units()
    write_json_exact(Path(outdir) / "units.json", {"units": derived})
    results["units"] = derived
    results["attempts"] = {uid: ledger.attempts(uid) for uid in ledger.unit_ids()}
    if lock is not None:
        results["lock"] = lock.evidence()
    write_json_exact(Path(outdir) / "stage3_results_v2.json", results)


def _finalize_lock_evidence_v2(outdir: Path, lock: ExecutionLock) -> None:
    p = Path(outdir) / "stage3_results_v2.json"
    if not p.exists():
        return
    try:
        data = load_json(p)
        data["lock"] = lock.evidence()
        atomic_write_json(p, data)
    except Exception:
        pass


class _InfraFault(Exception):
    """R1: a ledger rejection inside the execution loop is an infrastructure
    fault (rc 7), never a scientific unit result."""


def _report_infra_fault(outdir: Path, event: Dict[str, Any], exc: Exception) -> None:
    """R1: rc 7 stays explainable even if the ledger is unavailable — write the
    runner-side fault log AND stderr."""
    rec = {"at": _now_iso(), "event": event.get("event"), "attempt_id": event.get("attempt_id"),
           "unit_id": event.get("unit_id"), "error": f"{type(exc).__name__}: {exc}"}
    try:
        with open(outdir / "infrastructure_faults.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except OSError:
        pass
    print(f"[INFRA_FAULT rc=7] {rec['error']}", file=sys.stderr)


def _append_guarded(ledger: AttemptLedger, event: Dict[str, Any], outdir: Path) -> Dict[str, Any]:
    """R1 / spec S3: guard every ledger append in the execution loop."""
    try:
        return ledger.append(event)
    except CorruptAttemptHistory as exc:
        _report_infra_fault(outdir, event, exc)
        raise _InfraFault(str(exc)) from exc


def execute_v2(plan: Dict[str, Any], prereg: Dict[str, Any], outdir: Path,
               provenance: Dict[str, str], resume: bool = False,
               factories: Optional[Dict[str, Any]] = None,
               lock: Optional[ExecutionLock] = None,
               lock_dir: Optional[Path] = None,
               unit_runner: Any = None) -> int:
    """Reachable ONLY after preflight + authorization. V2-F1: the namespace is
    protocol_id + prereg sha + seed-manifest sha. V2-F2: the exclusive lock is
    taken BEFORE any substrate import and released on every exit path."""
    outdir = Path(outdir)
    ns = namespace_id(provenance.get("protocol_id", ""),
                      provenance.get("protocol_sha256", ""),
                      provenance.get("seed_manifest_sha256", ""))
    owns_lock = lock is None
    if lock is None:
        lock = ExecutionLock(Path(lock_dir) if lock_dir else default_lock_dir(REPO), ns)
        if not lock.acquire(provenance.get("runner_sha256", "")):
            return 6  # LOCK_REFUSED — nothing imported, nothing acquired
    try:
        return _execute_locked_v2(plan, prereg, outdir, provenance, resume,
                                  factories, lock, unit_runner)
    except _InfraFault:
        return 7                                       # R1: LEDGER_FAULT — distinct from unit results
    finally:
        if owns_lock:
            lock.release()
            _finalize_lock_evidence_v2(outdir, lock)


def _execute_locked_v2(plan: Dict[str, Any], prereg: Dict[str, Any], outdir: Path,
                       provenance: Dict[str, str], resume: bool,
                       factories: Optional[Dict[str, Any]], lock: ExecutionLock,
                       unit_runner: Any) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    ledger = AttemptLedger(outdir / "attempts.jsonl")
    try:
        ledger.load()                                  # V2-F4: load + validate history, fail closed
    except CorruptAttemptHistory:
        return 5
    if factories is None:
        factories = default_factories()               # real substrates (lazy, post-lock)
    if unit_runner is None:
        unit_runner = run_unit_v2
    units = plan.get("units") or build_units_v2(plan)   # v3: exact scope-checked unit list
    write_json_exact(outdir / "PLAN.json", plan)
    results: Dict[str, Any] = {
        "header": dict(provenance),
        "protocol_id": plan["protocol_id"], "protocol_version": plan["protocol_version"],
        "protocol_sha256": provenance.get("protocol_sha256"),
        "seed_manifest_sha256": provenance.get("seed_manifest_sha256"),
        "runner_sha256": provenance.get("runner_sha256"),     # V2-F7 provenance
        "acquired_location": plan["acquired_location"], "threshold_hz": plan["threshold_hz"],
        "units": {}, "attempts": {}, "lock": lock.evidence(),
    }
    derived = ledger.derived_units()
    for u in units:                                    # V2-F4: finished units recorded, never re-run
        if ledger.unit_status(u["unit_id"]) in FINAL_STATUSES:
            results["units"][u["unit_id"]] = derived.get(u["unit_id"], {})
    open_units = [u for u in units if ledger.unit_status(u["unit_id"]) in OPEN_STATUSES]
    if open_units and not resume:
        return 4                                       # PARTIAL_RUN_DETECTED — explicit --resume required
    adapter_counter = 0
    for u in units:
        uid = u["unit_id"]
        st = ledger.unit_status(uid)
        if st in FINAL_STATUSES:
            continue                                   # V2-F4: no duplicate acquisition
        existing = ledger.attempts(uid)
        if existing and st in OPEN_STATUSES and len(existing) >= MAX_ATTEMPTS_PER_UNIT:
            last_id = existing[-1]["attempt_id"]
            excl_j = _attempt_journal_v2(last_id, uid, u, len(existing), "none", last_id, provenance)
            excl_j.append("runner", "attempt_excluded", attempt_id=last_id, unit_id=uid,
                          reason="max resume attempts reached; substrate history uncertain")
            _append_guarded(ledger, {"event": "attempt_excluded", "attempt_id": last_id, "unit_id": uid,
                                     "status": "EXCLUDED", "attempt_index": len(existing),
                                     "reason": "max resume attempts reached; substrate history uncertain",
                                     "journal": journal_block(excl_j.as_dicts())}, outdir)
            _write_views_v2(ledger, outdir, results, lock)
            continue
        attempt_index = len(existing)
        attempt_id = f"{uid}.r{attempt_index}"
        resumes_attempt_id = existing[-1]["attempt_id"] if existing else None
        adapter_counter += 1
        adapter = factories["icarus"]()                # FRESH adapter per attempt (frozen rule)
        adapter_instance_id = f"icarus#{adapter_counter}@{id(adapter)}"
        journal = _attempt_journal_v2(attempt_id, uid, u, attempt_index, adapter_instance_id,
                                      resumes_attempt_id, provenance)
        begin = {"event": "attempt_begin", "attempt_id": attempt_id, "unit_id": uid,
                 "kind": u["kind"], "attempt_index": attempt_index, "seeds": u["seeds"],
                 "adapter_instance_id": adapter_instance_id,
                 "resumes_attempt_id": resumes_attempt_id,
                 "started_at": _now_iso(), "status": "RUNNING"}
        begin.update(provenance)                       # V2-F7: full provenance on every attempt
        _append_guarded(ledger, begin, outdir)
        try:
            status, outcome = unit_runner(u, factories, plan, outdir, adapter)
        except KeyboardInterrupt:                     # V2-F5: interruption handled, never COMPLETED
            journal.append("runner", "attempt_interrupted", attempt_id=attempt_id, unit_id=uid)
            outcome = {"attempt_id": attempt_id, "reason": "process interrupted",
                       "journal_hash": journal.head_hash()}
            _append_guarded(ledger, {"event": "attempt_end", "attempt_id": attempt_id, "unit_id": uid,
                                     "status": "INTERRUPTED", "outcome": outcome,
                                     "journal": journal_block(journal.as_dicts(), complete=False),
                                     "finished_at": _now_iso()}, outdir)
            _write_views_v2(ledger, outdir, results, lock)
            return 130
        except Exception as e:                         # V2-F5: containment; guard -> GUARD_FIRED (precedence 1)
            status = classify_exception(e)
            journal.append("runner", "attempt_exception", attempt_id=attempt_id, unit_id=uid,
                           error=f"{type(e).__name__}: {e}")
            outcome = {"attempt_id": attempt_id, "error": f"{type(e).__name__}: {e}"}
        exclusion_reason = None
        if status == "EXCLUDED":
            # R1/S1: EXCLUDED is a unit disposition, never an attempt_end status.
            # Emit a schema-valid terminal end FIRST, then attempt_excluded; a crash
            # between the two records leaves FAILED — the conservative direction (C-T3).
            exclusion_reason = str((outcome or {}).get("verdict") or "excluded by runner disposition")
            outcome = dict(outcome or {})
            outcome["disposition"] = "EXCLUDED"
            outcome["exclusion_reason"] = exclusion_reason
            status = "FAILED"
        subsystem = None
        try:
            subsystem = _subsystem_journal_v2(outcome, attempt_id)
        except ValueError as exc:
            status = "FAILED"
            outcome = {"attempt_id": attempt_id, "error": f"journal integrity failure: {exc}"}
            journal.append("runner", "journal_integrity_failure", attempt_id=attempt_id,
                           unit_id=uid, error=str(exc))
        journal.append("runner", "attempt_end", attempt_id=attempt_id, unit_id=uid, status=status)
        outcome = dict(outcome)
        outcome["journal_hash"] = journal.head_hash()
        end = {"event": "attempt_end", "attempt_id": attempt_id, "unit_id": uid, "status": status,
               "outcome": outcome, "journal": journal_block(journal.as_dicts()),
               "finished_at": _now_iso()}
        if subsystem is not None:
            end["subsystem_journal"] = subsystem
        _append_guarded(ledger, end, outdir)
        if exclusion_reason is not None:
            excl_j = _attempt_journal_v2(attempt_id, uid, u, attempt_index, adapter_instance_id,
                                         resumes_attempt_id, provenance)
            excl_j.append("runner", "attempt_excluded", attempt_id=attempt_id, unit_id=uid,
                          reason=exclusion_reason)
            _append_guarded(ledger, {"event": "attempt_excluded", "attempt_id": attempt_id,
                                     "unit_id": uid, "status": "EXCLUDED",
                                     "attempt_index": attempt_index,
                                     "reason": exclusion_reason,
                                     "journal": journal_block(excl_j.as_dicts())}, outdir)
        _write_views_v2(ledger, outdir, results, lock)
    return 0


def run_matrix_v2(prereg_path: Any = DEFAULT_PREREG, seeds_path: Any = DEFAULT_SEEDS,
                  manifest_path: Any = DEFAULT_MANIFEST, expect_prereg_sha: Optional[str] = None,
                  outdir: Any = V2_OUTDIR, authorization_path: Any = None, resume: bool = False,
                  preflight_only: bool = False, factories: Optional[Dict[str, Any]] = None,
                  lock_dir: Optional[Path] = None, unit_runner: Any = None,
                  root: Path = REPO) -> Dict[str, Any]:
    """Full guarded entry point: preflight -> authorization (V2-F3) -> execute_v2.

    Dispatches on the manifest record: FROZEN_PROTOCOL_MANIFEST_V3 routes to
    preflight_v3 + verify_authorization_v3 (v3 execution-safety path, fails
    closed); anything else uses the frozen v2 path. The v3 path additionally
    pins the outdir to results/m1_stage3_v3 BEFORE any substrate is constructed."""
    outdir = Path(outdir)
    manifest_path = Path(manifest_path)
    try:
        mrec = (load_json(manifest_path) or {}).get("record")
    except Exception:
        mrec = None
    is_v3 = (mrec == V3_MANIFEST_RECORD)
    if is_v3:
        outdir = V3_OUTDIR  # scope pinned: never write outside the v3 package
    execution_dir = outdir / "execution"
    if is_v3:
        pf = preflight_v3(Path(prereg_path), expect_prereg_sha, Path(seeds_path),
                          manifest_path, root=root)
    else:
        pf = preflight_v2(Path(prereg_path), expect_prereg_sha, Path(seeds_path),
                          manifest_path, root=root)
    if not pf["ok"]:
        return {"ok": False, "stage": "preflight", "rc": 2, "preflight": pf}
    runner_sha = sha256_file(Path(__file__))
    if preflight_only:
        return {"ok": True, "stage": "preflight_only", "rc": 0, "preflight": pf,
                "prereg_sha256": pf["prereg_sha256"], "runner_sha256": runner_sha}
    if not authorization_path:
        return {"ok": False, "stage": "not_authorized", "rc": 3,
                "runner_sha256": runner_sha, "prereg_sha256": pf["prereg_sha256"]}
    if is_v3:
        # V3: hash-bound authorization + scope verified before substrate import
        auth = verify_authorization_v3(Path(authorization_path), runner_sha, pf,
                                       outdir, root=root)
    else:
        # V2-F3: real signature — auth PATH + runner/prereg/seed hashes + manifest
        auth = verify_authorization(Path(authorization_path), runner_sha, pf["prereg_sha256"],
                                    pf["seeds_sha256"], pf["manifest"], frozen_outdir=outdir)
    if not auth["ok"]:
        return {"ok": False, "stage": "authorization_failed", "rc": 3,
                "authorization": auth, "runner_sha256": runner_sha}
    provenance = {"protocol_id": pf["prereg"]["protocol_id"],
                  "protocol_sha256": pf["prereg_sha256"],
                  "seed_manifest_sha256": pf["seeds_sha256"],
                  "runner_sha256": runner_sha}
    if is_v3:
        # V3: the plan carries the EXACT 30 authorized units (preflight verified
        # equality with the frozen carried_units set).
        plan = build_plan_v3(pf["prereg"], pf["seeds"])
        plan["units"] = build_units_v3(pf["prereg"], pf["seeds"])
    else:
        plan = build_plan_v2(pf["prereg"], pf["seeds"])
    rc = execute_v2(plan, pf["prereg"], execution_dir, provenance, resume=resume,
                    factories=factories, lock_dir=lock_dir, unit_runner=unit_runner)
    return {"ok": rc == 0, "stage": "executed", "rc": rc, "authorization": auth,
            "provenance": provenance, "runner_sha256": runner_sha}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="M1 Stage 3 Gate 2 v2 runner (PREPARED; execution requires authorization)")
    parser.add_argument("--prereg", type=Path, default=DEFAULT_PREREG)
    parser.add_argument("--seeds", type=Path, default=DEFAULT_SEEDS)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--expect-prereg-sha256", type=str, default=None)
    parser.add_argument("--out", type=Path, default=V2_OUTDIR / "execution")
    parser.add_argument("--authorization", type=Path, default=None,
                        help="Gate 2 v2 authorization record (external to the frozen outdir, "
                             "hash-pinned, with approval metadata)")
    parser.add_argument("--resume", action="store_true",
                        help="explicitly re-attempt units logged INTERRUPTED (fresh adapter, new attempt id)")
    parser.add_argument("--preflight-only", action="store_true",
                        help="verify hashes and report; never loads substrates, never executes")
    args = parser.parse_args(argv)
    outdir = args.out.parent if args.out.name == "execution" else args.out
    report = run_matrix_v2(prereg_path=args.prereg, seeds_path=args.seeds,
                           manifest_path=args.manifest,
                           expect_prereg_sha=args.expect_prereg_sha256,
                           outdir=outdir, authorization_path=args.authorization,
                           resume=args.resume, preflight_only=args.preflight_only)
    print(json.dumps(report, indent=1, default=str)[:4000])
    return int(report.get("rc", 1))


if __name__ == "__main__":
    raise SystemExit(main())
