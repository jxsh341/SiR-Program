"""THE CHANNEL MEASUREMENT: what the ALS actually reads at the probe.

    python prototypes/channel_column_measurements.py --out <path> \\
        --duration 1000 --trials 60 --probes 10 --pairing control_L_B

WHY THIS MEASUREMENT EXISTS
---------------------------
The successor-design decision document concluded that the preregistered design
is satisfiable because "the rewarded cue retrieves and the control cue does
not". That conclusion rests on the MN9_L READOUT.

But the ALS does not read MN9_L. The preregistration's channel is FOUR
columns, read from the substrate's own contract at the named populations:

    cue / sugar / bitter / MN9_L          (the harness's _channel_columns)

and the ALS consumes that channel on its reserved feature columns, alongside
its OWN cue-identity one-hot. The ALS's decision is made on the CHANNEL's
outcome-population columns: the sugar population's rate and the bitter
population's rate are what tell it which outcome class the cued cue carries.

So the question that actually decides the design is NOT "does the cue reach
MN9_L" but:

    DOES THE ASSOCIATION ACTIVATE ITS OWN OUTCOME POPULATION?

A cue -> bitter association that activates the BITTER population without
reaching MN9_L would still supply the ALS with the bitter column it needs to
discriminate the two outcome classes. That would make the design satisfiable
on a readout the previous measurement never examined - and it would mean the
whole "readout-site specificity" framing was pointing at the wrong number.

THE MEASUREMENT
---------------
For each pairing, on the real run-007 substrate, with the substrate's own
`step` (not the summary contract) so that the full observation survives:

    1. the baseline rates of all four channel columns, before any learning
    2. the association is acquired through the substrate's own `acquire()`
    3. the cue-only probe is repeated, and ALL FOUR column rates are recorded
       per probe trial, with the distribution reported
    4. the A5 erasure control: every association is erased and the probe is
       repeated, so a column that does not return to baseline is a confound

The OUTCOME COLUMN is the quantity that matters for the ALS: the mean rate of
the outcome population that the cue is associated with, against the mean rate
of the population it is NOT associated with.

Every measurement is isolated: it builds its OWN substrate, and a failure in
one is recorded as a result rather than killing the set.
"""
from __future__ import annotations

import argparse
import hashlib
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
from src.m1.location_mapping import LOCATION_CUES, READOUT_BODY_ID  # noqa: E402
from src.m1.real_icarus import characterized_drive_bodies  # noqa: E402

RETRIEVAL_THRESHOLD_HZ = 41.5

_SCRIPT_SHA256 = hashlib.sha256(
    pathlib.Path(__file__).read_bytes()).hexdigest()


def _emit(out: pathlib.Path, record: Dict[str, Any]) -> None:
    """Append one record, refusing to mix script versions in one file.

    A measurement file is EVIDENCE. Two defects can silently corrupt one:

      1. An earlier run of a DIFFERENT version of this script appending to the
         same path (the file is reopened per record, so a surviving process
         re-creates it after a rename). A record from a pre-fix script can
         then sit in the middle of a post-fix file.
      2. A re-run appending to the same file, so the file holds two runs that
         a reader cannot tell apart.

    So: the file must NOT exist, and every record carries the hash of the
    script that produced it.
    """
    record = dict(record)
    record["the_script_sha256"] = _SCRIPT_SHA256
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, default=str) + "\n")


def _column_rates(integ, cue_bodies: Tuple[int, ...], duration: float,
                  seed: int) -> Dict[str, Any]:
    """One cue-only probe through the substrate's OWN step, with all four
    channel columns read from the full observation."""
    import importlib

    cls = type(integ.substrate)
    mod = importlib.import_module(cls.__module__)
    InputEvent = getattr(mod, "InputEvent", None)
    StimulusPort = getattr(mod, "StimulusPort", None)
    if InputEvent is None or StimulusPort is None:
        return {"error": "the substrate's InputEvent/StimulusPort are unavailable"}
    event = InputEvent(
        duration_ms=duration, seed=seed,
        ports=(StimulusPort("cue", tuple(cue_bodies), 200.0, slot=1,
                            role="cue"),),
    )
    obs = integ.substrate.step(event)
    rates = getattr(obs, "rates_hz", {}) or {}

    def mean_rate(bodies) -> float:
        vals = [float(rates.get(int(b), 0.0)) for b in bodies]
        return (sum(vals) / len(vals)) if vals else 0.0

    sugar_pop = [int(b) for b in integ.populations.get("sugar", ())
                 if b in integ.neuron_index]
    bitter_pop = [int(b) for b in integ.populations.get("bitter", ())
                  if b in integ.neuron_index]
    cue_pop = sorted(set(int(b) for b in cue_bodies))
    readout = int(READOUT_BODY_ID)
    return {
        "cue_hz": mean_rate(cue_pop),
        "sugar_hz": mean_rate(sugar_pop),
        "bitter_hz": mean_rate(bitter_pop),
        "mn9l_hz": float(rates.get(readout, 0.0)),
        "readout_hz": float(getattr(obs, "readout_hz", 0.0) or 0.0),
    }


