"""Executable M1 demonstration -- runs the unified loop on REAL substrates.

IMPLEMENTATION AND DEMONSTRATION ONLY. This is NOT a preregistered
experiment: it consumes no experimental seed space, writes no experimental
evidence, and produces no verdict about Level 2. It produces an EXECUTABLE
artefact and an honest capability report.

Usage:
    python scripts/m1_demo.py --substrate real        # real ALS + real Icarus
    python scripts/m1_demo.py --substrate synthetic   # cheap doubles

The real-substrate run is MINUTE-SCALE: loading the Icarus snapshot and
acquiring one association dominates the wall clock (measured ~274 s for the
acquisition on this host). The synthetic run is a fast logic check and is
labelled `synthetic` in every capability result.

OUTPUT: a JSON capability report written under results/m1_demo/ and printed
as a summary. The report is a DEMONSTRATION record, not experimental
evidence.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.m1.m1_capabilities import (verify_coordination, verify_learning,
                                    verify_memory_across_tasks, verify_planning,
                                    verify_recovery)
from src.m1.m1_loop import M1Loop, M1Report

OUT_DIR = ROOT / "results" / "m1_demo"

# The characterized Icarus regime (ICA-M1-1): the GNG521 cue with the
# sugar_R drive. The drive population is what the characterized acquisition
# actually used; using the whole sugar_R population as the CUE trips the
# stability guard, so the cue stays the 2-body GNG521 population.
CUE = "L_A"

# The ALS feature vector. 16 features is the ALS checkpoint's own
# node_feature_dim (real_als.DEFAULT_INSPECTION_DIMS).
FEATURES = [0.1] * 16

# A seed base for the demonstration acquisition. This is NOT an experimental
# seed space: it is a fixed demonstration parameter, chosen to be disjoint
# from the Icarus protocol's own ranges. No seed space is consumed.
DEMO_SEED_BASE = 7_100_000


def build_real_loop() -> M1Loop:
    """The real ALS + the real Icarus substrate.

    The ALS uses its NATIVE cue addressing -- one cue prototype per
    location, decoded by the frozen G3 ridge decoder -- because a flat
    one-node feature vector measures 0/8 at EVERY horizon. The checkpoint
    is bound BY HASH, so the run cannot silently use an untrained model.

    The Icarus side uses the characterized ICA-M1-1 location API: the
    GNG521 cue with the sugar_R drive.
    """
    from src.m1.m1_als_native import build_native_als
    from src.m1.real_icarus import RealIcarusAssociativeMemory, characterized_drive_bodies

    native = build_native_als()
    drive = characterized_drive_bodies()
    am = RealIcarusAssociativeMemory(drive_body_ids=drive, n_trials=20,
                                      seed_base=DEMO_SEED_BASE)
    # the cell whose cue the ALS carries: the first cell of the frozen
    # codebook, so the encode and the decode share one codebook
    als_cell = list(native.readback["cue_cells"][0])
    return M1Loop(
        native, am, run_id="m1-demo-real",
        substrate_labels={"als": "real_als", "icarus": "real_icarus"},
        als_factory=lambda: build_native_als(),
        als_cell=als_cell,
    )


def build_synthetic_loop() -> M1Loop:
    """Cheap doubles, for exercising the loop logic deterministically."""
    from src.m1.m1_doubles import SyntheticALS, SyntheticIcarus

    wm = SyntheticALS()
    am = SyntheticIcarus()
    return M1Loop(
        wm, am, run_id="m1-demo-synthetic",
        substrate_labels={"als": "synthetic", "icarus": "synthetic"},
        als_factory=SyntheticALS,
    )


GOAL = "deliver_the_resource"
PLAN_STEPS = [
    {"step_id": "s1", "action": "recall_resource_location", "goal_ref": GOAL,
     "depends_on": ""},
    {"step_id": "s2", "action": "navigate_to_resource", "goal_ref": GOAL,
     "depends_on": "s1"},
    {"step_id": "s3", "action": "deliver_resource", "goal_ref": GOAL,
     "depends_on": "s2"},
]


def run_demo(substrate: str) -> M1Report:
    t0 = time.time()
    loop = build_real_loop() if substrate == "real" else build_synthetic_loop()
    report = M1Report(run_id=loop.run_id, started_at=loop.started_at)

    # 1. memory across tasks
    report.add(verify_memory_across_tasks(loop, FEATURES))

    # 2 + 3. multi-step reasoning, goal-directed planning
    for result in verify_planning(loop, GOAL, PLAN_STEPS):
        report.add(result)

    # 4. learning and adaptation
    report.add(verify_learning(loop, CUE, n_trials=20, seed_base=DEMO_SEED_BASE))

    # 5. continuity and recovery
    report.add(verify_recovery(loop, FEATURES))

    # 6. coordination
    report.add(verify_coordination(loop, FEATURES, CUE, n_trials=20,
                                   seed_base=DEMO_SEED_BASE))

    report.timeline = [
        {"index": s.index, "kind": s.kind, "detail": s.detail}
        for s in loop.steps
    ]
    report.substrate_evidence = {
        "substrate_labels": dict(loop.substrate_labels),
        "trajectory_digest": loop.digest(),
        "n_steps": len(loop.steps),
        "cue": CUE,
        "als_cell": loop.als_cell,
        "als_addressing": ("native_cue_prototype" if loop.als_cell
                           else "flat_feature_vector"),
        "als_readback_delay": loop.als_readback_delay(),
        "features": len(FEATURES),
        "demo_seed_base": DEMO_SEED_BASE,
        "note": ("the demonstration seed base is a fixed parameter, NOT an "
                 "experimental seed space; no experimental seed was consumed"),
    }
    report.limitations = [
        "This is a DEMONSTRATION, not a preregistered experiment: no "
        "acceptance criteria were frozen in advance and no seed space was "
        "consumed. It cannot support a Level 2 claim.",
        "Each capability is verified on ONE run of ONE configuration. A "
        "demonstration that a capability CAN hold is not evidence that it "
        "holds reliably, and no failure rate or confidence interval is "
        "available from a single run.",
        "The Icarus arm uses the characterized ICA-M1-1 configuration only "
        "(GNG521 cue, sugar_R drive, single MN9_L readout). Location identity "
        "is carried by cue/association identity, never by the readout, and "
        "the acquisition evidence behind it is n=1 exploratory pending the "
        "reviewed n=8 protocol. The G2/G3 VAL population question is open.",
        "The ALS arm uses the ALS's own delivered trained checkpoint under "
        "the G3 codebook addressing. It measures what that checkpoint can "
        "carry under that addressing, not that the ALS can carry an "
        "arbitrary code.",
        "The two memories are kept separate by construction: the ALS cue "
        "memory and the Icarus association are distinct stores and the "
        "coordinator never merges them. Coordination is therefore shown as "
        "non-interference plus joint contribution, not as a shared state.",
    ]
    report.elapsed_s = time.time() - t0
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--substrate", choices=("real", "synthetic"), default="synthetic",
                    help="which substrate to run the demonstration on")
    ap.add_argument("--out", default=None, help="output JSON path")
    args = ap.parse_args()

    report = run_demo(args.substrate)
    print(report.summary())

    out = Path(args.out) if args.out else OUT_DIR / f"{report.run_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report.as_dict(), indent=1, default=str) + "\n",
                   encoding="utf-8")
    print(f"\nreport written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
