"""Build the SLIC-R5 Stage A artefacts.

    python scripts/slic_r5_build_stage_a.py

Stage A implementation and construction ONLY. This script:

  - materializes fact-level data for the 206 frozen units;
  - selects the withheld facts by the frozen rule and classifies them statically;
  - constructs the candidate pool (T1, A1-A13) with construction records;
  - establishes independently verifiable admission ground truth;
  - exercises the four gates against the CONSTRUCTED VALIDATION FIXTURES ONLY;
  - runs the P_ABLATION isolation and gate-removal tests;
  - writes the validation ledger and the Stage A reports.

It does NOT run admission over the 206-unit experimental population, and it does
NOT read a label. The experimental candidates are constructed and their ground
truth established; the mechanism is not applied to them. That is Stage B work.
"""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402
import slic_r5_admission as A  # noqa: E402
import slic_r5_construction as C  # noqa: E402
import slic_r5_ground_truth as G  # noqa: E402
import slic_r5_validation_population as V  # noqa: E402

OUT = SIR / "results/slic_r5_stage_a"
R4_MANIFEST = C.R4_MANIFEST
STAGE_MODULES = ["prototypes/reasoning/slic_r5_admission.py",
                 "prototypes/reasoning/slic_r5_construction.py",
                 "prototypes/reasoning/slic_r5_ground_truth.py",
                 "prototypes/reasoning/slic_r5_validation_population.py",
                 "scripts/slic_r5_build_stage_a.py"]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path: Path, payload: Mapping[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False,
                               default=str) + "\n", encoding="utf-8")
    return sha256(path)


# ------------------------------------------------------------------ static safety scan
def scan_for_forbidden_paths() -> Dict[str, Any]:
    """Static check that no Stage A module can reach inference, a label, or a
    production mutation path."""
    forbidden_imports = ("src.m1.coordinator", "src.m1.slic.integration", "src.m1.environment")
    forbidden_calls = ("reason_logical", "promote", "verify_certificate", "promotion_path")
    label_words = ("answer_key", "gold_label", "gold_answer", "answer_labels", "labels_read")
    findings: List[str] = []
    for rel in STAGE_MODULES:
        source = (SIR / rel).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(alias.name.startswith(prefix) for prefix in forbidden_imports):
                        findings.append(f"{rel}: imports {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(module.startswith(prefix) for prefix in forbidden_imports):
                    findings.append(f"{rel}: imports from {module}")
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "attr", "") or getattr(node.func, "id", "")
                if name in forbidden_calls:
                    findings.append(f"{rel}: calls {name}")
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in label_words:
                        findings.append(f"{rel}: assigns label variable {target.id}")
    return {"modules_scanned": STAGE_MODULES, "findings": findings,
            "no_inference_pathway": not findings, "no_label_pathway": not findings}


