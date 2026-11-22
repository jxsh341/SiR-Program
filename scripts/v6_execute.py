"""Run the V6 arm family -- and refuse to run it without authorization.

THE BOUNDARY IS MECHANICAL. V6 is not authorized to execute. This script
will not run a unit unless it is given an authorization record that says so,
so "we have not run it yet" is a property of the code rather than a
promise.

WHAT IT DOES. It runs the units the SEED MANIFEST lists -- not a
constructed subset -- each with its own seed base, cue, encoded cell,
donor cell and arm, and it randomises the arm order within each replicate
(reproducibly, from the band) and records the order it used. It then
assembles the unit SET and recomputes the integrity report over the set,
because the distinctness check (I3) is a set-level check: a single unit
cannot satisfy it, and a single unit cannot fail it either.

Usage:
    python scripts/v6_execute.py --authorization <record.json> \
        --plan <preregistration.json> --seed-manifest <manifest.json> \
        --out-dir results/m1_stage3_v6/execution
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v6_contract import V6Plan, run_integrity_checks
from scripts.v6_executor import execute_unit


def _authorized(path: Path) -> Dict[str, Any]:
    """Read the authorization record, or refuse."""
    if not path.exists():
        raise SystemExit(
            f"REFUSED: no authorization record at {path}. V6 is not "
            "authorized to execute.")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(
            f"REFUSED: the authorization record is unreadable: {exc}")
    if not record.get("authorized"):
        raise SystemExit(
            "REFUSED: the authorization record does not authorize an "
            "execution.")
    return record


def _arm_order(units: List[Dict[str, Any]], band_start: int) -> List[Dict[str, Any]]:
    """The units, with the arm order randomised WITHIN each replicate.

    The order is seeded from the band, so it is reproducible and recorded:
    a reader can re-derive the order from the seed manifest alone, and no
    arm can be systematically first.
    """
    by_replicate: Dict[Any, List[Dict[str, Any]]] = {}
    for u in units:
        by_replicate.setdefault(u.get("replicate"), []).append(u)
    out: List[Dict[str, Any]] = []
    for replicate in sorted(by_replicate, key=lambda r: (r is None, r)):
        group = list(by_replicate[replicate])
        random.Random(f"{band_start}:{replicate}").shuffle(group)
        out.extend(group)
    return out


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--authorization", required=True, type=Path)
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--seed-manifest", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args(argv)

    record = _authorized(args.authorization)
    prereg = json.loads(args.plan.read_text(encoding="utf-8"))
    # The plan is the preregistration's PLAN BLOCK. Passing the whole
    # preregistration here yields an empty plan that fails its own
    # validation -- the CLI could never run the experiment it ships.
    plan = V6Plan.from_dict(prereg.get("plan") or {})
    plan.validate()
    manifest = json.loads(args.seed_manifest.read_text(encoding="utf-8"))
    units_spec = list(manifest.get("units") or [])
    if not units_spec:
        raise SystemExit("REFUSED: the seed manifest lists no units.")
    band_start = int((manifest.get("seed_band") or {}).get("start") or 0)
    plan_dict = plan.to_dict()
    # The window is PREREGISTERED. If the plan does not name one, the
    # execution is refused rather than run at the substrate's default:
    # a configuration the protocol did not freeze is not this
    # experiment.
    if plan.window_hops is None:
        raise SystemExit(
            "REFUSED: the preregistration's plan names no window_hops: "
            "the acquisition-plasticity window is preregistered and the "
            "executor will not substitute the substrate's default.")
    window_hops = int(plan.window_hops)
    cues = list(plan.cues) or ["L_A"]

    # F-AN-2: the protocol's read-back identity, resolved INDEPENDENTLY of
    # the executor from the pinned G3 record. The executor measures the
    # identity of the read-back it actually used; this is the value I6
    # compares that measurement against. If it cannot be resolved, the
    # execution is refused: an experiment that cannot name its read-back
    # cannot bind its results to one.
    from src.m1.m1_als_readback import load_g3_readback
    try:
        protocol_readback = load_g3_readback()
    except Exception as exc:
        raise SystemExit(
            f"REFUSED: the protocol's read-back cannot be resolved from the "
            f"frozen G3 record: {exc}. A missing prerequisite is not a "
            "successful prerequisite.")
    protocol_identity = protocol_readback.get("readback_identity_sha256")
    if not protocol_identity:
        raise SystemExit(
            "REFUSED: the protocol's read-back carries no canonical "
            "identity, so the execution's decoder could not be bound to it.")

    # F-AN-3: the gate's OWN certified plan hash, read from the frozen gate
    # record rather than from the executor's plan object. I7's two sides now
    # have independent sources.
    gate_record_path = ROOT / "results" / "m1_stage3_v6" / "validation_report.json"
    try:
        gate_record = json.loads(gate_record_path.read_text(encoding="utf-8"))
        gate_plan_sha = next(
            g.get("state_sha256") for g in gate_record["gate_results"]["gates"]
            if g.get("name") == "V6-G2")
    except Exception as exc:
        raise SystemExit(
            f"REFUSED: the gate's own certified plan hash cannot be read "
            f"from {gate_record_path}: {exc}. I7 compares the executor's "
            "plan against the gate's, and the executor cannot certify that "
            "comparison itself.")
    if not gate_plan_sha:
        raise SystemExit("REFUSED: the frozen gate record names no plan hash.")

    ordered = _arm_order(units_spec, band_start)
    records: List[Dict[str, Any]] = []
    artefacts: List[Dict[str, Any]] = []
    for i, unit in enumerate(ordered):
        replicate = unit.get("replicate")
        cue = unit.get("location") or cues[(int(replicate or 0)) % len(cues)]
        arm = unit["arm"]
        donor_cell = unit.get("donor_cell")
        result = execute_unit(
            cue, int(unit["seed_base"]), arm, plan,
            window_hops=window_hops,
            donor_cell=donor_cell if arm == "shuffled" else None,
            encoded_cell=unit.get("encoded_cell"),
            protocol_readback_sha256=protocol_identity,
            gate_plan_sha256=gate_plan_sha,
        )
        a = result.artefacts
        a["manifest_unit"] = unit
        a["run_order"] = i
        # The unit record is SELF-CONTAINED: the analysis consumes these
        # records and must not have to join them against a summary.
        a["integrity"] = result.integrity
        artefacts.append(a)
        records.append({"replicate": replicate, "arm": arm, "cue": cue,
                        "seed_base": unit["seed_base"],
                        "encoded_cell": unit.get("encoded_cell"),
                        "donor_cell": donor_cell,
                        "integrity": result.integrity,
                        "state_sha256": a["state_fingerprints"].get("test")})
        print(f"   ran {arm:<9} replicate {replicate} cell "
              f"{unit.get('encoded_cell')} -> "
              f"{a['phase_test'].get('target_with_readback')} "
              f"({result.integrity['n_passed']}/{result.integrity['n_checks']} "
              "checks passed)")

    # the SET: the distinctness check compares the arms with each other.
    # It compares the CHECKPOINT state -- the state the manipulation acts
    # on -- and it compares WITHIN A REPLICATE, because the arms are
    # paired at the same cell. The test-phase state cannot be compared:
    # the executor installs a blank probe during the test phase, so
    # every arm's test-phase state is identical by construction.
    unit_set = [{"arm": a["arm"],
                 "replicate": (a.get("manifest_unit") or {}).get("replicate"),
                 "state_sha256": a["state_fingerprints"].get("checkpoint")}
                for a in artefacts]
    for a in artefacts:
        a["units"] = unit_set
    report = run_integrity_checks(artefacts[0]) if artefacts else {"checks": []}
    # The SET-level report travels with the units. The distinctness check
    # (I3) is the one verdict a single unit CANNOT decide -- it needs the
    # whole arm family -- so without the set-level report the analysis
    # would never learn that the shuffled arm was a copy of the intact
    # one, and would report a content-specificity result over it.
    set_checks = {c.get("check"): c for c in (report.get("checks") or [])}
    for a in artefacts:
        a["set_integrity"] = {
            "checks": [dict(c) for c in (report.get("checks") or [])],
            "all_passed": report.get("all_passed"),
            "arm_state_distinct": dict(set_checks.get(
                "I3_arm_state_distinct") or {}),
        }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "units.json").write_text(
        json.dumps({"authorization": record, "plan": plan_dict,
                    "window_hops": window_hops,
                    "seed_manifest_sha256": _sha(args.seed_manifest),
                    "arm_order": [u.get("arm") for u in ordered],
                    "records": records, "units": artefacts},
                   indent=2, default=str), encoding="utf-8")
    (args.out_dir / "integrity_report.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"   wrote {args.out_dir/'units.json'} and the integrity report")
    return 0 if report.get("all_passed") else 1


def _sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
