"""Evaluate the gradient qualification records of the BPTT arms.

    python prototypes/brainpy/b3/gradient_gate.py

Exits non-zero unless EVERY arm's record passes all seven checks. Arms whose
record is missing are reported as MISSING and count as a failure: an arm that
was not qualified is not an arm that qualified silently.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contract as C  # noqa: E402
from qualification_schema import CHECKS, evaluate  # noqa: E402

RESULTS = HERE.parents[1] / "results"


def main() -> None:
    report, ok = {}, True
    for arm in ("B", "C"):
        path = RESULTS / f"b3_{arm}_gradient_qualification.json"
        if not path.exists():
            report[arm] = {"status": "MISSING", "passed": False}
            ok = False
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        verdict = evaluate(record)
        report[arm] = {"status": "QUALIFIED" if verdict["passed"] else "FAILED",
                       **verdict}
        ok = ok and verdict["passed"]
    print(json.dumps(report, indent=1))
    print("\nQUALIFICATION: " + ("ALL ARMS PASS" if ok else "NOT QUALIFIED"))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
