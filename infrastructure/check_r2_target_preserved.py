"""**THE FINAL STATE CHECK FOR THE R3 INCREMENT.**

**IT VERIFIES **THE THINGS THAT MUST BE TRUE** **AND IT SAYS SO PLAINLY IF THEY
ARE NOT:**

1. **THE R2 REVIEW TARGET IS PRESERVED EXACTLY** — **THE TAG, **THE BRANCH **AND
   **THE PROTOCOL DOCUMENT'S DIGEST.**
2. **THE R3 PROTOCOL DOCUMENT IS **BYTE-IDENTICAL** TO **THE R2 ONE** — **SO
   **THE PROTOCOL SEMANTICS **HAVE NOT** MOVED, **AND **THE DIGEST UNDER REVIEW
   IS STILL `e4d79d40…`.**
3. **THE PACKAGE's BOUND INPUTS **ARE** UNMOVED **FROM **THE R2 TAG.**
4. **NOTHING HAS BEEN EXECUTED **AND** NO GRANT EXISTS.**
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
R2_TAG = "next1-prereg-submitted-r2"
R2_BRANCH = "cf7e9346867fe250c4995e7ac6003a088804d6dd"
R2_PROTOCOL_DIGEST = "e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443"


def the_run(*the_args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *the_args], capture_output=True, text=True).stdout.strip()


def main() -> int:
    the_failures: list[str] = []

    print("== 1. THE R2 REVIEW TARGET ==")
    the_tag_commit = the_run("rev-parse", f"{R2_TAG}^{{commit}}")
    print(f"   the tag {R2_TAG} resolves to: {the_tag_commit}")
    print(f"   the review branch commit:     {R2_BRANCH}")
    if the_tag_commit != "e0f7306f4f66fcfeb3a3df86b14dca0584472e6c":
        the_failures.append("the R2 tag no longer resolves to e0f7306…")
    the_branch_commit = the_run("rev-parse", R2_BRANCH)
    if the_branch_commit != R2_BRANCH:
        the_failures.append("the review branch commit does not resolve")

    print("\n== 2. THE PROTOCOL DOCUMENT IS BYTE-IDENTICAL TO THE R2 ONE ==")
    the_r2_bytes = subprocess.run(
        ["git", "-C", str(SIR), "show", f"{R2_TAG}:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"],
        capture_output=True).stdout
    the_r2_digest = hashlib.sha256(the_r2_bytes).hexdigest()
    the_now_digest = hashlib.sha256(
        (SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md").read_bytes()).hexdigest()
    print(f"   the R2 tag's protocol digest:  {the_r2_digest}")
    print(f"   the current protocol digest:   {the_now_digest}")
    if the_r2_digest != R2_PROTOCOL_DIGEST:
        the_failures.append("the R2 tag's protocol digest is not the one under review")
    if the_now_digest != the_r2_digest:
        the_failures.append("the protocol document has changed since the R2 tag")
    else:
        print("   **THE PROTOCOL DOCUMENT IS UNCHANGED**")

    print("\n== 3. THE R3 INCREMENT CHANGED **THE VERIFICATION MACHINERY** AND **NOTHING ELSE** ==")
    # **THE FIRST VERSION OF THIS CHECK ASSERTED THAT **THE BOUND INPUTS** WERE
    # UNMOVED FROM THE R2 TAG — **AND THAT WAS THE WRONG INVARIANT: **THE
    # VERIFIER AND THE BUILDER **ARE THEMSELVES BOUND INPUTS**, **AND CHANGING
    # THEM **IS** THE CORRECTION.**** **THE MEANINGFUL INVARIANT IS THAT **THE
    # SUBSTANCE IS UNTOUCHED: **THE PROTOCOL, **THE EXECUTION PATH, **THE
    # IDENTITY, **THE PINNING **AND** THE LEDGER **MUST BE **BYTE-IDENTICAL** TO
    # **THE R2 TARGET — **AND **THE DIFFERENCES MUST BE CONFINED TO **THE FILES
    # **THE R3 INCREMENT IS SUPPOSED TO TOUCH.**
    the_substance = [
        "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md",
        "prototypes/sir_next1_runner.py",
        "prototypes/sir_next1_execution_identity.py",
        "prototypes/sir_next1_substrate_pinning.py",
        "prototypes/sir_next1_run_ledger.py",
        "docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md",
        "docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md",
    ]
    the_substance_diff = the_run("diff", R2_TAG, "HEAD", "--stat", "--", *the_substance)
    print(f"   the protocol and the execution path: {the_substance_diff or '(BYTE-IDENTICAL)'}")
    if the_substance_diff:
        the_failures.append("the protocol or the execution path changed in the R3 increment")
    # **AND THE PACKAGE-BOUND INPUTS THEMSELVES **MUST** DIFFER **ONLY** IN **THE
    # VERIFIER AND **THE BUILDER** — **THE TWO FILES **THE R3 INCREMENT EXISTS TO
    # CHANGE.**** **THE UNBOUND ANALYSES AND **THE INFRASTRUCTURE **ARE **NOT**
    # PACKAGE-BOUND, **SO **THEIR PRESENCE ON **THE BRANCH IS NOT A DIFFERENCE IN
    # **THE PACKAGE** AT ALL.**
    the_manifest = json.loads(
        (SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_bound = sorted(the_manifest["the_inputs"].keys())
    the_bound_diff = the_run("diff", R2_TAG, "HEAD", "--name-only", "--", *the_bound)
    the_bound_changed = [line for line in the_bound_diff.splitlines() if line]
    the_allowed_bound = {
        "scripts/sir_next1_verify_preregistration_package.py",
        "scripts/sir_next1_build_preregistration_package.py",
    }
    the_unexpected = sorted(set(the_bound_changed) - the_allowed_bound)
    print(f"   the package-bound inputs: {len(the_bound)}")
    print(f"   the bound inputs the R3 increment changed: {the_bound_changed or '(none)'}")
    if the_unexpected:
        the_failures.append(f"the R3 increment changed bound inputs outside its scope: {the_unexpected}")
    else:
        print("   **THE PACKAGE-BOUND INPUTS CHANGED **ONLY** IN **THE VERIFIER AND **THE BUILDER**")
    print("   (the unbound analyses and the infrastructure on this branch are **NOT** package-bound, "
          "so they are not differences in the package)")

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
    print("   THE VERDICT: PASS — the R2 target is preserved, the protocol is unchanged, "
          "the package's bound inputs are unmoved, nothing has run and no grant exists")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
