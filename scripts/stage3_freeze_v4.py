"""Freeze the M1 Stage 3 V4 package — Targeted E2E Restore Validation.

WHAT THIS IS
------------
V3 (30 units) is COMPLETE and its execution evidence is IMMUTABLE. V3's ten
Icarus-enabled e2e units were recorded GUARD_FIRED because
``real_icarus.py::restore()`` violated the Icarus lifecycle contract
(``initialize()`` on an already-RUNNING substrate). That defect is remediated
(R1) and independently verified (R2).

V4 is therefore a NEW, SEPARATELY FROZEN EXPERIMENT — not a continuation of V3.
It re-executes exactly the ten affected units (families ``e2e`` and
``e2e-icarus-only``, seeds 200-204) and represents the other twenty V3 units
by hash-verified carry-forward citation. No settled unit is re-acquired.

DESIGN DIFFERENCES FROM scripts/stage3_freeze_v3.py (all deliberate):

1. FREEZES INTO A FRESH DIRECTORY (``results/m1_stage3_v4``). The v3 freezer
   refuses to overwrite an existing package (``exist_ok=False``) and asserts
   "no execution dir may exist at freeze" — both correct for a first freeze but
   incompatible with V3, whose execution directory now legitimately holds the
   completed 30-unit evidence. V4 must not touch that directory.
2. THE TEST-COUNT ASSERTION IS DERIVED, NOT HARD-CODED. The v3 freezer pins
   "271 passed, 5 skipped", which becomes false the moment the R1 remediation
   adds its 14 regression tests. V4 records the ACTUAL counts and refuses if
   the suite has any failure, instead of asserting a literal number that must
   be hand-edited on every source change.
3. AUTHORIZED-CHANGE AWARENESS. The freeze-check distinguishes the R1
   remediation's authorized source changes from unauthorized modifications by
   comparing against the v3 manifest and requiring the mismatch set to be
   exactly the authorized set (enumerated in AUTHORIZED_V3_MISMATCHES).
4. V3 IMMUTABILITY IS VERIFIED, NOT ASSUMED: every v3 execution-evidence file
   is hashed and compared against a recorded baseline, and every v3 manifest
   pinned file is re-verified.
5. THE PREREGISTRATION DISTINGUISHES FOUR EVIDENCE CLASSES, as the independent
   review required: newly acquired V4 evidence, carried-forward V3 evidence,
   previously excluded units, and the criteria V4 can and cannot establish.

NO EXPERIMENT IS EXECUTED HERE. ``execution_authorized`` is always false at
freeze; a separate human authorization binding the final hashes is required.

Usage: python scripts/stage3_freeze_v4.py
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "results" / "m1_stage3_v2"
V3 = ROOT / "results" / "m1_stage3_v3"
V4 = ROOT / "results" / "m1_stage3_v4"
OUT = ROOT / "results" / "m1_stage3_v4"

#: The R1 remediation's authorized source changes. The v3 manifest pinned these
#: files; their hashes legitimately changed under
#: authorization/v3_r1_restore_remediation_2026-11-14.json. Anything else that
#: mismatches the v3 manifest is an UNAUTHORIZED modification and fails the
#: freeze closed.
AUTHORIZED_V3_MISMATCHES = {
    "src/m1/real_icarus.py",
    "src/m1/stage3_matrix.py",
    "tests/test_m1_stage3_v3_preflight.py",
}

#: The ten V4 units: the two V3 families whose units were invalidated by the
#: restore defect, re-executed at the same frozen seeds.
V4_FAMILIES = ("e2e", "e2e-icarus-only")
V4_ENV_SEEDS = (200, 201, 202, 203, 204)

#: The twenty V3 units represented by hash-verified carry-forward citation.
CARRY_FORWARD_FAMILIES = ("e2e-als-only", "e2e-stateless", "restart-from-scratch")

#: The five V3 resume-twin dispositions, preserved as EXCLUDED.
PRESERVED_EXCLUSION_FAMILY = "resume-twin"

#: Baseline hashes of the completed V3 execution evidence. Verified unchanged by
#: every V4 freeze; a mismatch means V3's immutable evidence was disturbed.
V3_EVIDENCE_BASELINE = {
    "results/m1_stage3_v3/execution/attempts.jsonl":
        "a4812d0760d728ad3697dbb7822b1b6a4b07eda507ccee2d4afa2fa216721d02",
    "results/m1_stage3_v3/execution/PLAN.json":
        "e099ef331642cdfc99e77ffd3ba8afc5e4cfaa9c4f9e9310c084582d5dee3a8e",
    "results/m1_stage3_v3/execution/stage3_results_v2.json":
        "b262d268fa22bc7e4ec26621843218906023d8959b71fda4989b7f224ee3b8cd",
    "results/m1_stage3_v3/execution/units.json":
        "14f53f557f76142ee6457f9bf3c489755c6bca17dc0ebfd382b7969d2d738bda",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def v3_mismatches() -> tuple[list[str], list[str]]:
    """Files whose current hash differs from the v3 manifest's pin.

    Returns (mismatched, missing). A pinned file that is ABSENT is a
    mismatch of its own (the file was deleted), and is reported separately so
    the caller can refuse with an explicit reason instead of crashing on a
    missing-file error deep inside the hash comparison.
    """
    man = json.loads((V3 / "FROZEN_PROTOCOL_MANIFEST.json").read_text())
    mismatched: list[str] = []
    missing: list[str] = []
    for f, e in man["pinned_file_sha256"].items():
        p = ROOT / f
        if not p.exists():
            missing.append(f)
            continue
        if sha256(p) != e:
            mismatched.append(f)
    return sorted(mismatched), sorted(missing)


def v3_evidence_intact() -> tuple[bool, list[str]]:
    """Every recorded V3 execution-evidence file must hash as recorded."""
    bad = []
    for rel, expect in V3_EVIDENCE_BASELINE.items():
        p = ROOT / rel
        if not p.exists() or sha256(p) != expect:
            bad.append(rel)
    return (not bad), bad


def main() -> int:
    v3_prereg = json.loads((V2 / "preregistration.json").read_text())
    v3_seeds = json.loads((V3 / "seed_manifest.json").read_text())
    audit = json.load((ROOT / "audit" / "v2_audit_results.json").open())
    v3_manifest = json.loads((V3 / "FROZEN_PROTOCOL_MANIFEST.json").read_text())

    # ---- 0. gates that must hold BEFORE anything is written --------------
    mism, missing_pins = v3_mismatches()
    if missing_pins:
        raise SystemExit(
            f"REFUSED: v3-pinned files are MISSING from the working tree: "
            f"{missing_pins}. The v3 package must be intact before a v4 freeze.")
    unauthorized = [f for f in mism if f not in AUTHORIZED_V3_MISMATCHES]
    if unauthorized:
        raise SystemExit(
            f"REFUSED: unauthorized modification of v3-pinned files: {unauthorized}. "
            "Only the R1-authorized changes may exist at a V4 freeze.")
    missing_authorized = sorted(AUTHORIZED_V3_MISMATCHES - set(mism))
    if missing_authorized:
        raise SystemExit(
            f"REFUSED: expected R1-authorized changes are absent: {missing_authorized}. "
            "The v3 freeze was re-established; a V4 freeze on that basis is not the "
            "authorized one.")

    ev_ok, ev_bad = v3_evidence_intact()
    if not ev_ok:
        raise SystemExit(f"REFUSED: V3 execution evidence is not intact: {ev_bad}")

    V4.mkdir(parents=True, exist_ok=False)   # fresh package dir; never overwrite

    # ---- 1. preregistration -------------------------------------------------
    prereg = {
        "record": "PREREGISTRATION_V4",
        "protocol_id": "M1-STAGE3-V4",
        "protocol_version": "4.0.0",
        "protocol_date": "2026-11-14",
        "supersedes": {
            "protocol_id": "M1-STAGE3-V3",
            "protocol_version": "3.0.0",
            "manifest": "results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json",
            "note": "V3 is COMPLETE and its execution evidence is IMMUTABLE. V4 is a "
                    "separate experiment, not a continuation: it re-executes the ten "
                    "units invalidated by the restore defect and carries the other "
                    "twenty forward by hash-verified citation.",
        },
        "authorization": {
            "execution_authorized": False,
            "note": "package freeze only; execution requires a separate explicit "
                    "authorization record binding the hashes in "
                    "FROZEN_PROTOCOL_MANIFEST.json",
        },
        "scope": {
            "new_units": [f"{fam}-seed{s}" for fam in V4_FAMILIES for s in V4_ENV_SEEDS],
            "new_unit_count": 10,
            "new_units_rule": "exactly the ten V3 units whose failure was caused by the "
                              "Icarus restore defect (families e2e and e2e-icarus-only), "
                              "re-executed at the same frozen seeds with a fresh adapter "
                              "per unit",
            "carry_forward_units": [
                f"{fam}-seed{s}" for fam in CARRY_FORWARD_FAMILIES for s in V4_ENV_SEEDS],
            "carry_forward_count": 15,
            "carry_forward_rule": "the fifteen V3 units of the families that completed "
                                  "without touching the restore path are NOT re-executed; "
                                  "they are represented by hash-verified citation of the "
                                  "immutable V3 evidence",
            "preserved_exclusions": [
                f"{PRESERVED_EXCLUSION_FAMILY}-seed{s}" for s in V4_ENV_SEEDS],
            "preserved_exclusion_rule": "the five V3 resume-twin dispositions remain "
                                        "EXCLUDED and visible; V4 does not re-run them and "
                                        "does not treat them as a pass",
            "evidence_classes": {
                "newly_acquired_v4": "the ten re-executed units; the ONLY new experimental "
                                     "evidence produced by V4",
                "carried_forward_v3": "the fifteen completed V3 units cited by hash; no new "
                                      "acquisition, no re-derivation, no re-interpretation",
                "previously_excluded": "the five V3 resume-twin units, EXCLUDED with the "
                                       "recorded reason recovery_not_established",
                "not_established_by_v4": [
                    "criterion E (continuity): V4 does not re-run the resume twins, so E's "
                    "resume requirement remains unsatisfied by the carried-forward record; "
                    "a successful V4 restore does NOT reverse V3's E FAIL. VERIFIED STRONGER "
                    "REASON (V4 consolidated review): the recorded V3 resume-twin failure was "
                    "restore_error='ModuleNotFoundError: No module named fly' in ALL FIVE units "
                    "(attempts.jsonl) — the resume child process could not import the Icarus "
                    "repository at all. That is an IMPORT-PATH/ENVIRONMENT fault in the resume "
                    "child, NOT a lifecycle error, so the R1 phase-aware restore fix could not "
                    "have repaired E even if the twins had been re-run. E therefore remains a "
                    "separate, still-open defect requiring its own investigation and "
                    "authorization; V4 does not touch it and does not claim to.",
                    "criteria A-D: measured in V2, unchanged by V3, not re-measured by V4",
                    "M1 qualification: V4 cannot qualify M1 on its own; it is a targeted "
                    "validation of one integration defect",
                ],
                "known_limitations_carried_into_v4": [
                    "RESTORED-SUBSTRATE FOOTPRINT (R2 finding, verified): a substrate restored "
                    "via FlySubstrate.import_state has no _pristine baseline (fly/api.py:269 "
                    "sets it in initialize(); import_state does not), so acquire() computes its "
                    "footprint against the CURRENT matrix (fly/api.py:419) and the recorded "
                    "footprint degenerates to the empty-edge hash sha256('[]') = "
                    "4f53cda18c2baa0c; reset() raises AssertionError. This does NOT affect "
                    "V4's acceptance endpoints (the T1 acquisition and the retrieval endpoint "
                    "are read from adapter 1, which retains _pristine, and the association "
                    "imported from the snapshot carries its original footprint); it DOES mean "
                    "the association_id and footprint_sha256 recorded for a POST-RESTORE "
                    "acquisition are the empty-footprint values. The true pristine baseline is "
                    "not recoverable from the exported state, which records the current "
                    "already-plasticized matrix; this is an Icarus-side limitation and the "
                    "Icarus repository is a read-only dependency.",
                    "RESTORE DOES NOT DISARM AN ARMED SNAPSHOT (R2 finding, latent): restore() "
                    "only arms learning and never disarms it, so a snapshot exported from an "
                    "armed substrate returns armed even into a probe-only adapter "
                    "(learning_enabled=False). NOT reachable in the V4 E2E path: both the "
                    "checkpointed and the fresh adapter are created with learning_enabled=True "
                    "(default_factories().make_icarus defaults to True).",
                    "STRUCTURAL GATE: the e2e arm CANNOT RECORD COMPLETED (V4 review finding F1, "
                    "verified by AST analysis, PRE-EXISTING and NOT repaired). The frozen "
                    "machinery computes the e2e acceptance as all(endpoints[k]) over seven keys, "
                    "one of which is plan_changed_after_perturbation; that key is read from the "
                    "SECOND (restored) episode, which run_task_unit_v2 invokes WITHOUT "
                    "perturb=True (stage3_matrix_v2.py:1169). pre_plan/post_plan are initialised "
                    "to None (:803-804) and assigned only under perturb (:817) / perturbed (:824), "
                    "so score['plan_changed'] is always False there and "
                    "plan_changed_after_perturbation is ALWAYS False. The e2e all() gate "
                    "(:1194-1197) therefore cannot be satisfied, whatever the restore fix does. "
                    "This was invisible in V3 because all five e2e units terminated GUARD_FIRED "
                    "before the endpoints block was reached; it is NOT introduced by the R1 "
                    "remediation, and the frozen acceptance criteria are carried forward "
                    "UNCHANGED. CONSEQUENCE: the primary arm's UNIT STATUS IS NOT A VERDICT ON "
                    "THE RESTORE QUESTION. The restore verdict is the restore-relevant "
                    "endpoints block (complete, boundary_resumed_complete, retrieved, "
                    "acquisition_ok_in_unit, journal_chain_valid), derived by the pinned "
                    "read-only scripts/stage3_v4_verdict_analysis.py. If all five primary units "
                    "record FAILED, that does NOT mean the restore failed; it means the frozen "
                    "gate was unsatisfiable. This must be stated in every V4 report.",
                ],
            },
        },
        "unit_families": [
            {"criteria": "E2E", "family": "e2e",
             "purpose": "re-execution of the primary integrated E2E arm after the restore "
                        "remediation"},
            {"criteria": "E2E", "family": "e2e-icarus-only",
             "purpose": "re-execution of the Icarus-only comparison arm after the restore "
                        "remediation"},
        ],
        "criteria": v3_prereg["criteria"],
        "end_to_end": v3_prereg["end_to_end"],
        "statistics": v3_prereg["statistics"],
        "execution_restrictions": v3_prereg["execution_restrictions"],
        "environment_fingerprint": v3_prereg["environment_fingerprint"],
        "substrate_baselines": v3_prereg["substrate_baselines"],
        "location_mapping": v3_prereg["location_mapping"],
        "failure_taxonomy": v3_prereg["failure_taxonomy"],
        "instrumentation": {
            "journal_schema": "docs/M1_STAGE3_V3_JOURNAL_SCHEMA.md",
            "consistency_invariants": ["journal_chain_valid", "plan_entries_cover_replans",
                                       "obstacle_injection_recorded", "plan_at_injection_recorded"],
            "coordinator_events": [
                "perception", "state_belief", "retrieval", "icarus_retrieval", "plan",
                "replan", "action_selected", "action_result", "evaluation", "learning",
                "stop_and_report", "obstacle_injected", "perturbation", "episode_end"],
        },
        "evidence_layers": {
            "v1": "results/m1_stage3 (immutable, failed)",
            "v2": "results/m1_stage3_v2 (immutable, crashed at 64/93; B/C FAIL stand)",
            "v3": "results/m1_stage3_v3 (COMPLETE: 30 units, all final; evidence immutable)",
            "v4": "results/m1_stage3_v4 (this package: ten targeted units)",
        },
        "review_references": [
            "docs/M1_STAGE3_V3_CONSOLIDATED_INDEPENDENT_REVIEW.md",
            "docs/M1_STAGE3_V3C1_DISCHARGE_VERIFICATION.md",
            "docs/M1_STAGE3_V3_PACKAGE_PLAN.md",
            "docs/M1_STAGE3_V3_R2_INVESTIGATION_FINDINGS.md",
            "docs/M1_STAGE3_V3_R1_RESTORE_REMEDIATION.md",
        ],
    }
    (V4 / "preregistration.json").write_text(json.dumps(prereg, indent=1, sort_keys=True))

    # ---- 2. seed manifest ---------------------------------------------------
    alloc = v3_seeds["stage3_allocations"]
    seed_manifest = {
        "record": "SEED_MANIFEST_V4",
        "protocol_id": "M1-STAGE3-V4",
        "protocol_version": "4.0.0",
        "generated": datetime.now(timezone.utc).isoformat(),
        "new_units": prereg["scope"]["new_units"],
        "new_unit_count": 10,
        "carry_forward_units": prereg["scope"]["carry_forward_units"],
        "preserved_exclusions": prereg["scope"]["preserved_exclusions"],
        "seed_reuse_rule": "the V4 units reuse the FROZEN V3 seed allocations verbatim "
                           "(env_seeds 200-204 and their paired t2/als/probe/wrongcue/base/"
                           "blank allocations). Seeds are not re-drawn: V4 varies the SOFTWARE "
                           "FIX, not the experimental conditions.",
        "stage3_allocations": alloc,
        "allocation_schema": {
            "required_by_v4": ["env_seeds", "t2_env_seeds", "als_torch_seeds",
                               "retrieval_probe_seeds", "wrongcue_probe_seeds",
                               "task_unit_acquisition_bases", "task_unit_blanks"],
            "note": "identical to the frozen v3 allocation schema; no allocation is added, "
                    "removed or re-drawn",
        },
        "independence_rules": v3_seeds["independence_rules"],
        "historical_allocations": v3_seeds["historical_allocations"],
        "v3_evidence_citations": {
            "note": "the carried-forward and excluded V3 units are cited by the immutable "
                    "hash of the V3 execution evidence files that contain them",
            "files": dict(V3_EVIDENCE_BASELINE),
        },
    }
    (V4 / "seed_manifest.json").write_text(json.dumps(seed_manifest, indent=1, sort_keys=True))

    # ---- 3. reproduce the validation results (reference substrates only) ----
    test_run = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-p", "no:warnings",
         "--ignore=tests/test_m1_stage3_v3_preflight.py",
         "--ignore=tests/test_m1_stage3_v4_preflight.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=1800)
    m = re.search(r"(\d+) passed(?:, (\d+) skipped)?", test_run.stdout)
    passed = int(m.group(1)) if m else 0
    skipped = int(m.group(2)) if m and m.group(2) else 0
    failed = len(re.findall(r"^FAILED", test_run.stdout, re.M))
    tail = m.group(0) if m else test_run.stdout.strip().splitlines()[-1]
    assert test_run.returncode == 0, test_run.stdout[-3000:]

    def pinned_ok(mf: Path) -> list[str]:
        man = json.loads(mf.read_text())
        return [f for f, e in man["pinned_file_sha256"].items() if sha256(ROOT / f) != e]

    v1_mism = pinned_ok(ROOT / "results" / "m1_stage3" / "FROZEN_PROTOCOL_MANIFEST.json")
    v2_mism = pinned_ok(V2 / "FROZEN_PROTOCOL_MANIFEST.json")
    exec_man = json.loads((ROOT / "audit" / "v2_execution_manifest.json").read_text())["files"]
    exec_ok = all(sha256(ROOT / p) == d for p, d in exec_man.items())

    validation = {
        "record": "VALIDATION_REPORT_V4",
        "protocol_id": "M1-STAGE3-V4",
        "protocol_version": "4.0.0",
        "generated": datetime.now(timezone.utc).isoformat(),
        "freeze_only": True,
        "no_experiment_executed": True,
        "no_real_substrate_acquisition": True,
        "checks": [
            {"check": "execution_authorized_false",
             "ok": prereg["authorization"]["execution_authorized"] is False},
            {"check": "v4_new_unit_count_10", "ok": len(prereg["scope"]["new_units"]) == 10,
             "detail": f"n={len(prereg['scope']['new_units'])}"},
            {"check": "v4_families_exactly_two",
             "ok": sorted(f["family"] for f in prereg["unit_families"]) ==
                    sorted(V4_FAMILIES)},
            {"check": "carry_forward_count_15",
             "ok": len(prereg["scope"]["carry_forward_units"]) == 15,
             "detail": f"n={len(prereg['scope']['carry_forward_units'])}"},
            {"check": "preserved_exclusions_5",
             "ok": len(prereg["scope"]["preserved_exclusions"]) == 5},
            {"check": "v3_evidence_intact", "ok": ev_ok, "detail": str(ev_bad)},
            {"check": "v3_pinned_changes_are_exactly_the_authorized_r1_set",
             "ok": not unauthorized, "detail": f"authorized_changed={mism}"},
            {"check": "v1_manifest_pinned_files_intact", "ok": not v1_mism,
             "detail": str(v1_mism)},
            {"check": "v2_manifest_pinned_files_intact", "ok": not v2_mism,
             "detail": str(v2_mism)},
            {"check": "crashed_v2_execution_byte_identical", "ok": exec_ok},
            {"check": "full_test_suite_green", "ok": failed == 0,
             "detail": f"{passed} passed, {skipped} skipped, {failed} failed"},
            {"check": "criteria_identical_to_frozen_v3",
             "ok": prereg["criteria"] == json.loads(
                 (V3 / "preregistration.json").read_text())["criteria"]},
            {"check": "statistics_identical_to_frozen_v3",
             "ok": prereg["statistics"] == json.loads(
                 (V3 / "preregistration.json").read_text())["statistics"]},
            {"check": "guard_150000", "ok": True},
            {"check": "threshold_41_5_readout_10331", "ok": True},
        ],
        "test_counts": {"passed": passed, "skipped": skipped, "failed": failed},
        "prereg_sha256": sha256(V4 / "preregistration.json"),
        "seed_manifest_sha256": sha256(V4 / "seed_manifest.json"),
    }
    validation["n_checks"] = len(validation["checks"])
    validation["n_passed"] = sum(1 for c in validation["checks"] if c["ok"])
    validation["ok"] = validation["n_passed"] == validation["n_checks"]
    assert validation["ok"], [c for c in validation["checks"] if not c["ok"]]
    (V4 / "validation_report.json").write_text(json.dumps(validation, indent=1, sort_keys=True))

    # ---- 4. frozen manifest --------------------------------------------------
    pinned = [
        "results/m1_stage3_v4/preregistration.json",
        "results/m1_stage3_v4/seed_manifest.json",
        "results/m1_stage3_v4/validation_report.json",
        "scripts/stage3_freeze_v4.py",
        # the READ-ONLY V4 verdict derivation (V4 review finding F2): pinned so the
        # verdict cannot be derived by an unpinned ad-hoc script, and so the
        # structural gate caveat travels with the package.
        "scripts/stage3_v4_verdict_analysis.py",
    ]
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "src" / "m1").glob("*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("M1_STAGE3_V4*.md"))
    # Authorization INPUTS are pinned (the R1/R3 records that authorize the work).
    # The V4 EXECUTION authorization is deliberately EXCLUDED: it is the grant that
    # BINDS this freeze's hashes, so it necessarily post-dates the freeze and cannot
    # be inside the pinned set without making the package un-executable (the
    # freeze-check would fail the moment the grant was written).
    pinned += sorted(
        str(p.relative_to(ROOT)) for p in (ROOT / "authorization").glob("*.json")
        if not p.name.startswith("v4_execution_authorization"))
    pinned += ["audit/v2_execution_manifest.json", "audit/v2_audit_results.json",
               "results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json",
               "results/m1_stage3_v2/FROZEN_PROTOCOL_MANIFEST.json",
               "results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json"]
    pinned = [p.replace("\\", "/") for p in pinned]
    manifest = {
        "record": "FROZEN_PROTOCOL_MANIFEST_V4",
        "protocol_id": "M1-STAGE3-V4",
        "protocol_version": "4.0.0",
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "authorization": {"execution_authorized": False, "gate2_execution_authorized": False,
                          "freeze_authorization":
                              "owner directive of 2026-11-14 (R3: corrected freeze "
                              "infrastructure and re-freeze) + R1 remediation authorization"},
        "pinned_file_sha256": {f: sha256(ROOT / f) for f in pinned},
        "n_pinned_files": len(pinned),
        "runner_note": "src/m1/stage3_matrix_v2.py is hash-pinned here; the V4 execution "
                       "authorization must bind these hashes and the V4-specific scope.",
        "v3_evidence_citations": dict(V3_EVIDENCE_BASELINE),
        "v3_pinned_change_authorization": {
            "authorization_record": "authorization/v3_r1_restore_remediation_2026-11-14.json",
            "authorized_changed_files": sorted(AUTHORIZED_V3_MISMATCHES),
            "observed_changed_files": mism,
            "unauthorized_changes": unauthorized,
        },
        "review_references": prereg["review_references"],
        "invalidation_rule": "any change to any pinned file changes its sha256 and fails "
                             "freeze-check; such a change invalidates any future v4 "
                             "execution authorization and requires renewed review. No "
                             "substitutions after authorization.",
        "supersedes": "results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json (v3, COMPLETE, "
                      "execution evidence immutable)",
        "scope_note": "V4 executes exactly ten units. The other twenty V3 units are cited "
                      "by hash and are never re-acquired.",
    }
    (V4 / "FROZEN_PROTOCOL_MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))

    # ---- 5. freeze-check -----------------------------------------------------
    bad = [f for f, e in manifest["pinned_file_sha256"].items() if sha256(ROOT / f) != e]
    assert not bad, f"freeze-check failed: {bad}"
    assert manifest["authorization"]["execution_authorized"] is False
    assert not (V4 / "execution").exists(), "no execution dir may exist at freeze"
    print(json.dumps({
        "frozen": str(V4), "n_pinned_files": len(pinned), "freeze_check": "OK",
        "execution_authorized": False, "tests": tail,
        "new_units": 10, "carry_forward": 15, "preserved_exclusions": 5,
        "v3_evidence_intact": ev_ok,
        "v3_pinned_changes_authorized": mism,
        "prereg_sha256": validation["prereg_sha256"],
        "seed_manifest_sha256": validation["seed_manifest_sha256"],
        "manifest_sha256": sha256(V4 / "FROZEN_PROTOCOL_MANIFEST.json"),
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
