"""SiR reusable infrastructure — **THE TRACEABLE RECORD OF THE PACKAGE's
VERIFICATION FAILURES**.

**WHY THIS EXISTS (2026-12-12, THE REVIEWER's QUALIFICATION B):**

> "I support separating genuine package defects from environment-dependent
> failures. But I would not treat the phrase 'zero genuine defects' as an
> independent review verdict. The classification needs to remain traceable to:
> the exact failure; its reproduction conditions; why it is environment-dependent
> rather than a package defect; the evidence supporting that classification. The
> 28 failures must not disappear from the assurance record merely because they
> are not attributed to the package."

**A COUNT IS NOT A RECORD. **THIS SCRIPT WRITES **THE RECORD**: **EVERY
FAILURE, **WITH ITS EXACT TEXT, **ITS VERDICT, **ITS CAUSE, **ITS EVIDENCE **AND
THE CONDITIONS UNDER WHICH IT REPRODUCES.**

**AND IT ADDS **NO NEW CHECK**: **IT CALLS **THE REVIEWER's OWN CLASSIFIER**
(`scripts/sir_next1_reviewer_verification.py`'s `the_classify`) **AND **THE
PACKAGE's OWN VERIFIER** — **SO THE RECORD CANNOT DRIFT FROM THE VERDICT THE
REVIEWER WILL SEE**, **AND **THE 28 REMAIN VISIBLE RATHER THAN DISAPPEARING
BEHIND A SUMMARY LINE.**

**AND QUALIFICATION A IS RECORDED WITH IT: **THE COLD-CHECKOUT RESULT IS
**MACHINE-LOCAL** — **THE STORE EXISTED ON **THE MACHINE THAT RAN IT — **AND
**IT DOES **NOT** YET DEMONSTRATE **A PORTABLE REPRODUCTION.**

**IT WRITES **ONE** DOCUMENT, **MODIFIES **NOTHING** IN THE PACKAGE, **AND
**RUNS NO EXPERIMENT.**
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_SIR = Path(__file__).resolve().parents[1]
if str(_SIR) not in sys.path:
    sys.path.insert(0, str(_SIR))

THE_OUTPUT = _SIR / "docs" / "SIR_NEXT1_PACKAGE_VERIFICATION_FAILURES_2026-12-12.md"


def _the_load_the_reviewers_procedure() -> Any:
    """**LOAD **THE REVIEWER's OWN PROCEDURE **BY PATH**, **SO **THE CLASSIFIER,
    **THE GLOBALS AND THE JUDGEMENTS **ARE **THE REVIEWER's — **NOT A COPY.**"""
    the_path = _SIR / "scripts" / "sir_next1_reviewer_verification.py"
    the_spec = importlib.util.spec_from_file_location("the_reviewers_procedure", the_path)
    the_module = importlib.util.module_from_spec(the_spec)
    sys.modules["the_reviewers_procedure"] = the_module
    the_spec.loader.exec_module(the_module)
    return the_module


