"""MUTATION CHECK for the V6 execution contract.

A regression suite that cannot fail is worse than no suite. Each rule of
the contract is reverted, one at a time, in a SCRATCH COPY of the module,
and the corresponding test is run against the mutant through the PRODUCTION
import path. A rule whose mutant SURVIVES is a finding about the test
suite: the suite does not yet pin that rule.

THE METHOD, UPGRADED. Every mutant is run against a CONTROL first: the
same test, with NO mutation, on the unmodified module. The control must
pass. A mutant is only reported as KILLED when the control passed and the
mutant failed -- so a failure caused by the SCRATCH ENVIRONMENT (a missing
artefact, an unimportable module, a test that fails on its own) can never
be mistaken for a catch. That is the failure the G2/G3 ledger had: a test
that failed in every scratch copy, with or without a mutation, was
recorded as a catch.

Exit code 0 means every mutant was killed and the control passed. Exit
code 1 means at least one mutant survived, or the control failed.
"""

from __future__ import annotations

import hashlib
import json
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "src" / "m1" / "v6_contract.py"
TESTS = ROOT / "tests" / "test_m1_v6_contract.py"
RUNNER = ROOT / "scripts" / "_mutant_runner.py"
REPORT = ROOT / "results" / "m1_stage3_v6" / "mutation_v6_contract.json"
MODULE_NAME = "src.m1.v6_contract"

#: (name, the exact source text to replace, its replacement, the test that
#: must FAIL when the mutant is used)
MUTANTS: List[Tuple[str, str, str, str]] = [
    (
        "i1_the_event_log_is_not_cross_checked",
        '    if int(rec.get("n_encode_events") or 0) != len(presents):',
        "    if False:",
        "test_I1_fails_when_the_record_contradicts_the_event_log",
    ),
    (
        "i1_a_declared_readback_state_is_accepted",
        '    if not rec.get("readback_observed_disabled"):\n'
        '        return _bad(check_id,\n'
        '                    "the read-back was consulted during the acquisition "',
        '    if False:\n'
        '        return _bad(check_id,\n'
        '                    "the read-back was consulted during the acquisition "',
        "test_I1_fails_when_the_read_back_is_declared_enabled",
    ),
    (
        "i2_requested_is_not_compared_with_applied",
        "    if requested != applied:",
        "    if False:",
        "test_I2_fails_when_a_requested_manipulation_was_not_applied",
    ),
    (
        "i2_an_unchanged_shuffled_state_is_accepted",
        '        if rec.get("state_hash_after") == rec.get("state_hash_before"):',
        "        if False:",
        "test_I2_fails_when_the_shuffled_state_is_unchanged",
    ),
    (
        "i3_a_copy_of_the_intact_arm_is_accepted",
        '            if u.get("state_sha256") in peers:',
        "            if False:",
        "test_I3_fails_when_a_manipulated_arm_copies_the_intact_arm",
    ),
    (
        "i3_the_reference_arm_is_not_found_by_family",
        '    reference_arm = next((a for a in sorted(by_arm)\n'
        '                          if a in REFERENCE_ARMS), None)',
        '    reference_arm = "e2e-md"',
        "test_I3_decides_on_the_V6_arm_family",
    ),
    (
        "i3_the_arms_are_compared_across_replicates",
        '            peers = intact_by_replicate.get(_replicate(u))',
        '            peers = set().union(*intact_by_replicate.values()) '
        'if intact_by_replicate else set()',
        "test_I3_compares_the_arms_within_a_replicate",
    ),
    (
        "i4_a_verdict_without_a_state_is_accepted",
        "        if not sha:",
        "        if False:",
        "test_I4_fails_when_a_verdict_names_no_state",
    ),
    (
        "i5_an_unexplained_state_change_is_accepted",
        '        if before != after and not w.get("explained"):',
        "        if False:",
        "test_I5_fails_when_a_measurement_changed_the_state_unexplained",
    ),
    (
        "i6_a_mismatched_handoff_is_accepted",
        "        if sender != receiver:",
        "        if False:",
        "test_I6_fails_when_the_two_sides_of_a_handoff_differ",
    ),
    (
        "i7_a_different_gate_plan_is_accepted",
        "    if executor_sha != gate_sha:",
        "    if False:",
        "test_I7_fails_when_the_gate_read_a_different_plan",
    ),
    (
        "i8_a_missing_expected_class_is_accepted",
        "    if expected is None:",
        "    if False:",
        "test_I8_fails_when_the_expected_class_is_missing",
    ),
    (
        "i9_a_rate_without_a_population_is_accepted",
        '        for key in ("numerator", "denominator", "population"):\n'
        '            if key not in d:',
        '        for key in ("numerator", "denominator", "population"):\n'
        '            if False:',
        "test_I9_fails_when_a_rate_does_not_name_its_population",
    ),
    (
        "i10_a_guard_without_a_caller_is_accepted",
        "        if not called:",
        "        if False:",
        "test_I10_fails_when_a_guard_has_no_production_caller",
    ),
    (
        "i11_a_used_instrument_is_accepted",
        "        if used:",
        "        if False:",
        "test_I11_fails_when_an_instrument_was_used",
    ),
    (
        "i12_a_verdict_that_does_not_follow_is_accepted",
        '        if (status == "DEMONSTRATED") != bool(holds):',
        "        if False:",
        "test_I12_fails_when_the_verdict_does_not_follow_from_its_endpoint",
    ),
    (
        "the_fingerprint_drops_the_ALS_runtime_state",
        '    payload = {"substrate": base, "als_runtime_state": runtime_digest}',
        '    payload = {"substrate": base, "als_runtime_state": None}',
        "test_the_manipulation_changes_the_state_identity",
    ),
    (
        "the_plan_does_not_require_an_acquisition_budget",
        "        if self.acquisition_budget is None:",
        "        if False:",
        "test_the_plan_must_carry_an_acquisition_budget",
    ),
    (
        "the_plan_does_not_require_an_interrupt_point",
        "        if self.interrupt_after is None:",
        "        if False:",
        "test_the_plan_must_carry_an_interrupt_point",
    ),
    (
        "the_gate_result_detail_type_is_not_checked",
        "        if not isinstance(detail, str):",
        "        if False:",
        "test_a_gate_result_whose_detail_is_not_a_string_is_refused",
    ),
    (
        "the_gate_result_shape_is_not_checked",
        "        if not isinstance(evidence, dict):",
        "        if False:",
        "test_a_gate_result_whose_evidence_is_not_a_dict_is_refused",
    ),
    (
        "the_gate_result_checks_key_is_not_required",
        '        if "checks" not in evidence:',
        "        if False:",
        "test_a_gate_result_without_checks_is_refused",
    ),    (
        "i6_a_unit_decoded_with_another_readback_is_accepted",
        '    if measured != protocol_identity:',
        '    if False:',
        "test_I6_fails_when_the_unit_used_a_different_readback",
    ),
    (
        "i6_a_missing_protocol_readback_identity_is_accepted",
        '    if not protocol_identity:',
        '    if False:',
        "test_I6_fails_when_the_protocol_identity_is_absent",
    ),
    (
        "i7_a_missing_gate_plan_hash_is_accepted",
        '    if not gate_sha:',
        '    if False:',
        "test_I7_fails_when_no_gate_plan_hash_was_recorded",
    ),

]


