"""NEXT-1 — **THE REVIEW PACKAGE's **RETRIEVAL AND **VERIFICATION HELPER.****

**THE REVIEWER (2026-12-12, R2): "**I ATTEMPTED TO RETRIEVE **THE NEW FILES FROM
**THE PUSHED BRANCH, BUT **THE GITHUB CONNECTOR RETURNED A 404. **I THEREFORE
CANNOT HONESTLY CALL **THE NEW SOURCE INDEPENDENTLY INSPECTED OR **THE TESTS
INDEPENDENTLY REPRODUCED.**"****

**SO **THIS SCRIPT **IS **THE ANSWER **TO **THAT 404** — **IT PRINTS **EVERY
**EXACT COMMAND **A REVIEWER **NEEDS, **AND **IT **RUNS **THE VERIFICATION
**ITSELF **IN **A FRESH CLONE **OF **THE PUSHED BRANCH** — **SO **THE REVIEWER
**CAN CONFIRM **THE RESULT **WITHOUT TRUSTING **THIS REPORT.****

**USAGE:**

```
python scripts/sir_next1_reviewer_retrieval.py            # the instructions only
python scripts/sir_next1_reviewer_retrieval.py --verify   # and VERIFY, in a fresh clone
```

**AND **THE VERIFICATION **IS **THE **SAME **ONE **THE REVIEWER's OWN REMOTE
REVIEW MUST BE ABLE TO REPRODUCE: **A CLEAN CLONE **OF **THE PUSHED BRANCH, **THE
TEST SUITE **RUN **FROM **IT, **AND **THE R2 TARGET's PRESERVATION **CHECKED
FROM **IT.**"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
THE_REPOSITORY = "https://github.com/jxsh341/SiR-Program.git"
THE_BRANCH = "next/next1-r3"
THE_R2_TAG = "next1-prereg-submitted-r2"
THE_R2_TAG_COMMIT = "e0f7306f4f66fcfeb3a3df86b14dca0584472e6c"
THE_R2_BRANCH = "review/next1-technical-review-r2"
THE_R2_BRANCH_COMMIT = "cf7e9346867fe250c4995e7ac6003a088804d6dd"

#: THE FILES **THE REVIEW NEEDS **TO **INSPECT.**** **THE PATH **IS **THE PATH
#: **ON **THE BRANCH**, **SO **THE REVIEWER **CAN **PASTE **IT **INTO **A
#: BLOB URL **OR **FETCH **IT **FROM **THE RAW URL** — **AND **BOTH **ARE
#: PRINTED.**
THE_REVIEW_FILES = (
    "prototypes/sir_next1_independence.py",
    "prototypes/sir_next1_independence_checks.py",
    "prototypes/sir_next1_independence_gate.py",
    "prototypes/sir_ice_harness.py",
    "prototypes/sir_next1_runner.py",
    "tests/test_sir_next1_independence.py",
    "tests/test_sir_next1_runner_and_ledger.py",
    "tests/test_sir_next1_harness_integration.py",
    "docs/SIR_NEXT1_R2_REVIEW_RESPONSE_2026-12-12.md",
    "docs/SIR_NEXT1_CHANGE_CLASSIFICATION_REGISTER_2026-12-12.md",
)


def the_head() -> str:
    return subprocess.run(["git", "-C", str(SIR), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def print_the_instructions(the_commit: str) -> None:
    print("=" * 78)
    print("NEXT-1 — THE REVIEW PACKAGE's RETRIEVAL INSTRUCTIONS")
    print("=" * 78)
    print(f"\nTHE REPOSITORY:  {THE_REPOSITORY}")
    print(f"THE BRANCH:      {THE_BRANCH}")
    print(f"THE COMMIT:      {the_commit}")
    print(f"THE R2 TAG:      {THE_R2_TAG} -> {THE_R2_TAG_COMMIT}")
    print(f"THE R2 BRANCH:   {THE_R2_BRANCH} -> {THE_R2_BRANCH_COMMIT}")

    print("\n--- 1. THE EXACT COMMIT (USE THIS, NOT THE BRANCH NAME) ---")
    print(f"    git clone {THE_REPOSITORY}")
    print(f"    cd SiR-Program")
    print(f"    git checkout {the_commit}")
    print("\n--- 2. THE FILES TO INSPECT, WITH BOTH URL FORMS ---")
    for the_file in THE_REVIEW_FILES:
        print(f"\n    THE FILE: {the_file}")
        print(f"      the blob: https://github.com/jxsh341/SiR-Program/blob/{the_commit}/{the_file}")
        print(f"      the raw:  https://raw.githubusercontent.com/jxsh341/SiR-Program/{the_commit}/{the_file}")
    print("\n--- 3. THE VERIFICATION COMMANDS ---")
    print("    python -m pytest tests/test_sir_next1_independence.py -q")
    print("    python -m pytest tests/test_sir_next1_runner_and_ledger.py -q")
    print("    python -m pytest tests/test_sir_next1_harness_integration.py -q")
    print("    python infrastructure/check_next1_harness_integration_state.py")
    print("    # The OLD R2 scope check now fails BY DESIGN: the runner and its")
    print("    # tests are package-bound, and the integration target moves them.")
    print("    python infrastructure/check_r2_target_preserved.py; echo $?")
    print("\n--- 4. WHAT THE VERIFICATION PROVES ---")
    print("    the D3/D5 suite includes the checker's runtime independence proof: the")
    print("    checker is executed in a subprocess where the generator module is")
    print("    UNIMPORTABLE, and it must still pass. A checker that reached the")
    print("    generator by any path would fail that test.")
    print("    the combined gate accepts one mandatory evidence object and validates")
    print("    every required field before running any check; D3 and D5 both run")
    print("    unconditionally, and the D5 permutation test always runs.")
    print("    the permutation test derives its true stream from the realised trial")
    print("    records, rejects synthetic or mismatched streams, requires a complete")
    print("    non-trivial permutation, and compares every position by index.")
    print("    the harness integration replaces the outcome-conditioned magnitude")
    print("    proxy: the outcome population's amplitude is the CURRENT CUE's")
    print("    amplitude, read back from the exact drive tensor, and the realised")
    print("    record carries that readback. D3 writes only the ALS-visible identity.")
    print("    the combined gate runs after realised P1 capture and before every")
    print("    post-P1 phase, and the runner refuses dispatch without a passing gate.")
    print("    the misaligned control has its own evidence schema, derivation, checker")
    print("    and gate: the true cue and true outcome amplitudes are recorded at zero,")
    print("    the misrouted population's actual amplitude is recorded, the ordinary")
    print("    D5 checker still refuses the control, and the control gate requires that")
    print("    refusal before accepting it. The runner does not accept a caller-supplied")
    print("    evidence mapping or path: it binds one structured trusted acquisition")
    print("    source issued by the harness's actual next1_trusted_capture method and")
    print("    an exact Harness instance whose acquisition methods are the class")
    print("    implementation. The trusted path cannot be replaced by a subclass, an")
    print("    unrelated class, or instance-level shadowing. The gateway")
    print("    attests only the value returned by that source; a forged callable, a")
    print("    directly constructed source and an instance-shadowed acquisition path are refused, and a provider")
    print("    that asks its context to attest arbitrary evidence is refused. The")
    print("    runner verifies the origin HMAC, unit, configuration and content digest")
    print("    before the gate; the actual harness capture path passes end to end.")
    print("    the integration state check proves the R2 target is preserved")
    print("    exactly, the protocol digest is unchanged, the package-bound")
    print("    movement is confined to the declared runner and runner-test files,")
    print("    and no unit and no grant exist. The successor package's identity is")
    print("    not established, so the OLD R2 scope check is expected to fail until")
    print("    a successor package is rebuilt and independently reviewed.")
    print("\n--- 5. WHAT IS **NOT** CLAIMED ---")
    print("    the D3/D5 harness integration is WIRED and is the new review target,")
    print("    but no NEXT-1 unit is authorised and none has run. The successor")
    print("    package's identity is not established, and no grant exists.")


def the_verify(the_commit: str) -> int:
    import tempfile
    with tempfile.TemporaryDirectory(prefix="the_next1_review_") as the_dir:
        the_clone = Path(the_dir) / "SiR-Program"
        print("\n" + "=" * 78)
        print("THE VERIFICATION, IN A FRESH CLONE OF THE PUSHED BRANCH")
        print("=" * 78)
        print(f"\n--- CLONING {THE_REPOSITORY} @ {the_commit} ---")
        the_clone_result = subprocess.run(
            ["git", "clone", "--branch", THE_BRANCH, "--single-branch", THE_REPOSITORY,
             str(the_clone)], capture_output=True, text=True, timeout=900)
        if the_clone_result.returncode != 0:
            print(f"    THE CLONE FAILED:\n{the_clone_result.stderr}")
            return 1
        the_checkout = subprocess.run(
            ["git", "-C", str(the_clone), "checkout", "--detach", the_commit],
            capture_output=True, text=True)
        the_head_result = subprocess.run(
            ["git", "-C", str(the_clone), "rev-parse", "HEAD"],
            capture_output=True, text=True).stdout.strip()
        print(f"    the clone's HEAD: {the_head_result}")
        if the_head_result != the_commit:
            print(f"    THE CLONE IS NOT AT THE COMMIT — it is at {the_head_result}")
            return 1
        the_failures = []

        print("\n--- THE FILES ARE PRESENT ---")
        for the_file in THE_REVIEW_FILES:
            the_path = the_clone / the_file
            if the_path.exists():
                print(f"    OK   {the_file} ({the_path.stat().st_size} bytes)")
            else:
                print(f"    MISSING  {the_file}")
                the_failures.append(f"the file is missing from the clone: {the_file}")

        print("\n--- THE D3/D5, RUNNER AND HARNESS-INTEGRATION TESTS ---")
        for the_suite in ("tests/test_sir_next1_independence.py",
                          "tests/test_sir_next1_runner_and_ledger.py",
                          "tests/test_sir_next1_harness_integration.py"):
            the_test = subprocess.run(
                [sys.executable, "-m", "pytest", the_suite, "-q"],
                cwd=str(the_clone), capture_output=True, text=True, timeout=1800)
            print(f"    {the_suite}: "
                  + (the_test.stdout.strip().splitlines() or ["(no output)"])[-1])
            if the_test.returncode != 0:
                print(the_test.stdout[-3000:])
                the_failures.append(f"the test suite failed in the fresh clone: {the_suite}")

        print("\n--- THE INTEGRATION TARGET's STATE ---")
        the_state = subprocess.run(
            [sys.executable,
             "infrastructure/check_next1_harness_integration_state.py"],
            cwd=str(the_clone), capture_output=True, text=True, timeout=900)
        print(the_state.stdout.strip())
        if the_state.returncode != 0:
            the_failures.append("the integration target's state check failed")

        print("\n--- THE REMOTE's REFERENCES ---")
        the_remote = subprocess.run(
            ["git", "-C", str(the_clone), "ls-remote", "origin",
             f"refs/heads/{THE_BRANCH}", f"refs/heads/{THE_R2_BRANCH}",
             f"refs/tags/{THE_R2_TAG}", f"refs/tags/{THE_R2_TAG}^{{}}", "refs/heads/main"],
            capture_output=True, text=True, timeout=300).stdout.strip()
        for the_line in the_remote.splitlines():
            print(f"    {the_line}")
        # **THE KEYS ARE **THE **REF NAMES, **AND **THEY **ARE **READ **AS
        # **THEY **APPEAR** — **SO **THE PEELED LINE's KEY **IS
        # `refs/tags/<tag>^{}` **WITH **THE **BRACES** — **AND **THE LOOKUP **MUST
        # **MATCH **IT **EXACTLY.**
        # **`ls-remote` PRINTS **THE SHA FIRST **AND **THE REF SECOND**, **SEPARATED
        # BY **A TAB** — **AND **THE FIRST VERSION OF **THIS PARSE READ **IT **THE
        # **OTHER **WAY **ROUND**, **WHICH **IS **WHY **EVERY **LOOKUP **RETURNED
        # `None` **WHILE **THE **PRINTED **LINES **WERE **OBVIOUSLY **CORRECT.**
        # **THE OUTPUT WAS **RIGHT **AND** **THE PARSER **WAS **WRONG.**
        the_refs = {}
        for the_line in the_remote.splitlines():
            if "\t" not in the_line:
                continue
            the_sha, the_ref = the_line.split("\t", 1)
            the_refs[the_ref] = the_sha
        # **AN ANNOTATED TAG's `ls-remote` LINE IS **THE TAG OBJECT**, **NOT **THE
        # **COMMIT **IT **POINTS **TO** — **AND **THE FIRST VERSION OF **THIS CHECK
        # **COMPARED **THE TAG OBJECT's SHA AGAINST **THE COMMIT, **WHICH **FAILED
        # **ON **A PERFECTLY **CORRECT **TAG.**** **THE `^{}` LINE **IS **THE
        # **COMMIT**, **AND **THE CHECK **MUST **USE IT.**
        the_peeled = f"refs/tags/{THE_R2_TAG}^{{}}"
        the_object = f"refs/tags/{THE_R2_TAG}"
        print(f"    the R2 tag's object:  {the_refs.get(the_object)}")
        print(f"    the R2 tag's COMMIT:  {the_refs.get(the_peeled)}")
        if the_refs.get(the_peeled) != THE_R2_TAG_COMMIT:
            the_failures.append(
                f"the R2 tag does not resolve to e0f7306… (it resolves to "
                f"{the_refs.get(the_peeled)})")
        if the_refs.get(f"refs/heads/{THE_R2_BRANCH}") != THE_R2_BRANCH_COMMIT:
            the_failures.append(
                f"the R2 review branch does not resolve to cf7e934… (it resolves to "
                f"{the_refs.get(f'refs/heads/{THE_R2_BRANCH}')})")

        print()
        if the_failures:
            for the_failure in the_failures:
                print(f"    FAIL: {the_failure}")
            print("    THE VERDICT: FAIL")
            return 1
        print("    THE VERDICT: PASS — the branch carries the review files, the D3/D5,")
        print("    runner and harness-integration suites pass in a fresh clone, the R2")
        print("    target is preserved, the integration movement is confined to its")
        print("    declared files, and the remote's references are the expected ones")
        return 0


def main() -> int:
    the_parser = argparse.ArgumentParser(description=__doc__)
    the_parser.add_argument("--verify", action="store_true",
                            help="clone the pushed branch and verify it")
    the_args = the_parser.parse_args()
    the_commit = the_head()
    print_the_instructions(the_commit)
    if the_args.verify:
        return the_verify(the_commit)
    print("\n(pass --verify to clone the pushed branch and run the verification yourself)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
