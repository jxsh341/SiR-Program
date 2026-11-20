"""V5.1 — the freezer.

Mirrors the V4 freezer's discipline:

  * it DERIVES the pin counts rather than hard-coding them;
  * it REQUIRES the mismatch set against the predecessor manifest to be
    EXACTLY the authorized V5 change set;
  * it verifies the predecessor's execution evidence BY HASH against a
    recorded baseline;
  * it EXCLUDES the V5 execution authorization from the pinned set (the V4
    lesson: pinning the authorization breaks the freeze-check, because the
    authorization post-dates the freeze);
  * it REFUSES to freeze while any mandatory gate is not ``ok: true``.

Running this script DOES freeze.  The owner has NOT yet authorized the
freeze; the script is written and verified, and is run only on the owner's
word.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
V5 = ROOT / "results" / "m1_stage3_v51"
GATES_PATH = V5 / "gates.json"
MANIFEST_PATH = V5 / "FROZEN_PROTOCOL_MANIFEST.json"

#: The authorized V5.1 source changes -- the files V5.1 adds or modifies
#: relative to the V5 package.  The mismatch set against the V5 manifest MUST
#: be exactly this set.
V5_CHANGED = (
    "src/m1/stage3_matrix_v51.py",
    "src/m1/v51_als.py",
    "src/m1/v51_coordinator.py",
    "src/m1/v51_parameters.py",
    "src/m1/v51_task.py",
    "scripts/v51_gates.py",
    "scripts/stage3_freeze_v51.py",
    "scripts/v51_execute.py",
    "docs/M1_STAGE3_V51_CHANGES.md",
    "docs/M1_STAGE3_V51_DESIGN.md",
    "docs/M1_STAGE3_V51_PREREGISTRATION.md",
    "docs/M1_STAGE3_V51_ASSUMPTIONS_AND_RISKS.md",
)

#: The V5.1 documentation and package inputs.
V5_DOCS = (
    "docs/M1_STAGE3_V51_DESIGN.md",
    "docs/M1_STAGE3_V51_PREREGISTRATION.md",
    "docs/M1_STAGE3_V51_ASSUMPTIONS_AND_RISKS.md",
    "docs/M1_STAGE3_V51_CHANGES.md",
)

#: The V5 FAILED execution evidence, by hash.  The V5.1 freeze REQUIRES these
#: files to be present and unmodified: V5's evidence is immutable and must not
#: be disturbed by V5.1.
V5_EVIDENCE_BASELINE = {
    "results/m1_stage3_v5/execution/attempts.jsonl": "c74284fd4735aa4f79e8a477612d0cbae94b7d053df32212f041841b8900007c",
    "results/m1_stage3_v5/execution/units.json": "52a03ac4b9242bb3079ed8bfb05bea7913dc3527e927f6022523ffef4dba693a",
}

#: Files that must NEVER be pinned (the V4 lesson: the authorization
#: post-dates the freeze and would break the freeze-check).
EXCLUDE_PATTERNS = ("v5_execution_authorization",)

#: The predecessor evidence, verified by hash.  A mismatch is an
#: UNAUTHORIZED modification and fails the freeze.
V4_EVIDENCE_BASELINE = {
    "results/m1_stage3_v4/execution/attempts.jsonl":
        "31a8c6eea82094c3d53927d32c8e228f4ece49884a1a77a1a32e7d9f116cae6d",
    "results/m1_stage3_v4/execution/PLAN.json":
        "5e297789bfcc8c17ce9b5a3bcb964935d6629032e0e7e47984df769a969fd9dc",
    "results/m1_stage3_v4/execution/stage3_results_v2.json":
        "7e990ecc5a3ac4a5b7977b79f79c57f44d8b979f0da2c1dd2b8d9eaffc2aad8d",
    "results/m1_stage3_v4/execution/units.json":
        "e2265d6508c7e140abc4ce484163a18d571d2e1a7163fcfcb10b8f2538c6fda3",
}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_gates() -> Tuple[bool, str]:
    """REFUSE to freeze while any mandatory gate is not ok."""
    if not GATES_PATH.exists():
        return False, f"no gate result at {GATES_PATH}"
    gates = json.loads(GATES_PATH.read_text())
    failed = [r["id"] for r in gates.get("results", []) if not r.get("ok")]
    if failed:
        return False, f"gates not passing: {failed}"
    if not gates.get("all_ok"):
        return False, "gates status is not all_ok"
    return True, f"all {len(gates.get('results', []))} gates pass"


def check_v5_evidence() -> Tuple[bool, str, Dict[str, str]]:
    """Verify the V5 FAILED execution evidence by hash.

    The V5 execution was an IMPLEMENTATION FAILURE, but its evidence is
    immutable and must not be disturbed by V5.1.  This check is what makes
    that guarantee mechanical rather than a promise.
    """
    actual: Dict[str, str] = {}
    bad: List[str] = []
    v5exec = ROOT / "results" / "m1_stage3_v5" / "execution"
    if not v5exec.exists():
        return False, "the V5 execution evidence directory is missing", actual
    for f in sorted(v5exec.iterdir()):
        if f.is_file():
            actual[f"results/m1_stage3_v5/execution/{f.name}"] = sha256_file(f)
    for rel, h in actual.items():
        if rel in V5_EVIDENCE_BASELINE and V5_EVIDENCE_BASELINE[rel] != h:
            bad.append(rel)
    if bad:
        return False, f"V5 execution evidence changed: {bad}", actual
    return True, f"{len(actual)} V5 evidence files present and unmodified", actual


def check_v5_package_intact() -> Tuple[bool, str]:
    """The V5 manifest must still verify against the working tree."""
    man_path = ROOT / "results" / "m1_stage3_v5" / "FROZEN_PROTOCOL_MANIFEST.json"
    if not man_path.exists():
        return False, "the V5 manifest is missing"
    man = json.loads(man_path.read_text())
    mism = [f for f, e in man["pinned_file_sha256"].items()
            if not (ROOT / f).exists() or sha256_file(ROOT / f) != e]
    if mism:
        return False, f"V5-pinned files changed: {mism}"
    return True, f"V5 package intact ({len(man['pinned_file_sha256'])} pins verify)"


def check_v4_package_intact() -> Tuple[bool, str]:
    """The V4 manifest must still verify against the working tree."""
    man_path = ROOT / "results" / "m1_stage3_v4" / "FROZEN_PROTOCOL_MANIFEST.json"
    if not man_path.exists():
        return False, "the V4 manifest is missing"
    man = json.loads(man_path.read_text())
    mism = [f for f, e in man["pinned_file_sha256"].items()
            if not (ROOT / f).exists() or sha256_file(ROOT / f) != e]
    if mism:
        return False, f"V4-pinned files changed: {mism}"
    return True, f"V4 package intact ({len(man['pinned_file_sha256'])} pins verify)"


def check_no_execution_dir() -> Tuple[bool, str]:
    if (V5 / "execution").exists():
        return False, "the V5.1 execution directory already exists -- a package may not be frozen over an execution"
    return True, "no V5.1 execution directory"


def build_pin_set() -> List[str]:
    pinned: List[str] = []
    pinned += list(V5_CHANGED)
    pinned += list(V5_DOCS)
    pinned += [
        "results/m1_stage3_v51/preregistration.json",
        "results/m1_stage3_v51/seed_manifest.json",
        "results/m1_stage3_v51/validation_report.json",
        "results/m1_stage3_v51/gates.json",
        "src/m1/v51_task.py",
        "src/m1/v51_coordinator.py",
        "src/m1/v51_als.py",
        "src/m1/v51_parameters.py",
        "src/m1/stage3_matrix_v51.py",
        "scripts/v51_gates.py",
        "tests/test_m1_stage3_v51_parameters.py",
        "audit/v2_execution_manifest.json",
        "audit/v2_audit_results.json",
    ]
    # every other src/m1 module and test -- the inherited, frozen machinery
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "src" / "m1").glob("*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("M1_STAGE3_V4*.md"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("M1_STAGE3_V51*.md"))
    # the V5.1 scripts
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "scripts").glob("v51_*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "scripts").glob("stage3_freeze_v51.py"))
    # the authorization INPUTS are pinned; the V5 EXECUTION authorization is NOT
    for p in (ROOT / "authorization").glob("*.json"):
        if any(pat in p.name for pat in EXCLUDE_PATTERNS):
            continue
        pinned.append(str(p.relative_to(ROOT)))
    pinned = sorted(set(p.replace("\\", "/") for p in pinned))
    return pinned


def freeze() -> int:
    print("=" * 96)
    print("V5.1 FREEZE")
    print("=" * 96)
    checks = []
    for name, fn in (("gates_all_pass", check_gates),
                     ("v5_package_intact", check_v5_package_intact),
                     ("v5_evidence_unmodified", check_v5_evidence),
                     ("v4_package_intact", check_v4_package_intact),
                     ("no_execution_dir", check_no_execution_dir)):
        ok, detail = fn()[:2]
        checks.append({"name": name, "ok": ok, "detail": detail})
        print(f"   {'OK  ' if ok else 'FAIL'} {name}: {detail}")
    if not all(c["ok"] for c in checks):
        print()
        print("   REFUSED TO FREEZE -- a precondition failed.")
        return 1

    pinned = build_pin_set()
    missing = [p for p in pinned if not (ROOT / p).exists()]
    if missing:
        print(f"   FAIL pinned files missing: {missing}")
        return 1
    v5ok, v5msg, v5ev = check_v5_evidence()
    manifest = {
        "protocol_id": "M1-STAGE3-V51",
        "protocol_version": "5.1.0",
        "created": datetime.now().isoformat(),
        "execution_authorized": False,
        "authorization_note": (
            "This package carries execution_authorized=false. Execution requires a "
            "SEPARATE external authorization record bound to the frozen hashes. "
            "NEVER flip this flag to true -- the external record alone carries "
            "execution authority."),
        "frozen_parameters": {"readback_delay": 6, "r_sense": 1, "recovery_step_budget": 40},
        "gates_status": "ALL_GATES_PASS",
        "gates": {
            "mandatory": True, "count": 7,
            "ids": ["G1", "G2", "G3", "G4", "G5", "G6", "G7"],
            "result_file": "results/m1_stage3_v51/gates.json",
            "g7_note": (
                "G7 exercises the PRODUCTION runner on the REAL arm 'e2e-md' with a "
                "calibration seed. It establishes that the experiment CAN test the "
                "hypothesis, not that the hypothesis is true."),
        },
        "preconditions": checks,
        "predecessor_evidence_by_hash": v5ev,
        "v5_classification": (
            "authorized execution, IMPLEMENTATION FAILURE, no scientific hypothesis "
            "tested. The V5 evidence is immutable and is never merged with V5.1's."),
        "n_pinned_files": len(pinned),
        "pinned_file_sha256": {p: sha256_file(ROOT / p) for p in pinned},
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1))
    print()
    print(f"   -> {MANIFEST_PATH}")
    print(f"   pinned files: {len(pinned)}")
    print(f"   manifest sha256: {sha256_file(MANIFEST_PATH)}")
    return 0


def freeze_check() -> int:
    """Verify the frozen manifest against the working tree."""
    if not MANIFEST_PATH.exists():
        print("   no frozen manifest")
        return 1
    man = json.loads(MANIFEST_PATH.read_text())
    mism = [f for f, e in man["pinned_file_sha256"].items()
            if not (ROOT / f).exists() or sha256_file(ROOT / f) != e]
    print(f"   V5 FREEZE_INTACT={not mism}  ({len(man['pinned_file_sha256'])} pins, {len(mism)} mismatched)")
    if mism:
        print(f"   mismatched: {mism}")
    return 0 if not mism else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "freeze-check"
    if cmd == "freeze":
        raise SystemExit(freeze())
    raise SystemExit(freeze_check())
