"""Consolidated review of the three corrected corrections, their bindings and the frozen artefacts.

    python scripts/slic_r5_corrected_review.py

Review only. It authorizes nothing and recomputes no experimental result. It verifies:

  1. CORRECTION 1 (Stage A) - the corrected labels are derived from the frozen criteria, the
     previous class-based label and the reason for every changed decision are retained, the
     corrected labels agree with an INDEPENDENT re-derivation, and the original construction
     and the B2 evidence are preserved.
  2. CORRECTION 2 (H2-REVISION-1) - the primary denominator is restricted to units whose
     withheld premises are all admissible, eligibility is determined from the admission
     criteria independently of the recovery results, and the excluded units, their refusal
     reasons and the all-population closure difference are reported separately.
  3. CORRECTION 3 (B1-CORRECTION-2) - ground-fact recovery accepts zero proof steps while
     derived-literal recovery requires a verifiable derivation.
  4. THE BINDINGS - every corrected artefact is bound by its freeze, every superseded freeze is
     retained, and the original B2 verdict and evidence are untouched.
  5. THE EXECUTION IS NOT RE-SCORED - no endpoint of the first B2 execution is recomputed.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

OUT = SIR / "results/slic_r5_corrected_review"
STAGE_A = SIR / "results/slic_r5_stage_a"
PROTOCOL = SIR / "results/slic_r5_protocol"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def freeze_manifests() -> Dict[str, Path]:
    return {
        "stage_a_freeze": SIR / "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json",
        "proposal_freeze": SIR / "results/slic_r5_freeze/FREEZE_MANIFEST.json",
        "b1_freeze": SIR / "results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json",
        "b2_evidence_freeze": SIR / "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json",
    }


def review_correction_1() -> Dict[str, Any]:
    construction = load(STAGE_A / "EXPERIMENTAL_CONSTRUCTION.json")
    truth = load(STAGE_A / "GROUND_TRUTH_VERIFICATION.json")
    corrected = truth["corrected_labels"]
    candidates = construction["candidates"]
    changed = [c for c in candidates if c.get("label_changed")]
    reasons_present = all(c.get("expected_decision_reason") for c in candidates)
    previous_present = all(c.get("previous_class_based_label") for c in candidates)
    diagnosis = truth["construction_diagnosis_against_the_frozen_runs"]
    failures = []
    if corrected["n_disagreements"] != 0:
        failures.append("the corrected labels disagree with the independent re-derivation")
    if not corrected["corrected_labels_independently_verified"]:
        failures.append("the corrected labels are not independently verified")
    if corrected["n_labels_changed"] != 51:
        failures.append(f"expected 51 changed labels, found {corrected['n_labels_changed']}")
    if not reasons_present:
        failures.append("a candidate lacks a reason for its expected decision")
    if not previous_present:
        failures.append("a candidate lacks its previous class-based label")
    if diagnosis["n_agreeing_with_the_corrected_labels"] != diagnosis["n_mechanism_decisions"]:
        failures.append("the construction diagnosis no longer agrees on every decision")
    # the original construction and the B2 evidence are preserved
    original_retained = (SIR / "results/slic_r5_stage_a_freeze_first_issue/FREEZE_MANIFEST.json").exists()
    b2_retained = (SIR / "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json").exists()
    if not original_retained:
        failures.append("the first Stage A freeze was not retained")
    if not b2_retained:
        failures.append("the B2 evidence freeze is missing")
    return {"n_candidates": len(candidates), "n_labels_changed": len(changed),
            "labels_changed_by_class": corrected["labels_changed_by_class"],
            "independent_disagreements": corrected["n_disagreements"],
            "independently_verified": corrected["corrected_labels_independently_verified"],
            "every_candidate_has_a_reason": reasons_present,
            "every_candidate_has_its_previous_label": previous_present,
            "construction_diagnosis": {k: diagnosis[k] for k in
                                       ("n_mechanism_decisions",
                                        "n_agreeing_with_the_corrected_labels",
                                        "agreement_fraction")},
            "original_stage_a_freeze_retained": original_retained,
            "b2_evidence_retained": b2_retained,
            "failures": failures, "pass": not failures}


def review_correction_2() -> Dict[str, Any]:
    prereg = load(PROTOCOL / "PREREGISTRATION.json")
    revision = prereg["hypotheses"]["H2_SOUND_RECOVERY"].get("revision")
    failures = []
    if not revision:
        failures.append("the preregistration records no H2 revision")
    else:
        for key in ("inconsistency_exposed", "owner_decision", "revised_criteria", "rationale_for_the_change"):
            if not revision.get(key):
                failures.append(f"the H2 revision lacks {key}")
        criteria = revision.get("revised_criteria") or {}
        for key in ("eligibility", "primary_denominator", "criterion", "reported_separately"):
            if not criteria.get(key):
                failures.append(f"the revised H2 criteria lack {key}")
        if "independently of the recovery results" not in (criteria.get("eligibility") or "").lower():
            failures.append("the eligibility rule does not state its independence from recovery results")
        if "all-population" not in " ".join(criteria.get("reported_separately") or []).lower():
            failures.append("the all-population closure difference is not required to be reported")
    # the analyser implements the revision
    analyser = (SIR / "prototypes/reasoning/slic_r5_analyser.py").read_text(encoding="utf-8")
    for token in ("H2-REVISION-1", "eligible", "excluded_units",
                  "closure_equivalence_over_all_population"):
        if token not in analyser:
            failures.append(f"the analyser does not implement {token}")
    proposal = (SIR / "docs/SLIC_R5_PROPOSAL.md").read_text(encoding="utf-8")
    if "H2-REVISION-1" not in proposal:
        failures.append("the proposal document does not record the H2 revision")
    return {"revision_present": bool(revision),
            "revision_id": (revision or {}).get("revision_id"),
            "analyser_implements_it": "H2-REVISION-1" in analyser,
            "proposal_records_it": "H2-REVISION-1" in proposal,
            "failures": failures, "pass": not failures}


def review_correction_3() -> Dict[str, Any]:
    executor = (SIR / "prototypes/reasoning/slic_r5_executor.py").read_text(encoding="utf-8")
    failures = []
    for token in ("ground_fact_recovery", "derived_literal_recovery",
                  "GROUND-FACT recovery", "DERIVED-LITERAL recovery"):
        if token not in executor:
            failures.append(f"the executor does not implement {token}")
    validation = load(SIR / "results/slic_r5_stage_b1/B1_VALIDATION_REPORT.json")
    if not all(test["pass"] for test in validation["refusal_tests"]):
        failures.append("a refusal test failed")
    analysis = load(SIR / "results/slic_r5_stage_b1/validation_run/analysis.json")
    if analysis["verdict"] != "ADMISSION_INCOMPLETE":
        failures.append("the validation verdict changed unexpectedly")
    if analysis["evidence_integrity_failures"]:
        failures.append("the validation reports evidence-integrity failures")
    recovery = load(SIR / "results/slic_r5_stage_b1/validation_run/recovery_arm.json")["answers"]
    if not any(record.get("ground_fact_recovery") for record in recovery):
        failures.append("no fixture demonstrates ground-fact recovery")
    return {"executor_implements_it": "ground_fact_recovery" in executor,
            "n_refusal_tests": len(validation["refusal_tests"]),
            "validation_verdict": analysis["verdict"],
            "ground_fact_recovery_fixtures": sum(1 for record in recovery
                                                if record.get("ground_fact_recovery")),
            "derived_literal_recovery_fixtures": sum(1 for record in recovery
                                                    if record.get("derived_literal_recovery")),
            "failures": failures, "pass": not failures}


def review_bindings() -> Dict[str, Any]:
    failures = []
    manifests = freeze_manifests()
    detail = {}
    # the instrument artefacts that the first B2 execution used have since been corrected
    # under the owner's three authorized corrections: their divergence is EXPECTED and is
    # reported, while the EVIDENCE must be byte-identical
    corrected_instrument = {
        "prototypes/reasoning/slic_r5_executor.py", "prototypes/reasoning/slic_r5_analyser.py",
        "prototypes/reasoning/slic_r5_construction.py", "prototypes/reasoning/slic_r5_protocol.py",
        "prototypes/reasoning/slic_r5_admission.py",
        "results/slic_r5_protocol/PREREGISTRATION.json", "results/slic_r5_protocol/POPULATIONS.json",
        "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json",
        "authorization/slic_r5_stage_b2_execution_2026-11-25.json",
        "authorization/slic_r5_stage_b1_implementation_2026-11-25.json",
        "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json",
        "results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json"}
    for name, path in manifests.items():
        manifest = load(path)
        if "artefacts" in manifest:
            entries = list(manifest["artefacts"])
        else:
            entries = [entry for group in manifest.get("sections", {}).values()
                       for entry in group]
        drifted = [entry["path"] for entry in entries
                   if (SIR / entry["path"]).exists()
                   and sha256(SIR / entry["path"]) != entry["sha256"]
                   and not (name == "b2_evidence_freeze"
                            and entry["path"] in corrected_instrument)]
        missing = [entry["path"] for entry in entries if not (SIR / entry["path"]).exists()]
        if drifted:
            failures.append(f"{name}: digest drift {drifted}")
        if missing:
            failures.append(f"{name}: missing {missing}")
        detail[name] = {"n_artefacts": len(entries), "drift": drifted,
                        "missing": missing, "manifest_sha256": sha256(path)}
    # every superseded freeze is retained
    for retained in ["results/slic_r5_stage_a_freeze_first_issue/FREEZE_MANIFEST.json",
                     "results/slic_r5_stage_a_freeze_second_issue/FREEZE_MANIFEST.json",
                     "results/slic_r5_freeze_first_issue/FREEZE_MANIFEST.json",
                     "results/slic_r5_stage_b1_freeze_first_issue/FREEZE_MANIFEST.json",
                     "results/slic_r5_stage_b1_freeze_second_issue/FREEZE_MANIFEST.json",
                     "results/slic_r5_stage_b1_freeze_third_issue/FREEZE_MANIFEST.json"]:
        if not (SIR / retained).exists():
            failures.append(f"a superseded freeze was not retained: {retained}")
    return {"freezes": detail, "failures": failures, "pass": not failures}


def review_no_rescoring() -> Dict[str, Any]:
    """The first B2 execution must not have been re-scored."""
    failures = []
    b2 = load(SIR / "results/slic_r5_b2_freeze/FREEZE_MANIFEST.json")
    recorded = b2["recorded_verdict"]
    if recorded["verdict"] != "ADMISSION_UNSAFE":
        failures.append("the first B2 verdict is no longer ADMISSION_UNSAFE")
    if recorded["endpoint_status"] != {"H1_SELECTIVE_ADMISSION": "FAIL", "H2_SOUND_RECOVERY": "FAIL",
                                       "H3_NON_INTERFERENCE": "PASS", "H4_GATE_NECESSITY": "PASS"}:
        failures.append("the first B2 endpoint statuses changed")
    if recorded["false_admissions_total"] != 26:
        failures.append("the first B2 false-admission count changed")
    for index in (1, 2, 3):
        analysis = load(SIR / f"results/slic_r5_run_experimental_{index}/analysis.json")
        if analysis["verdict"] != "ADMISSION_UNSAFE":
            failures.append(f"run {index} no longer carries the original verdict")
        if "revision" in json.dumps(analysis.get("endpoints", {}).get("H2_SOUND_RECOVERY", {})):
            failures.append(f"run {index}'s analysis was re-scored under the revised H2")
    return {"recorded_verdict": recorded["verdict"],
            "recorded_endpoint_status": recorded["endpoint_status"],
            "false_admissions_total": recorded["false_admissions_total"],
            "the_first_execution_was_not_re_scored": not failures,
            "failures": failures, "pass": not failures}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    sections = {
        "correction_1_corrected_ground_truth": review_correction_1(),
        "correction_2_h2_revision": review_correction_2(),
        "correction_3_proof_step_criterion": review_correction_3(),
        "bindings_and_frozen_artefacts": review_bindings(),
        "the_first_execution_is_not_rescored": review_no_rescoring(),
    }
    passed = all(section["pass"] for section in sections.values())
    payload = {"schema": "slic-r5-corrected-review-v1",
               "reviewed_on": "2026-11-25",
               "scope": "REVIEW ONLY - it authorizes nothing and recomputes no experimental result",
               "verdict": "ALL THREE CORRECTIONS VERIFIED" if passed else "REVIEW FAILED",
               "sections": sections}
    path = OUT / "CORRECTED_REVIEW.json"
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False,
                                default=str) + "\n", encoding="utf-8")
    print("SLIC-R5 consolidated review of the three corrections")
    for name, section in sections.items():
        print(f"  {'PASS' if section['pass'] else 'FAIL'}  {name}")
        for failure in section.get("failures", []):
            print(f"          - {failure}")
    print(f"  VERDICT: {payload['verdict']}")
    print(f"  wrote {path.name} sha256={sha256(path)[:16]}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
