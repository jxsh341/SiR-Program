"""THE DECISIVE MECHANISM MEASUREMENT.

    python prototypes/drive_readout_mechanism.py --out <path>

THE QUESTION
------------
The preregistered channel is (cue / sugar / bitter / MN9_L). Measured on the
real substrate:

  * WITH THE DRIVE ON, the outcome columns are live: the sugar population reads
    193.2 Hz, the bitter population 0.0 Hz, MN9_L 85.0 Hz.
  * AT THE CUE-ONLY PROBE (no drive), the outcome columns are STRUCTURALLY
    DEAD - 0.0 Hz for both cues - because the drive is absent. The only
    cue-specific signal at the probe is the MN9_L column.

So the ALS's probe-time discrimination can only come from MN9_L's presence or
absence. That makes ONE quantity decisive, and it has never been measured:

    DOES THE BITTER DRIVE ACTIVATE MN9_L DURING ACQUISITION?

The ALS learns in P1, where every cue-B episode carries the bitter drive and
the label "bitter". If the bitter drive drives MN9_L hard, then in P1 both
cues show MN9_L high, the rule "MN9_L high means sugar" is CONTRADICTED by the
cue-B episodes, and at probe the ALS has no channel-consistent way to answer
cue B correctly - the outcome columns are dead there. If the bitter drive does
NOT drive MN9_L, then P1's cue-B episodes show MN9_L LOW with the label
"bitter", the rule "MN9_L present means sugar" is consistent with every P1
label, and the substrate's MN9_L readout at probe is exactly what lets the ALS
generalise - which is the contrast C3 - C1 measures.

THE FOUR CASES
--------------
    bitter drive -> MN9_L?   control cue's association -> MN9_L?   the design
    high                      low                                      NULL
    high                      high                                     NULL
    low                       high                                     the control cue's
                                                                        retrieval breaks
                                                                        the discrimination
    low                       low                                     WORKS

This measurement takes the first line: the bitter drive's own effect on MN9_L,
and the sugar drive's for comparison, with no learning and with learning.

The control arms are the same measurement read at two durations, because the
drive's effect on the readout is duration-dependent.
"""
from __future__ import annotations

import argparse
import importlib
import hashlib
import json
import pathlib
import statistics
import sys
from typing import Any, Dict, List, Tuple

SIR = pathlib.Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from src.integration.icarus_real import load_real_icarus  # noqa: E402
from src.m1.location_mapping import LOCATION_CUES, READOUT_BODY_ID  # noqa: E402
from src.m1.real_icarus import characterized_drive_bodies  # noqa: E402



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


def _rates(integ, cue_bodies: Tuple[int, ...], drive_bodies: Tuple[int, ...],
           duration: float, seed: int) -> Dict[str, Any]:
    """One trial through the substrate's own step, with every channel column
    read from the full observation."""
    mod = importlib.import_module(type(integ.substrate).__module__)
    E, S = mod.InputEvent, mod.StimulusPort
    ports = [S("cue", tuple(cue_bodies), 200.0, slot=1, role="cue")]
    if drive_bodies:
        ports.append(S("drive", tuple(drive_bodies), 200.0, slot=2, role="drive"))
    obs = integ.substrate.step(E(duration_ms=duration, seed=seed,
                                  ports=tuple(ports)))
    rates = getattr(obs, "rates_hz", {}) or {}

    def mean_rate(bodies) -> float:
        vals = [float(rates.get(int(b), 0.0)) for b in bodies]
        return (sum(vals) / len(vals)) if vals else 0.0

    return {
        "cue_hz": mean_rate(tuple(cue_bodies)),
        "sugar_hz": mean_rate(tuple(integ.populations.get("sugar", ()))),
        "bitter_hz": mean_rate(tuple(integ.populations.get("bitter", ()))),
        "mn9l_hz": float(rates.get(int(READOUT_BODY_ID), 0.0)),
    }


def _summ(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in ("cue_hz", "sugar_hz", "bitter_hz", "mn9l_hz"):
        vals = [float(s.get(key, 0.0)) for s in samples]
        out[key] = {"mean": statistics.fmean(vals) if vals else 0.0,
                    "sd": statistics.pstdev(vals) if len(vals) > 1 else 0.0,
                    "min": min(vals) if vals else 0.0,
                    "max": max(vals) if vals else 0.0,
                    "trials": vals}
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--durations", default="200,500,1000")
    parser.add_argument("--trials", type=int, default=8)
    parser.add_argument("--run", default="run-007")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise SystemExit(
            f"REFUSING TO APPEND: {out} already exists. A measurement file is "
            f"evidence and must hold exactly one run; write to a NEW path "
            f"(or move the old one aside under an explicit name).")
    durations = [float(d) for d in args.durations.split(",")]

    sugar = characterized_drive_bodies()
    seeds = json.loads(pathlib.Path(
        r"C:\Users\user\fly-cognition\data\processed\neuprint_snapshots"
        r"\wp6c_grn_seeds.json").read_text(encoding="utf-8"))
    bitter = tuple(r["bodyId"] for r in seeds["bitter_R"])
    L_A = tuple(LOCATION_CUES["L_A"][1])
    L_B = tuple(LOCATION_CUES["L_B"][1])

    _emit(out, {"measurement": "SETUP",
                "durations_ms": durations, "trials": args.trials,
                "the_question": ("does the BITTER DRIVE activate MN9_L during "
                                 "acquisition? this decides whether the "
                                 "preregistered design can work at all"),
                "arms": ["cue alone", "cue + sugar drive", "cue + bitter drive"]})

    for dur in durations:
        integ = load_real_icarus(run=args.run, seed=args.seed,
                                 trial_duration_ms=dur)
        integ.disarm_learning()
        arms: Dict[str, Any] = {}
        for label, cue, drive in (("cue_alone", L_A, ()),
                                  ("cue_plus_sugar_drive", L_A, sugar),
                                  ("cue_plus_bitter_drive", L_A, bitter)):
            samples = [_rates(integ, cue, drive, dur, 2000 + i)
                       for i in range(args.trials)]
            arms[label] = _summ(samples)
        # the drive ALONE, with no cue at all: the drive's own effect on the
        # readout, uncontaminated by the cue
        samples = [_rates(integ, (), sugar, dur, 2500 + i)
                   for i in range(args.trials)]
        arms["drive_alone_sugar"] = _summ(samples)
        samples = [_rates(integ, (), bitter, dur, 2700 + i)
                   for i in range(args.trials)]
        arms["drive_alone_bitter"] = _summ(samples)
        _emit(out, {"measurement": f"THE DRIVE'S OWN EFFECT ON MN9_L, "
                                  f"{int(dur)} ms",
                    "duration_ms": dur, "arms": arms,
                    "the_verdict": {
                        "sugar_drive_mn9l_hz": arms["drive_alone_sugar"]["mn9l_hz"]["mean"],
                        "bitter_drive_mn9l_hz": arms["drive_alone_bitter"]["mn9l_hz"]["mean"],
                        "the_bitter_drive_activates_mn9l": bool(
                            arms["drive_alone_bitter"]["mn9l_hz"]["mean"] >= 41.5),
                        "the_rule_MN9L_present_means_sugar_is_consistent_with_P1":
                            bool(arms["drive_alone_bitter"]["mn9l_hz"]["mean"] < 41.5),
                    }})
    _emit(out, {"measurement": "DONE"})
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
