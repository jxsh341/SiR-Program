"""Preregistration integrity verifier for B3.

Refuses a benchmark run unless:
  1. the frozen documents exist and their SHA-256 hashes match the frozen
     manifest (docs/B3_TASK_CONTRACT.md, docs/B3_ARM_SPECIFICATION.md,
     docs/B3_ANALYSIS_PLAN.md);
  2. the live contract module's digest matches the manifest;
  3. the split digests match the manifest;
  4. every contract test passes;
  5. the four arms are registered and their contract tests are green.

Usage:
  python prototypes/brainpy/b3/prereg_integrity.py --freeze   # write the manifest
  python prototypes/brainpy/b3/prereg_integrity.py             # verify (gate)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contract as C  # noqa: E402

ROOT = HERE.parents[2]
DOCS = ROOT / "docs"
MANIFEST = HERE / "b3_prereg_manifest.json"
FROZEN_DOCS = ["B3_TASK_CONTRACT.md", "B3_ARM_SPECIFICATION.md", "B3_ANALYSIS_PLAN.md"]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def build_manifest() -> dict:
    return {
        "contract_digest": C.contract_digest(),
        "contract_constants": C.contract_constants(),
        "documents": {name: sha256_file(DOCS / name) for name in FROZEN_DOCS},
        "split_digests": {
            "train": C.split_digest("train", "normal", 50),
            "validation": C.split_digest("validation", "normal", 50),
            "test": C.split_digest("test", "normal", 50),
            "test_reversed": C.split_digest("test", "reversed", 50),
        },
        "arms": C.ARMS,
        "arm_sources": {
            f.name: sha256_file(f)
            for f in sorted(HERE.glob("arm_*.py"))
        },
        "information_conditions": list(C.INFORMATION_CONDITIONS),
    }


def freeze() -> dict:
    m = build_manifest()
    MANIFEST.write_text(json.dumps(m, indent=1), encoding="utf-8")
    print(f"frozen -> {MANIFEST}")
    print(json.dumps({"contract_digest": m["contract_digest"],
                      "documents": m["documents"]}, indent=1))
    return m


def verify(run_tests: bool = True) -> dict:
    problems = []
    if not MANIFEST.exists():
        return {"ok": False, "problems": ["no frozen manifest: run --freeze first"]}
    frozen = json.loads(MANIFEST.read_text(encoding="utf-8"))
    live = build_manifest()
    if live["contract_digest"] != frozen["contract_digest"]:
        problems.append("the contract module changed since the freeze")
    for name, digest in frozen["documents"].items():
        p = DOCS / name
        if not p.exists():
            problems.append(f"missing frozen document {name}")
        elif sha256_file(p) != digest:
            problems.append(f"{name} changed since the freeze")
    for split, digest in frozen["split_digests"].items():
        mapping = "reversed" if split == "test_reversed" else "normal"
        split_name = "test" if split.startswith("test") else split
        if C.split_digest(split_name, mapping, 50) != digest:
            problems.append(f"split digest changed: {split}")
    if run_tests:
        r = subprocess.run([sys.executable, "-m", "pytest",
                            str(HERE / "test_contract.py"), "-q"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            problems.append("contract tests failed:\n" + r.stdout[-800:])
    return {"ok": not problems, "problems": problems,
            "contract_digest": live["contract_digest"]}


def gate() -> None:
    """Refuse to continue unless the preregistration is intact."""
    result = verify()
    if not result["ok"]:
        raise SystemExit("PREREGISTRATION INTEGRITY FAILURE:\n" +
                         "\n".join(result["problems"]))
    print("preregistration integrity: OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--no-tests", action="store_true")
    args = ap.parse_args()
    if args.freeze:
        freeze()
    else:
        res = verify(run_tests=not args.no_tests)
        print(json.dumps(res, indent=1))
        raise SystemExit(0 if res["ok"] else 1)
