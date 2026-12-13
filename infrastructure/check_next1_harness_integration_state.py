"""The state check for the NEXT-1 D3/D5 harness-integration review target.

This check does NOT replace `check_r2_target_preserved.py`. That older check
pins the pre-integration package scope, and it now fails on purpose: the runner
and its tests are package-bound, and the integration deliberately moves them.
That movement means the successor package's identity must be rebuilt and
reviewed; nothing here grants execution.

What THIS check verifies:
1. The R2 review target is still exactly preserved.
2. The protocol document is still byte-identical to the R2 target.
3. The package-bound inputs changed ONLY in the declared integration files.
4. No NEXT-1 unit artefact and no NEXT-1 grant exists.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
R2_TAG = "next1-prereg-submitted-r2"
R2_BRANCH = "cf7e9346867fe250c4995e7ac6003a088804d6dd"
R2_TAG_COMMIT = "e0f7306f4f66fcfeb3a3df86b14dca0584472e6c"
R2_PROTOCOL_DIGEST = (
    "e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443")

#: The ONLY package-bound inputs the integration target may have moved. A
#: different name here is an undeclared boundary move and must fail.
THE_ALLOWED_BOUND_CHANGES = {
    # The R3 verification machinery's own allowed moves.
    "scripts/sir_next1_build_preregistration_package.py",
    "scripts/sir_next1_verify_preregistration_package.py",
    # The declared harness-integration moves.
    "prototypes/sir_next1_runner.py",
    "tests/test_sir_next1_runner_and_ledger.py",
}


def the_run(*the_args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *the_args],
                          capture_output=True, text=True).stdout.strip()


def main() -> int:
    the_failures: list[str] = []

    print("== 1. THE R2 REVIEW TARGET ==")
    the_tag_commit = the_run("rev-parse", f"{R2_TAG}^{{commit}}")
    the_branch_commit = the_run("rev-parse", R2_BRANCH)
    print(f"   the R2 tag resolves to:   {the_tag_commit}")
    print(f"   the R2 branch resolves to: {the_branch_commit}")
    if the_tag_commit != R2_TAG_COMMIT:
        the_failures.append("the R2 tag moved")
    if the_branch_commit != R2_BRANCH:
        the_failures.append("the R2 review branch moved")

    print("\n== 2. THE PROTOCOL DOCUMENT ==")
    the_r2_bytes = subprocess.run(
        ["git", "-C", str(SIR), "show",
         f"{R2_TAG}:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"],
        capture_output=True).stdout
    the_r2_digest = hashlib.sha256(the_r2_bytes).hexdigest()
    the_now_digest = hashlib.sha256(
        (SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md").read_bytes()
    ).hexdigest()
    print(f"   the R2 digest: {the_r2_digest}")
    print(f"   the current:   {the_now_digest}")
    if the_r2_digest != R2_PROTOCOL_DIGEST:
        the_failures.append("the R2 tag's protocol digest moved")
    if the_now_digest != the_r2_digest:
        the_failures.append("the protocol document changed")

    print("\n== 3. THE PACKAGE-BOUND INPUTS ==")
    the_manifest = json.loads(
        (SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json")
        .read_text(encoding="utf-8"))
    the_bound = sorted(the_manifest["the_inputs"].keys())
    the_changed = [line for line in the_run(
        "diff", R2_TAG, "HEAD", "--name-only", "--", *the_bound
    ).splitlines() if line]
    the_unexpected = sorted(set(the_changed) - THE_ALLOWED_BOUND_CHANGES)
    the_missing = sorted(THE_ALLOWED_BOUND_CHANGES - set(the_changed))
    print(f"   the bound inputs: {len(the_bound)}")
    print(f"   the declared integration moves: {the_changed or '(none)'}")
    if the_unexpected:
        the_failures.append(
            f"undeclared package-bound changes: {the_unexpected}")
    if the_missing:
        the_failures.append(
            f"the declared integration files did not change: {the_missing}")
    print("   (the successor package's identity is NOT established; the old "
          "preservation check fails on purpose until it is rebuilt and reviewed)")

    print("\n== 4. NOTHING HAS BEEN EXECUTED ==")
    the_units = list((SIR / "results/sir_next1_runs").rglob("cell_run.json")) \
        if (SIR / "results/sir_next1_runs").exists() else []
    the_grants = list((SIR / "authorization").glob("*next1*grant*.json"))
    print(f"   the NEXT-1 unit artefacts: {len(the_units)}")
    print(f"   the NEXT-1 grant files:    {len(the_grants)}")
    if the_units:
        the_failures.append("NEXT-1 unit artefacts exist")
    if the_grants:
        the_failures.append("NEXT-1 grant files exist")

    print()
    if the_failures:
        for the_failure in the_failures:
            print(f"   FAIL: {the_failure}")
        print("   THE VERDICT: FAIL")
        return 1
    print("   THE VERDICT: PASS — the R2 target is preserved, the protocol is "
          "unchanged, the package-bound movement is confined to the declared "
          "integration files, and no unit has run and no grant exists")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
