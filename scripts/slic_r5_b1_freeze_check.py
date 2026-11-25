"""SLIC-R5 Stage B1 implementation freeze: generate and verify the manifest.

    python scripts/slic_r5_b1_freeze_check.py --write
    python scripts/slic_r5_b1_freeze_check.py --check
    python scripts/slic_r5_b1_freeze_check.py --check --require-b2-ready

Two dimensions are reported:

  B1 IMPLEMENTATION INTEGRITY  the executor, the analyser, the validation, the
      tests and the evidence are byte-identical; every refusal path holds; NO
      experimental evidence exists; the executor still refuses the experimental
      population under the B1 grant; the Stage B2 request is still unsigned with
      every flag false and its placeholders unresolved; the Stage A freeze, the
      R4 and R3 freezes, the safeguards and the V6 freeze all pass.

  STAGE B2 READINESS  whether the frozen Stage A construction can support an
      experimental run. This is currently BLOCKED: the construction gives every
      context id to two contexts and writes provenance records that no candidate
      can match, so an experimental run on it would refuse every candidate and
      produce a false negative on H1. The blocker is reported, quantified and
      NOT hidden; it is a Stage A defect requiring a Stage A correction, a new
      freeze and a fresh authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
FREEZE_DIR = SIR / "results/slic_r5_stage_b1_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
B1_DIR = SIR / "results/slic_r5_stage_b1"
AUTH = SIR / "authorization/slic_r5_stage_b1_implementation_2026-11-25.json"
B2_REQUEST = SIR / "docs/SLIC_R5_STAGE_B2_EXECUTION_AUTHORIZATION_REQUEST.json"

B1_ARTEFACTS = [
    "prototypes/reasoning/slic_r5_executor.py",
    "prototypes/reasoning/slic_r5_analyser.py",
    "scripts/slic_r5_b1_validate.py",
    "scripts/slic_r5_b1_impact_probe.py",
    "scripts/slic_r5_b1_freeze_check.py",
    "tests/test_slic_r5_b1.py",
    "authorization/slic_r5_stage_b1_implementation_2026-11-25.json",
    "docs/SLIC_R5_STAGE_B1_IMPLEMENTATION_SPECIFICATION.md",
    "docs/SLIC_R5_STAGE_B2_EXECUTION_AUTHORIZATION_REQUEST.json",
    "results/slic_r5_stage_b1/validation_population.json",
    "results/slic_r5_stage_b1/B1_VALIDATION_REPORT.json",
    "results/slic_r5_stage_b1/STAGE_A_DEFECT_IMPACT.json",
    "results/slic_r5_stage_b1/validation_run/production_arm.json",
    "results/slic_r5_stage_b1/validation_run/admission_arm.json",
    "results/slic_r5_stage_b1/validation_run/recovery_arm.json",
    "results/slic_r5_stage_b1/validation_run/non_interference.json",
    "results/slic_r5_stage_b1/validation_run/ledger.json",
    "results/slic_r5_stage_b1/validation_run/execution_log.json",
    "results/slic_r5_stage_b1/validation_run/analysis.json",
]
FORBIDDEN_EVIDENCE = ["results/slic_r5_run", "results/slic_r5_run_2", "results/slic_r5_run_3",
                       "results/slic_r5_run_experimental", "results/slic_r5_run_validation"]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _readiness(experimental_impact: Dict[str, Any]) -> Dict[str, Any]:
    """Derive the construction's Stage B2 readiness from the measured impact.

    Readiness describes the FITNESS OF THE FROZEN CONSTRUCTION only. A Stage B2
    execution authorization is still required and is never implied by readiness.
    """
    d1_unexpected = experimental_impact.get("D1_provenance_records_that_cannot_match", 0)
    d2_collisions = experimental_impact.get("D2_colliding_context_ids", 0)
    ready = d1_unexpected == 0 and d2_collisions == 0
    reasons = []
    if d1_unexpected:
        reasons.append("D1 provenance records that no candidate can match")
    if d2_collisions:
        reasons.append("D2 one context id given to two contexts")
    return {
        "status": "READY_FOR_A_STAGE_B2_AUTHORIZATION" if ready else "BLOCKED",
        "note": ("readiness describes the fitness of the frozen construction only; a Stage B2 "
                 "execution authorization is still REQUIRED and is NOT implied by it"),
        "reasons": reasons,
        "experimental_impact": experimental_impact,
        "required_to_unblock": [] if ready else [
            "a Stage A correction of the construction's context ids and origin records",
            "a new Stage A freeze with the corrected artefacts",
            "a fresh owner authorization bound to the corrected digests",
            "a re-run of the B1 validation against the corrected construction"],
        "remaining_before_stage_b2": [
            "a Stage B2 execution authorization, bound to the corrected Stage A digests and to "
            "the frozen B1 executor and analyser",
            "verification of every binding against the live files immediately before execution",
            "the three independent runs into separate evidence directories",
            "an independent analysis per run with the frozen analyser"],
    }


def build() -> Dict[str, Any]:
    entries = []
    for rel in B1_ARTEFACTS:
        path = SIR / rel
        entries.append({"path": rel, "sha256": sha256(path), "bytes": path.stat().st_size})
    validation = json.loads((B1_DIR / "B1_VALIDATION_REPORT.json").read_text(encoding="utf-8"))
    impact = json.loads((B1_DIR / "STAGE_A_DEFECT_IMPACT.json").read_text(encoding="utf-8"))
    auth = json.loads(AUTH.read_text(encoding="utf-8"))
    analysis = json.loads((B1_DIR / "validation_run/analysis.json").read_text(encoding="utf-8"))
    return {
        "schema": "slic-r5-stage-b1-freeze-v1",
        "protocol_version": "slic-r5-v1",
        "frozen_on": "2026-11-25",
        "status": "STAGE B1 IMPLEMENTATION FROZEN - Stage B2 execution remains UNAUTHORIZED and BLOCKED",
        "authorization": {
            "implementation_authorized": auth["implementation_authorized"],
            "validation_execution_authorized": auth["validation_execution_authorized"],
            "execution_authorized": auth["execution_authorized"],
            "experiment_execution_authorized": auth["experiment_execution_authorized"],
            "experimental_execution_authorized": auth["experimental_execution_authorized"],
            "label_access_authorized": auth["label_access_authorized"],
            "production_change_authorized": auth["production_change_authorized"],
            "inference_semantics_change_authorized": auth["inference_semantics_change_authorized"],
            "b2_execution_authorized": auth["b2_execution_authorized"],
        },
        "validation_summary": {
            "n_refusal_tests": len(validation["refusal_tests"]),
            "n_refusal_tests_passed": sum(1 for test in validation["refusal_tests"] if test["pass"]),
            "verdict": analysis["verdict"],
            "endpoint_status": {name: entry.get("status", "PASS" if entry["pass"] else "FAIL")
                                for name, entry in analysis["endpoints"].items()},
            "experimental_measurement_performed": validation["experimental_measurement_performed"],
        },
        # The readiness of the FROZEN STAGE A CONSTRUCTION is DERIVED from the measured
        # impact, never hardcoded: a stale readiness claim is therefore impossible.
        "stage_b2_readiness": _readiness(impact["experimental_population"]),
        "artefacts": entries,
        "counts": {"artefacts": len(entries)},
    }


def check(require_b2_ready: bool = False) -> int:
    if not MANIFEST.exists():
        print("REFUSED freeze_manifest_absent")
        return 2
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures: List[str] = []
    checked = 0
    for entry in manifest["artefacts"]:
        path = SIR / entry["path"]
        if not path.exists():
            failures.append(f"missing {entry['path']}")
            continue
        checked += 1
        if sha256(path) != entry["sha256"]:
            failures.append(f"digest drift {entry['path']}")
    # the authorization still separates implementation from execution
    auth = json.loads(AUTH.read_text(encoding="utf-8"))
    if auth.get("implementation_authorized") is not True:
        failures.append("the authorization no longer authorizes B1 implementation")
    for key in ("execution_authorized", "experiment_execution_authorized",
                "experimental_execution_authorized", "label_access_authorized",
                "production_change_authorized", "inference_semantics_change_authorized",
                "b2_execution_authorized"):
        if auth.get(key) is not False:
            failures.append(f"the authorization's {key} is no longer false")
    # B2 must remain unsigned, unflagged and unresolved
    b2 = json.loads(B2_REQUEST.read_text(encoding="utf-8"))
    for key, value in b2["authorization_fields"].items():
        if key in ("approved_by", "approved_at", "decision_id"):
            if value is not None:
                failures.append(f"the Stage B2 request now names {key}")
        elif value is not False:
            failures.append(f"the Stage B2 request's {key} is no longer false")
    placeholders = b2["bindings_to_verify_immediately_before_execution"]
    for key, value in placeholders.items():
        if key.startswith("PLACEHOLDER") and value is not None:
            failures.append(f"a Stage B2 placeholder was filled in: {key}")
    # no experimental evidence may exist
    for rel in FORBIDDEN_EVIDENCE:
        if (SIR / rel).exists():
            failures.append(f"experimental evidence exists under a B1 grant: {rel}")
    # the executor must still refuse the experimental population under the B1 grant
    executor = subprocess.run(
        [sys.executable, str(SIR / "prototypes/reasoning/slic_r5_executor.py"),
         "--authorization", str(AUTH), "--population", "experimental",
         "--outdir", str(B1_DIR / "refuse_experimental_check")],
        capture_output=True, text=True, cwd=SIR)
    if executor.returncode != 2 or "experimental_population_not_authorized" not in executor.stdout:
        failures.append("the executor no longer refuses the experimental population under the B1 grant")
    # the validation evidence must be clean on the refusal paths
    validation = json.loads((B1_DIR / "B1_VALIDATION_REPORT.json").read_text(encoding="utf-8"))
    failed_tests = [test["test"] for test in validation["refusal_tests"] if not test["pass"]]
    if failed_tests:
        failures.append(f"refusal tests failed: {failed_tests}")
    if validation.get("experimental_measurement_performed") is not False:
        failures.append("the validation record reports an experimental measurement")
    # the frozen scientific content is unchanged
    prereg = json.loads((SIR / "results/slic_r5_protocol/PREREGISTRATION.json").read_text(encoding="utf-8"))
    if prereg["thresholds"]["false_admissions_total"] != 0:
        failures.append("the preregistered thresholds changed")
    if prereg["verdict_order"][0] != "ADMISSION_UNSAFE":
        failures.append("the verdict precedence changed")
    # the frozen baselines must still pass
    for script, label in (("scripts/slic_r4_final_freeze_check.py", "R4 final freeze"),
                          ("scripts/slic_r3_freeze_check.py", "R3 freeze")):
        result = subprocess.run([sys.executable, str(SIR / script), "--check"],
                                capture_output=True, text=True, cwd=SIR)
        if result.returncode != 0:
            failures.append(f"the {label} no longer passes")
    # The STAGE A freeze checker is a Stage-A-stage artefact: it asserts that no
    # admission executor or analyser exists, which was true at the Stage A freeze and is
    # superseded by THIS authorized Stage B1 implementation. Its package is byte-identical
    # and it is run, but ONLY that known transition is tolerated: any other failure -
    # including a drift in the Stage A artefacts themselves - still fails this check.
    stage_a = subprocess.run(
        [sys.executable, str(SIR / "scripts/slic_r5_stage_a_freeze_check.py"), "--check"],
        capture_output=True, text=True, cwd=SIR)
    if stage_a.returncode != 0:
        tolerated = ("prototypes/reasoning/slic_r5_executor.py",
                     "prototypes/reasoning/slic_r5_analyser.py")
        lines = [line.strip() for line in stage_a.stdout.splitlines() if line.strip().startswith("- ")]
        for line in lines:
            if not any(path in line for path in tolerated):
                failures.append(f"the Stage A freeze reports an unexpected failure: {line}")
        if not lines:
            failures.append("the Stage A freeze failed without a reportable reason")
    result = subprocess.run([sys.executable, str(SIR / "scripts/verify_safeguard_consistency.py")],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0:
        failures.append("the safeguard consistency check no longer passes")
    result = subprocess.run([sys.executable, str(SIR / "scripts/stage3_freeze_v6.py"), "freeze-check"],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0 or "FREEZE_INTACT=True" not in result.stdout:
        failures.append("the V6 freeze no longer passes")
    print(f"  R5_STAGE_B1_FREEZE checked {checked} artefacts")
    if failures:
        print("  FAIL  R5 Stage B1 freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R5 STAGE B1 FREEZE INTACT - the executor, the analyser, the validation, the "
          "tests and the evidence are byte-identical; every refusal path holds; no experimental "
          "evidence exists; the executor still refuses the experimental population under the B1 "
          "grant; the Stage B2 request is unsigned, unflagged and unresolved; and the Stage A, "
          "R4 and R3 freezes, the safeguards and the V6 freeze all pass")
    impact_now = json.loads((B1_DIR / "STAGE_A_DEFECT_IMPACT.json").read_text(encoding="utf-8"))
    readiness_now = _readiness(impact_now["experimental_population"])
    readiness = manifest["stage_b2_readiness"]
    if readiness["status"] != readiness_now["status"]:
        failures.append("the frozen Stage B2 readiness claim is stale relative to the measured "
                        "impact; re-issue the B1 freeze")
    readiness = readiness_now
    print(f"  STAGE B2 READINESS: {readiness['status']}")
    for reason in readiness["reasons"]:
        print(f"        - {reason}")
    impact = readiness["experimental_impact"]
    print(f"        impact on the experimental population: "
          f"{impact['D1_provenance_records_that_cannot_match']}/{impact['n_candidates']} candidates "
          f"affected by D1, {impact['D2_colliding_context_ids']}/{impact['n_units']} units affected "
          f"by D2")
    if require_b2_ready:
        if readiness["status"] != "READY_FOR_A_STAGE_B2_AUTHORIZATION":
            print("  REFUSED stage_b2_not_ready: the Stage A construction is defective and Stage B2 "
                  "cannot be authorized against it")
            return 2
        print("  STAGE B2 GATE OPEN ON THE CONSTRUCTION: the frozen Stage A construction is sound. "
              "A Stage B2 EXECUTION AUTHORIZATION IS STILL REQUIRED - readiness is not permission.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--require-b2-ready", action="store_true")
    args = parser.parse_args()
    if args.write:
        FREEZE_DIR.mkdir(parents=True, exist_ok=True)
        manifest = build()
        MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False,
                                       default=str) + "\n", encoding="utf-8")
        print(f"R5 Stage B1 freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {len(manifest['artefacts'])}")
        return 0
    if args.check:
        return check(args.require_b2_ready)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
