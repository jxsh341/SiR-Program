"""Shared plumbing for the B3 arms: contract use, reporting, information checks.

Every arm imports this so that the contract is consumed identically.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract as C  # noqa: E402


def check_information(arm: str, condition: str, trial: C.Trial) -> dict:
    """Take the arm's permitted view of a trial and assert it is lawful."""
    observed = C.information_for(arm, condition, trial)
    problems = C.information_violation(arm, condition, observed)
    if problems:
        raise RuntimeError(f"contract violation: {problems}")
    return observed


def report(arm: str, condition: str, records: list, extra: dict) -> dict:
    out = {
        "arm": arm,
        "arm_spec": C.ARMS[arm],
        "information_condition": condition,
        "contract_digest": C.contract_digest(),
        "n_trials": len(records),
        "records": records,
        **extra,
    }
    path = Path(__file__).resolve().parents[2] / "results" / f"b3_{arm}_{condition}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return out
