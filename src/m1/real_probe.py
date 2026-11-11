"""The REAL-substrate memory probe: does the coordinator's associative-memory
contract work against the actual Icarus substrate?

This is a separate, clearly-labelled experiment from the reference-substrate
condition matrix. It answers ONE question: can the coordinator learn an
association on the real substrate and retrieve it later through the delivered
v1.1.0 API, with the retrieval judged by the substrate's own frozen criterion
(MN9_L >= 41.5 Hz)?

It does NOT run the five M1 acceptance criteria on the real substrate. The
task-level mapping from a grid location to a neural cue population is a
research question (WP2 §D.5: transfer unproven, P1 NEGATIVE-ACQUISITION), and
this probe deliberately does not pretend otherwise.

Usage:
    python -m src.m1.real_probe --out prototypes/results/m1_real_icarus_probe.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List

from .real_icarus import RealIcarusAssociativeMemory, load_cue_populations


def run_probe(cue: str = "cue", drive: str = "sugar", n_trials: int = 20,
              seed_base: int = 3_300_000) -> Dict[str, Any]:
    populations = load_cue_populations()
    if cue not in populations:
        raise KeyError(f"cue {cue!r} not in the substrate's cue populations: {sorted(populations)}")
    drive_ids = populations.get(drive, [])

    memory = RealIcarusAssociativeMemory(
        cue_populations={cue: populations[cue]},
        drive_body_ids=tuple(drive_ids),
        n_trials=n_trials,
        seed_base=seed_base,
    )
    out: Dict[str, Any] = {
        "substrate": "real-icarus",
        "api": "fly/api.py v1.1.0",
        "cue": cue,
        "drive": drive,
        "n_cue_bodies": len(populations[cue]),
        "n_drive_bodies": len(drive_ids),
        "n_trials": n_trials,
        "seed_base": seed_base,
    }

    pre = memory.probe(cue)
    out["pre_probe"] = pre

    acquired = memory.acquire(
        cue=cue,
        drive={"value": "probe", "kind": "real_substrate_probe"},
        n_trials=n_trials,
        seed_base=seed_base,
    )
    out["acquire"] = acquired

    post = memory.probe(cue)
    out["post_probe"] = post

    retrieval = memory.present_cue(cue)
    out["retrieval"] = retrieval.as_dict()

    out["behaviour_changed"] = bool(pre != post)
    out["status"] = "learning_verified" if out["behaviour_changed"] else "learning_not_verified"
    out["retrieval_above_threshold"] = bool(post.get("retrieved"))
    out["note"] = (
        "This is a contract probe on the real substrate: acquire -> present_cue -> "
        "behavioural change, judged by the substrate's own frozen MN9_L threshold "
        "(41.5 Hz). It is not an M1 acceptance-criterion result: the task-level "
        "mapping from a grid location to a neural cue population is unproven "
        "(WP2 P1 NEGATIVE-ACQUISITION)."
    )
    return out


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Real Icarus associative-memory contract probe")
    parser.add_argument("--out", default=os.path.join("prototypes", "results", "m1_real_icarus_probe.json"))
    parser.add_argument("--cue", default="cue")
    parser.add_argument("--drive", default="sugar")
    parser.add_argument("--n-trials", type=int, default=20)
    parser.add_argument("--seed-base", type=int, default=3_300_000)
    args = parser.parse_args(argv)

    result = run_probe(cue=args.cue, drive=args.drive, n_trials=args.n_trials, seed_base=args.seed_base)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    print("REAL ICARUS CONTRACT PROBE")
    print(f"  cue={result['cue']} bodies={result['n_cue_bodies']} trials={result['n_trials']}")
    print(f"  pre : {result['pre_probe']}")
    print(f"  post: {result['post_probe']}")
    print(f"  acquired: {result['acquire'].get('id')} footprint={result['acquire'].get('footprint_sha256', '')[:12]}")
    print(f"  status: {result['status']} (retrieval_above_threshold={result['retrieval_above_threshold']})")
    print(f"  written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
