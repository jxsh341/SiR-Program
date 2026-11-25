"""SLIC-R3 freeze: generate and verify the freeze manifest.

R3 is complete as an authorized, reproducible diagnostic experiment. This script
records exactly what that means, as a set of digests that can be re-verified at
any time, together with the authorization status of each evidence set.

  --write    (re)generate results/slic_r3_freeze/FREEZE_MANIFEST.json
  --check    verify the existing manifest and report PASS/FAIL

The manifest covers the protocol package, the implementation modules, BOTH
evidence sets and both authorization records. It deliberately does not cover
the narrative documents, so the freeze does not depend on prose.

The original run's authorization status is recorded as UNRESOLVED and the repeat's
as authorized; the checker asserts both, so a later silent re-grant or a silent
status change is detected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
FREEZE_DIR = SIR / "results/slic_r3_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
ORIGINAL = SIR / "results/slic_r3_run"
REPEAT = SIR / "results/slic_r3_run_authorized"

# what the freeze asserts about the experiment itself
CONCLUSION = {
    "status": "COMPLETE — an authorized, reproducible diagnostic experiment",
    "authorized_repeat": {
        "authorization": "authorization/slic_r3_reauthorization_2026-11-25.json",
        "decision": "D24",
        "verdict": "COMPLETENESS_OBSTACLES_CHARACTERIZED",
        "endpoints": {"Q1": True, "Q2": True, "Q3": True, "Q4": True,
                      "Q5": True, "Q6": True, "Q7": True},
    },
    "original_run": {
        "authorization_status": "UNRESOLVED",
        "note": ("the D24 repeat does NOT retroactively authorize the original run; its evidence is "
                 "retained byte-identical as an authorization-unresolved diagnostic"),
    },
    "scientific_conclusion": (
        "Within this investigated population and taxonomy, SLIC's observed completeness obstacles "
        "were concentrated in candidate-route availability (NO_INFERENCE_ROUTE, 15) and polarity "
        "asymmetry (POLARITY_ASYMMETRY, 20), rather than in observed rule-satisfaction "
        "(RULE_BODIES_UNSATISFIED, 0) or chain-construction (CHAIN_CONSTRUCTION, 0) failures."),
    "what_the_zero_counts_mean": (
        "The zero counts are meaningful WITHIN this population and taxonomy. They do NOT establish "
        "that those failure mechanisms cannot occur elsewhere."),
    "selected_population_versus_prevalence": (
        "Group A was selected as the negated failures whose complement has candidate rules, so "
        "POLARITY_ASYMMETRY there is guaranteed by the selection criterion. The result VALIDATES the "
        "classification; it does NOT establish the prevalence of polarity asymmetry in an unselected "
        "population."),
    "what_is_not_established": [
        "that 28.2% of the population is a recoverable accuracy improvement",
        "that complementary inference would successfully derive the missing conclusions",
        "that production reasoning should change",
        "that R1's conservative soundness would survive a new inference mechanism",
        "unified SiR cognition or a general reasoning capability",
    ],
    "counterfactual_status": (
        "DIAGNOSTIC UPPER BOUND ONLY: 20 of 71 units (28.2%) would carry a different judgment if the "
        "blocking premises were available. Nothing was applied and no mechanism was changed."),
    "production_changes_made": False,
    "successor_experiment_authorized": False,
}

SECTIONS: Dict[str, List[Path]] = {
    "protocol_package": [
        SIR / "results/slic_r3_protocol/PREREGISTRATION.json",
        SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json",
        SIR / "results/slic_r3_protocol/PROVENANCE.json",
    ],
    "implementation_modules": [
        SIR / "scripts/slic_r3_execute.py",
        SIR / "scripts/slic_r3_analyze.py",
        SIR / "scripts/slic_r3_generate_protocol.py",
        SIR / "scripts/slic_r3_validate.py",
        SIR / "scripts/slic_r3_repeat_reproducibility.py",
        SIR / "prototypes/reasoning/slic_r3_harness.py",
        SIR / "prototypes/reasoning/slic_r3_polarity.py",
        SIR / "prototypes/reasoning/slic_r2_diagnostics.py",
        SIR / "prototypes/reasoning/slic_r2_harness.py",
    ],
    "original_run_evidence_UNRESOLVED": sorted(p for p in ORIGINAL.iterdir() if p.is_file()),
    "repeat_run_evidence_AUTHORIZED": sorted(p for p in REPEAT.iterdir() if p.is_file()),
    "authorization_records": [
        SIR / "authorization/slic_r3_execution_authorization_2026-11-25.json",
        SIR / "authorization/slic_r3_reauthorization_2026-11-25.json",
    ],
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> Dict[str, Any]:
    sections: Dict[str, Any] = {}
    for name, paths in SECTIONS.items():
        entries = []
        for path in paths:
            entries.append({"path": str(path.relative_to(SIR)).replace("\\", "/"),
                            "sha256": sha256(path), "bytes": path.stat().st_size})
        sections[name] = entries
    return {
        "schema": "slic-r3-freeze-v1",
        "protocol_version": "slic-r3-v1",
        "frozen_on": "2026-11-25",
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
    # the authorization statuses must be exactly as frozen
    status_path = ORIGINAL / "AUTHORIZATION_STATUS.json"
    if status_path.exists():
        status = json.loads(status_path.read_text(encoding="utf-8"))
        if status.get("authorization_status") != "UNRESOLVED":
            failures.append(f"original run authorization_status is "
                            f"{status.get('authorization_status')!r}, expected 'UNRESOLVED'")
    else:
        failures.append("original run: AUTHORIZATION_STATUS.json missing")
    repeat_auth = SIR / "authorization/slic_r3_reauthorization_2026-11-25.json"
    if repeat_auth.exists():
        record = json.loads(repeat_auth.read_text(encoding="utf-8"))
        if record.get("experiment_execution_authorized") is not True:
            failures.append("the D24 repeat authorization is not marked authorized")
    else:
        failures.append("the D24 repeat authorization record is missing")
    conclusion = manifest.get("conclusion", {})
    if conclusion.get("production_changes_made") is not False:
        failures.append("the freeze asserts production changes were made")
    if conclusion.get("successor_experiment_authorized") is not False:
        failures.append("the freeze asserts the successor experiment is authorized")
    print(f"  R3_FREEZE checked {checked} artefacts across "
          f"{len(manifest['sections'])} sections")
    if failures:
        print("  FAIL  R3 freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R3 FREEZE INTACT — protocol, modules, both evidence sets and both "
          "authorization records are byte-identical; the original run's status is still "
          "UNRESOLVED and the repeat is still authorized")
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
        print(f"R3 freeze manifest written: {MANIFEST}")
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
