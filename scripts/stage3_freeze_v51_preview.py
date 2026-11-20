"""V5.1 — the FREEZE PACKAGE PREVIEW (the draft manifest).

This script computes the EXACT pin set and the EXACT hashes that
``scripts/stage3_freeze_v51.py`` would write, and writes them to
``results/m1_stage3_v51/FROZEN_PROTOCOL_MANIFEST.DRAFT.json``.

IT DOES NOT FREEZE.  It does not write ``FROZEN_PROTOCOL_MANIFEST.json``, and
it does not touch the execution directory.  The owner has not authorized the
freeze; this exists so the owner can inspect the actual package -- the real
file names and the real hashes -- and make a separate freeze decision.

The freezer's own ``freeze()`` is what actually freezes, and it is run only
on the owner's word.

Usage:  python scripts/stage3_freeze_v51_preview.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
V51 = ROOT / "results" / "m1_stage3_v51"
DRAFT_PATH = V51 / "FROZEN_PROTOCOL_MANIFEST.DRAFT.json"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from scripts.stage3_freeze_v51 import (  # noqa: E402
        V5_CHANGED,
        V5_DOCS,
        build_pin_set,
        check_gates,
        check_no_execution_dir,
        check_v4_package_intact,
        check_v5_evidence,
        check_v5_package_intact,
    )

    print("=" * 96)
    print("V5.1 FREEZE PACKAGE PREVIEW -- the draft manifest (NOT a freeze)")
    print("=" * 96)

    # ---- the preconditions, exactly as the freezer checks them ------------
    ok, msg = check_gates()
    print(f"   gates                : {'OK ' if ok else 'FAIL'}  {msg}")
    ok5, msg5 = check_v5_package_intact()
    print(f"   V5 package intact    : {'OK ' if ok5 else 'FAIL'}  {msg5}")
    ok4, msg4 = check_v4_package_intact()
    print(f"   V4 package intact    : {'OK ' if ok4 else 'FAIL'}  {msg4}")
    oke, msge, v5ev = check_v5_evidence()
    print(f"   V5 evidence intact   : {'OK ' if oke else 'FAIL'}  {msge}")
    okx, msgx = check_no_execution_dir()
    print(f"   no execution dir     : {'OK ' if okx else 'FAIL'}  {msgx}")
    if not all([ok, ok5, ok4, oke, okx]):
        print()
        print("   REFUSED: a precondition failed; the package cannot be previewed.")
        return 1

    pinned = build_pin_set()
    missing = [p for p in pinned if not (ROOT / p).exists()]
    if missing:
        print(f"   REFUSED: pinned files are missing: {missing}")
        return 1

    hashes: Dict[str, str] = {p: sha256_file(ROOT / p) for p in pinned}

    payload = {
        "protocol_id": "M1-STAGE3-V51",
        "protocol_version": "5.1.0",
        "status": "DRAFT -- NOT FROZEN",
        "note": (
            "This is the DRAFT manifest: the exact pin set and hashes that "
            "scripts/stage3_freeze_v51.py would write. It is NOT the frozen "
            "manifest. The frozen manifest does not exist, and "
            "execution_authorized remains false. The owner has not authorized "
            "the freeze."),
        # NOTE: no timestamp.  The draft must be REPRODUCIBLE: the review
        # document is pinned inside it, so a changing field would make the
        # package's own hash unstable.  The freeze itself -- which is the
        # authoritative act -- does carry its timestamp.
        "generated_by": "scripts/stage3_freeze_v51_preview.py (reproducible: no timestamp)",
        "execution_authorized": False,
        "authorization_note": (
            "This package carries execution_authorized=false. Execution requires a "
            "SEPARATE external authorization record bound to the frozen hashes. "
            "NEVER flip this flag to true -- the external record alone carries "
            "execution authority."),
        "frozen_parameters": {"readback_delay": 6, "r_sense": 1, "recovery_step_budget": 40},
        "gates": {
            "mandatory": True,
            "count": 7,
            "ids": ["G1", "G2", "G3", "G4", "G5", "G6", "G7"],
            "result_file": "results/m1_stage3_v51/gates.json",
            "status": "ALL_GATES_PASS",
            "g7_note": (
                "G7 exercises the PRODUCTION runner on the REAL arm 'e2e-md' with a "
                "calibration seed. It establishes that the experiment CAN test the "
                "hypothesis, not that the hypothesis is true."),
        },
        "predecessor_evidence_by_hash": v5ev,
        "v5_classification": (
            "authorized execution, IMPLEMENTATION FAILURE, no scientific hypothesis "
            "tested. The V5 evidence is immutable and is never merged with V5.1's."),
        "n_pinned": len(pinned),
        "pinned_file_sha256": hashes,
    }

    # the five hashes the owner's authorization record must bind
    key = {
        "runner": "src/m1/stage3_matrix_v51.py",
        "coordinator": "src/m1/v51_coordinator.py",
        "adapter": "src/m1/v51_als.py",
        "parameters": "src/m1/v51_parameters.py",
        "task": "src/m1/v51_task.py",
        "gates_script": "scripts/v51_gates.py",
        "executor": "scripts/v51_execute.py",
        "freezer": "scripts/stage3_freeze_v51.py",
        "preregistration": "results/m1_stage3_v51/preregistration.json",
        "seed_manifest": "results/m1_stage3_v51/seed_manifest.json",
        "gate_results": "results/m1_stage3_v51/gates.json",
        "validation_report": "results/m1_stage3_v51/validation_report.json",
    }
    payload["authorization_binding_targets"] = {
        k: {"path": v, "sha256": hashes.get(v)} for k, v in key.items()
    }

    V51.mkdir(parents=True, exist_ok=True)
    DRAFT_PATH.write_text(json.dumps(payload, indent=1))
    print()
    print(f"   pinned files         : {len(pinned)}")
    print(f"   -> {DRAFT_PATH}")
    print(f"   DRAFT manifest sha256: {sha256_file(DRAFT_PATH)}")
    print()
    print("   NOTE: this is a DRAFT. scripts/stage3_freeze_v51.py was NOT run and")
    print("         FROZEN_PROTOCOL_MANIFEST.json does NOT exist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
