"""Run the V6 arm family -- and refuse to run it without authorization.

THE BOUNDARY IS MECHANICAL. V6 is not authorized to execute. This script
will not run a unit unless it is given an authorization record that says so,
so "we have not run it yet" is a property of the code rather than a
promise.

WHAT IT DOES. It runs each arm of the family through the production
executor, assembles the unit SET, and recomputes the integrity report over
the set -- because the distinctness check (I3) is a set-level check: a
single unit cannot satisfy it, and a single unit cannot fail it either.

Usage:
    python scripts/v6_execute.py --authorization <record.json> \
        --plan <preregistration.json> --out-dir results/v6 [--arm ...]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v6_contract import V6Plan, run_integrity_checks
from scripts.v6_executor import execute_unit

#: The arm family the distinctness check compares.
ARM_FAMILY = ("e2e-md", "e2e-md-als-shuffled", "e2e-md-als-blanked")


def _authorized(path: Path) -> Dict[str, Any]:
    """Read the authorization record, or refuse."""
    if not path.exists():
        raise SystemExit(
            f"REFUSED: no authorization record at {path}. V6 is not "
            "authorized to execute.")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(f"REFUSED: the authorization record is unreadable: {exc}")
    if not record.get("authorized"):
        raise SystemExit(
            "REFUSED: the authorization record does not authorize an "
            "execution.")
    return record


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--authorization", required=True, type=Path)
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--arm", action="append", default=None)
    ap.add_argument("--seed-base", type=int, default=7_200_000)
    ap.add_argument("--cue", default=None)
    args = ap.parse_args(argv)

    record = _authorized(args.authorization)
    plan = V6Plan.from_dict(json.loads(args.plan.read_text(encoding="utf-8")))
    plan.validate()

    from scripts.m1_repeatability import LOCATIONS
    cue = args.cue or plan.cues[0]
    arms = tuple(args.arm) if args.arm else ARM_FAMILY
    donor_cell = None
    try:
        from src.m1 import location_mapping as lm
        other = [c for c in lm.CANONICAL_CELLS.values()
                 if list(c) != list(lm.CANONICAL_CELLS.get(cue) or [])]
        donor_cell = list(other[0]) if other else None
    except Exception:
        donor_cell = None

    units: List[Dict[str, Any]] = []
    for arm in arms:
        result = execute_unit(cue, args.seed_base, arm, plan,
                               donor_cell=donor_cell if "shuffled" in arm else None)
        units.append(result.artefacts)
        print(f"   ran {arm}: "
              f"{result.integrity['n_passed']}/{result.integrity['n_checks']} "
              "checks passed")

    # the SET: the distinctness check compares the arms with each other
    unit_set = [{"arm": u["arm"], "state_sha256": u["state_fingerprints"]["test"]}
                for u in units]
    for u in units:
        u["units"] = unit_set
    report = run_integrity_checks(units[0]) if units else {"checks": []}

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "units.json").write_text(
        json.dumps({"authorization": record, "plan": plan.to_dict(),
                    "units": units}, indent=2, default=str), encoding="utf-8")
    (args.out_dir / "integrity_report.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"   wrote {args.out_dir/'units.json'} and the integrity report")
    return 0 if report.get("all_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
