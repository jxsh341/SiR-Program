"""SLIC-R5 proposal freeze: generate and verify the frozen proposal package.

    python scripts/slic_r5_freeze_check.py --write
    python scripts/slic_r5_freeze_check.py --check

R5's proposal package authorizes NOTHING. The checker asserts, in addition to
the digests, that:
  - no admission pathway, executor or analyser exists yet;
  - no R5 experimental evidence directory exists;
  - the preregistration's authorization flags are all false;
  - the preregistration's thresholds and verdict precedence are unchanged;
  - the R4 closure baseline still passes its own final freeze check.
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
FREEZE_DIR = SIR / "results/slic_r5_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
PROTOCOL_DIR = SIR / "results/slic_r5_protocol"

PROPOSAL_ARTEFACTS = [
    "docs/SLIC_R5_PROPOSAL.md",
    "docs/SLIC_R5_STAGE_A_AUTHORIZATION_TEMPLATE.json",
    "prototypes/reasoning/slic_r5_protocol.py",
    "scripts/slic_r5_generate_protocol.py",
    "scripts/slic_r5_freeze_check.py",
    "results/slic_r5_protocol/PREREGISTRATION.json",
    "results/slic_r5_protocol/POPULATIONS.json",
    "results/slic_r5_protocol/PROVENANCE.json",
]
# paths that MUST NOT exist yet: R5 is a proposal, and an implemented admission
# pathway under an unauthorized proposal would be an unrecorded capability.
FORBIDDEN_PATHS = [
    "prototypes/reasoning/slic_r5_admission.py",
    "prototypes/reasoning/slic_r5_executor.py",
    "prototypes/reasoning/slic_r5_analyser.py",
    "scripts/slic_r5_execute.py",
    "scripts/slic_r5_analyse.py",
    "results/slic_r5_run",
    "results/slic_r5_run_2",
    "results/slic_r5_run_3",
    "results/slic_r5_run_validation",
    "results/slic_r5_implementation",
    "results/slic_r5_implementation_freeze",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build() -> Dict[str, Any]:
    entries = []
    for rel in PROPOSAL_ARTEFACTS:
        path = SIR / rel
        entries.append({"path": rel, "sha256": sha256(path), "bytes": path.stat().st_size})
    prereg = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    return {
        "schema": "slic-r5-freeze-v1",
        "protocol_version": "slic-r5-v1",
        "frozen_on": "2026-11-25",
        "status": "R5 PROPOSAL FROZEN - authorizes nothing",
        "authorization": {
            "implementation_authorized": False,
            "execution_authorized": False,
            "label_access_authorized": False,
            "production_change_authorized": False,
            "inference_semantics_change_authorized": False,
            "successor_experiment_authorized": False,
        },
        "research_question": prereg["r4_evidence_boundary"]["research_question"],
        "gates": prereg["gate_order"],
        "hypotheses": sorted(prereg["hypotheses"]),
        "thresholds": prereg["thresholds"],
        "verdict_order": prereg["verdict_order"],
        "artefacts": entries,
        "counts": {"artefacts": len(entries)},
    }


def check() -> int:
    if not MANIFEST.exists():
        print("REFUSED freeze_manifest_absent")
        return 2
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures: List[str] = []
    checked = 0
    for entry in manifest["artefacts"]:
        path = SIR / entry["path"]
        if not path.exists():
            failures.append(f"missing {entry['path']}")
            continue
        checked += 1
        if sha256(path) != entry["sha256"]:
            failures.append(f"digest drift {entry['path']}")
    # the proposal must still authorize nothing
    for key, value in manifest["authorization"].items():
        if value is not False:
            failures.append(f"the frozen authorization flag {key} is no longer false")
    prereg = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    for key in ("implementation_authorized", "execution_authorized", "experiment_execution_authorized",
                "experimental_execution_authorized", "label_access_authorized",
                "production_change_authorized", "inference_semantics_change_authorized",
                "successor_experiment_authorized"):
        if prereg["authorization"].get(key) is not False:
            failures.append(f"the preregistration's {key} is no longer false")
    if prereg["authorization"].get("approved_by") is not None:
        failures.append("the preregistration names an approver")
    if prereg["thresholds"] != manifest["thresholds"]:
        failures.append("the preregistered thresholds changed")
    if prereg["verdict_order"] != manifest["verdict_order"]:
        failures.append("the verdict precedence changed")
    if prereg["gate_order"] != manifest["gates"]:
        failures.append("the gate set or order changed")
    if sorted(prereg["hypotheses"]) != manifest["hypotheses"]:
        failures.append("the hypothesis set changed")
    # nothing may be implemented or executed under an unauthorized proposal
    for rel in FORBIDDEN_PATHS:
        if (SIR / rel).exists():
            failures.append(f"an R5 implementation or evidence path exists under an unauthorized proposal: {rel}")
    # the R4 closure baseline must still pass
    run = subprocess.run([sys.executable, str(SIR / "scripts/slic_r4_final_freeze_check.py"), "--check"],
                         capture_output=True, text=True, cwd=SIR)
    if run.returncode != 0:
        failures.append("the R4 closure baseline no longer passes its own final freeze check")
    print(f"  R5_FREEZE checked {checked} artefacts")
    if failures:
        print("  FAIL  R5 proposal freeze:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  R5 PROPOSAL FREEZE INTACT - the package is byte-identical, it authorizes nothing, "
          "no admission pathway or experimental evidence exists, and the R4 closure baseline still passes")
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
        print(f"R5 proposal freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {len(manifest['artefacts'])}")
        return 0
    if args.check:
        return check()
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
