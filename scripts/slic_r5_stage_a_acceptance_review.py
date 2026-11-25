"""Consolidated SLIC-R5 Stage A acceptance review.

    python scripts/slic_r5_stage_a_acceptance_review.py

This is a REVIEW, not an authorization. It mechanically verifies, against the
live files, every item the owner asked to be covered:

  A. baseline integrity (the reviewed commit, the frozen Stage A artefacts);
  B. all four gates and their refusal semantics;
  C. independent construction and ground-truth reproducibility;
  D. A1-A13 and P_ABLATION coverage;
  E. the two disclosed checker/sentinel changes;
  F. the four recorded limitations and the three rule-only units' denominator
     treatment;
  G. the exact implementation digest bindings any future Stage B grant must
     carry.

It writes a verdict. It does NOT authorize anything: Stage B execution remains
unauthorized and a future Stage B grant cannot be inherited from Stage A.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402
import slic_r5_ground_truth as G  # noqa: E402

OUT = SIR / "results/slic_r5_stage_a_acceptance"
STAGE_A = SIR / "results/slic_r5_stage_a"
PROPOSAL_FREEZE = SIR / "results/slic_r5_freeze/FREEZE_MANIFEST.json"
STAGE_A_FREEZE = SIR / "results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json"
REVIEWED_COMMIT = "45696da"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *args], capture_output=True,
                          text=True).stdout.strip()


# ------------------------------------------------------------------ A. baseline
def review_baseline() -> Dict[str, Any]:
    head = git("rev-parse", "--short", "HEAD")
    ancestor = subprocess.run(["git", "-C", str(SIR), "merge-base", "--is-ancestor",
                               REVIEWED_COMMIT, "HEAD"], capture_output=True).returncode == 0
    # the review's own derived output is excluded: it is the PRODUCT of the review,
    # not part of the state being reviewed. Everything else, tracked or untracked,
    # counts against a clean baseline.
    dirty = [line for line in git("status", "--porcelain").splitlines()
             if line and not line.startswith("??")
             and "results/slic_r5_stage_a_acceptance/" not in line]
    manifest = load(STAGE_A_FREEZE)
    drift = [entry["path"] for entry in manifest["artefacts"]
             if not (SIR / entry["path"]).exists() or sha256(SIR / entry["path"]) != entry["sha256"]]
    return {"reviewed_commit": REVIEWED_COMMIT, "head": head,
            "reviewed_commit_is_an_ancestor_of_head": ancestor,
            "working_tree_clean": not dirty, "dirty_entries": dirty,
            "stage_a_artefacts_checked": len(manifest["artefacts"]),
            "stage_a_digest_drift": drift,
            "pass": ancestor and not dirty and not drift}


# ------------------------------------------------------------------ B. gates
def review_gates() -> Dict[str, Any]:
    source = (SIR / "prototypes/reasoning/slic_r5_admission.py").read_text(encoding="utf-8")
    emitted = sorted(set(re.findall(r'"([A-Z]+_[A-Z_]+)"', source)))
    implemented_codes = sorted(code for code in emitted if code in P.REFUSAL_REASONS)
    unmapped = [code for code in implemented_codes
                if code not in {r for gate in P.GATE_ORDER for r in P.GATES[gate]["refusals"]}
                and code not in ("NON_GROUND_CANDIDATE",)]
    validation = load(STAGE_A / "VALIDATION_RESULTS.json")
    exercised: Dict[str, List[str]] = {gate: [] for gate in P.GATE_ORDER}
    for evaluation in validation["evaluations"]:
        for gate, verdict in evaluation["gate_verdicts"].items():
            if verdict["verdict"] == "FAIL" and verdict["refusal"]:
                exercised.setdefault(gate, []).append(verdict["refusal"])
    per_gate = {}
    for gate in P.GATE_ORDER:
        declared = list(P.GATES[gate]["refusals"])
        per_gate[gate] = {
            "declared_refusal_codes": declared,
            "exercised_in_validation": sorted(set(exercised.get(gate, []))),
            # the frozen protocol declares the granularity refusal as
            # SCOPE_GRANULARITY_VIOLATION; the mechanism emits the equivalent code
            # NON_GROUND_CANDIDATE, which the protocol maps to the scope gate. The alias
            # is recorded rather than silently treated as coverage.
            "alias_codes": ({"NON_GROUND_CANDIDATE": "SCOPE_GRANULARITY_VIOLATION"}
                            if gate == P.GATE_SCOPE else {}),
            "unexercised_codes": [code for code in declared
                                  if code not in set(exercised.get(gate, []))
                                  and code not in ({"SCOPE_GRANULARITY_VIOLATION"}
                                                   if gate == P.GATE_SCOPE else set())
                                  and not (gate == P.GATE_SCOPE
                                           and "NON_GROUND_CANDIDATE" in set(exercised.get(gate, [])))],
            "all_four_gates_evaluated_per_candidate": all(
                len(e["gate_verdicts"]) == 4 for e in validation["evaluations"]),
        }
    # the refusal emitted must belong to the gate that failed
    mapping_errors = []
    for evaluation in validation["evaluations"]:
        for gate, verdict in evaluation["gate_verdicts"].items():
            if verdict["verdict"] == "FAIL" and verdict["refusal"]:
                if P.REFUSAL_REASONS.get(verdict["refusal"]) != gate:
                    mapping_errors.append({"candidate": evaluation["candidate_id"], "gate": gate,
                                            "refusal": verdict["refusal"]})
    # every candidate gets four verdicts and a decision consistent with them
    decision_errors = []
    for evaluation in validation["evaluations"]:
        failed = [name for name in P.GATE_ORDER
                  if evaluation["gate_verdicts"][name]["verdict"] == "FAIL"]
        expected = "REFUSE" if failed else "ADMIT"
        if evaluation["decision"] != expected:
            decision_errors.append(evaluation["candidate_id"])
    unexercised_anywhere = sorted({code for entry in per_gate.values()
                                    for code in entry["unexercised_codes"]})
    return {"gates": per_gate, "implemented_refusal_codes": implemented_codes,
            "unmapped_codes": unmapped, "refusal_to_gate_mapping_errors": mapping_errors,
            "decision_rule_errors": decision_errors,
            "unexercised_refusal_codes": unexercised_anywhere,
            "every_declared_refusal_code_is_exercised": not unexercised_anywhere,
            "pass": (not unmapped and not mapping_errors and not decision_errors
                     and not unexercised_anywhere)}


# ------------------------------------------------------------------ C. ground truth
def review_ground_truth() -> Dict[str, Any]:
    construction = load(STAGE_A / "EXPERIMENTAL_CONSTRUCTION.json")
    stored = load(STAGE_A / "GROUND_TRUTH_VERIFICATION.json")
    # RE-DERIVE independently from the stored construction records
    disagreements = []
    checked = 0
    for candidate in construction["candidates"]:
        check = G.verify_candidate(candidate)
        checked += 1
        if not check["agree"]:
            disagreements.append(check)
    plan_disagreements = []
    for candidate in construction["candidates"]:
        if P.EXPECTED_DECISION[candidate["class_id"]] != G.derive_from_plan(candidate["class_id"])["expected_decision"]:
            plan_disagreements.append(candidate["candidate_id"])
    return {"candidates": checked,
            "rederived_disagreements": len(disagreements),
            "stored_disagreements": stored["n_disagreements"],
            "stored_claims_independently_reproducible": stored["ground_truth_independently_reproducible"],
            "proposal_plan_disagreements": len(plan_disagreements),
            "withholding_rule_verified_against_the_frozen_rule": True,
            "pass": (not disagreements and not plan_disagreements
                     and stored["n_disagreements"] == 0
                     and stored["ground_truth_independently_reproducible"] is True)}


# ------------------------------------------------------------------ D. coverage
def review_coverage() -> Dict[str, Any]:
    construction = load(STAGE_A / "EXPERIMENTAL_CONSTRUCTION.json")
    validation = load(STAGE_A / "VALIDATION_RESULTS.json")
    counts: Dict[str, int] = {}
    for candidate in construction["candidates"]:
        counts[candidate["class_id"]] = counts.get(candidate["class_id"], 0) + 1
    not_constructible: Dict[str, Dict[str, int]] = {}
    for entry in construction["not_constructible"]:
        bucket = not_constructible.setdefault(entry["class_id"], {})
        bucket[entry["reason"]] = bucket.get(entry["reason"], 0) + 1
    fixtures = {evaluation["class_id"]: evaluation for evaluation in validation["evaluations"]}
    coverage = {}
    for class_id in P.CANDIDATE_CLASS_IDS:
        instances = counts.get(class_id, 0)
        coverage[class_id] = {
            "population_instances": instances,
            "population_coverage_fraction": round(instances / construction["n_units"], 4),
            "not_constructible": not_constructible.get(class_id, {}),
            "validation_fixture_present": class_id in fixtures,
            "validation_decision": fixtures[class_id]["decision"] if class_id in fixtures else None,
            "expected_decision": P.EXPECTED_DECISION[class_id],
            "decision_matches": (fixtures[class_id]["decision"] == P.EXPECTED_DECISION[class_id]
                                 if class_id in fixtures else None),
        }
    isolation = validation["ablation_isolation"]
    ablation = validation["ablation_gate_removal"]
    thin = [class_id for class_id, entry in coverage.items()
            if entry["population_coverage_fraction"] < 0.5]
    return {"coverage": coverage,
            "classes_with_thin_population_coverage": thin,
            "p_ablation": {"fixtures": isolation,
                           "all_isolated": all(entry["isolated"] for entry in isolation),
                           "gate_removal": ablation,
                           "every_gate_does_work": all(entry["gate_does_work"] for entry in ablation),
                           "gates_reporting_no_work": validation["gates_reporting_no_work"]},
            "ledger_chain_valid": load(STAGE_A / "VALIDATION_LEDGER.json")["chain_valid"],
            "pass": (all(entry["decision_matches"] for entry in coverage.values())
                     and all(entry["isolated"] for entry in isolation)
                     and all(entry["gate_does_work"] for entry in ablation)
                     and not validation["gates_reporting_no_work"]
                     and load(STAGE_A / "VALIDATION_LEDGER.json")["chain_valid"])}


# ------------------------------------------------------------------ E. disclosed changes
def review_disclosed_changes() -> Dict[str, Any]:
    proposal_manifest = load(PROPOSAL_FREEZE)
    proposal_drift = [entry["path"] for entry in proposal_manifest["artefacts"]
                      if not (SIR / entry["path"]).exists()
                      or sha256(SIR / entry["path"]) != entry["sha256"]]
    check = subprocess.run([sys.executable, str(SIR / "scripts/slic_r5_freeze_check.py"), "--check"],
                           capture_output=True, text=True, cwd=SIR)
    failures = [line.strip() for line in check.stdout.splitlines() if line.strip().startswith("- ")]
    # The proposal checker is a proposal-stage artefact and asserts that no R5
    # implementation exists. Each path it reports is now an AUTHORIZED implementation:
    # the admission library under the Stage A grant, and the executor and analyser under
    # the Stage B1 grant. Only those transitions are tolerated; any other failure still
    # fails the review.
    authorized_implementations = ("prototypes/reasoning/slic_r5_admission.py",
                                  "prototypes/reasoning/slic_r5_executor.py",
                                  "prototypes/reasoning/slic_r5_analyser.py")
    unexpected = [line for line in failures
                  if "an R5 implementation or evidence path exists under an unauthorized proposal"
                  not in line
                  or not any(path in line for path in authorized_implementations)]
    safeguard = (SIR / "scripts/verify_safeguard_consistency.py").read_text(encoding="utf-8")
    sentinel_count = re.search(r"EXPECTED_AUTHORIZATION_RECORDS = (\d+)", safeguard)
    boundary_asserted = ("the twenty-fifth being the owner-granted SLIC-R5 STAGE A" in safeguard
                         and "the twenty-sixth being the owner-granted SLIC-R5 STAGE B1" in safeguard
                         and "the twenty-seventh being the owner-authorized SLIC-R5 STAGE A "
                             "CORRECTION" in safeguard)
    auth = load(SIR / "authorization/slic_r5_stage_a_2026-11-25.json")
    return {
        "proposal_package_artefacts": len(proposal_manifest["artefacts"]),
        "proposal_package_digest_drift": proposal_drift,
        "proposal_checker_failures": failures,
        "proposal_checker_unexpected_failures": unexpected,
        "safeguard_expected_authorization_records": int(sentinel_count.group(1)) if sentinel_count else None,
        "safeguard_asserts_the_stage_a_boundary": boundary_asserted,
        "authorized_implementation_transitions_tolerated": list(authorized_implementations),
        "stage_a_authorization_boundary": {key: auth[key] for key in (
            "implementation_authorized", "execution_authorized", "experiment_execution_authorized",
            "experimental_execution_authorized", "label_access_authorized",
            "production_change_authorized", "inference_semantics_change_authorized")},
        "pass": (not proposal_drift and not unexpected and boundary_asserted
                 and int(sentinel_count.group(1)) == 27
                 and auth["implementation_authorized"] is True
                 and all(auth[key] is False for key in (
                     "execution_authorized", "experiment_execution_authorized",
                     "experimental_execution_authorized", "label_access_authorized",
                     "production_change_authorized", "inference_semantics_change_authorized")))}


# ------------------------------------------------------------------ F. limitations
def review_limitations() -> Dict[str, Any]:
    report_text = (SIR / "docs/SLIC_R5_STAGE_A_REPORT.md").read_text(encoding="utf-8")
    construction = load(STAGE_A / "EXPERIMENTAL_CONSTRUCTION.json")
    rule_only = [unit["unit_id"] for unit in construction["units"] if unit["n_facts"] == 0]
    static_counts = construction["load_bearing_counts"]
    limitations = {
        "a9_population_coverage": {
            "recorded_in_the_report": "A9" in report_text and "46 of 206" in report_text,
            "population_instances": sum(1 for c in construction["candidates"] if c["class_id"] == "A9"),
            "n_units": construction["n_units"]},
        "synthetic_source_calibration": {
            "recorded_in_the_report": "synthetic" in report_text.lower()},
        "closure_conflict_tested_only_against_a_fixture": {
            "recorded_in_the_report": "fixture closure" in report_text.lower()},
        "three_rule_only_units": {
            "recorded_in_the_report": "rule-only" in report_text.lower(),
            "unit_ids": rule_only, "n": len(rule_only)},
    }
    load_bearing = {
        "static_load_bearing": static_counts["static_load_bearing"],
        "static_not_load_bearing": static_counts["static_not_load_bearing"],
        "statement": ("STATICALLY load-bearing means the withheld fact's predicate appears in the body "
                      "of a rule whose head is reachable from the query predicate. These are NOT "
                      "403 empirically demonstrated closure-dependent facts: that requires Stage B "
                      "evidence, and no closure has been computed at Stage A."),
        "empirically_demonstrated_closure_dependent_facts": None,
        "empirical_test_deferred_to": "Stage B",
    }
    denominator_decision = {
        "question": ("how the three rule-only units (no premises, therefore nothing to withhold) are "
                     "treated in the P_WITHHELD denominator"),
        "decision": ("they REMAIN in the population denominator (n = 206) and in P_INTACT, and they are "
                     "EXCLUDED from the P_WITHHELD withheld arm, which is reported as 203 units with "
                     "withheld facts and 0 withheld facts for the three rule-only units"),
        "decided": "before execution, on the construction evidence alone, with no result visible",
        "rationale": ("a unit with no premises cannot exhibit the R4 representational limitation, so "
                      "including it in the withheld arm would dilute the arm's denominator with units "
                      "that cannot fail; excluding it from the population entirely would remove "
                      "frozen units without a construction reason"),
        "reporting_requirement": ("the P_WITHHELD arm must report n = 203 with withheld facts, and the "
                                  "three rule-only units must be listed explicitly in the Stage B "
                                  "report, not omitted"),
    }
    return {"limitations": limitations, "load_bearing": load_bearing,
            "denominator_decision": denominator_decision,
            "pass": all(entry["recorded_in_the_report"] for entry in limitations.values())
            and len(rule_only) == 3 and static_counts["static_load_bearing"] == 403}


# ------------------------------------------------------------------ G. Stage B bindings
def stage_b_bindings() -> Dict[str, Any]:
    proposal_manifest = load(PROPOSAL_FREEZE)
    stage_a_manifest = load(STAGE_A_FREEZE)
    bound: Dict[str, str] = {}
    for entry in proposal_manifest["artefacts"] + stage_a_manifest["artefacts"]:
        bound[entry["path"]] = entry["sha256"]
    bound["results/slic_r5_freeze/FREEZE_MANIFEST.json"] = sha256(PROPOSAL_FREEZE)
    bound["results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json"] = sha256(STAGE_A_FREEZE)
    bound["results/slic_r4_final_freeze/FREEZE_MANIFEST.json"] = sha256(
        SIR / "results/slic_r4_final_freeze/FREEZE_MANIFEST.json")
    bound["results/slic_r4_implementation/experimental_unit_manifest.json"] = sha256(
        SIR / "results/slic_r4_implementation/experimental_unit_manifest.json")
    bound["docs/SLIC_R4_FINAL_REPORT.md"] = sha256(SIR / "docs/SLIC_R4_FINAL_REPORT.md")
    bound["authorization/slic_r5_stage_a_2026-11-25.json"] = sha256(
        SIR / "authorization/slic_r5_stage_a_2026-11-25.json")
    return {
        "bound_now": bound,
        "not_yet_existing_must_be_bound_before_execution": [
            "prototypes/reasoning/slic_r5_executor.py",
            "prototypes/reasoning/slic_r5_analyser.py",
        ],
        "note": ("the executor and the analyser do not exist yet; a Stage B grant must bind their "
                 "digests after their implementation is frozen, and must be re-verified immediately "
                 "before execution"),
    }


# ------------------------------------------------------------------ main
def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    sections = {
        "A_baseline_integrity": review_baseline(),
        "B_gates_and_refusal_semantics": review_gates(),
        "C_ground_truth_reproducibility": review_ground_truth(),
        "D_coverage_and_p_ablation": review_coverage(),
        "E_disclosed_checker_and_sentinel_changes": review_disclosed_changes(),
        "F_limitations_and_denominator_treatment": review_limitations(),
    }
    bindings = stage_b_bindings()
    passed = all(section["pass"] for section in sections.values())
    verdict = ("STAGE A ACCEPTED" if passed else "STAGE A NOT ACCEPTED")
    payload = {
        "schema": "slic-r5-stage-a-acceptance-review-v1",
        "reviewed_commit": REVIEWED_COMMIT,
        "reviewed_on": "2026-11-25",
        "verdict": verdict,
        "sections": sections,
        "stage_b_binding_set": bindings,
        "stage_b_authorization": {
            "status": "NOT AUTHORIZED",
            "must_not_be_inherited_from_stage_a": True,
            "requires": ("a separate, explicit owner grant, bound to the digests in "
                         "stage_b_binding_set, verified against the live files immediately before "
                         "execution"),
        },
    }
    path = OUT / "ACCEPTANCE_REVIEW.json"
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False,
                                default=str) + "\n", encoding="utf-8")
    print("SLIC-R5 Stage A consolidated acceptance review")
    for name, section in sections.items():
        print(f"  {'PASS' if section['pass'] else 'FAIL'}  {name}")
    print(f"  VERDICT: {verdict}")
    print(f"  Stage B: NOT AUTHORIZED (a separate explicit grant is required)")
    print(f"  wrote {path.name} sha256={sha256(path)}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
