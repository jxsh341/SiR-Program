"""SLIC-R4 final freeze: generate and verify the closing manifest.

    python scripts/slic_r4_final_freeze_check.py --write
    python scripts/slic_r4_final_freeze_check.py --check

R4 is CLOSED. This freezes the completed experimental baseline: the three
independent runs and their separate analyses, the four historical
implementation freezes, the frozen proposal package, the Stage B authorization
record, and the final report.

The checker asserts the conclusion and the authorization invariants as well as
the digests, so a later silent change of verdict, a silent accuracy claim or a
silent removal of the interruption disclosure would be detected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
FREEZE_DIR = SIR / "results/slic_r4_final_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
RUNS = [SIR / "results/slic_r4_run_experimental",
        SIR / "results/slic_r4_run_experimental_2",
        SIR / "results/slic_r4_run_experimental_3"]
HISTORICAL_FREEZES = [
    SIR / "results/slic_r4_implementation_freeze_first_issue/FREEZE_MANIFEST.json",
    SIR / "results/slic_r4_implementation_freeze_second_issue/FREEZE_MANIFEST.json",
    SIR / "results/slic_r4_implementation_freeze_third_issue/FREEZE_MANIFEST.json",
    SIR / "results/slic_r4_implementation_freeze/FREEZE_MANIFEST.json",
]
REQUIRED_RUN_FILES = ["production_arm.json", "shadow_arm.json", "shadow_pass1.json",
                      "shadow_pass2.json", "shadow_pass3.json", "repeatability.json",
                      "non_interference.json", "null_frozen.json", "null_frozen.sha256",
                      "execution_log.json", "analysis.json"]

CONCLUSION = {
    "status": "CLOSED — R4 answered its scientific question within its defined scope",
    "verdict": "DISCOVERY_ONLY_NO_VALID_DERIVATION (identical in all three independent runs)",
    "H1_closure_maximal": "SUPPORTED",
    "H2_search_limitation": "NOT SUPPORTED",
    "endpoints": {"E1": True, "E2": True, "E3": True, "E4": True, "E5": True},
    "finding": (
        "under the specified rule set, premises, inference semantics and execution assumptions, "
        "production reaches its specified least fixed point; the investigated completeness "
        "obstacles are not explained by interrupted search"),
    "verified_additional_derivations": 0,
    "resource_limit_events": 0,
    "unselected_opportunity_prevalence": {"units": 36, "n": 150, "fraction": 0.24,
                                          "wilson95": [0.179, 0.314]},
    "what_the_prevalence_is_not": (
        "it is the prevalence of an OPERATIONALLY DEFINED OPPORTUNITY, not a recoverable-answer "
        "rate and not an accuracy improvement; the E2 count is zero"),
    "labels_read": False,
    "production_changes_made": False,
    "shadow_conclusions_promoted": 0,
    "successor_experiment_authorized": False,
    "tooling_interruption_disclosure": (
        "the first attempt at run 3 was terminated by the session tooling's 300-second ceiling, "
        "NOT by the instrument; the partial directory was removed and run 3 was repeated from "
        "scratch with the frozen instrument, and the partial artefacts were discarded, not "
        "analysed"),
    "implementation_freezes_retained": 4,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> Dict[str, Any]:
    sections: Dict[str, Any] = {}
    for index, run in enumerate(RUNS, start=1):
        entries = []
        for name in REQUIRED_RUN_FILES:
            path = run / name
            entries.append({"path": path.relative_to(SIR).as_posix(),
                            "sha256": sha256(path), "bytes": path.stat().st_size})
        sections[f"run_{index}_evidence"] = entries
    sections["historical_implementation_freezes"] = [
        {"path": path.relative_to(SIR).as_posix(),
         "sha256": sha256(path), "bytes": path.stat().st_size} for path in HISTORICAL_FREEZES]
    sections["proposal_and_authorization"] = [
        {"path": path.relative_to(SIR).as_posix(),
         "sha256": sha256(path), "bytes": path.stat().st_size}
        for path in [
            SIR / "results/slic_r4_protocol/PREREGISTRATION.json",
            SIR / "results/slic_r4_protocol/POPULATIONS.json",
            SIR / "results/slic_r4_protocol/PROVENANCE.json",
            SIR / "authorization/slic_r4_stage_b_execution_2026-11-25.json",
            SIR / "authorization/slic_r4_implementation_2026-11-25.json",
        ]]
    sections["closing_documents"] = [
        {"path": path.relative_to(SIR).as_posix(),
         "sha256": sha256(path), "bytes": path.stat().st_size}
        for path in [
            SIR / "docs/SLIC_R4_FINAL_REPORT.md",
            SIR / "docs/SLIC_R4_EXECUTION_REPORT.md",
            SIR / "docs/SLIC_R4_STAGE_B_CORRECTION_1.md",
            SIR / "docs/SLIC_R4_STAGE_B_CORRECTION_2.md",
        ]]
    return {
        "schema": "slic-r4-final-freeze-v1",
        "protocol_version": "slic-r4-v1",
        "frozen_on": "2026-11-25",
        "status": "R4 CLOSED - the completed experimental baseline",
        "conclusion": CONCLUSION,
        "sections": sections,
        "counts": {name: len(entries) for name, entries in sections.items()},
    }


def check() -> int:
    if not MANIFEST.exists():
        print("REFUSED freeze_manifest_absent")
        return 2
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures: List[str] = []
    checked = 0
    for name, entries in manifest["sections"].items():
        for entry in entries:
            path = SIR / entry["path"]
            if not path.exists():
                failures.append(f"{name}: missing {entry['path']}")
                continue
            actual = sha256(path)
            checked += 1
            if actual != entry["sha256"]:
                failures.append(f"{name}: digest drift {entry['path']}")
    conclusion = manifest.get("conclusion", {})
    if conclusion.get("H1_closure_maximal") != "SUPPORTED":
        failures.append("the recorded H1 verdict changed")
    if conclusion.get("H2_search_limitation") != "NOT SUPPORTED":
        failures.append("the recorded H2 verdict changed")
    if conclusion.get("verified_additional_derivations") != 0:
        failures.append("an additional derivation was silently added")
    if conclusion.get("resource_limit_events") != 0:
        failures.append("the recorded resource-limit count changed")
    if conclusion.get("labels_read") is not False:
        failures.append("labels are now recorded as read")
    if conclusion.get("production_changes_made") is not False:
        failures.append("a production change is now recorded")
    if conclusion.get("shadow_conclusions_promoted") != 0:
        failures.append("a shadow conclusion is now recorded as promoted")
    if conclusion.get("successor_experiment_authorized") is not False:
        failures.append("a successor experiment is now recorded as authorized")
    if conclusion.get("implementation_freezes_retained") != 4:
        failures.append("the historical implementation freezes are no longer all retained")
    if "tooling" not in (conclusion.get("tooling_interruption_disclosure") or ""):
        failures.append("the tooling-interruption disclosure was removed")
    # every historical freeze must still exist
    for path in HISTORICAL_FREEZES:
        if not path.exists():
            failures.append(f"a historical freeze was removed: {path.name} in {path.parent.name}")
    # the R3 baseline must still pass
    run = subprocess.run([sys.executable, str(SIR / "scripts/slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    if run.returncode != 0:
        failures.append("the frozen R1-R3 baseline no longer passes its own freeze check")
    # the final report must still carry the verdict and the disclosure
    final_report = SIR / "docs/SLIC_R4_FINAL_REPORT.md"
    if final_report.exists():
        text = final_report.read_text(encoding="utf-8")
        if "R4 IS CLOSED" not in text:
            failures.append("the final report no longer records R4 as closed")
        if "300-second ceiling" not in text:
            failures.append("the final report no longer carries the interruption disclosure")
    print(f"  R4_FINAL_FREEZE checked {checked} artefacts across {len(manifest['sections'])} sections")
    if failures:
        print("  FAIL  R4 final freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R4 FINAL FREEZE INTACT - all three runs, all four implementation freezes, the "
          "proposal package, the Stage B authorization and the final report are byte-identical; "
          "the verdict, the zero counts and the interruption disclosure are unchanged")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        FREEZE_DIR.mkdir(parents=True, exist_ok=True)
        manifest = build()
        MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"R4 final freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {sum(manifest['counts'].values())} across "
              f"{len(manifest['sections'])} sections")
        for name, count in manifest["counts"].items():
            print(f"    {name}: {count}")
        return 0
    if args.check:
        return check()
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
