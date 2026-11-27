"""THE CUE-IDENTITY AMBIGUITY TEST, on the real task stream.

    python prototypes/cue_identity_ambiguity_test.py --out <path>

THE QUESTION
------------
The harness's `_graph` writes the cue identity one-hot into the first 8
feature columns and the substrate's channel into the reserved columns past
them. Its docstring claims the cue identity "is AMBIGUOUS on its own: it says
which stimulus is present, never which stimulus is rewarded - that is the
substrate's contribution to make".

That claim is testable and decisive:

  * If the cue symbol PERFECTLY predicts the outcome class in P1 (cue A always
    sugar, cue B always bitter), then the ALS can learn the task from its OWN
    features, the substrate contributes nothing, and the preregistration's
    baseline rule ("the majority-class rate of the exact test split, never
    0.5") gives a baseline of 1.0 - so L1 is UNSATISFIABLE BY CONSTRUCTION in
    every cell, and no probe accuracy can exceed it.
  * If the mapping is ambiguous (some sequences reverse it), the baseline is
    below 1.0 and the substrate's channel can carry the information the cue
    cannot.

The test computes, over the REAL task stream the harness builds:
  - the cue -> label counts
  - the number of sequences whose cue reverses the mapping
  - the probe set's expected-class counts and the majority-class baseline
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from typing import Any, Dict, List

SIR = pathlib.Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes"))

from sir_ice_harness import (  # noqa: E402
    ExperimentConfig, build_task, CUES, OUTCOMES, sequence_split,
)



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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise SystemExit(
            f"REFUSING TO APPEND: {out} already exists. A measurement file is "
            f"evidence and must hold exactly one run; write to a NEW path "
            f"(or move the old one aside under an explicit name).")
    cfg = ExperimentConfig()

    _emit(out, {"measurement": "SETUP",
                "sequences_per_seed": cfg.sequences_per_seed,
                "probe_trials_per_sequence": cfg.probe_trials_per_sequence,
                "the_question": ("does the cue symbol perfectly predict the "
                                 "outcome class? if it does, the "
                                 "majority-class baseline is 1.0 and L1 is "
                                 "unsatisfiable by construction")})

    for phase, rewarded in (("P1_acquisition", "A"),
                            ("P4_changed_contingency", "B")):
        items = build_task(cfg, args.seed, phase, rewarded)
        by_cue: Dict[str, Dict[int, int]] = {}
        for it in items:
            by_cue.setdefault(it.cue, {})
            by_cue[it.cue][it.label] = by_cue[it.cue].get(it.label, 0) + 1

        seq_map: Dict[int, set] = {}
        for it in items:
            seq_map.setdefault(it.sequence_id, set()).add((it.cue, it.label))
        reversed_seqs = [sid for sid, ps in seq_map.items() if len(ps) > 1]

        probe_expected: List[int] = []
        probed = [sid for sid in range(cfg.sequences_per_seed)
                  if sequence_split(cfg, sid) == "test"]
        for _sid in probed:
            for probe_index in range(cfg.probe_trials_per_sequence):
                cue = CUES[probe_index % len(CUES)]
                probe_expected.append(OUTCOMES.index(
                    "sugar" if cue == rewarded else "bitter"))
        counts = {c: probe_expected.count(c) for c in range(len(OUTCOMES))}
        majority = max(counts.values()) / len(probe_expected)

        _emit(out, {
            "measurement": f"THE CUE-IDENTITY AMBIGUITY TEST, {phase}",
            "phase": phase, "rewarded_cue": rewarded,
            "n_items": len(items),
            "n_sequences": len(seq_map),
            "the_cue_to_label_counts": {k: {str(c): v for c, v in d.items()}
                                        for k, d in by_cue.items()},
            "the_sequences_that_reverse_the_mapping": len(reversed_seqs),
            "the_probe_set_size": len(probe_expected),
            "the_expected_class_counts": {str(k): v for k, v in counts.items()},
            "the_majority_class_rate": majority,
            "THE_VERDICT": {
                "the_cue_identity_perfectly_predicts_the_class":
                    bool(majority >= 1.0),
                "L1_IS_UNSATISFIABLE_BY_CONSTRUCTION": bool(majority >= 1.0),
                "the_baseline": majority,
                "the_maximum_attainable_probe_accuracy": 1.0,
                "the_headroom_over_the_baseline": 1.0 - majority,
            },
        })
    _emit(out, {"measurement": "DONE"})
    print("DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
