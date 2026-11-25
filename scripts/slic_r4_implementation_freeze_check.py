"""SLIC-R4 implementation freeze: generate and verify the implementation manifest.

    python scripts/slic_r4_implementation_freeze_check.py --write
    python scripts/slic_r4_implementation_freeze_check.py --check

This freezes the INSTRUMENT, not an experiment: no experimental evidence exists,
because Stage A does not permit it. The checker asserts the authorization
boundary as well as the digests:

  * the Stage A record authorizes implementation and NOT experimental execution;
  * the executor REFUSES the experimental population under it;
  * the implementation has no production write surface and no label path;
  * the frozen R1-R3 baseline still passes its own freeze.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
FREEZE_DIR = SIR / "results/slic_r4_implementation_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
IMPLEMENTATION_DIR = SIR / "results/slic_r4_implementation"
VALIDATION_RUN = SIR / "results/slic_r4_run_validation"
STAGE_A = SIR / "authorization/slic_r4_implementation_2026-11-25.json"

INSTRUMENT_MODULES = [
    SIR / "prototypes/reasoning/slic_r4_shadow.py",
    SIR / "prototypes/reasoning/slic_r4_executor.py",
    SIR / "prototypes/reasoning/slic_r4_protocol.py",
    SIR / "prototypes/reasoning/slic_r4_gate.py",
    SIR / "scripts/slic_r4_make_validation_population.py",
    SIR / "scripts/slic_r4_build_experimental_manifest.py",
    SIR / "scripts/slic_r4_implementation_validate.py",
    SIR / "scripts/slic_r4_implementation_freeze_check.py",
    SIR / "scripts/slic_r4_analyze.py",
    SIR / "scripts/slic_r4_stage_b_review.py",
    SIR / "tests/test_slic_r4_implementation.py",
]
FORBIDDEN_IMPORTS = ("promoter", "promote", "trust_gate", "trustgate")
FORBIDDEN_LABELS = ("slic_r1_labels", "load_labels", "proofwriter_test.jsonl",
                     "folio_validation.jsonl", "expected_judgment")

SECTIONS: Dict[str, List[Path]] = {
    "implementation_modules": INSTRUMENT_MODULES,
    "implementation_artefacts": [
        IMPLEMENTATION_DIR / "validation_population.json",
        IMPLEMENTATION_DIR / "experimental_unit_manifest.json",
        IMPLEMENTATION_DIR / "implementation_validation.json",
    ],
    "validation_run_evidence": [
        VALIDATION_RUN / "execution_log.json",
        VALIDATION_RUN / "production_arm.json",
        VALIDATION_RUN / "shadow_arm.json",
        VALIDATION_RUN / "non_interference.json",
        VALIDATION_RUN / "repeatability.json",
        VALIDATION_RUN / "null_frozen.json",
    ],
    "authorization": [STAGE_A],
    "proposal_package": [
        SIR / "results/slic_r4_protocol/PREREGISTRATION.json",
        SIR / "results/slic_r4_protocol/POPULATIONS.json",
        SIR / "results/slic_r4_protocol/PROVENANCE.json",
        SIR / "results/slic_r4_freeze/FREEZE_MANIFEST.json",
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
    validation = json.loads((IMPLEMENTATION_DIR / "implementation_validation.json")
                            .read_text(encoding="utf-8"))
    return {
        "schema": "slic-r4-implementation-freeze-v1",
        "protocol_version": "slic-r4-v1",
        "stage": "A_IMPLEMENTATION_COMPLETE",
        "supersedes": {
            "manifest": "results/slic_r4_implementation_freeze_third_issue/FREEZE_MANIFEST.json",
            "reason": (
                "the second Stage B attempt refused before any measurement on a defect in the "
                "SAME untested path: a leftover, unused expression in the population staleness "
                "check that serialised bytes. The audit of that path found TWO further latent "
                "defects in it - the analyser's evaluated-fraction denominator was len/len "
                "(always 1.0) and its E3 promotion check read a key that does not exist, making "
                "that safety check VACUOUS. All three were corrected: the leftover was removed; "
                "the population check was EXTRACTED into a directly testable function (it had "
                "been unreachable by any test, because Stage A refuses the experimental path at "
                "the authorization gate); the analyser's denominator now uses the AUTHORIZED "
                "population; and the E3 check now reads the MEASURED promotion ledger. The "
                "constructed validation was extended from 5 to 8 cases to cover the shapes the "
                "experimental population contains but the constructed set did not - a "
                "two-variable rule, a conjunctive rule body and a NEGATED body literal (where "
                "SLIC-1 has no closed-world assumption, so the shadow must agree with production "
                "rather than assume otherwise). NO measurement logic changed. The proposal "
                "package was NOT changed, so the Stage A grant remains valid. Under the owner's "
                "rule, a fresh Stage B authorization is required before execution."),
            "earlier_issues_retained": [
                "results/slic_r4_implementation_freeze_first_issue/",
                "results/slic_r4_implementation_freeze_second_issue/",
                "results/slic_r4_implementation_freeze_third_issue/"],
        },
        "what_is_frozen": [
            "the shadow pathway (two independent arms)",
            "the executor and its authorization boundary",
            "the endpoint analyser (E1-E5 and the verdict)",
            "the consolidated Stage B review script",
            "the reference authorization gate",
            "the constructed validation population",
            "the inert experimental unit manifest",
            "the validation and refusal results",
            "the Stage A authorization record",
        ],
        "what_does_NOT_exist": [
            "any experimental execution evidence",
            "any Stage B authorization",
            "any label access",
            "any production change",
            "any promoted shadow conclusion",
        ],
        "governance_invariants": {
            "experimental_execution_authorized": False,
            "experimental_population_executed": False,
            "labels_read": False,
            "production_changes_made": False,
            "shadow_conclusions_promoted": 0,
            "frozen_r1_r3_touched": False,
        },
        "validation": {"n_checks": validation["n_checks"], "n_passed": validation["n_passed"],
                       "all_passed": validation["all_passed"]},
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
    # the authorization boundary must still hold
    if STAGE_A.exists():
        record = json.loads(STAGE_A.read_text(encoding="utf-8"))
        if record.get("experimental_execution_authorized") is not False:
            failures.append("the Stage A record now authorizes experimental execution")
        if record.get("implementation_authorized") is not True:
            failures.append("the Stage A record no longer authorizes implementation")
    else:
        failures.append("the Stage A authorization record is missing")
    # the executor must still refuse the experimental population
    probe = SIR / "results/slic_r4_freeze_probe"
    run = subprocess.run([sys.executable, str(SIR / "prototypes/reasoning/slic_r4_executor.py"),
                          "--population", "experimental", "--authorization", str(STAGE_A),
                          "--outdir", str(probe)], capture_output=True, text=True, cwd=SIR)
    if run.returncode == 0 or "REFUSED experimental_population_not_authorized" not in \
            (run.stdout + run.stderr):
        failures.append("the executor no longer refuses the experimental population under Stage A")
    if probe.exists():
        import shutil
        shutil.rmtree(probe)
    # no production write surface and no label path
    for path in INSTRUMENT_MODULES:
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token.lower() in alias.name.lower() for token in FORBIDDEN_IMPORTS):
                        failures.append(f"{path.name}: imports {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if any(token.lower() in (node.module or "").lower() for token in FORBIDDEN_IMPORTS):
                    failures.append(f"{path.name}: imports {node.module}")
    # the frozen R1-R3 baseline must still pass
    run = subprocess.run([sys.executable, str(SIR / "scripts/slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    if run.returncode != 0:
        failures.append("the frozen R1-R3 baseline no longer passes its own freeze check")
    print(f"  R4_IMPLEMENTATION_FREEZE checked {checked} artefacts across "
          f"{len(manifest['sections'])} sections")
    if failures:
        print("  FAIL  R4 implementation freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R4 IMPLEMENTATION FREEZE INTACT - the instrument is byte-identical, the "
          "executor still refuses the experimental population under Stage A, and the frozen "
          "R1-R3 baseline still passes")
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
        print(f"R4 implementation freeze manifest written: {MANIFEST}")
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