def _summarise(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The distribution of each column over the probe trials."""
    out: Dict[str, Any] = {}
    for key in ("cue_hz", "sugar_hz", "bitter_hz", "mn9l_hz"):
        vals = [float(s.get(key, 0.0)) for s in samples]
        out[key] = {
            "trials": vals,
            "mean": statistics.fmean(vals) if vals else 0.0,
            "sd": statistics.pstdev(vals) if len(vals) > 1 else 0.0,
            "min": min(vals) if vals else 0.0,
            "max": max(vals) if vals else 0.0,
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--duration", type=float, default=1000.0)
    parser.add_argument("--trials", type=int, default=60)
    parser.add_argument("--probes", type=int, default=10)
    parser.add_argument("--run", default="run-007")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--pairing", default="control_L_B",
                        choices=("control_L_B", "control_514197", "preregistered",
                                 "swapped"))
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise SystemExit(
            f"REFUSING TO APPEND: {out} already exists. A measurement file is "
            f"evidence and must hold exactly one run; write to a NEW path "
            f"(or move the old one aside under an explicit name).")
    dur = float(args.duration)
    n_acq = int(args.trials)
    n_probe = int(args.probes)

    sugar = characterized_drive_bodies()
    seeds = json.loads(pathlib.Path(
        r"C:\Users\user\fly-cognition\data\processed\neuprint_snapshots"
        r"\wp6c_grn_seeds.json").read_text(encoding="utf-8"))
    bitter = tuple(r["bodyId"] for r in seeds["bitter_R"])
    L_A = tuple(LOCATION_CUES["L_A"][1])
    L_B = tuple(LOCATION_CUES["L_B"][1])
    CUE_514197 = (514197,)

    if args.pairing == "control_L_B":
        legs = (("A", L_A, "sugar", sugar), ("B", L_B, "bitter", bitter))
    elif args.pairing == "control_514197":
        legs = (("A", L_A, "sugar", sugar), ("B", CUE_514197, "bitter", bitter))
    elif args.pairing == "preregistered":
        legs = (("A", L_A, "sugar", sugar), ("B", CUE_514197, "bitter", bitter))
    else:
        legs = (("A", L_A, "bitter", bitter), ("B", L_B, "sugar", sugar))

    _emit(out, {"measurement": "SETUP", "pairing": args.pairing,
                "duration_ms": dur, "acquisition_trials": n_acq,
                "probe_trials": n_probe, "threshold_hz": RETRIEVAL_THRESHOLD_HZ,
                "channel": ["cue", "sugar", "bitter", "MN9_L"],
                "legs": [{"cue": c, "bodies": list(b), "outcome": o,
                          "drive_n": len(d)} for c, b, o, d in legs]})

    def fresh():
        integ = load_real_icarus(run=args.run, seed=args.seed,
                                 trial_duration_ms=dur)
        integ.arm_learning()
        return integ

    def measure(name: str, fn) -> None:
        record: Dict[str, Any] = {"measurement": name, "pairing": args.pairing,
                                   "duration_ms": dur,
                                   "acquisition_trials": n_acq,
                                   "probe_trials": n_probe}
        try:
            record.update(fn())
            record["ok"] = True
        except Exception as exc:  # a failure is a RESULT, not a crash
            record["ok"] = False
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["traceback"] = traceback.format_exc()[-1800:]
        _emit(out, record)

    # --- 1. the baselines, on a fresh substrate ---
    def baselines() -> Dict[str, Any]:
        integ = fresh()
        integ.disarm_learning()
        out_d: Dict[str, Any] = {}
        for label, cue, _outcome, _drive in legs:
            samples = [_column_rates(integ, cue, dur, 500 + i)
                       for i in range(n_probe)]
            out_d[label] = _summarise(samples)
        return {"baselines": out_d}

    measure("BASELINES, all four channel columns", baselines)

    # --- 2. the legs, each isolated, with the FULL channel ---
    def isolated_leg(label: str, cue: Tuple[int, ...], outcome: str,
                     drive: Tuple[int, ...]) -> Dict[str, Any]:
        integ = fresh()
        integ.acquire(tuple(cue), tuple(drive), n_trials=n_acq,
                      seed_base=3300000, duration_ms=dur)
        integ.disarm_learning()
        samples = [_column_rates(integ, cue, dur, 700 + i)
                   for i in range(n_probe)]
        s = _summarise(samples)
        own = f"{outcome}_hz"
        other = "bitter_hz" if outcome == "sugar" else "sugar_hz"
        return {
            "leg": f"{label} + {outcome} (isolated)",
            "cue_bodies": list(cue),
            "outcome": outcome,
            "channels": s,
            # THE DECISION QUANTITY: the associated outcome population's rate
            # against the other outcome population's rate.
            "own_outcome_mean_hz": s[own]["mean"],
            "other_outcome_mean_hz": s[other]["mean"],
            "own_minus_other_hz": s[own]["mean"] - s[other]["mean"],
            "own_outcome_above_threshold": bool(
                s[own]["mean"] >= RETRIEVAL_THRESHOLD_HZ),
            "mn9l_mean_hz": s["mn9l_hz"]["mean"],
            "mn9l_above_threshold": bool(
                s["mn9l_hz"]["mean"] >= RETRIEVAL_THRESHOLD_HZ),
            "outcome_column_activated": bool(
                s[own]["mean"] > max(s[other]["mean"], 0.0)),
        }

    for label, cue, outcome, drive in legs:
        measure(f"LEG {label} + {outcome} (isolated), the full channel",
                lambda l=label, c=cue, o=outcome, d=drive: isolated_leg(l, c, o, d))

    # --- 3. the co-held contingency, then the A5 erasure control ---
    def co_held() -> Dict[str, Any]:
        integ = fresh()
        ids: List[str] = []
        for label, cue, outcome, drive in legs:
            res = integ.acquire(tuple(cue), tuple(drive), n_trials=n_acq,
                                 seed_base=3300000, duration_ms=dur)
            # THE CONTRACT'S KEY IS "id" - not "association_id". Reading the
            # wrong key silently yields an empty id list, which makes the A5
            # erasure control a NO-OP and leaves the "after_erasure" numbers
            # as a second copy of the before-erasure numbers. That happened
            # once in this programme and is exactly the kind of control that
            # must be asserted, never assumed.
            if isinstance(res, dict) and res.get("id"):
                ids.append(str(res["id"]))
            elif isinstance(res, dict):
                ids.append("")
        integ.disarm_learning()
        before: Dict[str, Any] = {}
        for label, cue, _o, _d in legs:
            samples = [_column_rates(integ, cue, dur, 900 + i)
                       for i in range(n_probe)]
            before[label] = _summarise(samples)
        # the A5 erasure control
        erased = False
        erase_records: List[Dict[str, Any]] = []
        if not any(ids):
            erase_records.append({"ok": False,
                                  "error": "NO ASSOCIATION IDS - the erasure "
                                           "control would have been a NO-OP"})
        for aid in ids:
            if not aid:
                continue
            try:
                rec = integ.erase(aid, 1.0)
                erased = True
                erase_records.append({"association_id": aid, "ok": True,
                                      "record": rec})
            except Exception as exc:
                erase_records.append({"association_id": aid, "ok": False,
                                      "error": f"{type(exc).__name__}: {exc}"})
        after: Dict[str, Any] = {}
        for label, cue, _o, _d in legs:
            samples = [_column_rates(integ, cue, dur, 1100 + i)
                       for i in range(n_probe)]
            after[label] = _summarise(samples)
        return {"acquired": {l: o for l, _c, o, _d in legs},
                "association_ids": ids,
                "before_erasure": before,
                "after_erasure": after,
                "erasure_applied": erased,
                "erasure_records": erase_records}

    measure("THE CO-HELD CONTINGENCY, then the A5 ERASURE CONTROL", co_held)
    _emit(out, {"measurement": "DONE", "pairing": args.pairing})
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
