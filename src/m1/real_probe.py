"""The real-substrate Icarus contract probe.

Implements the FIVE preregistered measurements in
`docs/M1_ICARUS_CONTRACT_PROBE.md` section 2, in order, with the
preregistered failure taxonomy and verdict rules. The protocol was committed
BEFORE this run (git show 7d4541b); nothing here is tuned after observing a
result.

    1 acquisition   - an association is registered, and the weight hash moved
    2 stability     - no guard fired
    3 retrieval     - cue-only present_cue crosses Icarus's frozen 41.5 Hz
    4 behaviour     - readout_hz after > readout_hz before
    5 retention     - 5 blank (no-port) trials change nothing and retrieval holds

This is a CONTRACT probe on the real substrate. It is not integrated M1
memory: it does not show that the association contributes causally to task
completion.

Run it with ICARUS'S OWN venv (numpy 1.26.4); the Hybrid venv's numpy 2.x
dies inside scipy.sparse on this matrix.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from typing import Any, Dict, List

from .real_icarus import (
    DEFAULT_RUN,
    ICARUS_REPO,
    RealIcarusAssociativeMemory,
    load_cue_populations,
)
from . import location_mapping as lm

RETRIEVAL_HZ = 41.5
N_BLANK_TRIALS = 5


def _blank_trials(
    memory: RealIcarusAssociativeMemory, seed_base: int, n: int = N_BLANK_TRIALS
) -> List[Dict[str, Any]]:
    """Intervening trials with NO stimulus ports.

    With no cue-role port present, Icarus's learning rule cannot fire, so
    these trials must leave the weight matrix untouched. That is what makes
    the retention measurement a measurement of retention rather than of
    re-learning.
    """
    from fly.api import InputEvent

    substrate = memory._load()
    out = []
    for i in range(n):
        obs = substrate.step(
            InputEvent(duration_ms=1000.0, seed=seed_base + i, ports=())
        )
        out.append(
            {
                "seed": seed_base + i,
                "n_spikes": obs.n_spikes,
                "weight_hash": obs.weight_hash,
            }
        )
    return out


def run_probe(
    cue: str = "cue",
    drive: str = "sugar",
    n_trials: int = 20,
    seed_base: int = 3_300_000,
    blank_seed_base: int = 3_400_000,
    repo=ICARUS_REPO,
) -> Dict[str, Any]:
    from fly.api import LifecycleError

    populations = load_cue_populations(repo)
    if cue not in populations:
        raise KeyError(
            f"cue {cue!r} not in the substrate's cue populations: {sorted(populations)}"
        )
    drive_ids = populations.get(drive, [])

    memory = RealIcarusAssociativeMemory(
        repo=repo,
        cue_populations={cue: populations[cue]},
        drive_body_ids=tuple(drive_ids),
        n_trials=n_trials,
        seed_base=seed_base,
    )

    out: Dict[str, Any] = {
        "protocol": "docs/M1_ICARUS_CONTRACT_PROBE.md",
        "preregistration_commit": "7d4541b",
        "substrate": "real-icarus",
        "api": "fly/api.py v1.1.0",
        "snapshot": DEFAULT_RUN,
        "configuration": {
            "cue": cue,
            "cue_body_ids": populations[cue],
            "drive": drive,
            "drive_body_ids": drive_ids,
            "n_trials": n_trials,
            "seed_base": seed_base,
            "trial_seeds": [seed_base + t for t in range(n_trials)],
            "duration_ms": 1000.0,
            "blank_trial_seeds": [blank_seed_base + i for i in range(N_BLANK_TRIALS)],
            "readout_body_id": 10331,
            "retrieval_threshold_hz": RETRIEVAL_HZ,
            "guard_max_spikes_per_trial": 150000,
        },
        "criteria": {},
        "measurements": {},
        "failures": [],
    }

    t0 = time.time()

    # --- pre-acquisition cue-only readout ---------------------------------
    pre = memory.probe(cue)
    out["measurements"]["pre_probe"] = pre

    # --- measurements 1+2: acquisition (the guard lives inside) -----------
    try:
        acquired = memory.acquire(
            cue=cue,
            drive={"value": "probe", "kind": "real_substrate_probe"},
            n_trials=n_trials,
            seed_base=seed_base,
        )
    except LifecycleError as exc:
        out["failures"].append(
            {"criterion": "stability", "class": "stability failure", "detail": str(exc)}
        )
        out["verdict"] = "FAIL"
        out["failure_class"] = "stability failure"
        out["elapsed_s"] = round(time.time() - t0, 1)
        return out
    except Exception as exc:  # noqa: BLE001 - classified as inconclusive
        out["failures"].append(
            {
                "criterion": "acquisition",
                "class": "inconclusive",
                "detail": f"{type(exc).__name__}: {exc}",
            }
        )
        out["verdict"] = "INCONCLUSIVE"
        out["failure_class"] = "inconclusive result"
        out["elapsed_s"] = round(time.time() - t0, 1)
        return out

    out["measurements"]["acquire"] = acquired
    out["measurements"]["post_probe"] = memory.probe(cue)
    out["measurements"]["retrieval"] = memory.present_cue(cue).as_dict()

    # --- measurement 5: retention over 5 blank (no-port) trials ------------
    try:
        out["measurements"]["blank_trials"] = _blank_trials(memory, blank_seed_base)
        out["measurements"]["post_blank_probe"] = memory.probe(cue)
        out["measurements"]["post_blank_retrieval"] = memory.present_cue(cue).as_dict()
    except LifecycleError as exc:
        out["failures"].append(
            {"criterion": "stability", "class": "stability failure", "detail": str(exc)}
        )
        out["verdict"] = "FAIL"
        out["failure_class"] = "stability failure"
        out["elapsed_s"] = round(time.time() - t0, 1)
        return out

    # --- preregistered scoring -------------------------------------------
    pre_hz = float(pre.get("readout_hz") or 0.0)
    post_hz = float(out["measurements"]["post_probe"].get("readout_hz") or 0.0)
    retained_hz = float(out["measurements"]["post_blank_probe"].get("readout_hz") or 0.0)
    pre_hash = out["measurements"]["post_probe"].get("weight_hash")
    post_hash = out["measurements"]["post_blank_probe"].get("weight_hash")

    out["criteria"] = {
        "1_acquisition": {
            "met": bool(
                acquired.get("id")
                and acquired.get("footprint_sha256")
                and acquired.get("n_edges", 0) > 0
            ),
            "n_edges": acquired.get("n_edges"),
            "id": acquired.get("id"),
            "footprint_sha256": acquired.get("footprint_sha256"),
            "weight_hash_after_acquire": acquired.get("weight_hash"),
            "weight_hash_before_acquire": pre.get("weight_hash"),
            "weights_changed": acquired.get("weight_hash") != pre.get("weight_hash"),
        },
        "2_stability": {"met": True, "detail": "no guard fired"},
        "3_cue_only_retrieval": {
            "met": bool(post_hz >= RETRIEVAL_HZ),
            "readout_hz": post_hz,
            "threshold_hz": RETRIEVAL_HZ,
        },
        "4_behavioural_change": {
            "met": bool(post_hz > pre_hz),
            "pre_hz": pre_hz,
            "post_hz": post_hz,
        },
        "5_retention": {
            "met": bool(retained_hz >= RETRIEVAL_HZ and pre_hash == post_hash),
            "retained_readout_hz": retained_hz,
            "weight_hash_before_blanks": pre_hash,
            "weight_hash_after_blanks": post_hash,
            "weights_unchanged": pre_hash == post_hash,
            "retrieval_held": bool(retained_hz >= RETRIEVAL_HZ),
        },
    }

    classes = {
        "1_acquisition": "acquisition failure",
        "2_stability": "stability failure",
        "3_cue_only_retrieval": "retrieval failure",
        "4_behavioural_change": "behavioural threshold failure",
        "5_retention": "retention failure",
    }
    for key, criterion in out["criteria"].items():
        if not criterion["met"]:
            out["failures"].append(
                {"criterion": key, "class": classes[key], "detail": criterion}
            )

    if out["failures"]:
        out["verdict"] = "FAIL"
        out["failure_class"] = out["failures"][0]["class"]
    else:
        out["verdict"] = "PASS"
        out["failure_class"] = None

    out["n_repetitions"] = 1
    out["scope_note"] = (
        "n=1 repetition. The multi-repetition protocol is PROPOSED FOR REVIEW in "
        "docs/M1_ICARUS_CONTRACT_PROBE.md section 6 and was NOT executed: no "
        "preregistered sample size existed for this probe."
    )
    out["non_claims"] = [
        "does not establish integrated M1 memory",
        "does not establish that arbitrary task content can be encoded as a neural cue",
        "does not establish retention beyond the 5 blank trials measured",
        "does not establish any ALS contribution",
    ]
    out["elapsed_s"] = round(time.time() - t0, 1)
    return out


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Real Icarus contract probe (preregistered)"
    )
    parser.add_argument(
        "--out",
        default=os.path.join("prototypes", "results", "m1_real_icarus_probe.json"),
    )
    parser.add_argument(
        "--log",
        default=os.path.join("prototypes", "results", "m1_real_icarus_probe.log"),
    )
    parser.add_argument("--cue", default="cue")
    parser.add_argument("--drive", default="sugar")
    parser.add_argument("--n-trials", type=int, default=20)
    parser.add_argument("--seed-base", type=int, default=3_300_000)
    args = parser.parse_args(argv)

    result = run_probe(
        cue=args.cue,
        drive=args.drive,
        n_trials=args.n_trials,
        seed_base=args.seed_base,
    )

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    with open(args.log, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(result, indent=1))

    cfg = result["configuration"]
    print("REAL ICARUS CONTRACT PROBE (preregistered: docs/M1_ICARUS_CONTRACT_PROBE.md)")
    print(f"  config: cue={cfg['cue_body_ids']} drive={len(cfg['drive_body_ids'])} bodies "
          f"trials={cfg['n_trials']} seed_base={cfg['seed_base']}")
    m = result["measurements"]
    print(f"  pre  : readout_hz={m.get('pre_probe', {}).get('readout_hz')}")
    print(f"  acq  : id={m.get('acquire', {}).get('id')} n_edges={m.get('acquire', {}).get('n_edges')}")
    print(f"  post : readout_hz={m.get('post_probe', {}).get('readout_hz')} "
          f"retrieved={m.get('post_probe', {}).get('retrieved')}")
    print(f"  blank: readout_hz={m.get('post_blank_probe', {}).get('readout_hz')} "
          f"retrieved={m.get('post_blank_probe', {}).get('retrieved')}")
    for key, criterion in result.get("criteria", {}).items():
        print(f"  criterion {key}: met={criterion['met']}")
    print(f"  VERDICT: {result.get('verdict')} ({result.get('failure_class')})")
    print(f"  elapsed: {result.get('elapsed_s')}s")
    print(f"  written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
