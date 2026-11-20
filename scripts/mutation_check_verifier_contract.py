"""MUTATION CHECK for the M1 verifier contract.

A regression suite that cannot fail is worse than no suite. Each rule of
the contract is reverted, one at a time, in a SCRATCH COPY of the module,
and the corresponding test is run against the mutant through the PRODUCTION
import path. A rule whose mutant SURVIVES is a finding about the test
suite: the suite does not yet pin that rule.

Exit code 0 means every mutant was killed. Exit code 1 means at least one
mutant survived -- the suite is NOT proven non-vacuous.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "src" / "m1" / "verifier_contract.py"
TESTS = ROOT / "tests" / "test_m1_verifier_contract.py"
RUNNER = ROOT / "scripts" / "_mutant_runner.py"

#: (name, the exact source text to replace, its replacement, the test that
#: must FAIL when the mutant is used)
MUTANTS: List[Tuple[str, str, str, str]] = [
    (
        "reuse_ignored",
        "            present = bool(handler.probe(self.loop))",
        "            handler.probe(self.loop)\n            present = False",
        "test_state_present_is_reused_without_acquisition",
    ),
    (
        "may_acquire_ignored",
        "            elif not contract.may_acquire:",
        "            elif False:",
        "test_consumer_that_may_not_acquire_does_not_acquire",
    ),
    (
        "isolation_never_fires",
        "        explained = (n_acq > 0) or (n_trans > 0)",
        "        explained = True",
        "test_unexplained_state_change_is_an_isolation_violation",
    ),
    (
        "ledger_overwrites_resolutions",
        "            self.ledger.resolutions.append({",
        "            self.ledger.resolutions = [{",
        "test_acquisitions_are_append_only",
    ),
    (
        "fingerprint_drops_the_learning_configuration",
        '            "learning": learning_cfg,',
        '            "learning": None,',
        "test_fingerprint_changes_when_the_learning_configuration_changes",
    ),
    (
        "unresolved_state_reported_as_evaluated",
        '            "evaluated": not unresolved,',
        '            "evaluated": True,',
        "test_required_state_without_a_handler_is_not_evaluated",
    ),
    (
        "ownership_by_association_id_dropped",
        "                present = bool(current & established)",
        "                present = present",
        "test_an_INNATE_association_is_not_the_state_this_run_owns",
    ),
    (
        "known_location_read_as_a_learned_association",
        "            if r.get(\"associations\") or []:",
        "            if (r.get(\"associations\") or []) or r.get(\"supported\"):",
        "test_a_known_location_is_not_a_learned_association",
    ),
    (
        "end_to_end_accepts_a_missing_prerequisite",
        '        ok = all(statuses.get(c) == "DEMONSTRATED" for c in capabilities)',
        '        ok = all(statuses.get(c) in ("DEMONSTRATED", NOT_EVALUATED)\n'
        '                  for c in capabilities)',
        "test_the_END_TO_END_view_counts_a_missing_prerequisite_as_a_FAILURE",
    ),
    (
        "acquisition_attribution_dropped",
        '                        "api": "acquire",\n'
        '                        "capability": enforcer._active,',
        '                        "api": "acquire",\n'
        '                        "capability": None,',
        "test_acquisition_during_a_measurement_is_attributed_to_the_capability",
    ),
]


def run_mutant(source: str, name: str, old: str, new: str,
               test: str) -> Tuple[bool, str]:
    """Apply the mutation to a scratch copy and run the named test."""
    if source.count(old) != 1:
        return False, (f"the mutation site for {name!r} was found "
                       f"{source.count(old)} times (expected exactly 1)")
    mutated = source.replace(old, new, 1)
    with tempfile.TemporaryDirectory() as tmp:
        mutant_path = Path(tmp) / "verifier_contract_mutant.py"
        mutant_path.write_text(mutated, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUNNER), str(mutant_path), str(TESTS),
             "-k", test],
            cwd=str(ROOT), capture_output=True, text=True,
        )
    out = (proc.stdout or "") + (proc.stderr or "")
    tail = out.strip().splitlines()[-3:] if out.strip() else []
    return proc.returncode != 0, " | ".join(tail)


def main() -> int:
    if not MODULE.exists() or not TESTS.exists():
        print("FATAL: the module or the test file is missing")
        return 2
    source = MODULE.read_text(encoding="utf-8")
    results: List[Dict[str, object]] = []
    for name, old, new, test in MUTANTS:
        killed, detail = run_mutant(source, name, old, new, test)
        results.append({"mutant": name, "test": test, "killed": killed,
                        "detail": detail})
        print(f"   {'KILLED ' if killed else 'SURVIVED'}  {name:<45} "
              f"-> {test}")
        if not killed:
            print(f"            {detail}")

    survived = [r for r in results if not r["killed"]]
    print()
    print(f"{len(results) - len(survived)}/{len(results)} mutants killed")
    if survived:
        print("SURVIVORS (the suite does not pin these rules):")
        for r in survived:
            print(f"   - {r['mutant']} (test: {r['test']})")
        return 1
    print("RESULT: PASS -- every rule of the contract is pinned by a test "
          "that fails when the rule is reverted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