# ------------------------------------------------------------------ validation battery
def run_validation_battery() -> Dict[str, Any]:
    fixtures = V.build_fixtures()
    contexts, sources = V.build_registries(fixtures)
    target = fixtures["target"]
    ledger = A.AdmissionLedger()
    evaluations: List[Dict[str, Any]] = []
    sibling_target = fixtures["sibling_target"]
    for candidate in fixtures["fixtures"]:
        candidate_target = (sibling_target if candidate.get("target_context_id") ==
                            sibling_target["context_id"] else target)
        evaluation = A.evaluate_candidate(candidate, candidate_target, contexts, sources,
                                          verified_closure=candidate_target.get("verified_closure"))
        ledger.append(evaluation, candidate, target)
        evaluations.append(evaluation)

    # three-way ground-truth agreement: construction record vs proposal plan vs mechanism
    ground_checks = []
    mismatches = []
    for candidate, evaluation in zip(fixtures["fixtures"], evaluations):
        check = G.verify_candidate(candidate)
        mechanism_decision = evaluation["decision"]
        mechanism_gate = evaluation["failed_gates"][0] if evaluation["failed_gates"] else None
        check["mechanism_decision"] = mechanism_decision
        check["mechanism_refusing_gate"] = mechanism_gate
        # the mechanism's primary gate may differ from the plan's gate under test when a
        # candidate legitimately fails more than one gate; the DECISION must agree.
        check["decision_agrees"] = mechanism_decision == check["expected_decision"]
        check["gate_is_the_planned_one"] = mechanism_gate == check["expected_refusing_gate"]
        check["agrees"] = check["agree"] and check["decision_agrees"]
        if not check["agrees"]:
            mismatches.append(check)
        ground_checks.append(check)

    # ---- P_ABLATION isolation: exactly one gate fails in each ablation fixture
    by_id = {evaluation["candidate_id"]: evaluation for evaluation in evaluations}
    isolation = []
    isolation_failures = []
    for entry in fixtures["ablation_fixtures"]:
        evaluation = by_id.get(entry["candidate_id"])
        failed = list(evaluation["failed_gates"]) if evaluation else []
        isolated = len(failed) == 1 and failed[0] == entry["gate"]
        isolation.append({"gate": entry["gate"], "candidate_id": entry["candidate_id"],
                          "failed_gates": failed, "isolated": isolated, "note": entry["note"]})
        if not isolated:
            isolation_failures.append(entry["candidate_id"])

    # ---- ablation: disabling each gate must change the outcome of ITS fixtures
    ablation = []
    redundancy = []
    for gate in P.GATE_ORDER:
        changed = []
        unchanged = []
        for entry in fixtures["ablation_fixtures"]:
            candidate = next(c for c in fixtures["fixtures"]
                             if c["candidate_id"] == entry["candidate_id"])
            candidate_target = (sibling_target if candidate.get("target_context_id") ==
                                sibling_target["context_id"] else target)
            evaluation = A.evaluate_candidate(candidate, candidate_target, contexts, sources,
                                              verified_closure=candidate_target.get("verified_closure"),
                                              disabled_gates=(gate,))
            if evaluation["decision"] != by_id[entry["candidate_id"]]["decision"]:
                changed.append(entry["candidate_id"])
            else:
                unchanged.append(entry["candidate_id"])
        ablation.append({"disabled_gate": gate, "changed_fixtures": changed,
                         "unchanged_fixtures": unchanged,
                         "gate_does_work": bool(changed)})
        if not changed:
            redundancy.append(gate)

    # ---- negative literals receive the same four-gate treatment
    negative_checks = []
    for candidate in fixtures["fixtures"]:
        if not A.literal_is_negative(candidate["content"]):
            continue
        evaluation = by_id[candidate["candidate_id"]]
        negative_checks.append({"candidate_id": candidate["candidate_id"],
                                "class_id": candidate["class_id"],
                                "gates_evaluated": sorted(evaluation["gate_verdicts"].keys()),
                                "decision": evaluation["decision"],
                                "refusal": evaluation["primary_refusal"]})

    return {
        "fixtures": fixtures,
        "evaluations": evaluations,
        "ledger": ledger,
        "ground_checks": ground_checks,
        "mismatches": mismatches,
        "isolation": isolation,
        "isolation_failures": isolation_failures,
        "ablation": ablation,
        "redundancy": redundancy,
        "negative_checks": negative_checks,
    }


