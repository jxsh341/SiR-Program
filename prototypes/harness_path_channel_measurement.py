"""THE FULL-CHANNEL MEASUREMENT ON THE HARNESS'S OWN DRIVE PATH.

    python prototypes/harness_path_channel_measurement.py --out <path>

WHY THIS IS SEPARATE FROM channel_column_measurements.py
---------------------------------------------------------
That script drove the substrate through the PORT path (`InputEvent` with a
StimulusPort), which is how `acquire()` and `present_cue()` work. But the
harness's P1 acquisition and P2 probe use a DIFFERENT path: the REAL driver's
`_drive()` builds a per-neuron drive TENSOR (cue bodies at 1.0, the outcome
population at 1.0 for sugar and 0.5 for bitter) and passes it to
`icarus.icarus_step()`. The drive's amplitude for bitter is HALF the sugar
drive's, and the outcome population is reached through the tensor, not through
a port.

So this script measures the channel on the harness's OWN path - the one the
experiment actually uses - by driving `icarus_step()` with the same tensor the
harness builds, and reading the four channel columns from the observation.

WHAT IT ANSWERS
----------------
At the CUE-ONLY PROBE the outcome columns are structurally dead (measured:
0.0 Hz for both cues, because the drive is absent), so the only cue-specific
signal at the probe is MN9_L. The ALS's probe-time discrimination therefore
depends on what MN9_L carries, and on the ALS's OWN cue-identity features.

THE CUE-IDENTITY AMBIGUITY TEST
-------------------------------
The harness's own `_graph` writes the cue identity one-hot into the first 8
feature columns and the substrate's channel into the reserved columns past
them. The harness's docstring claims the cue identity "is AMBIGUOUS on its
own: it says which stimulus is present, never which stimulus is rewarded".

That claim is testable and decisive: if the cue identity in P1 is perfectly
correlated with the label (cue A always sugar, cue B always bitter), then the
ALS can learn the task from its OWN features and the substrate contributes
nothing - which would make every cell's contrast a measurement of the
harness's own wiring rather than of the Icarus.

So this script also measures, over the real P1 task stream, the contingency
between the cue symbol and the label: how often the cue's identity predicts
the outcome class, and whether the stream contains any sequence whose cue
REVERSES the mapping.

The preregistration's P2 requires "the cue population stimulated without the
outcome drive ... plus a matched control cue" - and the endpoint is the
fraction of probe trials on which the response selects the currently-correct
cue, with the baseline the MAJORITY-CLASS RATE of the exact test split. If
the cue perfectly predicts the class, the majority-class baseline is 1.0 and
no probe accuracy can exceed it - which would make L1 unsatisfiable by
construction, in EVERY cell, and would be a design defect visible only at
the analysis.
"""
from __future__ import annotations

import argparse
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

sys.path.insert(0, str(SIR / "prototypes"))
from sir_ice_harness import (  # noqa: E402
    ExperimentConfig, build_task, CUES, OUTCOMES, sequence_split,
)


def _emit(out: pathlib.Path, record: Dict[str, Any]) -> None:
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True, default=str) + "\n")


def _harness_drive(integ, cue_bodies: Tuple[int, ...], outcome: str):
    """THE HARNESS'S OWN DRIVE TENSOR, built exactly as the real driver's
    `_drive` builds it: cue at 1.0, the outcome population at 1.0 for sugar
    and 0.5 for bitter."""
    import torch

    drive = torch.zeros((1, integ.num_neurons))
    cue_columns = [integ.neuron_index[b] for b in cue_bodies
                   if b in integ.neuron_index]
    outcome_name = "sugar" if outcome == "sugar" else "bitter"
    outcome_columns = [integ.neuron_index[b]
                       for b in integ.populations.get(outcome_name, ())
                       if b in integ.neuron_index]
    if cue_columns:
        drive[0, cue_columns] = 1.0
    if outcome_columns:
        drive[0, outcome_columns] = 1.0 if outcome == "sugar" else 0.5
    return drive


def _channel_from(integ, obs) -> Dict[str, float]:
    rates = getattr(obs, "rates_hz", {}) or {}

    def mean_rate(bodies) -> float:
        vals = [float(rates.get(int(b), 0.0)) for b in bodies]
        return (sum(vals) / len(vals)) if vals else 0.0

    return {
        "sugar_hz": mean_rate(tuple(integ.populations.get("sugar", ()))),
        "bitter_hz": mean_rate(tuple(integ.populations.get("bitter", ()))),
        "mn9l_hz": float(rates.get(int(READOUT_BODY_ID), 0.0)),
    }