def run_test(source: str, name: str, old: str, new: str,
             test: str) -> Tuple[bool, str]:
    """Apply the mutation to a scratch copy and run the named test."""
    if source.count(old) != 1:
        return False, (f"the mutation site for {name!r} was found "
                       f"{source.count(old)} times (expected exactly 1)")
    mutated = source.replace(old, new, 1)
    with tempfile.TemporaryDirectory() as tmp:
        mutant_path = Path(tmp) / "v6_contract_mutant.py"
        mutant_path.write_text(mutated, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUNNER), str(mutant_path), str(TESTS),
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
    """The SAME test with NO mutation: it must PASS.

    Without this, a test that fails in the scratch environment for any
    other reason would be recorded as a catch -- the defect the G2/G3
    ledger had.
    """
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "v6_contract_control.py"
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

    # The machine-generated report: the freeze reads this instead of a
    # hand-typed count, so the count cannot go stale the way F-A's did.
    # It is DETERMINISTIC (no timestamp), so pinning it is safe and a
    # re-run does not break the freeze.
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "check": "scripts/mutation_check_v6_contract.py",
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
    print()
    print(f"{len(results) - len(survived)}/{len(results)} mutants killed "
          f"(each against a passing control)")
    if survived:
        print("SURVIVORS (the suite does not pin these rules):")
        for r in survived:
            why = ("the CONTROL failed" if not r.get("control_passed")
                   else "the mutant survived")
            print(f"   - {r['mutant']} (test: {r['test']}) -- {why}")
        return 1
    print("RESULT: PASS -- every rule of the V6 contract is pinned by a test "
          "that fails when the rule is reverted, and every mutant was run "
          "against a passing control.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
