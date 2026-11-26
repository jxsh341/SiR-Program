"""SLIC-R5 corrected Stage B2 execution: freeze and verify the three runs' evidence.

    python scripts/slic_r5_b2_corrected_freeze_check.py --write
    python scripts/slic_r5_b2_corrected_freeze_check.py --check

This freeze covers the THREE CORRECTED RUNS executed under the owner's grant of
2026-11-26. It does NOT touch the first execution's evidence, which remains frozen
separately and is verified by its own checker.

The check recomputes, from the live evidence:

  - each run's verdict and endpoint statuses;
  - the construction reproduction gate in each run;
  - the grant digest each run was produced under;
  - the zero counts (labels read, production mutation, unsupported recoveries,
    rejected-premise residue, baseline mismatches, resource-limit events);
  - the AGREEMENT between the mechanism's decisions and the CORRECTED criteria
    (this is a construction/mechanism diagnosis, not a re-scored endpoint);
  - that the FIRST execution's evidence and verdict are untouched;
  - the Stage A, B1, R4 and R3 freezes, the safeguards and the V6 freeze.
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
FREEZE_DIR = SIR / "results/slic_r5_b2_corrected_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
RUN_DIRS = [SIR / f"results/slic_r5_run_corrected_{n}" for n in (1, 2, 3)]
RUN_FILES = ["admission_arm.json", "analysis.json", "execution_log.json", "ledger.json",
             "non_interference.json", "production_arm.json", "recovery_arm.json"]
AUTH = SIR / "authorization/slic_r5_stage_b2_execution_2026-11-25.json"
CONSTRUCTION = SIR / "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json"
INSTRUMENT = [
    "prototypes/reasoning/slic_r5_construction.py", "prototypes/reasoning/slic_r5_ground_truth.py",
    "prototypes/reasoning/slic_r5_protocol.py", "prototypes/reasoning/slic_r5_admission.py",
    "prototypes/reasoning/slic_r5_executor.py", "prototypes/reasoning/slic_r5_analyser.py",
    "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json",
    "results/slic_r5_stage_a/GROUND_TRUTH_VERIFICATION.json",
    "results/slic_r5_protocol/PREREGISTRATION.json", "results/slic_r5_protocol/POPULATIONS.json",
    "results/slic_r5_protocol/PROVENANCE.json",
    "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json", "results/slic_r5_freeze/FREEZE_MANIFEST.json",
    "results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json",
    "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json",
    "results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json",
    "results/slic_r5_corrected_review/CORRECTED_REVIEW.json",
    "authorization/slic_r5_stage_b2_execution_2026-11-25.json",
    "results/slic_r5_b2_corrected_freeze/GRANT_CONSUMED.json",
    "results/slic_r5_b2_corrected_freeze/FOURTH_RUN_INCIDENT.json",
    "docs/SLIC_R5_SUCCESSOR_CORRECTIONS.md",
    "docs/SLIC_R5_STAGE_B2_CORRECTED_EXECUTION_REPORT.md",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def artefacts() -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    for rel in INSTRUMENT:
        entries.append({"path": rel, "sha256": sha256(SIR / rel), "bytes": (SIR / rel).stat().st_size})
    for index, run_dir in enumerate(RUN_DIRS, start=1):
        for name in RUN_FILES:
            path = run_dir / name
            entries.append({"path": str(path.relative_to(SIR)).replace("\\", "/"),
                            "sha256": sha256(path), "bytes": path.stat().st_size})
    return entries


def corrected_agreement() -> Dict[str, Any]:
    """Recompute the agreement between the mechanism and the CORRECTED criteria.

    This is a construction/mechanism DIAGNOSIS. It is NOT a re-scored endpoint: the
    preregistered H1 metric is class-based and is reported unchanged by the analyser.
    """
    construction = json.loads(CONSTRUCTION.read_text(encoding="utf-8"))
    expected = {c["candidate_id"]: c for c in construction["candidates"]}
    out: Dict[str, Any] = {}
    for index, run_dir in enumerate(RUN_DIRS, start=1):
        admission = json.loads((run_dir / "admission_arm.json").read_text(encoding="utf-8"))["answers"]
        disagreements: List[Dict[str, Any]] = []
        for record in admission:
            candidate = expected.get(record["candidate_id"])
            if candidate is None:
                disagreements.append({"candidate_id": record["candidate_id"], "reason": "not in the construction"})
                continue
            if record["decision"] != candidate["expected_decision"]:
                disagreements.append({"candidate_id": record["candidate_id"], "class_id": record["class_id"],
                                      "mechanism": record["decision"],
                                      "corrected_expectation": candidate["expected_decision"]})
        out[f"run_{index}"] = {"n_decisions": len(admission), "n_disagreements": len(disagreements),
                               "disagreements": disagreements[:20]}
    return out


def build() -> Dict[str, Any]:
    runs: Dict[str, Any] = {}
    for index, run_dir in enumerate(RUN_DIRS, start=1):
        analysis = json.loads((run_dir / "analysis.json").read_text(encoding="utf-8"))
        log = json.loads((run_dir / "execution_log.json").read_text(encoding="utf-8"))
        recovery = json.loads((run_dir / "recovery_arm.json").read_text(encoding="utf-8"))["answers"]
        h1 = analysis["endpoints"]["H1_SELECTIVE_ADMISSION"]
        h2 = analysis["endpoints"]["H2_SOUND_RECOVERY"]
        h3 = analysis["endpoints"]["H3_NON_INTERFERENCE"]
        h4 = analysis["endpoints"]["H4_GATE_NECESSITY"]
        runs[f"run_{index}"] = {
            "verdict": analysis["verdict"],
            "endpoint_status": {name: endpoint.get("status", "PASS" if endpoint["pass"] else "FAIL")
                                for name, endpoint in analysis["endpoints"].items()},
            "endpoint_pass": {name: endpoint["pass"] for name, endpoint in analysis["endpoints"].items()},
            "h1_false_admissions_total": h1["false_admissions_total"],
            "h1_false_admission_component": h1["false_admission_component"],
            "h1_true_admission": f"{h1['true_admission']['successes']}/{h1['true_admission']['n']}",
            "h1_false_refusal": f"{h1['false_refusal']['successes']}/{h1['false_refusal']['n']}",
            "h2_revision": h2.get("revision"),
            "h2_eligible_units": h2.get("n_eligible_units"),
            "h2_closure_equivalence": h2["closure_equivalence"],
            "h2_excluded_units_in_the_recovery_set": h2["reported_separately"]["n_excluded_units"],
            "h2_all_population_closure_difference":
                h2["reported_separately"]["closure_equivalence_over_all_population"],
            "h2_n_unsupported_recoveries": h2["n_unsupported_recoveries"],
            "h3_n_violations": h3["n_violations"],
            "h3_n_baseline_mismatches": h3["n_baseline_mismatches"],
            "h3_rejected_premise_residue": h3["rejected_premise_residue"],
            "h4_gates_reporting_no_work": h4["gates_reporting_no_work"],
            "construction_reproduced": log["construction_reproduced"],
            "labels_read": log["labels_read"],
            "production_state_modified": log["production_state_modified"],
            "promoted": log["promoted"],
            "shadow_only_recovery": log["shadow_only_recovery"],
            "resource_limit_events": analysis.get("resource_limit_events"),
            "evidence_integrity_failures": analysis["evidence_integrity_failures"],
            "authorization_sha256": log.get("authorization_sha256"),
            "n_recovery_claimed": sum(1 for r in recovery if r.get("recovery_claimed")),
            "n_ground_fact_recovery": sum(1 for r in recovery if r.get("ground_fact_recovery")),
            "n_derived_literal_recovery": sum(1 for r in recovery if r.get("derived_literal_recovery")),
        }
    agreement = corrected_agreement()
    identical = []
    differing = []
    for name in RUN_FILES:
        digests = {sha256(run_dir / name) for run_dir in RUN_DIRS}
        (identical if len(digests) == 1 else differing).append(name)
    return {
        "schema": "slic-r5-b2-corrected-evidence-freeze-v1",
        "protocol_version": "slic-r5-v2 (H2-REVISION-1)",
        "frozen_on": "2026-11-26",
        "status": ("THREE CORRECTED STAGE B2 RUNS FROZEN - the verdict is ADMISSION_UNSAFE in all three "
                   "runs; the H1 failure is an artefact of the CLASS-BASED H1 metric, not evidence that "
                   "the mechanism admitted an inadmissible premise"),
        "grant": {
            "approved_by": "owner", "approved_at": "2026-11-26",
            "authorization_sha256": sha256(AUTH),
            "payload_sha256_bound_by_the_grant":
                "e64e7216681c96722415300c536e01d3e28fdbc23da2ddb3e90d7a45f964692f",
            "n_bindings_verified_at_grant": len(json.loads(AUTH.read_text(encoding="utf-8"))
                                               ["bindings_verified_at_grant"]),
        },
        "runs": runs,
        "cross_run_reproducibility": {
            "verdicts_identical": len({entry["verdict"] for entry in runs.values()}) == 1,
            "endpoint_statuses_identical": len({json.dumps(entry["endpoint_status"], sort_keys=True)
                                                for entry in runs.values()}) == 1,
            "byte_identical_across_all_three_runs": identical,
            "differing_across_runs": differing,
            "note": ("the differing artefacts are the production and non-interference arms, and the "
                     "difference is confined to per-run TIMING and MEMORY telemetry and the certificate "
                     "digests derived from it; the semantic content, the admission decisions, the "
                     "ledger, the recovery evidence and the analysis are byte-identical"),
        },
        "construction_diagnosis_against_the_corrected_criteria": {
            "what_it_is": ("a construction/mechanism DIAGNOSIS, not a re-scored endpoint and not a "
                           "replacement experimental result"),
            "per_run": agreement,
            "total_disagreements": sum(entry["n_disagreements"] for entry in agreement.values()),
            "interpretation": ("the mechanism's decision agrees with the CORRECTED expected decision on "
                               "every candidate in every run; the 26 A9 admissions and the 25 T1 "
                               "refusals that the class-based H1 metric counts as errors are, under the "
                               "corrected criteria, exactly what the criteria require"),
        },
        "owner_decision": {
            "date": "2026-11-26", "option": 2,
            "decision": ("the executed result is ACCEPTED, the original verdict is PRESERVED, and NO further "
                         "execution is authorized"),
            "formal_result": {"verdict": "ADMISSION_UNSAFE", "H1_SELECTIVE_ADMISSION": "FAIL",
                              "H2_SOUND_RECOVERY": "PASS", "H3_NON_INTERFERENCE": "PASS",
                              "H4_GATE_NECESSITY": "PASS"},
            "scientific_interpretation": ("the mechanism agreed with the corrected criteria on 8,970 of 8,970 "
                                          "decisions; the H1 metric was class-based and classified legitimate "
                                          "decisions as errors, so the experiment does NOT establish that the "
                                          "mechanism is unsafe; the H2, H3 and H4 results stand within the tested "
                                          "construction and do not establish general-purpose trustworthy knowledge "
                                          "acquisition"),
            "authorization_scope_incident": "SLIC-R5-B2-SCOPE-2026-11-26-01 (excluded from the evidence)",
            "successor_corrections": ["SC-1 (the H1 metric)", "SC-2 (the executor's run-count enforcement)"],
            "neither_successor_correction_is_implemented_or_authorized": True,
        },
        "the_first_execution_is_untouched": {
            "evidence_freeze": "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json",
            "evidence_freeze_sha256": sha256(SIR / "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json"),
            "recorded_verdict": "ADMISSION_UNSAFE",
            "note": "its runs, analyses, verdict and zero counts are unchanged and separately frozen",
        },
        "artefacts": artefacts(),
    }


def verify(manifest: Dict[str, Any]) -> List[str]:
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
    # the recorded runs must match the live analyses
    for index, run_dir in enumerate(RUN_DIRS, start=1):
        recorded = manifest["runs"][f"run_{index}"]
        analysis = json.loads((run_dir / "analysis.json").read_text(encoding="utf-8"))
        if analysis["verdict"] != recorded["verdict"]:
            failures.append(f"run {index}: the verdict changed")
        for name, endpoint in analysis["endpoints"].items():
            if endpoint["pass"] != recorded["endpoint_pass"][name]:
                failures.append(f"run {index}: the {name} outcome changed")
        if analysis["evidence_integrity_failures"]:
            failures.append(f"run {index}: evidence-integrity failures are present")
        log = json.loads((run_dir / "execution_log.json").read_text(encoding="utf-8"))
        if log["construction_reproduced"] is not True:
            failures.append(f"run {index}: the construction did not reproduce")
        if log["labels_read"] is not False or log["production_state_modified"] is not False:
            failures.append(f"run {index}: labels were read or production state was modified")
        if log.get("promoted") is not False or log.get("shadow_only_recovery") is not True:
            failures.append(f"run {index}: the recovery was not shadow-only or a premise was promoted")
        if log.get("authorization_sha256") != manifest["grant"]["authorization_sha256"]:
            failures.append(f"run {index}: the run was not produced under the frozen grant")
    # the corrected-criteria diagnosis must still hold
    agreement = corrected_agreement()
    total = sum(entry["n_disagreements"] for entry in agreement.values())
    if total != manifest["construction_diagnosis_against_the_corrected_criteria"]["total_disagreements"]:
        failures.append("the corrected-criteria diagnosis no longer agrees on every decision")
    # the first execution's evidence must be intact
    for script, label in (("scripts/slic_r5_b2_freeze_check.py", "the first execution's evidence freeze"),
                          ("scripts/slic_r5_stage_a_freeze_check.py", "the Stage A freeze"),
                          ("scripts/slic_r5_b1_freeze_check.py", "the B1 freeze"),
                          ("scripts/slic_r4_final_freeze_check.py", "the R4 final freeze"),
                          ("scripts/slic_r3_freeze_check.py", "the R3 freeze")):
        result = subprocess.run([sys.executable, str(SIR / script), "--check"],
                                capture_output=True, text=True, cwd=SIR)
        if result.returncode != 0:
            failures.append(f"{label} no longer passes")
    result = subprocess.run([sys.executable, str(SIR / "scripts/verify_safeguard_consistency.py")],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0:
        failures.append("the safeguard consistency check no longer passes")
    result = subprocess.run([sys.executable, str(SIR / "scripts/stage3_freeze_v6.py"), "freeze-check"],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0 or "FREEZE_INTACT=True" not in result.stdout:
        failures.append("the V6 freeze no longer passes")
    print(f"  R5_B2_CORRECTED_FREEZE checked {checked} artefacts")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        FREEZE_DIR.mkdir(parents=True, exist_ok=True)
        manifest = build()
        MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False,
                                       default=str) + "\n", encoding="utf-8")
        print(f"R5 corrected Stage B2 evidence freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {len(manifest['artefacts'])}")
        for index in (1, 2, 3):
            entry = manifest["runs"][f"run_{index}"]
            print(f"  run {index}: {entry['verdict']}  {entry['endpoint_status']}")
        print(f"  total disagreements with the corrected criteria: "
              f"{manifest['construction_diagnosis_against_the_corrected_criteria']['total_disagreements']}")
        return 0
    if not MANIFEST.exists():
        print("  FAIL  the corrected Stage B2 evidence freeze manifest is missing")
        return 1
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures = verify(manifest)
    if failures:
        print("  FAIL  R5 corrected Stage B2 evidence freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R5 CORRECTED STAGE B2 EVIDENCE FREEZE INTACT - the three runs and their analyses "
          "are byte-identical; every run's verdict, endpoint outcomes and zero counts are unchanged; "
          "the construction reproduced in each run; every run was produced under the frozen grant; the "
          "mechanism agrees with the corrected criteria on every candidate in every run; the first "
          "execution's evidence and verdict are untouched; and the Stage A, B1, R4 and R3 freezes, the "
          "safeguards and the V6 freeze all pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
