"""MUTATION CHECK for the V6 gate suite.

Each rule of the gate suite is reverted, one at a time, in a SCRATCH COPY of
the module, and the corresponding test is run against the mutant through
the PRODUCTION import path. A rule whose mutant SURVIVES is a finding
about the test suite: the suite does not yet pin that rule.

Every mutant is run against a CONTROL first: the same test, with NO
mutation, on the unmodified module. The control must pass. A mutant is
only reported as KILLED when the control passed and the mutant failed --
so a failure caused by the SCRATCH ENVIRONMENT can never be mistaken for
a catch.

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
MODULE = ROOT / "src" / "m1" / "v6_gates.py"
TESTS = ROOT / "tests" / "test_m1_v6_gates.py"
RUNNER = ROOT / "scripts" / "_mutant_runner.py"
REPORT = ROOT / "results" / "m1_stage3_v6" / "mutation_v6_gates.json"
MODULE_NAME = "src.m1.v6_gates"

MUTANTS: List[Tuple[str, str, str, str]] = [
    (
        "a_missing_preregistration_element_is_accepted",
        '    if missing:\n        return _result("V6-G1", False,',
        '    if False:\n        return _result("V6-G1", False,',
        "test_G1_fails_when_an_element_is_missing",
    ),
    (
        "a_preregistration_claiming_an_authorization_is_accepted",
        '    if prereg.get("execution_authorized") is True:',
        "    if False:",
        "test_G1_fails_when_the_preregistration_claims_an_authorization",
    ),
    (
        "an_invalid_plan_is_accepted",
        "        v6plan.validate()",
        "        _ = None",
        "test_G2_fails_when_the_plan_has_no_acquisition_budget",
    ),
    (
        "a_disagreeing_plan_hash_is_accepted",
        '    if plan.get("plan_sha256") and plan["plan_sha256"] != sha:',
        "    if False:",
        "test_G2_fails_when_the_recorded_plan_hash_disagrees",
    ),
    (
        "a_gate_naming_a_different_plan_than_the_executor_is_accepted",
        "    sha = v6plan.plan_sha256",
        "    sha = plan_hash(plan)",
        "test_G2_hashes_the_same_plan_the_executor_will_run",
    ),
    (
        "a_preregistration_recording_the_raw_plan_hash_is_accepted",
        '    if plan.get("plan_sha256") and plan["plan_sha256"] != sha:',
        '    if plan.get("plan_sha256") and plan["plan_sha256"] != plan_hash(\n'
        '        {k: v for k, v in plan.items() if k != "plan_sha256"}):',
        "test_G2_rejects_a_recorded_plan_hash_the_executor_would_not_stamp",
    ),
    (
        "a_readback_that_does_not_resolve_is_accepted",
        "        readback = resolve_readback(selection)",
        '        readback = {"decoder_sha256": "x" * 64}',
        "test_G3_fails_when_the_selection_carries_no_decoder",
    ),
    (
        "a_readback_that_disagrees_with_the_preregistration_is_accepted",
        '        if key in declared and declared[key] != readback.get(key):',
        "        if False:",
        "test_G3_fails_when_the_preregistration_names_a_different_decoder",
    ),
    (
        "an_unimplemented_check_is_accepted",
        "    if missing or extra or not_implemented:",
        "    if False:",
        "test_G4_fails_when_a_check_is_not_declared",
    ),
    (
        "a_colliding_seed_band_is_accepted",
        '            if any(u <= int(rule["value"]) for u in used):',
        "            if False:",
        "test_G5_fails_when_the_band_collides_with_another_protocol",
    ),
    (
        "a_band_inside_an_excluded_RANGE_is_accepted",
        "            if any(lo <= u <= hi for u in used):",
        "            if False:",
        "test_G5_fails_when_the_band_collides_with_the_m1_band_space",
    ),
    (
        "a_declared_instrument_is_accepted",
        "    if declared:",
        "    if False:",
        "test_G6_fails_when_the_preregistration_declares_an_instrument",
    ),
    (
        "an_incomplete_claim_vocabulary_is_accepted",
        '    if problems:\n        return _result("V6-G7", False,',
        '    if False:\n        return _result("V6-G7", False,',
        "test_G7_fails_when_a_conclusion_branch_is_missing",
    ),
    (
        "repeated_replicate_cells_are_accepted",
        "    if len(set(encoded)) != len(encoded):",
        "    if False:",
        "test_G8_fails_when_two_replicates_share_a_cell",
    ),
    (
        "a_donor_equal_to_its_encoded_cell_is_accepted",
        "        if e == d:",
        "        if False:",
        "test_G8_fails_when_a_donor_equals_its_encoded_cell",
    ),
    (
        "a_cell_outside_the_frozen_codebook_is_accepted",
        "        if e not in cb:",
        "        if False:",
        "test_G8_fails_when_a_cell_is_not_in_the_frozen_codebook",
    ),
    (
        "a_gate_verdict_that_names_no_state_is_accepted",
        "        r if r.state_sha256 else",
        "        r if True else",
        "test_the_suites_own_results_are_uniform",
    ),
]


def run_test(source: str, name: str, old: str, new: str,
             test: str) -> Tuple[bool, str]:
    if source.count(old) != 1:
        return False, (f"the mutation site for {name!r} was found "
                       f"{source.count(old)} times (expected exactly 1)")
    mutated = source.replace(old, new, 1)
    with tempfile.TemporaryDirectory() as tmp:
        mutant_path = Path(tmp) / "v6_gates_mutant.py"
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
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "v6_gates_control.py"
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
        "check": "scripts/mutation_check_v6_gates.py",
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
    print("RESULT: PASS -- every rule of the V6 gate suite is pinned by a "
          "test that fails when the rule is reverted, and every mutant was "
          "run against a passing control.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
