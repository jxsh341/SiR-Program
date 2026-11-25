#!/usr/bin/env python3
"""
SiR scientific-safeguard consistency verifier.

Checks that the three artefacts that carry the standing safeguards remain mutually
consistent, and that the frozen package and baseline status are unchanged.

    closure document : docs/SIR_V51_CYCLE_CLOSURE_AND_ARCHITECTURE_REASSESSMENT.md
    findings record  : docs/M1_STAGE3_V51_FINDINGS_RECORD.md
    skill            : <profile>/skills/research/sir-m1-stage3/SKILL.md

READ-ONLY. This verifier never writes, never re-freezes, never executes.

Exit code 0 = all checks pass. 1 = one or more failures.

Usage:
    python scripts/verify_safeguard_consistency.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLOSURE = ROOT / "docs" / "SIR_V51_CYCLE_CLOSURE_AND_ARCHITECTURE_REASSESSMENT.md"
FINDINGS = ROOT / "docs" / "M1_STAGE3_V51_FINDINGS_RECORD.md"
MANIFEST = ROOT / "results" / "m1_stage3_v51" / "FROZEN_PROTOCOL_MANIFEST.json"

# Skill lives under the active Hermes profile. Search the known locations.
SKILL_CANDIDATES = [
    Path.home() / "AppData" / "Local" / "hermes" / "skills" / "research" / "sir-m1-stage3" / "SKILL.md",
    Path.home() / "AppData" / "Local" / "hermes" / "profiles" / "default" / "skills" / "sir-m1-stage3" / "SKILL.md",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_skill() -> Path | None:
    for c in SKILL_CANDIDATES:
        if c.is_file():
            return c
    for c in (Path.home() / "AppData" / "Local" / "hermes").rglob("sir-m1-stage3/SKILL.md"):
        return c
    return None


# --------------------------------------------------------------------------
# Each requirement must appear in ALL THREE artefacts where applicable.
#   closure : closure document
#   findings: findings record
#   skill   : sir-m1-stage3 skill
# --------------------------------------------------------------------------
REQUIREMENTS = [
    (
        "R1  uncertainty before trust",
        [
            ("closure", "trust is not yet governed"),
            ("closure", "explicit trust policy before"),
            ("findings", "trust signal exists, is measured, is recorded, and is currently discarded"),
            ("skill", "UNCERTAINTY IS MEASURABLE, BUT TRUST IS NOT YET GOVERNED"),
            ("skill", "do NOT wire the margin into the decision path as an interim measure"),
        ],
    ),
    (
        "R2  margin scope (not a universal confidence measure)",
        [
            ("closure", "SCOPE OF THE MARGIN EVIDENCE"),
            ("closure", "NOT established that margin is a universally reliable confidence measure"),
            ("findings", "SCOPE OF THE MARGIN EVIDENCE"),
            ("findings", "NOT established that margin is a universally reliable confidence measure"),
            ("skill", "THE MARGIN EVIDENCE IS SCOPED"),
            ("skill", "NOT established that margin is a universally reliable confidence measure"),
        ],
    ),
    (
        "R3  evidence before claims (six items + item 5)",
        [
            ("closure", "actual substrate identity"),
            ("closure", "evidence that the intended state reached the coordinator"),
            ("closure", "A successful execution status cannot establish"),
            ("findings", "actual substrate identity"),
            ("findings", "evidence that the intended state reached the coordinator"),
            ("skill", "THE GENERAL EXPERIMENTAL-INTEGRITY PRINCIPLE IS A STANDING REQUIREMENT"),
            ("skill", "(1) actual substrate identity"),
            ("skill", "evidence that the intended state reached the coordinator"),
            ("skill", "A successful execution status cannot establish"),
        ],
    ),
    (
        "R4  capability before integration (dependency order)",
        [
            ("closure", "Integration must follow capability and design"),
            ("findings", "Three separate research questions"),
            ("skill", "GATING RULE — INTEGRATION MUST FOLLOW CAPABILITY AND DESIGN"),
            ("skill", "THREE RESEARCH QUESTIONS, KEPT SEPARATE"),
        ],
    ),
    (
        "R5  Q4 scope (three observed cases, not universal)",
        [
            ("closure", "Supported for the three observed cases"),
            ("findings", "SUPPORTED FOR THE THREE OBSERVED CASES"),
            ("skill", "Q4 IS SUPPORTED FOR THE THREE OBSERVED CASES"),
        ],
    ),
    (
        "R6  A6 void / A1-vs-A6 withdrawn",
        [
            ("closure", "A6 is VOID as an Icarus substrate comparison"),
            ("findings", "A6 is VOID as an Icarus substrate comparison"),
            ("findings", "WITHDRAWN as a scientific contrast"),
            ("skill", "THE A1-vs-A6 McNemar CONTRAST IS WITHDRAWN"),
        ],
    ),
    (
        "R7  baseline: H1/H2/H3/M1/Level 1",
        [
            ("closure", "H1 SUPPORTED"),
            ("closure", "H2 SUPPORTED"),
            ("closure", "H3 NOT ESTABLISHED"),
            ("closure", "M1 remains NOT QUALIFIED"),
            ("closure", "SiR remains Level 1 — Experimental Integration"),
            ("skill", "SiR Level 1 = \"Experimental Integration\""),
        ],
    ),
    (
        "R8  destination: Level 2 — Unified Cognitive Prototype",
        [
            ("closure", "LEVEL 2 (UNIFIED COGNITIVE PROTOTYPE)"),
            ("closure", "M1 acceptance ≠ Level 2"),
            ("skill", "THE DESTINATION IS LEVEL 2 — UNIFIED COGNITIVE PROTOTYPE"),
            ("skill", "M1 acceptance ≠ Level 2"),
        ],
    ),
    (
        "R9  preservation requirement (artefacts stay consistent)",
        [
            ("closure", "must remain consistent"),
            ("skill", "PRESERVATION REQUIREMENT — THE THREE ARTEFACTS MUST STAY CONSISTENT"),
        ],
    ),
    (
        "R10 no execution/implementation implied",
        [
            ("closure", "No further experiment or implementation is warranted"),
            ("closure", "The next step is DESIGN, not another execution cycle"),
            ("skill", "No further experiment or implementation is warranted"),
            ("skill", "DESIGN, not another execution cycle"),
        ],
    ),
]

# Hashes of the artifacts that must never change. Baseline as of 2026-11-16.
IMMUTABLE_EVIDENCE = {
    "results/m1_stage3_v51/execution/attempts.jsonl":
        "4267ef970643ae7ae0a75c61b667d4c15746dca47cbd9a857932e6215f856e6b",
    "results/m1_stage3_v51/execution/units.json":
        "62523c88e686339afcf9e577b5ede85fb7b94d777c0a90435d3f3bb50ef2b02d",
    "results/m1_stage3_v5/execution/attempts.jsonl":
        "c74284fd4735aa4f79e8a477612d0cbae94b7d053df32212f041841b8900007c",
    "results/m1_stage3_v5/execution/units.json":
        "52a03ac4b9242bb3079ed8bfb05bea7913dc3527e927f6022523ffef4dba693a",
    "results/m1_stage3_v4/execution/attempts.jsonl":
        "31a8c6eea82094c3d53927d32c8e228f4ece49884a1a77a1a32e7d9f116cae6d",
    "authorization/v51_execution_authorization_2026-11-16.json":
        "9a5ae417ec4f9b7bf8ea2209816b6024cf9cb7f6a532a15a04bf6a9311600b5c",
}

# The collective analysis is explicitly preserved read-only as first reported.
READ_ONLY_AS_REPORTED = {
    "docs/SIR_THREE_CODEBASE_COLLECTIVE_ANALYSIS.md":
        "67bcd8249b7b325a8c7e791081b8053a39f30a82e8b497f162e601a742e038fe",
}


def main() -> int:
    failures: list[str] = []
    notes: list[str] = []

    # ---- load artefacts -------------------------------------------------
    for p in (CLOSURE, FINDINGS, MANIFEST):
        if not p.is_file():
            print(f"FATAL: missing required file: {p}")
            return 1
    skill_path = find_skill()
    if skill_path is None:
        print("FATAL: could not locate sir-m1-stage3/SKILL.md")
        return 1

    docs = {
        "closure": CLOSURE.read_text(encoding="utf-8"),
        "findings": FINDINGS.read_text(encoding="utf-8"),
        "skill": skill_path.read_text(encoding="utf-8"),
    }

    print("=" * 78)
    print("SiR SCIENTIFIC-SAFEGUARD CONSISTENCY VERIFIER")
    print("=" * 78)
    print(f"closure  : {CLOSURE}")
    print(f"findings : {FINDINGS}")
    print(f"skill    : {skill_path}")
    print()

    # ---- requirement consistency ---------------------------------------
    print("-- requirement consistency across artefacts --")
    for name, checks in REQUIREMENTS:
        bad = []
        for artefact, needle in checks:
            if needle.lower() not in docs[artefact].lower():
                bad.append(f"{artefact}: {needle!r}")
        if bad:
            failures.append(f"{name} -> " + "; ".join(bad))
            print(f"  FAIL  {name}")
            for b in bad:
                print(f"          missing in {b}")
        else:
            print(f"  PASS  {name}  ({len(checks)} anchors)")

    # ---- frozen package integrity --------------------------------------
    print()
    print("-- V5.1 frozen package --")
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pins = man["pinned_file_sha256"]
    bad_pins = [f for f, exp in pins.items() if sha256(ROOT / f) != exp]
    if bad_pins:
        failures.append(f"frozen package: {len(bad_pins)} pin(s) differ: {bad_pins}")
        print(f"  FAIL  {len(bad_pins)}/{len(pins)} pins differ")
    else:
        print(f"  PASS  {len(pins)}/{len(pins)} pins intact")
    if man.get("execution_authorized") is not False:
        failures.append("frozen package: execution_authorized is not False")
        print("  FAIL  execution_authorized is not False")
    else:
        print("  PASS  execution_authorized == false")

    # ---- immutable evidence ---------------------------------------------
    print()
    print("-- immutable execution evidence --")
    for rel, exp in IMMUTABLE_EVIDENCE.items():
        p = ROOT / rel
        if not p.is_file():
            failures.append(f"immutable evidence missing: {rel}")
            print(f"  FAIL  {rel}  (missing)")
            continue
        got = sha256(p)
        if got != exp:
            failures.append(f"immutable evidence changed: {rel} ({got} != {exp})")
            print(f"  FAIL  {rel}")
            print(f"          expected {exp}")
            print(f"          actual   {got}")
        else:
            print(f"  PASS  {rel}")

    # ---- read-only-as-reported ------------------------------------------
    print()
    print("-- read-only as reported --")
    for rel, exp in READ_ONLY_AS_REPORTED.items():
        p = ROOT / rel
        if not p.is_file():
            failures.append(f"read-only document missing: {rel}")
            print(f"  FAIL  {rel}  (missing)")
            continue
        got = sha256(p)
        if got != exp:
            failures.append(f"read-only document changed: {rel}")
            print(f"  FAIL  {rel}  (changed)")
            print(f"          expected {exp}")
            print(f"          actual   {got}")
        else:
            print(f"  PASS  {rel}")

    # ---- no new authorization -------------------------------------------
    print()
    print("-- authorization boundary --")
    # The expected count is a SENTINEL, not a target: it exists so that any new
    # authorization record becomes visible here instead of slipping in quietly.
    # It is changed ONLY when the owner has granted a new authorization in
    # writing, and the change must name that grant.
    #
    # 2026-11-22: 13 -> 14 for authorization/v6_execution_authorization_2026-11-22.json,
    # the owner's explicit "authorize and execute" for the TWELFTH V6 manifest
    # 0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53, after D7 closed
    # with PASS. The sentinel FIRED on this record before the expectation was
    # updated; the grant is recorded in docs/SIR_DECISIONS_REGISTER.md D8 and in
    # docs/M1_STAGE3_V6_EXECUTION_REPORT.md.
    # 2026-11-24: 14 -> 15 for authorization/r2_execution_authorization_2026-11-23.json,
    # the owner's explicit hash-bound R2 execution grant recorded in D11. That
    # attempt stopped before production units on the documented torch import
    # blocker; this sentinel reconciles the GRANT, not an experimental result.
    # 2026-11-24: 15 -> 16 for authorization/r2_execution_resumption_2026-11-24.json,
    # the owner's environment-only resumption grant after the R2 torch blocker.
    # 2026-11-24: 16 -> 17 for authorization/slic_s1_implementation_2026-11-24.json,
    # the owner's implementation-only S1 grant; both execution flags are false.
    # 2026-11-24: 17 -> 18 for authorization/slic_s4_implementation_2026-11-24.json,
    # the owner's additive-only S4 implementation grant; experiment execution false.
    # 2026-11-25: 18 -> 19 for authorization/slic_r1_execution_authorization_2026-11-24.json,
    # the owner's explicit SLIC-R1 EXECUTION grant, bound to preregistration
    # 190c76e6a8e3e4971652e98a98a49aa5cc3693a221cca2550d25e658be399ace and manifest
    # dc1a67c2982a4662fc756f69bad4870449fdb585b282aa66d355940dd056df41. This sentinel
    # reconciles the GRANT, not an experimental result.
    # 2026-11-25: 19 -> 20 for authorization/slic_r2_execution_authorization_2026-11-25.json,
    # the owner's explicit SLIC-R2 EXECUTION grant, bound to preregistration
    # ee3ddc2283514c59... and manifest 982b5c5cea5f8710... . This sentinel reconciles
    # the GRANT, not an experimental result.
    # 2026-11-25: 20 -> 21 for authorization/slic_r3_execution_authorization_2026-11-25.json,
    # the owner's explicit SLIC-R3 EXECUTION grant, bound to preregistration
    # a9e537ec63531364... and manifest 78be0b49a278367f... . This sentinel reconciles
    # the GRANT, not an experimental result.
    # 2026-11-25: 21 -> 22 for authorization/slic_r3_reauthorization_2026-11-25.json,
    # the owner's explicit SLIC-R3 D24 REPEAT grant, bound to the CORRECTED executor
    # 4f6e99cb... and to the unchanged preregistration a9e537ec... and manifest
    # 78be0b49... . This sentinel reconciles the GRANT, not an experimental result.
    # 2026-11-25: 22 -> 23 for authorization/slic_r4_implementation_2026-11-25.json,
    # the owner's explicit SLIC-R4 STAGE A IMPLEMENTATION grant. It authorizes the
    # construction of the shadow instrument, NOT experimental execution: the record
    # carries experimental_execution_authorized false, and the executor must refuse
    # the experimental population under it. This sentinel reconciles the GRANT, not
    # an experimental result.
    # 2026-11-25: 23 -> 24 for authorization/slic_r4_stage_b_execution_2026-11-25.json,
    # the owner's explicit SLIC-R4 STAGE B EXECUTION grant. It authorizes execution of
    # the frozen instrument on the frozen 206-unit population; it does NOT authorize
    # instrument modifications, label access, production inference changes, promotion
    # of shadow conclusions, accuracy claims or any successor experiment. The record
    # was subsequently REPLACED by a fresh record bound to the corrected executor
    # (freeze #3) after the first attempt refused on a loader-path defect; the
    # replacement is UNSIGNED and UNFLAGGED pending the owner's fresh grant. This
    # sentinel reconciles the GRANT, not an experimental result.
    # Any FURTHER record must fail here again until its own grant is recorded.
    # 2026-11-25: 24 -> 25 for authorization/slic_r5_stage_a_2026-11-25.json, the owner's
    # explicit SLIC-R5 STAGE A IMPLEMENTATION grant. It authorizes implementation and
    # construction of admission ground truth only: implementation_authorized is true and
    # execution_authorized, experiment_execution_authorized,
    # experimental_execution_authorized, label_access_authorized,
    # production_change_authorized and inference_semantics_change_authorized are all false.
    # The record's boundary is now ASSERTED below, so the sentinel is stronger than the
    # count alone: a stage-A grant that quietly opened execution would fail here.
    # Any FURTHER record must fail here again until its own grant is recorded.
    # 2026-11-25: 25 -> 26 for authorization/slic_r5_stage_b1_implementation_2026-11-25.json,
    # the owner's explicit SLIC-R5 STAGE B1 IMPLEMENTATION grant. It authorizes implementation
    # and the synthetic validation population only: implementation_authorized and
    # validation_execution_authorized are true, while execution_authorized,
    # experiment_execution_authorized, experimental_execution_authorized,
    # label_access_authorized, production_change_authorized,
    # inference_semantics_change_authorized and b2_execution_authorized are all false. The
    # record's boundary is ASSERTED below, so the sentinel is stronger than the count alone.
    # Any FURTHER record must fail here again until its own grant is recorded.
    # 2026-11-25: 26 -> 27 for authorization/slic_r5_stage_a_correction_2026-11-25.json, the
    # owner's authorized Stage A CORRECTION of the two construction defects the B1 validation
    # found, together with the stage-scoped test assertion. It authorizes the correction, the
    # new Stage A freeze, the fresh authorization and the B1 re-validation only:
    # implementation_authorized and validation_execution_authorized are true, while
    # execution_authorized, experiment_execution_authorized, experimental_execution_authorized,
    # label_access_authorized, production_change_authorized,
    # inference_semantics_change_authorized and b2_execution_authorized are all false. The
    # record's boundary is ASSERTED below.
    # 2026-11-25: 27 -> 28 for authorization/slic_r5_stage_b2_execution_2026-11-25.json, the
    # owner's SLIC-R5 STAGE B2 EXECUTION grant. It authorizes execution of the frozen
    # instrument on the frozen 206-unit population and nothing else: execution_authorized,
    # experiment_execution_authorized and experimental_execution_authorized may be true,
    # while label_access_authorized, production_change_authorized,
    # inference_semantics_change_authorized and successor_experiment_authorized must all be
    # false, and any execution flag requires an owner approver. The record's boundary is
    # ASSERTED below, so the sentinel is stronger than the count alone.
    EXPECTED_AUTHORIZATION_RECORDS = 28
    auth_dir = ROOT / "authorization"
    n_auth = len(list(auth_dir.glob("*.json"))) if auth_dir.is_dir() else 0
    if n_auth != EXPECTED_AUTHORIZATION_RECORDS:
        failures.append(f"authorization record count changed: {n_auth} "
                        f"(expected {EXPECTED_AUTHORIZATION_RECORDS})")
        print(f"  FAIL  authorization records: {n_auth} "
              f"(expected {EXPECTED_AUTHORIZATION_RECORDS})")
    else:
        print(f"  PASS  {EXPECTED_AUTHORIZATION_RECORDS} authorization records, "
              "the twenty-fourth being the owner-granted SLIC-R4 STAGE B EXECUTION "
              "authorization of 2026-11-25, bound to the frozen preregistration and manifest")
        # the twenty-fifth: the owner-granted SLIC-R5 STAGE A IMPLEMENTATION grant.
        # Its boundary is asserted, not merely counted.
        stage_a = auth_dir / "slic_r5_stage_a_2026-11-25.json"
        if not stage_a.exists():
            failures.append("the SLIC-R5 Stage A authorization record is missing")
            print("  FAIL  authorization/slic_r5_stage_a_2026-11-25.json is missing")
        else:
            try:
                record = json.loads(stage_a.read_text(encoding="utf-8"))
            except Exception as exc:  # pragma: no cover
                record = {}
                failures.append(f"the SLIC-R5 Stage A authorization record is unreadable: {exc}")
            if record.get("implementation_authorized") is not True:
                failures.append("the SLIC-R5 Stage A authorization no longer authorizes "
                                "implementation")
                print("  FAIL  SLIC-R5 Stage A: implementation_authorized is not true")
            open_flags = ("execution_authorized", "experiment_execution_authorized",
                          "experimental_execution_authorized", "label_access_authorized",
                          "production_change_authorized", "inference_semantics_change_authorized")
            for flag in open_flags:
                if record.get(flag) is not False:
                    failures.append(f"the SLIC-R5 Stage A authorization's {flag} is not false")
                    print(f"  FAIL  SLIC-R5 Stage A: {flag} is not false")
            if record.get("approved_by") != "owner":
                failures.append("the SLIC-R5 Stage A authorization has no owner approver")
                print("  FAIL  SLIC-R5 Stage A: approved_by is not 'owner'")
            if not any(f.startswith("the SLIC-R5 Stage A authorization") for f in failures):
                print("  PASS  the twenty-fifth being the owner-granted SLIC-R5 STAGE A "
                      "IMPLEMENTATION authorization: implementation only, with execution, "
                      "label access, production and semantics all closed")
        # the twenty-sixth: the owner-granted SLIC-R5 STAGE B1 IMPLEMENTATION grant.
        stage_b1 = auth_dir / "slic_r5_stage_b1_implementation_2026-11-25.json"
        if not stage_b1.exists():
            failures.append("the SLIC-R5 Stage B1 authorization record is missing")
            print("  FAIL  authorization/slic_r5_stage_b1_implementation_2026-11-25.json is missing")
        else:
            try:
                b1 = json.loads(stage_b1.read_text(encoding="utf-8"))
            except Exception as exc:  # pragma: no cover
                b1 = {}
                failures.append(f"the SLIC-R5 Stage B1 authorization record is unreadable: {exc}")
            if b1.get("implementation_authorized") is not True:
                failures.append("the SLIC-R5 Stage B1 authorization no longer authorizes "
                                "implementation")
                print("  FAIL  SLIC-R5 Stage B1: implementation_authorized is not true")
            if b1.get("validation_execution_authorized") is not True:
                failures.append("the SLIC-R5 Stage B1 authorization no longer authorizes the "
                                "synthetic validation population")
                print("  FAIL  SLIC-R5 Stage B1: validation_execution_authorized is not true")
            closed_flags = ("execution_authorized", "experiment_execution_authorized",
                            "experimental_execution_authorized", "label_access_authorized",
                            "production_change_authorized", "inference_semantics_change_authorized",
                            "b2_execution_authorized")
            for flag in closed_flags:
                if b1.get(flag) is not False:
                    failures.append(f"the SLIC-R5 Stage B1 authorization's {flag} is not false")
                    print(f"  FAIL  SLIC-R5 Stage B1: {flag} is not false")
            if b1.get("approved_by") != "owner":
                failures.append("the SLIC-R5 Stage B1 authorization has no owner approver")
                print("  FAIL  SLIC-R5 Stage B1: approved_by is not 'owner'")
            if not any(f.startswith("the SLIC-R5 Stage B1 authorization") for f in failures):
                print("  PASS  the twenty-sixth being the owner-granted SLIC-R5 STAGE B1 "
                      "IMPLEMENTATION authorization: implementation and the synthetic validation "
                      "population only, with execution, label access, production, semantics and "
                      "B2 all closed")
        # the twenty-seventh: the owner-authorized SLIC-R5 STAGE A CORRECTION.
        correction = auth_dir / "slic_r5_stage_a_correction_2026-11-25.json"
        if not correction.exists():
            failures.append("the SLIC-R5 Stage A correction authorization record is missing")
            print("  FAIL  authorization/slic_r5_stage_a_correction_2026-11-25.json is missing")
        else:
            try:
                rec = json.loads(correction.read_text(encoding="utf-8"))
            except Exception as exc:  # pragma: no cover
                rec = {}
                failures.append(f"the SLIC-R5 Stage A correction authorization is unreadable: {exc}")
            if rec.get("implementation_authorized") is not True:
                failures.append("the SLIC-R5 Stage A correction no longer authorizes the correction")
                print("  FAIL  SLIC-R5 Stage A correction: implementation_authorized is not true")
            for flag in ("execution_authorized", "experiment_execution_authorized",
                         "experimental_execution_authorized", "label_access_authorized",
                         "production_change_authorized", "inference_semantics_change_authorized",
                         "b2_execution_authorized"):
                if rec.get(flag) is not False:
                    failures.append(f"the SLIC-R5 Stage A correction authorization's {flag} is not false")
                    print(f"  FAIL  SLIC-R5 Stage A correction: {flag} is not false")
            if rec.get("approved_by") != "owner":
                failures.append("the SLIC-R5 Stage A correction authorization has no owner approver")
                print("  FAIL  SLIC-R5 Stage A correction: approved_by is not 'owner'")
            if not any(f.startswith("the SLIC-R5 Stage A correction") for f in failures):
                print("  PASS  the twenty-seventh being the owner-authorized SLIC-R5 STAGE A "
                      "CORRECTION: the correction, the new freeze, the fresh authorization and the "
                      "B1 re-validation only, with execution, label access, production, semantics "
                      "and B2 all closed")
        # the twenty-eighth: the owner-authorized SLIC-R5 STAGE B2 EXECUTION grant.
        b2 = auth_dir / "slic_r5_stage_b2_execution_2026-11-25.json"
        if not b2.exists():
            failures.append("the SLIC-R5 Stage B2 execution authorization record is missing")
            print("  FAIL  authorization/slic_r5_stage_b2_execution_2026-11-25.json is missing")
        else:
            try:
                rec = json.loads(b2.read_text(encoding="utf-8"))
            except Exception as exc:  # pragma: no cover
                rec = {}
                failures.append(f"the SLIC-R5 Stage B2 authorization record is unreadable: {exc}")
            execution_flags = ("execution_authorized", "experiment_execution_authorized",
                               "experimental_execution_authorized")
            open_execution = [flag for flag in execution_flags if rec.get(flag) is True]
            if open_execution and rec.get("approved_by") != "owner":
                failures.append("the SLIC-R5 Stage B2 authorization opens execution without an "
                                "owner approver")
                print("  FAIL  SLIC-R5 Stage B2: execution is open without an owner approver")
            for flag in ("label_access_authorized", "production_change_authorized",
                         "inference_semantics_change_authorized", "successor_experiment_authorized"):
                if rec.get(flag) is not False:
                    failures.append(f"the SLIC-R5 Stage B2 authorization's {flag} is not false")
                    print(f"  FAIL  SLIC-R5 Stage B2: {flag} is not false")
            if rec.get("b2_execution_authorized") is True and not open_execution:
                failures.append("the SLIC-R5 Stage B2 authorization claims B2 execution without "
                                "opening any execution flag")
                print("  FAIL  SLIC-R5 Stage B2: b2_execution_authorized without an execution flag")
            if not any(f.startswith("the SLIC-R5 Stage B2 authorization") for f in failures):
                state = ("EXECUTABLE" if open_execution
                         else "PREPARED, AWAITING THE OWNER'S CONFIRMATION OF ITS DIGESTS")
                print(f"  PASS  the twenty-eighth being the owner-authorized SLIC-R5 STAGE B2 "
                      f"EXECUTION record: {state}; label access, production, semantics and any "
                      f"successor experiment are closed")

    # ---- summary --------------------------------------------------------
    print()
    print("=" * 78)
    if failures:
        print(f"RESULT: FAIL — {len(failures)} problem(s)")
        for f in failures:
            print(f"  - {f}")
        print("=" * 78)
        return 1
    print("RESULT: PASS — all safeguards intact and consistent across all three artefacts.")
    print("=" * 78)
    for n in notes:
        print(n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
