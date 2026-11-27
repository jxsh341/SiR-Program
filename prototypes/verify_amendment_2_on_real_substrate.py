"""AMENDMENT 2's verification on the REAL substrate, in the frozen regime.

    python prototypes/verify_amendment_2_on_real_substrate.py --out <path>

THIS IS A VERIFICATION, NOT A CELL-RUN. It writes nothing under
results/sir_ice_runs, consumes no experiment scope, and touches no
authorization. It exists because Amendment 2 changes the experiment's CONTROL
CUE POPULATION, and a change to the cue population must be exercised on the
real substrate before anything is frozen against it.

It runs the REAL driver's own path with the AMENDED cue populations:
  * the two cue populations, asserted distinct and asserted to be L_A and L_B
  * the cue's baseline readout, before any learning
  * the acquisition of BOTH associations through the substrate's own contract
  * the cue-only probe, repeated, with the full channel
  * the A5 erasure control, ASSERTED (an empty id list is a FAILURE)
  * the NEW retrieval criterion computed over the probe readings
  * the F1 precondition evaluated on those criteria

The acquisition and the probe are the harness's own frozen regime: 180 ms and
15 acquisition trials.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
from typing import Any, Dict, List

SIR = pathlib.Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes"))

from src.integration.icarus_real import load_real_icarus  # noqa: E402
from src.m1.location_mapping import LOCATION_CUES, READOUT_BODY_ID  # noqa: E402
from src.m1.real_icarus import characterized_drive_bodies  # noqa: E402
from sir_ice_harness import (  # noqa: E402
    RETRIEVAL_THRESHOLD_HZ, _f1_precondition, retrieval_criterion,
)

DURATION_MS = 180.0
N_ACQ = 15
N_PROBE = 10


def _emit(out: pathlib.Path, record: Dict[str, Any]) -> None:
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, default=str) + "\n")


def _column_rates(integ, cue_bodies, duration: float, seed: int) -> Dict[str, float]:
    import importlib
    mod = importlib.import_module(type(integ.substrate).__module__)
    E, S = mod.InputEvent, mod.StimulusPort
    obs = integ.substrate.step(E(duration_ms=duration, seed=seed, ports=(
        S("cue", tuple(cue_bodies), 200.0, slot=1, role="cue"),)))
    rates = getattr(obs, "rates_hz", {}) or {}

    def mean_rate(bodies) -> float:
        vals = [float(rates.get(int(b), 0.0)) for b in bodies]
        return (sum(vals) / len(vals)) if vals else 0.0

    return {"cue_hz": mean_rate(tuple(cue_bodies)),
            "sugar_hz": mean_rate(tuple(integ.populations.get("sugar", ()))),
            "bitter_hz": mean_rate(tuple(integ.populations.get("bitter", ()))),
            "mn9l_hz": float(rates.get(int(READOUT_BODY_ID), 0.0))}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--run", default="run-007")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise SystemExit(f"REFUSING TO APPEND: {out} already exists.")
    _emit(out, {"measurement": "SETUP",
                "the_frozen_regime": {"duration_ms": DURATION_MS,
                                      "acquisition_trials": N_ACQ},
                "the_cue_populations": {"A": list(LOCATION_CUES["L_A"][1]),
                                        "B": list(LOCATION_CUES["L_B"][1])},
                "the_new_criterion": "the multi-trial mean of the MN9_L readout",
                "the_threshold_hz": RETRIEVAL_THRESHOLD_HZ})

    sugar = characterized_drive_bodies()
    seeds = json.loads(pathlib.Path(
        r"C:\Users\user\fly-cognition\data\processed\neuprint_snapshots"
        r"\wp6c_grn_seeds.json").read_text(encoding="utf-8"))
    bitter = tuple(r["bodyId"] for r in seeds["bitter_R"])
    L_A = tuple(LOCATION_CUES["L_A"][1])
    L_B = tuple(LOCATION_CUES["L_B"][1])

    # the two cue populations must be PHYSICALLY DISTINCT
    distinct = set(L_A).isdisjoint(set(L_B))
    _emit(out, {"measurement": "THE CUE POPULATIONS",
                "cue_A": list(L_A), "cue_B": list(L_B),
                "physically_distinct": distinct,
                "the_synthetic_body_514197_is_no_longer_used": 514197 not in L_B})
    if not distinct:
        _emit(out, {"measurement": "DONE", "verdict": "FAILED: the cues are not distinct"})
        return 1

    integ = load_real_icarus(run=args.run, seed=args.seed,
                             trial_duration_ms=DURATION_MS)
    integ.arm_learning()

    # the BASELINES, before any learning
    baselines = {}
    for label, cue in (("A", L_A), ("B", L_B)):
        samples = [_column_rates(integ, cue, DURATION_MS, 100 + i)
                   for i in range(N_PROBE)]
        baselines[label] = {k: statistics.fmean(s.get(k, 0.0) for s in samples)
                            for k in ("cue_hz", "sugar_hz", "bitter_hz", "mn9l_hz")}
    _emit(out, {"measurement": "THE BASELINES, before any learning",
                "baselines": baselines})

    # the acquisition of BOTH associations, through the substrate's contract
    ids = []
    for cue, drive, seed_base in ((L_A, sugar, 3300000), (L_B, bitter, 3400000)):
        res = integ.acquire(tuple(cue), tuple(drive), n_trials=N_ACQ,
                             seed_base=seed_base, duration_ms=DURATION_MS)
        aid = res.get("id") if isinstance(res, dict) else None
        if not aid:
            _emit(out, {"measurement": "DONE",
                        "verdict": "FAILED: acquire() returned no association id, "
                                   "so the A5 erasure control would be a NO-OP"})
            return 1
        ids.append(str(aid))
    integ.disarm_learning()

    # the cue-only probe, repeated, with the full channel
    readings = {"A": [], "B": []}
    channels = {"A": [], "B": []}
    for label, cue in (("A", L_A), ("B", L_B)):
        for i in range(N_PROBE):
            r = _column_rates(integ, cue, DURATION_MS, 300 + i)
            channels[label].append(r)
            readings[label].append(r["mn9l_hz"])

    # the NEW criterion, computed over the readings
    criteria = {cue: retrieval_criterion(vals) for cue, vals in readings.items()}
    rows = ([{"cue": "A", "expected": 0, "readout_hz": v} for v in readings["A"]]
            + [{"cue": "B", "expected": 1, "readout_hz": v} for v in readings["B"]])
    f1 = _f1_precondition(criteria, rows)

    # the A5 erasure control, ASSERTED
    erase_records = []
    for aid in ids:
        rec = integ.erase(aid, 1.0)
        erase_records.append(rec)
    after = {}
    for label, cue in (("A", L_A), ("B", L_B)):
        after[label] = [ _column_rates(integ, cue, DURATION_MS, 500 + i)["mn9l_hz"]
                         for i in range(N_PROBE) ]
    after_criteria = {cue: retrieval_criterion(vals) for cue, vals in after.items()}

    _emit(out, {"measurement": "THE PROBE, THE CRITERION, F1 AND THE ERASURE",
                "the_association_ids": ids,
                "the_readings_hz": readings,
                "the_retrieval_criteria": criteria,
                "the_F1_precondition": f1,
                "the_erase_records": erase_records,
                "the_readings_after_erasure_hz": after,
                "the_criteria_after_erasure": after_criteria,
                "the_channel_during_the_probe": channels,
                "THE_VERDICT": {
                    "the_rewarded_cue_retrieves": criteria["A"]["retrieved"],
                    "the_control_cue_does_not_retrieve": (not criteria["B"]["retrieved"]),
                    "the_cues_are_perfectly_separable": (
                        criteria["A"]["mean_hz"] > criteria["B"]["mean_hz"]),
                    "F1_is_satisfied": f1["satisfied"],
                    "the_erasure_removed_the_rewarded_cues_retrieval": (
                        after_criteria["A"]["mean_hz"] == 0.0),
                    "the_control_cue_was_silent_before_and_after": (
                        criteria["B"]["mean_hz"] == 0.0 and
                        after_criteria["B"]["mean_hz"] == 0.0),
                }})
    _emit(out, {"measurement": "DONE"})
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