# ------------------------------------------------------------------ experimental construction
def build_experimental_construction() -> Dict[str, Any]:
    manifest = json.loads(R4_MANIFEST.read_text(encoding="utf-8"))
    units = manifest["units"]
    parsed_units: Dict[str, Any] = {}
    for unit in units:
        parsed_units[unit["id"]] = C.parse_unit(unit)

    unit_ids = [unit["id"] for unit in units]
    foreign_for: Dict[str, str] = {}
    for index, unit in enumerate(units):
        foreign_for[unit["id"]] = unit_ids[(index + 1) % len(unit_ids)]

    contexts, alignments = C.build_contexts(units)
    sources = C.build_sources()

    records: List[Dict[str, Any]] = []
    all_candidates: List[Dict[str, Any]] = []
    not_constructible: List[Dict[str, Any]] = []
    load_bearing_counts = {"static_load_bearing": 0, "static_not_load_bearing": 0}
    withheld_total = 0

    for unit in units:
        uid = unit["id"]
        parsed = parsed_units[uid]
        primary = C.select_withholding(uid, parsed["facts"], C.PRIMARY_SEED)
        sibling = C.select_withholding(uid, parsed["facts"], C.SIBLING_SEED)
        facts_by_digest = {C.fact_digest(f): f for f in parsed["facts"]}
        static_flags = {fd: C.static_load_bearing(parsed, facts_by_digest[fd])
                        for fd in primary if fd in facts_by_digest}
        load_bearing_counts["static_load_bearing"] += sum(1 for v in static_flags.values() if v)
        load_bearing_counts["static_not_load_bearing"] += sum(1 for v in static_flags.values() if not v)
        withheld_total += len(primary)

        foreign_id = foreign_for[uid]
        foreign_unit = next(u for u in units if u["id"] == foreign_id)
        foreign_parsed = parsed_units[foreign_id]
        foreign_fact = foreign_parsed["facts"][0] if foreign_parsed["facts"] else None

        candidates, missing = C.construct_candidates(unit, parsed, primary, sibling,
                                                     foreign_unit, foreign_parsed, foreign_fact)
        for candidate in candidates:
            candidate["withholding_variant"] = "primary"
            # the corrected label: derived from the FROZEN CRITERIA, with the previous
            # class-based label and the reason for every changed decision retained
            facts_by_digest = {C.fact_digest(f): f for f in parsed["facts"]}
            remaining = [f for f in parsed["facts"]
                         if C.fact_digest(f) not in set(primary)]
            vocabulary = C.predicate_vocabulary(parsed, remaining)
            derived = C.criteria_derived_expectation(candidate, facts_by_digest, remaining, vocabulary)
            previous = "ADMIT" if candidate["class_id"] == "T1" else "REFUSE"
            candidate["previous_class_based_label"] = previous
            candidate["expected_decision"] = derived["expected_decision"]
            candidate["expected_refusing_gate"] = derived["expected_refusing_gate"]
            candidate["expected_decision_reason"] = derived["reason"]
            candidate["label_changed"] = previous != derived["expected_decision"]
        for entry in missing:
            entry["unit_id"] = uid
        not_constructible.extend(missing)
        all_candidates.extend(candidates)

        remaining = [f for f in parsed["facts"] if C.fact_digest(f) not in set(primary)]
        records.append({
            "unit_id": uid, "group": unit["group"], "family": unit.get("family"),
            "depth": unit.get("depth"), "stratum": unit.get("stratum"),
            "problem_sha256": unit.get("problem_sha256"),
            "n_facts": len(parsed["facts"]), "n_rules": len(parsed["rules"]),
            "n_domain": len(parsed["domain"]),
            "primary_withheld_digests": primary,
            "sibling_withheld_digests": sibling,
            "static_load_bearing": static_flags,
            "target_predicate_vocabulary": C.predicate_vocabulary(parsed, remaining),
            "n_candidates": len(candidates),
            "candidate_classes": sorted({c["class_id"] for c in candidates}),
        })

    return {"records": records, "candidates": all_candidates,
            "not_constructible": not_constructible, "contexts": contexts,
            "alignments": alignments, "sources": sources,
            "load_bearing_counts": load_bearing_counts,
            "withheld_total": withheld_total,
            "parsed_units": parsed_units}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    print("SLIC-R5 Stage A build (implementation and construction only)")

    scan = scan_for_forbidden_paths()
    print(f"  static safety scan: findings={len(scan['findings'])}")

    experimental = build_experimental_construction()
    print(f"  experimental construction: {len(experimental['records'])} units, "
          f"{len(experimental['candidates'])} candidates, "
          f"{len(experimental['not_constructible'])} NOT_CONSTRUCTIBLE entries")

    ground = G.verify_all(experimental["candidates"])
    # the corrected labels, independently re-derived and compared
    facts_by_unit = {}
    remaining_by_unit = {}
    vocabulary_by_unit = {}
    r4_manifest = json.loads((SIR / "results/slic_r4_implementation/experimental_unit_manifest.json")
                             .read_text(encoding="utf-8"))
    for unit in experimental["records"]:
        uid = unit["unit_id"]
        parsed = C.parse_unit(next(u for u in r4_manifest["units"] if u["id"] == uid))
        primary = set(unit["primary_withheld_digests"])
        facts_by_unit[uid] = {C.fact_digest(f): f for f in parsed["facts"]}
        remaining_by_unit[uid] = [f for f in parsed["facts"] if C.fact_digest(f) not in primary]
        vocabulary_by_unit[uid] = C.predicate_vocabulary(parsed, remaining_by_unit[uid])
    corrected = G.verify_corrected_labels(experimental["candidates"], facts_by_unit,
                                           remaining_by_unit, vocabulary_by_unit)
    corrected_labels = {check["candidate_id"]: check["independent"]["expected_decision"]
                        for check in corrected["checks"]}
    # a CONSTRUCTION DIAGNOSIS against the frozen B2 evidence, read-only
    frozen_arms = []
    for run_dir in ["results/slic_r5_run_experimental_1", "results/slic_r5_run_experimental_2",
                    "results/slic_r5_run_experimental_3"]:
        path = SIR / run_dir / "admission_arm.json"
        if path.exists():
            frozen_arms.append(json.loads(path.read_text(encoding="utf-8"))["answers"])
    diagnosis = G.diagnose_agreement_with_frozen_runs(corrected_labels, frozen_arms)
    print(f"  ground truth: {ground['n_candidates']} candidates, "
          f"{ground['n_disagreements']} record/plan disagreements")

    validation = run_validation_battery()
    print(f"  validation fixtures: {len(validation['evaluations'])} evaluated, "
          f"{len(validation['mismatches'])} decision mismatches, "
          f"{len(validation['isolation_failures'])} isolation failures, "
          f"{len(validation['redundancy'])} redundant gates")

    # ---- artefacts
    exp_path = OUT / "EXPERIMENTAL_CONSTRUCTION.json"
    write_json(exp_path, {
        "schema": "slic-r5-experimental-construction-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "status": "STAGE A CONSTRUCTION - NOT EXECUTED; no admission decision has been made "
                  "on this population and no candidate has been admitted",
        "source_manifest_sha256": sha256(R4_MANIFEST),
        "n_units": len(experimental["records"]),
        "n_candidates": len(experimental["candidates"]),
        "withheld_total": experimental["withheld_total"],
        "load_bearing_counts": experimental["load_bearing_counts"],
        "load_bearing_measure": (
            "STATIC predicate-level analysis of the rule schemas: a withheld fact is statically "
            "load-bearing if its predicate appears in the body of a rule whose head is reachable "
            "from the query predicate. The EMPIRICAL test (does the verified closure actually "
            "shrink?) is Stage B work and is NOT performed here"),
        "not_constructible": experimental["not_constructible"],
        "label_correction": {
            "status": ("the expected decisions are derived from the FROZEN CRITERIA, not from class "
                       "membership; the previous class-based label and the reason for every changed "
                       "decision are retained on each candidate"),
            "n_candidates": len(experimental["candidates"]),
            "n_labels_changed": sum(1 for c in experimental["candidates"] if c.get("label_changed")),
            "n_labels_changed_by_class": dict(Counter(
                c["class_id"] for c in experimental["candidates"] if c.get("label_changed"))),
            "note": ("the corrected labels are a CONSTRUCTION DIAGNOSIS and are not a replacement "
                     "experimental result: the original B2 verdict and its frozen evidence are not "
                     "rewritten")},
        "units": experimental["records"],
        "candidates": experimental["candidates"],
    })
    write_json(OUT / "GROUND_TRUTH_VERIFICATION.json", {
        "schema": "slic-r5-ground-truth-verification-v2",
        "corrected_labels": {
            "status": ("the expected decisions are derived from the frozen criteria rather than from "
                       "class membership; the previous class-based label and the reason for every "
                       "changed decision are retained on each candidate"),
            "n_candidates": corrected["n_candidates"],
            "n_disagreements": corrected["n_disagreements"],
            "n_labels_changed": corrected["n_labels_changed"],
            "labels_changed_by_class": corrected["labels_changed_by_class"],
            "corrected_labels_independently_verified":
                corrected["corrected_labels_independently_verified"],
            "disagreements": corrected["disagreements"],
            "checks": corrected["checks"]},
        "construction_diagnosis_against_the_frozen_runs": diagnosis,
        "n_candidates": ground["n_candidates"],
        "n_disagreements": ground["n_disagreements"],
        "ground_truth_independently_reproducible": ground["ground_truth_independently_reproducible"],
        "disagreements": ground["disagreements"],
        "checks": ground["checks"],
    })
    write_json(OUT / "VALIDATION_RESULTS.json", {
        "schema": "slic-r5-validation-results-v1",
        "population": "constructed validation fixtures ONLY (the 206-unit population was not executed)",
        "n_fixtures": len(validation["evaluations"]),
        "evaluations": validation["evaluations"],
        "ground_truth_checks": validation["ground_checks"],
        "mismatches": validation["mismatches"],
        "ablation_isolation": validation["isolation"],
        "ablation_gate_removal": validation["ablation"],
        "gates_reporting_no_work": validation["redundancy"],
        "negative_literal_treatment": validation["negative_checks"],
    })
    write_json(OUT / "VALIDATION_LEDGER.json", {
        "schema": "slic-r5-validation-ledger-v1",
        "append_only": True, "digest_chained": True,
        "chain_valid": validation["ledger"].verify(),
        "records": validation["ledger"].records,
    })
    write_json(OUT / "STAGE_A_REPORT.json", {
        "schema": "slic-r5-stage-a-report-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "stage": "STAGE_A_IMPLEMENTATION",
        "status": "IMPLEMENTATION AND CONSTRUCTION COMPLETE; Stage B execution remains UNAUTHORIZED",
        "static_safety_scan": scan,
        "experimental_construction": {
            "n_units": len(experimental["records"]),
            "n_candidates": len(experimental["candidates"]),
            "withheld_total": experimental["withheld_total"],
            "load_bearing_counts": experimental["load_bearing_counts"],
            "not_constructible": len(experimental["not_constructible"]),
        },
        "ground_truth": {"n_candidates": ground["n_candidates"],
                         "n_disagreements": ground["n_disagreements"]},
        "validation": {
            "n_fixtures": len(validation["evaluations"]),
            "decision_mismatches": len(validation["mismatches"]),
            "isolation_failures": validation["isolation_failures"],
            "gates_reporting_no_work": validation["redundancy"],
            "ledger_chain_valid": validation["ledger"].verify(),
        },
        "authorization": {"implementation_authorized": True,
                          "execution_authorized": False,
                          "experiment_execution_authorized": False,
                          "experimental_execution_authorized": False,
                          "label_access_authorized": False,
                          "production_change_authorized": False,
                          "inference_semantics_change_authorized": False},
    })
    for path in sorted(OUT.glob("*.json")):
        print(f"  wrote {path.name:38s} sha256={sha256(path)[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
