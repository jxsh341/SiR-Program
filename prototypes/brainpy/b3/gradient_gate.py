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
    # PERMANENT B3 VALIDATION RULE: no gradient-transmission result is
    # interpreted as evidence of temporal credit assignment unless the arm
    # first demonstrates a non-saturated, input-sensitive behavioural readout.
    # The activity-regime record is therefore a PREREQUISITE, and a missing
    # record counts as a failure.
    regime_path = RESULTS / "b3_activity_regime.json"
    regimes = json.loads(regime_path.read_text(encoding="utf-8")) if regime_path.exists() else {}
    print("activity-regime prerequisite:")
    for arm in ("A", "B", "C", "D"):
        rec = regimes.get(arm)
        state = "MISSING" if rec is None else ("PASS" if rec.get("non_degenerate_readout") else "FAIL")
        print(f"  arm {arm}: {state}")

    report, ok = {}, True
    for arm in ("B", "C"):
        path = RESULTS / f"b3_{arm}_gradient_qualification.json"
        if not path.exists():
            report[arm] = {"status": "MISSING", "passed": False}
            ok = False
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        verdict = evaluate(record)
        rec = regimes.get(arm)
        regime_ok = bool(rec and rec.get("non_degenerate_readout"))
        report[arm] = {"status": "QUALIFIED" if (verdict["passed"] and regime_ok) else "FAILED",
                       "activity_regime": "PASS" if regime_ok else ("MISSING" if rec is None else "FAIL"),
                       **verdict}
        ok = ok and verdict["passed"] and regime_ok
    print(json.dumps(report, indent=1))
    print("\nQUALIFICATION: " + ("ALL ARMS PASS" if ok else "NOT QUALIFIED"))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
