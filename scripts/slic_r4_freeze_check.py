"""SLIC-R4 proposal freeze: generate and verify the freeze manifest.

    python scripts/slic_r4_freeze_check.py --write    # write the manifest
    python scripts/slic_r4_freeze_check.py --check    # verify it

The manifest freezes the PROPOSAL PACKAGE - not an experiment, because none
exists. It covers the frozen protocol files, the proposal modules, the
validation output, the governance documents and the upstream frozen artefacts
R4 depends on.

The checker additionally asserts the governance invariants that matter:
  * the proposal authorizes nothing (the preregistration's authority flag is
    false and the authorization template's flag is false);
  * no shadow pathway has been implemented (the proposal modules import no
    proof kernel and define no inference entry point);
  * the frozen R1-R3 baseline still passes its own freeze check.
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
FREEZE_DIR = SIR / "results/slic_r4_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
PROTOCOL_DIR = SIR / "results/slic_r4_protocol"

PROPOSAL_MODULES = [
    SIR / "prototypes/reasoning/slic_r4_protocol.py",
    SIR / "prototypes/reasoning/slic_r4_gate.py",
    SIR / "scripts/slic_r4_generate_protocol.py",
    SIR / "scripts/slic_r4_validate.py",
    SIR / "scripts/slic_r4_freeze_check.py",
    SIR / "tests/test_slic_r4.py",
]

BANNED_IMPORTS = ("src.m1.slic.kernel", "slic_r1_harness", "slic_r2_harness",
                  "slic_r3_harness", "slic_r3_polarity", "slic_r2_diagnostics")
BANNED_FUNCTIONS = {"evaluate", "derive", "forward_chain", "backward_chain", "run_pass",
                    "run_diagnostic", "run_polarity_diagnostic", "closure"}

SECTIONS: Dict[str, List[Path]] = {
    "proposal_package": [
        PROTOCOL_DIR / "PREREGISTRATION.json",
        PROTOCOL_DIR / "POPULATIONS.json",
        PROTOCOL_DIR / "PROVENANCE.json",
    ],
    "proposal_modules": PROPOSAL_MODULES,
    "proposal_validation": [SIR / "results/slic_r4_proposal_validation/validation.json"],
    "governance": [
        SIR / "docs/SLIC_R4_PROTOCOL.md",
        SIR / "docs/SLIC_R4_EXECUTION_AUTHORIZATION_TEMPLATE.json",
    ],
    "upstream_frozen_artefacts": [
        SIR / "results/slic_r1_protocol/PREREGISTRATION.json",
        SIR / "results/slic_r3_protocol/PREREGISTRATION.json",
        SIR / "results/slic_r3_protocol/UNIT_MANIFEST.json",
        SIR / "results/slic_r3_run_authorized/diagnostics_pass1.json",
        SIR / "results/slic_r3_freeze/FREEZE_MANIFEST.json",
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
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    return {
        "schema": "slic-r4-proposal-freeze-v1",
        "protocol_version": "slic-r4-v1",
        "frozen_on": "2026-11-25",
        "status": ("PROPOSAL PACKAGE FROZEN FOR REVIEW - NOT AUTHORIZED, NOT IMPLEMENTED, NOT "
                   "EXECUTED"),
        "what_is_frozen": [
            "the protocol and preregistration", "the population definitions and selection rule",
            "the three non-negotiable gates and their verdict precedence",
            "the shadow pathway's allowed and forbidden operations",
            "the non-interference declarations", "the endpoints and the hypotheses",
            "the reference authorization gate and its refusal semantics",
            "the validation suite and its results",
        ],
        "what_is_NOT_frozen_because_it_does_not_exist": [
            "any shadow-pathway implementation", "any executor", "any R4 execution evidence",
            "any authorization record for R4", "any production change",
        ],
        "populations": {"n_units": populations["n_units"],
                        "groups": {k: v["n"] for k, v in populations["groups"].items()}},
        "governance_invariants": {
            "proposal_authorizes_execution": False,
            "shadow_pathway_implemented": False,
            "labels_read": False,
            "production_changes_made": False,
            "frozen_r1_r3_touched": False,
        },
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
    # governance invariants
    prereg_path = PROTOCOL_DIR / "PREREGISTRATION.json"
    if prereg_path.exists():
        prereg = json.loads(prereg_path.read_text(encoding="utf-8"))
        if prereg["authority"]["this_protocol_authorizes_execution"] is not False:
            failures.append("the proposal now authorizes execution")
        if prereg["label_policy"]["labels_read"] is not False:
            failures.append("the proposal now reads labels")
    else:
        failures.append("the proposal preregistration is missing")
    template = SIR / "docs/SLIC_R4_EXECUTION_AUTHORIZATION_TEMPLATE.json"
    if template.exists():
        record = json.loads(template.read_text(encoding="utf-8"))
        if record.get("experiment_execution_authorized") is not False:
            failures.append("the authorization template is no longer inert")
    else:
        failures.append("the authorization template is missing")
    # no shadow pathway may have been implemented
    for path in PROPOSAL_MODULES:
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(token in alias.name for token in BANNED_IMPORTS):
                        failures.append(f"{path.name}: imports {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if any(token in (node.module or "") for token in BANNED_IMPORTS):
                    failures.append(f"{path.name}: imports {node.module}")
            elif isinstance(node, ast.FunctionDef):
                if node.name in BANNED_FUNCTIONS:
                    failures.append(f"{path.name}: defines {node.name}")
    # the R3 baseline must still be intact
    run = subprocess.run([sys.executable, str(SIR / "scripts/slic_r3_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    if run.returncode != 0:
        failures.append("the frozen R3 baseline no longer passes its own freeze check")
    print(f"  R4_FREEZE checked {checked} artefacts across {len(manifest['sections'])} sections")
    if failures:
        print("  FAIL  R4 proposal freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R4 PROPOSAL FREEZE INTACT — the package is byte-identical, it authorizes "
          "nothing, no shadow pathway is implemented, and the frozen R1-R3 baseline still passes")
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
        print(f"R4 proposal freeze manifest written: {MANIFEST}")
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