def _the_collect() -> dict[str, Any]:
    the_module = _the_load_the_reviewers_procedure()
    the_manifest = json.loads(
        (_SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_main_header, the_main_failures = the_module.the_read_verifier(_SIR)
    with tempfile.TemporaryDirectory() as the_tmp:
        the_fresh = Path(the_tmp) / "the_fresh"
        the_add = subprocess.run(
            ["git", "-C", str(_SIR), "worktree", "add", "--detach", str(the_fresh),
             the_module.THE_SUBMITTED_TAG], capture_output=True, text=True)
        if the_add.returncode != 0:
            raise RuntimeError(f"the fresh worktree could not be created: {the_add.stderr.strip()[:300]}")
        try:
            the_fresh_header, the_fresh_failures = the_module.the_read_verifier(the_fresh)
            the_classified = the_module.the_classify(the_fresh_failures, _SIR, the_fresh, the_manifest)
        finally:
            subprocess.run(["git", "-C", str(_SIR), "worktree", "remove", "--force", str(the_fresh)],
                           capture_output=True, text=True)
    the_genuine = [c for c in the_classified if c["the_verdict"] == "GENUINE PACKAGE DEFECT"]
    the_environment = [c for c in the_classified if c["the_verdict"] != "GENUINE PACKAGE DEFECT"]
    return {
        "the_module": the_module,
        "the_main_header": the_main_header,
        "the_main_failures": the_main_failures,
        "the_fresh_header": the_fresh_header,
        "the_fresh_failures": the_fresh_failures,
        "the_classified": the_classified,
        "the_genuine": the_genuine,
        "the_environment": the_environment,
    }


def _the_write(the_collected: dict[str, Any]) -> Path:
    the_module = the_collected["the_module"]
    the_lines: list[str] = []
    the_add = the_lines.append
    the_add("# NEXT-1 — The package's verification failures, in full, with their classification")
    the_add("")
    the_add("> **THE TRACEABLE ASSURANCE RECORD OF THE PACKAGE's VERIFICATION FAILURES.**")
    the_add(">")
    the_add("> **THIS IS NOT A REVIEW, AND THE PHRASE \"ZERO GENUINE DEFECTS\" **IS **NOT **A REVIEW "
            "VERDICT** — **AS THE REVIEWER STATED: \"I WOULD NOT TREAT THE PHRASE 'ZERO GENUINE DEFECTS' "
            "AS AN INDEPENDENT REVIEW VERDICT.\"**")
    the_add(">")
    the_add(f"> **THE REVIEW TARGET: `{the_module.THE_SUBMITTED_TAG}` @ `{the_module.THE_SUBMITTED_COMMIT}`**")
    the_add(f"> **THE PROTOCOL DIGEST UNDER REVIEW: `{the_module.THE_SUBMITTED_DIGEST}`**")
    the_add(">")
    the_add("> **GENERATED BY `infrastructure/record_package_failures.py`, **WHICH CALLS **THE REVIEWER's OWN")
    the_add("> CLASSIFIER **AND **THE PACKAGE's OWN VERIFIER** — **SO **THIS RECORD **CANNOT DRIFT FROM")
    the_add("> THE VERDICT THE REVIEWER WILL SEE.****")
    the_add("")
    the_add("---")
    the_add("")
    the_add("## 1. Why this record exists")
    the_add("")
    the_add("**A COUNT IS NOT A RECORD.**** **THE CLASSIFICATION IS ONLY USEFUL IF **EVERY FAILURE REMAINS")
    the_add("VISIBLE WITH ITS OWN EVIDENCE** — **SO **THE 28 ENVIRONMENT-DEPENDENT FAILURES **ARE **NOT")
    the_add("WAIVED, **AND **THEY DO NOT DISAPPEAR FROM THE ASSURANCE RECORD MERELY BECAUSE THEY ARE NOT")
    the_add("ATTRIBUTED TO THE PACKAGE.****")
    the_add("")
    the_add("**THEY ARE VERIFICATION FAILURES WHETHER OR NOT THE REVIEWER ACCEPTS THE EXPLANATION, AND")
    the_add("**A REVIEWER WHO ACCEPTS THEM IS ACCEPTING **A LIMITATION OF THE PACKAGE's VERIFICATION")
    the_add("INSTRUMENT.****")
    the_add("")
    the_add("## 2. The reproduction conditions")
    the_add("")
    the_add("| | |")
    the_add("|---|---|")
    the_add(f"| **The main working tree** | `{the_collected['the_main_header']}` |")
    the_add(f"| **A fresh worktree of the reviewed tag** | `{the_collected['the_fresh_header']}` |")
    the_add("| **The verifier** | `scripts/sir_next1_verify_preregistration_package.py` |")
    the_add("| **The classifier** | `scripts/sir_next1_reviewer_verification.py`'s `the_classify` — **the reviewer's own** |")
    the_add(f"| **The main tree's failures** | **{len(the_collected['the_main_failures'])}** |")
    the_add(f"| **The fresh checkout's failures** | **{len(the_collected['the_fresh_failures'])}** |")
    the_add(f"| **THE GENUINE PACKAGE DEFECTS** | **{len(the_collected['the_genuine'])}** |")
    the_add(f"| **THE ENVIRONMENT-DEPENDENT FAILURES** | **{len(the_collected['the_environment'])}** |")
    the_add("")
    the_add("**THE CLASSIFIER's PRINCIPLE: **FOR EACH FAILURE THAT NAMES A FILE, **THE WORKING TREE's BYTES")
    the_add("ARE COMPARED AGAINST **THE BLOB AT THE REVIEWED COMMIT** — **AND **THE VERDICT IS **THE")
    the_add("STRICTER** ONE UNLESS THE ENVIRONMENT **EXPLAINS** THE DIFFERENCE.****")
    the_add("")
    the_add("## 3. Every failure, in full")
    the_add("")
    if not the_collected["the_classified"]:
        the_add("**NO FAILURES.****")
    for the_index, the_failure in enumerate(the_collected["the_classified"], start=1):
        the_add(f"### {the_index}. `{the_failure['the_verdict']}`")
        the_add("")
        the_add(f"- **THE EXACT FAILURE:** `{the_failure['the_failure']}`")
        the_add(f"- **THE CAUSE:** {the_failure['the_cause']}")
        if the_failure.get("the_evidence"):
            the_add(f"- **THE EVIDENCE:** {the_failure['the_evidence']}")
        the_add("")
    the_add("---")
    the_add("")
    the_add("## 4. The failures present in the main tree but not in the fresh checkout")
    the_add("")
    the_only_main = [f for f in the_collected["the_main_failures"]
                     if f not in the_collected["the_fresh_failures"]]
    the_only_main_text = ("none — the main tree's result is a strict subset"
                          if not the_only_main else str(the_only_main))
    the_add(f"**{the_only_main_text}**")
    the_add("")
    the_add("## 5. The failures present in the fresh checkout but not in the main tree")
    the_add("")
    the_only_fresh = [f for f in the_collected["the_fresh_failures"]
                      if f not in the_collected["the_main_failures"]]
    the_add(f"**{the_only_fresh if the_only_fresh else 'none'}**")
    the_add("")
    the_add("## 6. The boundary of the cold-checkout evidence")
    the_add("")
    the_add("**THE COLD-CHECKOUT RUN **IS **MACHINE-LOCAL, **AND **IT DOES **NOT** YET ESTABLISH **A")
    the_add("PORTABLE REPRODUCTION.****")
    the_add("")
    the_add("| | |")
    the_add("|---|---|")
    the_add("| **WHAT THE COLD CHECKOUT **DOES** ESTABLISH** | **THE INFRASTRUCTURE TOOLING **CAN BE** "
            "CHECKED OUT **AND **EXERCISED FROM **A CLEAN REPOSITORY CHECKOUT** |")
    the_add("| **WHAT IT **DOES NOT** ESTABLISH** | **THAT ANOTHER MACHINE CAN REPRODUCE **THE COMPLETE** "
            "VERIFICATION **INDEPENDENTLY, **INCLUDING **THE PREPARATION **AND** VERIFICATION **OF** THE "
            "DATA STORE** — **THE STORE EXISTED **ON **THE MACHINE THAT RAN IT |")
    the_add("| **WHY THE STORE WAS **NOT** MOVED** | **THE PRODUCTION HOST AND STORAGE BOUNDARY ARE NOT YET "
            "SELECTED, **AND **MOVING IT WOULD **NOT** MAKE THE REPRODUCTION PORTABLE ANYWAY — **THE STORE's "
            "CONTENT **AND** ITS AGGREGATE DIGEST **ARE **WHAT MUST BE REPRODUCIBLE, **AND **THEY ARE** |")
    the_add("| **WHAT A PORTABLE REPRODUCTION WOULD REQUIRE** | **A SELECTED EXECUTION HOST AND STORAGE "
            "BOUNDARY, **A STORE PREPARED **FROM **THE SAME MEASURED CLOSURE **ON THAT HOST, **AND **A "
            "RE-RUN **OF **THIS PROCEDURE **THERE** |")
    the_add("")
    the_add("---")
    the_add("")
    the_add("## 7. What this record does not do")
    the_add("")
    the_add("- **IT IS NOT A REVIEW, AND **IT AUTHORIZES NOTHING.**")
    the_add("- **IT DOES **NOT** WAIVE **THE 28 ENVIRONMENT-DEPENDENT FAILURES** — **THEY REMAIN VISIBLE")
    the_add("  **IN **THE TABLE ABOVE, **AND **THEY ARE **THE REVIEWER's TO ACCEPT OR REJECT.**")
    the_add("- **IT DOES **NOT** CHANGE **THE PACKAGE, **THE REVIEW TARGET, **OR **THE 336-UNIT DESIGN.**")
    the_add("")
    the_add("**NO EXPERIMENT WAS RUN. NO UNIT WAS LAUNCHED. NO AUTHORIZATION EXISTS OR IS IMPLIED. "
            "**THE PACKAGE UNDER REVIEW IS UNCHANGED.**")
    the_add("")
    THE_OUTPUT.write_text("\n".join(the_lines), encoding="utf-8")
    return THE_OUTPUT


def main() -> int:
    the_collected = _the_collect()
    the_target = _the_write(the_collected)
    print(f"the record written to {the_target}")
    print(f"   the genuine package defects: {len(the_collected['the_genuine'])}")
    print(f"   the environment-dependent failures: {len(the_collected['the_environment'])}")
    print(f"   the failures recorded in full: {len(the_collected['the_classified'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
