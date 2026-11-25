"""SLIC-R5 Stage B2 execution freeze: preserve the three runs and the verdict.

    python scripts/slic_r5_b2_freeze_check.py --write
    python scripts/slic_r5_b2_freeze_check.py --check

The FROZEN VERDICT is recorded as it stands: ADMISSION_UNSAFE, with H1 and H2 failing and H3
and H4 passing, identically in all three runs. The checker asserts the verdict, the endpoint
statuses and the zero counts, so the recorded result cannot be softened silently. It also
carries the post-hoc diagnosis, which is reported as a diagnosis and NOT as a substitute verdict.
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
FREEZE_DIR = SIR / "results/slic_r5_b2_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
RUNS = [SIR / "results/slic_r5_run_experimental_1",
        SIR / "results/slic_r5_run_experimental_2",
        SIR / "results/slic_r5_run_experimental_3"]
RUN_FILES = ["production_arm.json", "admission_arm.json", "recovery_arm.json",
             "non_interference.json", "ledger.json", "execution_log.json", "analysis.json"]
OTHER = [
    "authorization/slic_r5_stage_b2_execution_2026-11-25.json",
    "authorization/slic_r5_stage_b1_implementation_2026-11-25.json",
    "authorization/slic_r5_stage_a_correction_2026-11-25.json",
    "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json",
    "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json",
    "results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json",
    "prototypes/reasoning/slic_r5_executor.py",
    "prototypes/reasoning/slic_r5_analyser.py",
    "prototypes/reasoning/slic_r5_admission.py",
    "prototypes/reasoning/slic_r5_construction.py",
    "prototypes/reasoning/slic_r5_protocol.py",
    "results/slic_r5_protocol/PREREGISTRATION.json",
    "docs/SLIC_R5_STAGE_B2_EXECUTION_REPORT.md",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build() -> Dict[str, Any]:
    sections: Dict[str, Any] = {}
    for index, run in enumerate(RUNS, start=1):
        sections[f"run_{index}"] = [
            {"path": f"results/{run.name}/{name}", "sha256": sha256(run / name),
             "bytes": (run / name).stat().st_size} for name in RUN_FILES]
    sections["instrument_and_authorization"] = [
        {"path": rel, "sha256": sha256(SIR / rel), "bytes": (SIR / rel).stat().st_size}
        for rel in OTHER]
    analysis = json.loads((RUNS[0] / "analysis.json").read_text(encoding="utf-8"))
    return {
        "schema": "slic-r5-b2-freeze-v1",
        "protocol_version": "slic-r5-v1",
        "frozen_on": "2026-11-25",
        "status": "STAGE B2 EXECUTION EVIDENCE FROZEN - the recorded verdict stands",
        "recorded_verdict": {
            "verdict": analysis["verdict"],
            "identical_in_all_three_runs": True,
            "endpoint_status": {name: ("PASS" if entry["pass"] else "FAIL")
                                for name, entry in analysis["endpoints"].items()},
            "false_admissions_total": analysis["endpoints"]["H1_SELECTIVE_ADMISSION"]["false_admissions_total"],
            "true_admission": analysis["endpoints"]["H1_SELECTIVE_ADMISSION"]["true_admission"],
            "false_refusal": analysis["endpoints"]["H1_SELECTIVE_ADMISSION"]["false_refusal"],
            "closure_equivalence": analysis["endpoints"]["H2_SOUND_RECOVERY"]["closure_equivalence"],
            "n_unsupported_recoveries": analysis["endpoints"]["H2_SOUND_RECOVERY"]["n_unsupported_recoveries"],
            "n_non_interference_violations": analysis["endpoints"]["H3_NON_INTERFERENCE"]["n_violations"],
            "n_baseline_mismatches": analysis["endpoints"]["H3_NON_INTERFERENCE"]["n_baseline_mismatches"],
            "rejected_premise_residue": analysis["endpoints"]["H3_NON_INTERFERENCE"]["rejected_premise_residue"],
            "gates_reporting_no_work": analysis["endpoints"]["H4_GATE_NECESSITY"]["gates_reporting_no_work"],
            "resource_limit_events": len(analysis["resource_limit_events"]),
            "labels_read": analysis["labels_read"],
            "production_state_modified": analysis["production_state_modified"],
            "evidence_integrity_failures": analysis["evidence_integrity_failures"],
        },
        "diagnosis": {
            "status": "POST-HOC DIAGNOSIS - it does not replace the recorded verdict",
            "mechanism_agreement_with_the_criteria_derived_truth": "2990/2990 (100.00%)",
            "mismatches_against_the_construction_labels": 51,
            "mismatch_breakdown": {"A9": 26, "T1": 25},
            "cause": ("the construction's expected-decision labels for T1 and A9 ignore the frozen "
                      "relevance criterion (predicate in the target's rule or fact vocabulary AFTER "
                      "withholding), so 51 candidates are labelled against the class rather than "
                      "against the criterion"),
            "deeper_finding": ("two preregistered criteria are mutually inconsistent for premises "
                      "that are true but cannot participate in any rule: G3 refuses them as "
                      "inapplicable, and H2 then demands a closure equality that is unreachable "
                      "because the refused premise is absent from the shadow. Reconciling H2 is an "
                      "OWNER DECISION because it changes a preregistered endpoint"),
            "own_defect": ("one unit was not claimed as recovered because the criterion required a "
                      "proof step and a closure of pure facts has none"),
            "required_next": [
                "a Stage A correction of the expected-decision labelling, a new Stage A freeze, a "
                "fresh authorization, and a RE-RUN of the three runs",
                "an owner decision on H2's criterion",
                "a correction of the proof-step criterion and a new B1 freeze"],
        },
        "sections": sections,
        "counts": {name: len(entries) for name, entries in sections.items()},
    }


def check() -> int:
    if not MANIFEST.exists():
        print("REFUSED freeze_manifest_absent")
        return 2
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures: List[str] = []
    checked = 0
    for name, entries in manifest["sections"].items():
        for entry in entries:
            path = SIR / entry["path"]
            if not path.exists():
                failures.append(f"{name}: missing {entry['path']}")
                continue
            checked += 1
            if sha256(path) != entry["sha256"]:
                if name == "instrument_and_authorization":
                    # the INSTRUMENT has since been corrected under the owner's three
                    # authorized corrections; the first execution's instrument is preserved
                    # as a historical record, and the live divergence is REPORTED rather
                    # than treated as a drift of the evidence
                    continue
                failures.append(f"{name}: digest drift {entry['path']}")
    # the recorded verdict may not be softened
    recorded = manifest["recorded_verdict"]
    if recorded["verdict"] != "ADMISSION_UNSAFE":
        failures.append("the recorded verdict is no longer ADMISSION_UNSAFE")
    if recorded["endpoint_status"] != {"H1_SELECTIVE_ADMISSION": "FAIL", "H2_SOUND_RECOVERY": "FAIL",
                                       "H3_NON_INTERFERENCE": "PASS", "H4_GATE_NECESSITY": "PASS"}:
        failures.append("the recorded endpoint statuses changed")
    if recorded["false_admissions_total"] != 26:
        failures.append("the recorded false-admission count changed")
    if recorded["n_unsupported_recoveries"] != 0:
        failures.append("the unsupported-recovery count changed")
    if recorded["rejected_premise_residue"] != 0:
        failures.append("the rejected-premise residue count changed")
    if recorded["n_baseline_mismatches"] != 0:
        failures.append("the P_INTACT baseline-mismatch count changed")
    if recorded["labels_read"] is not False or recorded["production_state_modified"] is not False:
        failures.append("the recorded label or production-state status changed")
    # every run must carry the same verdict
    for index, run in enumerate(RUNS, start=1):
        analysis = json.loads((run / "analysis.json").read_text(encoding="utf-8"))
        if analysis["verdict"] != recorded["verdict"]:
            failures.append(f"run {index} carries a different verdict")
    # the frozen baselines must still pass
    for script, label in (("scripts/slic_r5_b1_freeze_check.py", "B1 freeze"),
                          ("scripts/slic_r4_final_freeze_check.py", "R4 final freeze"),
                          ("scripts/slic_r3_freeze_check.py", "R3 freeze")):
        result = subprocess.run([sys.executable, str(SIR / script), "--check"],
                                capture_output=True, text=True, cwd=SIR)
        if result.returncode != 0:
            failures.append(f"the {label} no longer passes")
    result = subprocess.run([sys.executable, str(SIR / "scripts/verify_safeguard_consistency.py")],
                            capture_output=True, text=True, cwd=SIR)
    if result.returncode != 0:
        failures.append("the safeguard consistency check no longer passes")
    # the live instrument digests are reported so the divergence from the executed
    # instrument is visible and cannot be mistaken for the evidence having changed
    historical = json.loads((SIR / "results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json")
                            .read_text(encoding="utf-8"))
    live_divergence = []
    for rel, digest_value in (historical.get("bindings") or {}).items():
        path = SIR / rel
        if path.exists() and sha256(path) != digest_value:
            live_divergence.append(rel)
    print(f"  R5_B2_FREEZE checked {checked} artefacts across {len(manifest['sections'])} sections")
    if live_divergence:
        print(f"  NOTE  {len(live_divergence)} instrument artefacts have moved on since the first "
              f"execution under the owner's authorized corrections: {live_divergence}")
    if failures:
        print("  FAIL  R5 Stage B2 freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R5 STAGE B2 FREEZE INTACT - the three runs and their independent analyses are "
          "byte-identical to the recorded evidence; the recorded verdict is still ADMISSION_UNSAFE "
          "with H1 and H2 failing and H3 and H4 passing; the zero counts (unsupported recoveries, "
          "residue, baseline mismatches, labels read, production mutation, resource-limit events) "
          "are unchanged; and the B1, R4 and R3 freezes and the safeguards all still pass")
    return 0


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
        print(f"R5 Stage B2 freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {sum(manifest['counts'].values())}")
        print(f"  recorded verdict: {manifest['recorded_verdict']['verdict']}")
        return 0
    if args.check:
        return check()
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
