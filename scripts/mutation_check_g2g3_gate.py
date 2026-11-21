"""MUTATION CHECK for the corrected G2/G3 gate path.

Each rule of the gate path is reverted, one at a time, in a SCRATCH COPY of
the module, and the corresponding test is run against the mutant through
the PRODUCTION import path. A rule whose mutant SURVIVES is a finding
about the test suite: the suite does not yet pin that rule.

THE METHOD, UPGRADED. Every mutant is run against a CONTROL first: the
same test, with NO mutation, on the unmodified module. The control must
pass. A mutant is only reported as KILLED when the control passed and the
mutant failed -- so a failure caused by the SCRATCH ENVIRONMENT can never
be mistaken for a catch.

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
MODULE = ROOT / "src" / "m1" / "g2g3_gate.py"
TESTS = ROOT / "tests" / "test_m1_g2g3_gate.py"
RUNNER = ROOT / "scripts" / "_mutant_runner.py"
REPORT = ROOT / "results" / "m1_stage3_v6" / "mutation_g2g3_gate_path.json"
MODULE_NAME = "src.m1.g2g3_gate"

#: (name, the exact source text to replace, its replacement, the test that
#: must FAIL when the mutant is used)
MUTANTS: List[Tuple[str, str, str, str]] = [
    (
        "a_handoff_mismatch_is_accepted",
        "    if not handoff_ok:",
        "    if False:",
        "test_the_gate_refuses_an_executor_readback_that_is_not_the_selection",
    ),
    (
        "the_handoff_is_not_recorded",
        '         "handoff": {"name": f"{gid}_readback",\n'
        '                     "sender_id": sender_identity,\n'
        '                     "receiver_id": receiver_identity},\n'
        '         "readback_identity": used_identity,',
        '         "readback_identity": used_identity,',
        "test_the_result_records_the_handoff",
    ),
    (
        "an_executor_plan_that_differs_is_accepted",
        "    if executor_plan_sha is not None and executor_plan_sha != plan_sha:",
        "    if False:",
        "test_the_corrected_gate_refuses_an_executor_plan_that_differs",
    ),
    (
        "a_preregistration_with_no_plan_is_accepted",
        "    if not isinstance(plan, Mapping) or not plan:",
        "    if False:",
        "test_the_corrected_gate_refuses_a_preregistration_with_no_plan",
    ),
    (
        "a_plan_with_no_interrupt_point_is_accepted",
        '    if not isinstance(task, Mapping) or task.get("interrupt_after") is None:',
        "    if False:",
        "test_the_corrected_gate_refuses_a_plan_with_no_interrupt_point",
    ),
    (
        "a_selection_with_no_decoder_is_accepted",
        "    if not decoder:",
        "    if False:",
        "test_a_selection_with_no_decoder_is_refused",
    ),
    (
        "a_selection_with_no_cue_prototypes_is_accepted",
        "    if not prototypes:",
        "    if False:",
        "test_a_selection_with_no_cue_prototypes_is_refused",
    ),
    (
        "a_selection_with_no_cue_cells_is_accepted",
        "    if not cells:",
        "    if False:",
        "test_a_selection_with_no_cue_cells_is_refused",
    ),
    (
        "the_identity_ignores_the_decoder",
        '        "decoder": selection.get("decoder"),',
        '        "decoder": None,',
        "test_the_identity_is_content_addressed",
    ),
    (
        "the_gate_does_not_name_its_state",
        "    certified_state = state_sha256 or used_identity",
        "    certified_state = state_sha256",
        "test_the_corrected_result_is_uniform",
    ),
    (
        "the_probe_verdict_is_ignored",
        '    ok = all(bool(c.get("ok")) for c in checks) if checks else False',
        "    ok = True",
        "test_the_gate_fails_when_a_probe_check_fails",
    ),
]


def run_test(source: str, name: str, old: str, new: str,
             test: str) -> Tuple[bool, str]:
    if source.count(old) != 1:
        return False, (f"the mutation site for {name!r} was found "
                       f"{source.count(old)} times (expected exactly 1)")
    mutated = source.replace(old, new, 1)
    with tempfile.TemporaryDirectory() as tmp:
        mutant_path = Path(tmp) / "g2g3_gate_mutant.py"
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
    """The SAME test with NO mutation: it must PASS."""
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "g2g3_gate_control.py"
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
        "check": "scripts/mutation_check_g2g3_gate.py",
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
    print("RESULT: PASS -- every rule of the corrected gate path is pinned "
          "by a test that fails when the rule is reverted, and every mutant "
          "was run against a passing control.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