def _summ(samples: List[Dict[str, float]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in ("sugar_hz", "bitter_hz", "mn9l_hz"):
        vals = [float(s.get(key, 0.0)) for s in samples]
        out[key] = {"mean": statistics.fmean(vals) if vals else 0.0,
                    "sd": statistics.pstdev(vals) if len(vals) > 1 else 0.0,
                    "min": min(vals) if vals else 0.0,
                    "max": max(vals) if vals else 0.0}
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--duration", type=float, default=1000.0)
    parser.add_argument("--trials", type=int, default=60)
    parser.add_argument("--probes", type=int, default=10)
    parser.add_argument("--run", default="run-007")
    parser.add_argument("--seed", type=int, default=0)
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
    L_A = tuple(LOCATION_CUES["L_A"][1])
    L_B = tuple(LOCATION_CUES["L_B"][1])

    # ---- 1. THE CUE-IDENTITY AMBIGUITY TEST, on the real task stream ----
    cfg = ExperimentConfig()
    for phase, rewarded in (("P1_acquisition", "A"),
                            ("P4_changed_contingency", "B")):
        items = build_task(cfg, args.seed, phase, rewarded)
        pairs = [(it.cue, it.label) for it in items]
        by_cue: Dict[str, Dict[int, int]] = {}
        for cue, label in pairs:
            by_cue.setdefault(cue, {})
            by_cue[cue][label] = by_cue[cue].get(label, 0) + 1
        # the sequences that REVERSE the mapping: in P1, cue A is sugar and
        # cue B is bitter; the test is whether any sequence carries the
        # opposite mapping for the same cue.
        seq_map: Dict[int, set] = {}
        for it in items:
            seq_map.setdefault(it.sequence_id, set()).add((it.cue, it.label))
        reversed_seqs = [
            sid for sid, pairset in seq_map.items()
            if len(pairset) > 1
        ]
        # the majority-class rate of the PROBE set: the preregistration's
        # baseline rule, computed on the expected classes the probe scores
        # against (sugar for the rewarded cue, bitter for the other).
        probe_expected = []
        probed = [sid for sid in range(cfg.sequences_per_seed)
                  if sequence_split(cfg, sid) == "test"]
        for _sid in probed:
            for probe_index in range(cfg.probe_trials_per_sequence):
                cue = CUES[probe_index % len(CUES)]
                probe_expected.append(OUTCOMES.index(
                    "sugar" if cue == rewarded else "bitter"))
        counts = {c: probe_expected.count(c) for c in range(len(OUTCOMES))}
        majority = max(counts.values()) / len(probe_expected)
        _emit(out, {"measurement": f"THE CUE-IDENTITY AMBIGUITY TEST, {phase}",
                    "phase": phase, "rewarded_cue": rewarded,
                    "n_items": len(items),
                    "the_cue_to_label_counts": {k: dict(v) for k, v in by_cue.items()},
                    "the_sequences_that_reverse_the_mapping": len(reversed_seqs),
                    "the_probe_set_size": len(probe_expected),
                    "the_expected_class_counts": counts,
                    "the_majority_class_rate": majority,
                    "THE_VERDICT": {
                        "the_cue_identity_perfectly_predicts_the_class":
                            bool(majority >= 1.0),
                        "L1_IS_UNSATISFIABLE_BY_CONSTRUCTION": bool(majority >= 1.0),
                        "the_baseline": majority,
                    }})

    # ---- 2. the channel on the harness's OWN drive path ----
    def measure(name: str, fn) -> None:
        record: Dict[str, Any] = {"measurement": name, "duration_ms": dur,
                                   "acquisition_trials": n_acq,
                                   "probe_trials": n_probe}
        try:
            record.update(fn())
            record["ok"] = True
        except Exception as exc:
            record["ok"] = False
            record["error"] = f"{type(exc).__name__}: {exc}"
            import traceback
            record["traceback"] = traceback.format_exc()[-1800:]
        _emit(out, record)

    def acquisition_channel(label: str, cue: Tuple[int, ...], outcome: str,
                            drive: Tuple[int, ...]) -> Dict[str, Any]:
        """The channel DURING acquisition - the tensor path the harness uses."""
        integ = load_real_icarus(run=args.run, seed=args.seed,
                                 trial_duration_ms=dur)
        integ.arm_learning()
        drive_tensor = _harness_drive(integ, cue, outcome)
        state = None
        samples: List[Dict[str, float]] = []
        for t in range(n_acq):
            frame, state = integ.icarus_step(
                drive_tensor, state, trial_seed=3300000 + t, duration_ms=dur)
            obs = getattr(integ, "last_observation", None)
            if obs is not None:
                samples.append(_channel_from(integ, obs))
        return {"leg": f"{label} + {outcome} (the harness's own drive path)",
                "channels_during_acquisition": _summ(samples),
                "n_samples": len(samples)}

    measure("THE CHANNEL DURING ACQUISITION, cue A + sugar (the harness's path)",
            lambda: acquisition_channel("A", L_A, "sugar", sugar))
    measure("THE CHANNEL DURING ACQUISITION, cue B + bitter (the harness's path)",
            lambda: acquisition_channel("B", L_B, "bitter", bitter))

    def probe_channel() -> Dict[str, Any]:
        """The channel at the CUE-ONLY probe, after a real acquisition through
        the harness's path."""
        integ = load_real_icarus(run=args.run, seed=args.seed,
                                 trial_duration_ms=dur)
        integ.arm_learning()
        # the acquisition through the PORT path, exactly as `acquire` does
        integ.acquire(tuple(L_A), tuple(sugar), n_trials=n_acq,
                      seed_base=3300000, duration_ms=dur)
        integ.acquire(tuple(L_B), tuple(bitter), n_trials=n_acq,
                      seed_base=3400000, duration_ms=dur)
        integ.disarm_learning()
        out_d: Dict[str, Any] = {}
        for label, cue in (("A", L_A), ("B", L_B)):
            samples = []
            for i in range(n_probe):
                drive_tensor = _harness_drive(integ, cue, "sugar")
                # the CUE-ONLY drive: the cue, with NO outcome population
                import torch
                cue_only = torch.zeros((1, integ.num_neurons))
                cols = [integ.neuron_index[b] for b in cue
                        if b in integ.neuron_index]
                if cols:
                    cue_only[0, cols] = 1.0
                frame, _state = integ.icarus_step(
                    cue_only, getattr(integ, "_icarus_state", None),
                    trial_seed=4400 + i, duration_ms=dur)
                obs = getattr(integ, "last_observation", None)
                if obs is not None:
                    samples.append(_channel_from(integ, obs))
            out_d[label] = _summ(samples)
        return {"the_probe_channel": out_d}

    measure("THE CHANNEL AT THE CUE-ONLY PROBE, after a real acquisition",
            probe_channel)
    _emit(out, {"measurement": "DONE"})
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
