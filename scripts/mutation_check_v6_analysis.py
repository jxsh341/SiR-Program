"""MUTATION CHECK for V6's analysis.

Each rule of the analysis is reverted, one at a time, in a SCRATCH COPY of
the module, and the corresponding test is run against the mutant through
the PRODUCTION import path. A rule whose mutant SURVIVES is a finding
about the test suite: the suite does not yet pin that rule.

Every mutant is run against a CONTROL first: the same test, with NO
mutation, on the unmodified module. The control must pass. A mutant is
only reported as KILLED when the control passed and the mutant failed -- so
a failure caused by the SCRATCH ENVIRONMENT can never be mistaken for a
catch.

THE REPORT. The check writes a machine-generated report to
`results/m1_stage3_v6/mutation_v6_analysis.json`, carrying the number of
mutants, the number killed, and the hash of THIS script. The freeze reads
that report instead of a hand-typed count, so the count cannot go stale
the way F-A's did: if the script changes without the check being re-run,
the hash no longer matches and the freeze refuses.

NO EXPERIMENTAL SEED IS CONSUMED AND NO EXPERIMENT IS RUN HERE. The tests
use synthetic fixtures and the frozen protocol's structure only.

Exit code 0 means every mutant was killed and every control passed.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "src" / "m1" / "v6_analysis.py"
TESTS = ROOT / "tests" / "test_m1_v6_analysis.py"
RUNNER = ROOT / "scripts" / "_mutant_runner.py"
MODULE_NAME = "src.m1.v6_analysis"
REPORT = ROOT / "results" / "m1_stage3_v6" / "mutation_v6_analysis.json"

MUTANTS: List[Tuple[str, str, str, str]] = [
    (
        "a_unit_without_the_canonical_field_is_accepted",
        '    if CANONICAL_EXPECTED_CLASS_FIELD not in unit:',
        '    if False:',
        "test_a_unit_without_the_canonical_field_is_refused",
    ),
    (
        "an_empty_expected_class_is_accepted",
        '    if expected is None or (isinstance(expected, (list, tuple)) and not expected) \\',
        '    if False:',
        "test_a_unit_with_an_empty_expected_class_is_refused",
    ),
    (
        "a_verdict_without_a_derivation_is_accepted",
        '    if not _has_derivation(unit, PRIMARY_ENDPOINT_VERDICT):',
        '    if False:',
        "test_a_verdict_without_a_derivation_is_refused",
    ),
    (
        "a_hardcoded_chance_rate_is_accepted",
        '        chance_rate = float(primary["chance_rate"])',
        '        chance_rate = 1.0 / 14.0',
        "test_the_analysis_refuses_without_a_frozen_chance_rate",
    ),
    (
        "a_hardcoded_primary_arm_is_accepted",
        '    primary_arm = rule.get("primary_arm")',
        '    primary_arm = "shuffled"',
        "test_the_analysis_refuses_without_a_frozen_primary_arm",
    ),
    (
        "a_hardcoded_branch_mapping_is_accepted",
        '    conclusion_key = branches.get(branch)',
        '    conclusion_key = {"demonstrated": "positive", '
        '"not_demonstrated": "negative", "inconclusive": "inconclusive"}'
        '[branch]',
        "test_the_analysis_refuses_without_a_frozen_branch_mapping",
    ),
    (
        "a_hardcoded_decision_threshold_is_accepted",
        '        at_least = int(dem["count_at_least"])',
        '        at_least = 6',
        "test_the_frozen_thresholds_decide_the_branch",
    ),
    (
        "the_record_count_used_as_the_denominator_is_accepted",
        '        population = n_per_arm',
        '        population = len(arm_rows)',
        "test_the_end_to_end_view_keeps_the_population_denominator",
    ),
    (
        "a_pending_check_is_counted_as_a_failure_is_accepted",
        '        if c.get("status") == "FAIL":',
        '        if c.get("status") == "FAIL" or c.get("passed") is False:',
        "test_a_pending_check_is_not_a_failure",
    ),
    (
        "an_invalidated_unit_is_not_a_failure_is_accepted",
        '        if r["invalid"]:',
        '        if False:',
        "test_an_invalidated_unit_counts_as_a_failure_and_is_listed",
    ),
    (
        "an_invalidated_unit_stays_in_the_capability_denominator_is_accepted",
        '    eligible = [r for r in rows\n                if r["exercised"] and not r["invalid"]]',
        '    eligible = [r for r in rows if r["exercised"]]',
        "test_an_invalidated_unit_leaves_the_capability_level_denominator",
    ),
    (
        "an_unexercised_criterion_is_counted_is_accepted",
        '    exercised = bool(trace)',
        '    exercised = status is not None',
        "test_a_verdict_without_a_readback_leaves_the_capability_denominator",
    ),
    (
        "only_one_view_is_reported_is_accepted",
        '        "decision_view_capability_level": cap_verdict,',
        '        "decision_view_capability_level": e2e_verdict,',
        "test_both_views_are_reported_with_distinct_denominators",
    ),
    (
        "a_count_outside_every_branch_is_accepted_is_accepted",
        '        raise AnalysisError(\n            f"the count {successes}/{n} falls outside EVERY branch of the "',
        '        branch = "inconclusive"\n        if False:\n            raise AnalysisError(\n            f"the count {successes}/{n} falls outside EVERY branch of the "',
        "test_the_analysis_refuses_a_rule_that_leaves_a_gap",
    ),
    (
        "a_paraphrased_conclusion_is_accepted",
        '    may_say = text.get("may_say") or ""',
        '    may_say = "The read-back tracked the installed content."',
        "test_the_conclusion_is_the_preregistrations_own_wording",
    ),
    (
        "the_power_limit_is_dropped_is_accepted",
        '        "must_say_with_it": text.get("must_say_with_it"),',
        '        "must_say_with_it": None,',
        "test_the_negative_branch_carries_the_power_limit",
    ),
    (
        "a_mismatched_arm_family_is_accepted",
        '    if recorded_arms != declared_arms:',
        '    if False:',
        "test_the_analysis_refuses_a_mismatched_arm_family",
    ),
    (
        "units_from_different_plans_are_pooled_is_accepted",
        '    if len(plan_hashes) > 1:',
        '    if False:',
        "test_the_analysis_refuses_to_pool_units_from_different_plans",
    ),
    (
        "an_empty_allocation_is_accepted",
        '        if planned == 0:',
        '        if False:',
        "test_the_analysis_refuses_a_seed_manifest_that_disagrees",
    ),
    (
        "a_seed_manifest_disagreement_is_accepted",
        '        if planned == 0:',
        '        if False:',
        "test_the_analysis_refuses_a_seed_manifest_that_disagrees",
    ),
    (
        "the_confusion_matrix_is_scored_over_the_population_is_accepted",
        '              "executed_denominator": len(executed),',
        '              "executed_denominator": n_per_arm,',
        "test_the_confusion_matrix_separates_the_executed_set_from_the_population",
    ),
    (
        "the_secondary_endpoints_are_claimed_is_accepted",
        '                  "treatment": "descriptive only; not the claim and not "\n                               "corrected for multiplicity"}',
        '                  "treatment": "primary"}',
        "test_the_secondary_endpoints_are_descriptive_only",
    ),
    (
        "the_limitations_are_dropped_is_accepted",
        '        "limitations": list(prereg.get("known_limitations") or []),',
        '        "limitations": [],',
        "test_the_limitations_and_constraints_travel_with_the_result",
    ),
    (
        "an_impossible_count_is_accepted",
        '    if n < 0 or successes < 0 or successes > n:',
        '    if False:',
        "test_an_impossible_count_is_refused",
    ),
    (
        "an_unresolved_p_value_placeholder_is_accepted",
        '    may_say = may_say.replace("(k/8, Wilson [lo, hi], exact one-sided p)",',
        '    may_say = may_say.replace("(k/8, Wilson [lo, hi], exact one-sided p-value)",',
        "test_the_inconclusive_branch_resolves_the_p_value",
    ),
    (
        "an_unresolved_placeholder_reaches_a_conclusion",
        '    if leftovers:',
        '    if False:',
        "test_no_unresolved_placeholder_reaches_a_conclusion",
    ),
    (
        "a_missing_decision_view_is_defaulted",
        '    decision_view = rule.get("decision_view")',
        '    decision_view = rule.get("decision_view") or "end_to_end"',
        "test_the_analysis_refuses_a_missing_decision_view",
    ),
    (
        "a_missing_control_arm_is_accepted",
        '    if not control_arm:\n'
        '        raise AnalysisError(',
        '    if False:\n'
        '        raise AnalysisError(',
        "test_the_analysis_refuses_a_missing_or_unrecorded_control_arm",
    ),
    (
        "a_duplicate_replicate_is_accepted",
        '        if duplicates:',
        '        if False:',
        "test_a_duplicate_replicate_is_refused",
    ),
    (
        "an_unverified_unit_is_accepted",
        '    if not integrity:\n'
        '        return ["the unit carries no check outcomes at all"]',
        '    if not integrity:\n'
        '        return []',
        "test_a_unit_with_no_check_outcomes_is_not_verified",
    ),
    (
        "a_check_that_did_not_run_is_accepted",
        '        if passed is False:',
        '        if False:',
        "test_a_check_that_did_not_run_leaves_the_unit_unverified",
    ),
    (
        "a_contradicting_derivation_is_accepted",
        '    conflict = _derivation_conflicts(unit, protocol_arms)',
        '    conflict = None',
        "test_a_derivation_that_contradicts_its_verdict_leaves_the_unit_unverified",
    ),
    (
        "a_disagreeing_chance_rate_is_accepted",
        '    if rule_chance is not None and abs(float(rule_chance) - chance_rate) > 1e-12:',
        '    if False:',
        "test_the_analysis_refuses_a_disagreeing_chance_rate",
    ),
    (
        "an_empty_denominator_is_a_verdict",
        '    if n <= 0:',
        '    if False:',
        "test_an_empty_denominator_is_not_evaluable_not_a_verdict",
    ),
    (
        "a_record_set_that_is_not_the_allocation_is_accepted",
        '            if planned_unit is None:',
        '            if False:',
        "test_a_record_set_that_is_not_the_allocation_is_refused",
    ),
    (
        "a_tampered_seed_base_is_accepted",
        '                if recorded_seed != allocated_seed:',
        '                if False:',
        "test_a_tampered_seed_base_is_refused",
    ),
    (
        "a_tampered_expected_class_is_accepted",
        '                if recorded_class is not None and \\\n                        recorded_class != canonical:',
        '                if False:',
        "test_a_tampered_expected_class_is_refused",
    ),
    (
        "a_check_entry_with_no_outcome_is_accepted",
        '        if status is None and passed is None:',
        '        if False:',
        "test_a_check_entry_with_no_outcome_is_unverified",
    ),
    (
        "a_check_whose_status_contradicts_its_flag_is_accepted",
        '        if status == "PASS" and passed is not True:',
        '        if status == "PASS" and False:',
        "test_a_check_whose_status_contradicts_its_flag_is_unverified",
    ),
    (
        "a_criterion_recorded_twice_is_accepted",
        '    if duplicates:\n'
        '        raise AnalysisError(',
        '    if False:\n'
        '        raise AnalysisError(',
        "test_a_criterion_recorded_twice_is_refused",
    ),
    (
        "a_duplicated_criterion_in_the_new_guard_is_accepted",
        '    duplicates = sorted(n for n, c in seen.items() if c > 1)',
        '    duplicates = []',
        "test_a_duplicated_non_primary_criterion_is_refused",
    ),
    (
        "units_without_a_plan_hash_are_accepted",
        '        if missing:\n'
        '            raise AnalysisError(',
        '        if False:\n'
        '            raise AnalysisError(',
        "test_units_without_a_plan_hash_are_refused",
    ),
    (
        "units_run_under_another_plan_are_accepted_in_the_pooling_check",
        '    if len(plan_hashes) > 1:\n'
        '        raise AnalysisError(',
        '    if False:\n'
        '        raise AnalysisError(',
        "test_units_run_under_more_than_one_plan_are_refused",
    ),
    (
        "an_unchecked_derivation_rule_is_accepted",
        '        if rule not in IMPLEMENTED_RULES:',
        '        if False:',
        "test_an_unchecked_derivation_rule_is_unverified",
    ),
    (
        "a_derivation_that_reports_another_observation_is_accepted",
        '        if is_primary and observed != recorded_observation:',
        '        if False:',
        "test_a_derivation_that_reports_another_observation_leaves_the_unit_unverified",
    ),
    (
        "a_nameless_failing_check_is_accepted",
        '            failed.append(c.get("check") or "an unnamed failing check")',
        '            failed.append(c.get("check"))',
        "test_a_nameless_failing_check_still_invalidates_the_unit",
    ),
    (
        "a_duplicated_non_primary_criterion_is_accepted",
        '    duplicates = sorted(n for n, c in seen.items() if c > 1)',
        '    duplicates = []',
        "test_a_duplicated_non_primary_criterion_is_refused",
    ),
    (
        "the_analysis_runs_without_the_allocation",
        '    if seed_manifest is None:',
        '    if False:',
        "test_the_analysis_refuses_without_the_seed_manifest",
    ),
    (
        "units_run_under_another_plan_are_accepted",
        '    if plan_hashes != {expected_plan}:',
        '    if False:',
        "test_units_run_under_another_plan_are_refused",
    ),
    (
        "a_tampered_record_seed_base_is_accepted",
        '                    ("the record", unit.get("seed_base"))):',
        '                    ("the record", allocated_seed)):',
        "test_a_tampered_record_seed_base_is_refused",
    ),
    (
        "a_failed_set_level_distinctness_is_accepted",
        '        if status == "FAIL":\n'
        '            raise AnalysisError(\n'
        '                "the set-level integrity report records that the arms are "',
        '        if False:\n'
        '            raise AnalysisError(\n'
        '                "the set-level integrity report records that the arms are "',
        "test_a_failed_set_level_distinctness_refuses_the_analysis",
    ),
    (
        "a_placeholder_spelled_with_spaces_is_accepted",
        '        squeezed = _re2.sub(r"\\s+", "", value)',
        '        squeezed = value',
        "test_a_placeholder_spelled_with_spaces_is_refused",
    ),
    (
        "a_placeholder_in_may_not_say_is_accepted",
        '    for _index, _value in enumerate(out.get("may_not_say") or []):',
        '    for _index, _value in []:',
        "test_a_placeholder_in_may_not_say_is_refused",
    ),
    (
        "a_forged_readback_trace_exercises_a_no_als_unit",
        '    if protocol_has_no_readback and exercised:',
        '    if False:',
        "test_a_forged_readback_trace_cannot_exercise_a_no_als_unit",
    ),
    (
        "the_no_readback_arm_is_read_from_the_record_not_the_protocol",
        '        if "no read-back" in expected or "no readback" in expected:',
        '        if False:',
        "test_a_forged_readback_trace_cannot_exercise_a_no_als_unit",
    ),
    (
        "the_blanked_arm_is_treated_as_having_no_readback",
        '        if "no read-back" in expected or "no readback" in expected:',
        '        if "no " in expected:',
        "test_the_blanked_arm_still_exercises_its_readback",
    ),
    (
        "a_record_without_a_seed_base_is_accepted",
        '                if recorded_seed is None:',
        '                if False:',
        "test_a_record_without_a_seed_base_is_refused",
    ),
    (
        "an_unimplemented_rule_is_accepted",
        '        if rule not in IMPLEMENTED_RULES:',
        '        if False:',
        "test_an_unimplemented_rule_leaves_the_unit_unverified",
    ),
    (
        "a_self_consistent_derivation_contradicting_the_protocol_is_accepted",
        '            if protocol_expected is not None and observed != protocol_expected:',
        '            if False:',
        "test_a_self_consistent_derivation_that_contradicts_the_protocol_is_refused",
    ),
    (
        "a_criterion_contradicting_its_equals_derivation_is_accepted",
        '        elif rule == "equals":',
        '        elif False:',
        "test_a_non_primary_criterion_that_contradicts_its_verdict_is_unverified",
    ),
    (
        "a_non_primary_criterion_contradicting_its_verdict_is_accepted",
        '        if rule == "greater_than_zero":',
        '        if False:',
        "test_a_criterion_whose_greater_than_zero_derivation_is_false_is_unverified",
    ),
    (
        "an_empty_conclusion_is_accepted",
        '    if not may_say.strip():',
        '    if False:',
        "test_an_empty_conclusion_is_refused",
    ),
    (
        "a_record_set_with_no_set_level_report_is_accepted",
        '        if not isinstance(raw_set, Mapping) or not raw_set:',
        '        if False:',
        "test_a_record_set_with_no_set_level_report_is_refused",
    ),
    (
        "a_set_level_report_with_no_distinctness_verdict_is_accepted",
        '        if not isinstance(raw_distinct, Mapping) or not raw_distinct:',
        '        if False:',
        "test_a_set_level_report_that_names_no_distinctness_verdict_is_refused",
    ),
    (
        "a_failing_set_level_distinctness_is_accepted",
        '        if status == "FAIL":\n'
        '            raise AnalysisError(\n'
        '                "the set-level integrity report records that the arms are "',
        '        if False:\n'
        '            raise AnalysisError(\n'
        '                "the set-level integrity report records that the arms are "',
        "test_a_failing_set_level_distinctness_is_refused",
    ),
    (
        "an_undecided_set_level_distinctness_is_accepted",
        '        if status != "PASS":',
        '        if False:',
        "test_an_undecided_set_level_distinctness_is_refused",
    ),
    (
        "a_set_level_report_with_a_missing_or_null_status_is_accepted",
        '        if status != "PASS":',
        '        if status not in ("PASS", None):',
        "test_a_set_level_report_with_a_missing_or_null_status_is_refused",
    ),
    (
        "a_self_contradictory_set_level_report_is_accepted",
        '        if distinct.get("passed") is False:',
        '        if False:',
        "test_a_self_contradictory_set_level_report_is_refused",
    ),
    (
        "a_set_level_report_of_the_wrong_type_crashes_the_analysis",
        '        if not isinstance(raw_set, Mapping) or not raw_set:',
        '        if not raw_set:',
        "test_a_malformed_set_level_report_is_refused_rather_than_crashing",
    ),
    (
        "a_distinctness_verdict_of_the_wrong_type_crashes_the_analysis",
        '        if not isinstance(raw_distinct, Mapping) or not raw_distinct:',
        '        if not raw_distinct:',
        "test_a_malformed_set_level_report_is_refused_rather_than_crashing",
    ),    (
        "a_unit_without_a_readback_identity_is_accepted",
        '        if not measured:',
        '        if False:',
        "test_a_unit_that_names_no_readback_identity_is_refused",
    ),
    (
        "units_decoded_with_another_readback_are_accepted",
        '    if identities != {protocol_identity}:',
        '    if False:',
        "test_a_unit_decoded_with_another_readback_is_refused",
    ),
    (
        "a_readback_parameter_contradicting_the_preregistration_is_accepted",
        '                    identity.get(key) != declared:',
        '                    identity.get(key) != declared and False:',
        "test_a_readback_parameter_that_contradicts_the_preregistration_is_refused",
    ),
    (
        "a_no_readback_arm_with_an_identity_is_accepted",
        '            if measured:',
        '            if False:',
        "test_a_no_readback_arm_that_claims_an_identity_is_refused",
    ),

]


def run_test(source: str, name: str, old: str, new: str,
             test: str) -> Tuple[bool, str]:
    """Apply the mutation to a scratch copy and run the named test."""
    if source.count(old) != 1:
        return False, (f"the mutation site was found {source.count(old)} times "
                       "in the module -- the site must be unique")
    mutant = source.replace(old, new, 1)
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "v6_analysis_mutant.py"
        copy_path.write_text(mutant, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUNNER), str(copy_path), str(TESTS),
             "-k", test, "--module", MODULE_NAME],
            cwd=str(ROOT), capture_output=True, text=True,
        )
    out = (proc.stdout or "") + (proc.stderr or "")
    tail = out.strip().splitlines()[-3:] if out.strip() else []
    if proc.returncode == 5:
        # pytest's "NO TESTS COLLECTED" exit code is NOT a kill: a mutant
        # whose named test does not exist would be a VACUOUS kill, which
        # is exactly the defect class the M1 contract check was found to
        # have. Only a genuine test failure (rc 1) kills a mutant.
        return False, ("the named test collected NOTHING (pytest rc=5): "
                       "this is a vacuous kill, not a catch | "
                       + " | ".join(tail))
    return proc.returncode == 1, " | ".join(tail)


def run_control(test: str) -> Tuple[bool, str]:
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "v6_analysis_control.py"
        copy_path.write_text(MODULE.read_text(encoding="utf-8"), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUNNER), str(copy_path), str(TESTS),
             "-k", test, "--module", MODULE_NAME],
            cwd=str(ROOT), capture_output=True, text=True,
        )
    out = (proc.stdout or "") + (proc.stderr or "")
    tail = out.strip().splitlines()[-3:] if out.strip() else []
    return proc.returncode == 0, " | ".join(tail)


def main() -> int:
    if not MODULE.exists() or not TESTS.exists():
        print("FATAL: the module or the test file is missing")
        return 2
    source = MODULE.read_text(encoding="utf-8")
    results: List[Dict[str, object]] = []
    for name, old, new, test in MUTANTS:
        control_ok, control_detail = run_control(test)
        if not control_ok:
            print(f"   CONTROL FAILED  {name:<45} -> {test}")
            print(f"            {control_detail}")
            results.append({"mutant": name, "test": test, "killed": False,
                            "control_passed": False})
            continue
        killed, detail = run_test(source, name, old, new, test)
        results.append({"mutant": name, "test": test, "killed": killed,
                        "control_passed": True})
        print(f"   {'KILLED ' if killed else 'SURVIVED'}  {name:<45} "
              f"-> {test}")
        if not killed:
            print(f"            {detail}")

    survived = [r for r in results if not r["killed"]]
    print()
    print(f"{len(results) - len(survived)}/{len(results)} mutants killed "
          f"(each against a passing control)")
    # The machine-generated report: the freeze reads this instead of a
    # hand-typed count, so the count cannot go stale.
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "check": "scripts/mutation_check_v6_analysis.py",
        "script_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "module_sha256": hashlib.sha256(MODULE.read_bytes()).hexdigest(),
        "tests_sha256": hashlib.sha256(TESTS.read_bytes()).hexdigest(),
        "n_mutants": len(results),
        "n_killed": len(results) - len(survived),
        "n_controls_passed": sum(1 for r in results if r.get("control_passed")),
        "all_killed": not survived,
        "mutants": results,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"   wrote {REPORT.relative_to(ROOT)}")
    if survived:
        print("SURVIVORS (the suite does not pin these rules):")
        for r in survived:
            why = ("the CONTROL failed" if not r.get("control_passed")
                   else "the mutant survived")
            print(f"   - {r['mutant']} (test: {r['test']}) -- {why}")
        return 1
    print("RESULT: PASS -- every rule of the V6 analysis is pinned by a "
          "test that fails when the rule is reverted, and every mutant was "
          "run against a passing control.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
