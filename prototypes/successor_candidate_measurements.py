"""THE SUCCESSOR-CANDIDATE DECISION MEASUREMENTS.

    python prototypes/successor_candidate_measurements.py --out <path> \\
        --duration 1000 --trials 60 --probes 10 --pairing swapped|preregistered

What this decides
-----------------
The owner selected TPMN2 as the PREFERRED successor-design direction for the
second outcome population, subject to a properly specified amendment, and
stated the governing caution: "simultaneous retrieval is encouraging evidence
of accessibility, not yet proof of the full causal learning mechanism".

The first TPMN2 measurement set (results/sir_ice_tpmn2_decision.jsonl) shows:

    M1  TPMN2 driven alone            5.6 Hz   below the 41.5 Hz threshold
    L_A   + TPMN2 (isolated)          0.0 Hz   NOT retrieved
    514197 + TPMN2 (isolated)     27.8-44.4 Hz  MARGINAL - it straddles the
                                         threshold depending on the PROBE SEED
    L_B   + TPMN2 (isolated)          0.0 Hz   NOT retrieved
    M5  co-held A+sugar + B+TPMN2    cue A 72.2 Hz, cue B 55.6 Hz, both retrieved

The 27.8-vs-44.4 Hz spread is the SINGLE-TRIAL probe's noise: the substrate's
retrieval readout is a one-trial spike count, so a single reading is not a
sound basis for a 41.5 Hz threshold. The harness's own probe protocol uses
`probe_trials_per_sequence` trials per cue per sequence and averages over the
test split. THIS probe uses --probes trials per cue and reports the MEAN, the
spread and the fraction above the threshold, so the criterion is applied to a
distribution rather than to one trial.

THE THREE CANDIDATE PAIRINGS, each measured with the same protocol
-------------------------------------------------------------------
preregistered : cue A (L_A) -> sugar   and   cue B (514197) -> bitter
swapped       : cue A (L_A) -> bitter  and   cue B (L_B)     -> sugar

The swapped pairing exists because of two isolated measurements on the real
substrate: L_A + bitter retrieves at 67.0 Hz (1000 ms, 100 trials) and
L_B + sugar retrieves at 65.0 Hz (1000 ms, 100 trials). Both legs of the
swapped pairing are already measured to work IN ISOLATION; what has never been
measured is whether they work SIMULTANEOUSLY, which is the property the
preregistered contingency actually requires.

THE DISCRIMINATING CONTROL
---------------------------
After the co-held acquisition, EVERY association is erased (the A5 erasure
control, amount 1.0) and both cues are re-probed. If a leg's readout does NOT
return to its baseline, that leg's apparent retrieval was NOT caused by the
learned association. A leg that fails this control is a confound, not a
result, whatever its raw readout says.

Every measurement is isolated: it builds its OWN substrate, and a failure in
one is recorded as a result rather than killing the set.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
import traceback
from typing import Any, Dict, List, Tuple

SIR = pathlib.Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from src.integration.icarus_real import load_real_icarus  # noqa: E402
from src.m1.location_mapping import LOCATION_CUES  # noqa: E402
from src.m1.real_icarus import characterized_drive_bodies  # noqa: E402

RETRIEVAL_THRESHOLD_HZ = 41.5


def _tpmn2_bodies() -> Tuple[int, ...]:
    import json as _json
    base = pathlib.Path(r"C:\Users\user\fly-cognition\data\processed"
                        r"\neuprint_snapshots\run-007")
    bodies: List[int] = []
    for path in sorted(base.glob("neurons_batch_*.json")):
        for rec in _json.loads(path.read_text(encoding="utf-8")):
            if (rec.get("type") == "TPMN2"
                    and rec.get("predictedNt") == "acetylcholine"):
                bodies.append(int(rec["bodyId"]))
    return tuple(sorted(set(bodies)))


def _emit(out: pathlib.Path, record: Dict[str, Any]) -> None:
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, default=str) + "\n")


def _probe_trials(integrator, cue: Tuple[int, ...], duration: float,
                  n: int, seed_base: int) -> Dict[str, Any]:
    """The cue-only probe, repeated. The substrate's readout is a ONE-TRIAL
    spike count, so a single reading is noise; this reports the distribution."""
    hz: List[float] = []
    for i in range(n):
        result = integrator.substrate.present_cue(
            cue, seed=seed_base + i, duration_ms=duration)
        hz.append(float(result["readout_hz"]))
    above = sum(1 for v in hz if v >= RETRIEVAL_THRESHOLD_HZ)
    return {
        "hz_trials": hz,
        "mean_hz": statistics.fmean(hz),
        "median_hz": statistics.median(hz),
        "min_hz": min(hz), "max_hz": max(hz),
        "sd_hz": statistics.pstdev(hz) if len(hz) > 1 else 0.0,
        "n_above_threshold": above,
        "fraction_above_threshold": above / len(hz),
        "retrieved": bool(statistics.fmean(hz) >= RETRIEVAL_THRESHOLD_HZ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--duration", type=float, default=1000.0)
    parser.add_argument("--trials", type=int, default=60)
    parser.add_argument("--probes", type=int, default=10)
    parser.add_argument("--run", default="run-007")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--pairing", default="swapped",
                        choices=("swapped", "preregistered", "tpmn2",
                                 "control_514197", "control_L_B"))
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dur = float(args.duration)
    n_acq = int(args.trials)
    n_probe = int(args.probes)

    sugar = characterized_drive_bodies()
    seeds = json.loads(pathlib.Path(
        r"C:\Users\user\fly-cognition\data\processed\neuprint_snapshots"
        r"\wp6c_grn_seeds.json").read_text(encoding="utf-8"))
    bitter = tuple(r["bodyId"] for r in seeds["bitter_R"])
    tpmn2 = _tpmn2_bodies()
    L_A = tuple(LOCATION_CUES["L_A"][1])
    L_B = tuple(LOCATION_CUES["L_B"][1])
    CUE_514197 = (514197,)

    if args.pairing == "swapped":
        legs = (("A", L_A, "bitter", bitter), ("B", L_B, "sugar", sugar))
    elif args.pairing == "preregistered":
        legs = (("A", L_A, "sugar", sugar), ("B", CUE_514197, "bitter", bitter))
    elif args.pairing == "control_L_B":
        # THE PREREGISTERED DESIGN WITH THE MAPPING'S OWN AUDITED SECOND CUE.
        # The preregistration's P2 is "the cue population stimulated without the
        # outcome drive ... plus a matched control cue", and the endpoint is the
        # ALS's PROBE ACCURACY: so the design needs the REWARDED cue to retrieve
        # and the CONTROL cue NOT to. L_B is the M1 mapping's own second cue
        # and its baseline is 0.0 Hz, so it is the clean control.
        legs = (("A", L_A, "sugar", sugar), ("B", L_B, "bitter", bitter))
    elif args.pairing == "control_514197":
        legs = (("A", L_A, "sugar", sugar), ("B", CUE_514197, "bitter", bitter))
    else:
        legs = (("A", L_A, "sugar", sugar), ("B", CUE_514197, "tpmn2", tpmn2))

    _emit(out, {"measurement": "SETUP", "pairing": args.pairing, "duration_ms": dur,
                "acquisition_trials": n_acq, "probe_trials": n_probe,
                "threshold_hz": RETRIEVAL_THRESHOLD_HZ,
                "legs": [{"cue": c, "bodies": list(b), "outcome": o,
                          "drive_n": len(d)} for c, b, o, d in legs]})

    def fresh():
        integ = load_real_icarus(run=args.run, seed=args.seed, trial_duration_ms=dur)
        integ.arm_learning()
        return integ

    def measure(name: str, fn) -> None:
        record: Dict[str, Any] = {"measurement": name, "pairing": args.pairing,
                                   "duration_ms": dur, "acquisition_trials": n_acq,
                                   "probe_trials": n_probe}
        try:
            record.update(fn())
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["traceback"] = traceback.format_exc()[-400:]
        _emit(out, record)
        print(json.dumps(record, sort_keys=True, default=str), flush=True)

    # ---- the BASELINES: each cue alone, before any acquisition -----------
    def baselines():
        integ = fresh()
        return {name: _probe_trials(integ, bodies, dur, n_probe, seed_base=900)
                for name, bodies, _o, _d in legs}
    measure("BASELINES (each cue alone, before any acquisition)", baselines)

    # ---- each leg in ISOLATION -------------------------------------------
    for index, (name, bodies, outcome, drive) in enumerate(legs):
        def leg(bodies=bodies, drive=drive, name=name, outcome=outcome):
            integ = fresh()
            integ.acquire(bodies, drive, n_trials=n_acq,
                          seed_base=3_300_000 + 100_000 * index,
                          duration_ms=dur)
            p = _probe_trials(integ, bodies, dur, n_probe, seed_base=1_000)
            p["edges"] = integ.edge_count()
            p["association_ids"] = integ.association_ids()
            return p
        measure(f"LEG {name} + {outcome} (isolated)", leg)

    # ---- THE CO-HELD CONTINGENCY -----------------------------------------
    def coheld():
        integ = fresh()
        acquired = {}
        for index, (name, bodies, outcome, drive) in enumerate(legs):
            integ.acquire(bodies, drive, n_trials=n_acq,
                          seed_base=3_300_000 + 100_000 * index,
                          duration_ms=dur)
            acquired[name] = outcome
        before = {name: _probe_trials(integ, bodies, dur, n_probe, seed_base=2_000)
                  for name, bodies, _o, _d in legs}
        ids = integ.association_ids()
        erased = {}
        for assoc_id in ids:
            erased[assoc_id] = integ.erase(assoc_id, 1.0, seed=3_000)
        after = {name: _probe_trials(integ, bodies, dur, n_probe, seed_base=2_000)
                 for name, bodies, _o, _d in legs}
        return {
            "acquired": acquired,
            "before_erasure": before,
            "after_erasure": after,
            "association_ids": ids,
            "erasure": {k: {kk: vv for kk, vv in v.items()
                            if kk in ("cycles", "f_meas", "erased_edges")}
                        for k, v in erased.items()},
            "both_retrieved_before": bool(all(v["retrieved"] for v in before.values())),
            "both_returned_to_baseline_after": bool(
                all(not v["retrieved"] for v in after.values())),
        }
    measure("THE CO-HELD CONTINGENCY, then the A5 ERASURE CONTROL", coheld)

    _emit(out, {"measurement": "DONE", "pairing": args.pairing})
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
