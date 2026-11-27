"""SIR-ICE - one cell-run, in its own process.

    python prototypes/sir_ice_worker.py --cell C3 --seed 0 --restart 0 --outdir DIR

The scheduler invokes this. It runs ONE cell-run of the four-phase protocol and
writes its evidence to its own directory. It never touches another unit's
directory, and it never runs more than the one unit it was given.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (DEFAULT_CONFIG, DoubleSubstrateDriver,  # noqa: E402
                                        Harness)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cell", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--restart", type=int, required=True)
    parser.add_argument("--outdir", required=True)
    parser.add_argument("--config-digest", default=None)
    parser.add_argument("--real", action="store_true",
                        help="drive the REAL substrates instead of the doubles")
    parser.add_argument("--append-only", action="store_true", default=True,
                        help="write the evidence incrementally (O3)")
    args = parser.parse_args()

    config = DEFAULT_CONFIG
    if args.config_digest and args.config_digest != config.config_digest():
        print(f"REFUSED config_digest_mismatch: the worker runs configuration "
              f"{config.config_digest()} but was invoked with {args.config_digest()}")
        return 2

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    if args.real:
        from prototypes.sir_ice_harness import RealSubstrateDriver
        from src.integration.als_real import (ALS_BASE_NODE_FEATURE_DIM,
                                             als_base_checkpoint_path,
                                             load_real_als)
        from src.integration.icarus_real import load_real_icarus

        # O1: the snapshot, the populations, the correspondence and the ALS are
        # loaded ONCE per worker process and reused across the cell-runs this
        # worker executes. The structures are read-only; between cell-runs the
        # substrate is restored to its pristine matrix and the ALS is
        # re-initialised, so every cell-run still starts from a pristine
        # substrate and a fresh ALS.
        # The substrate's DEFAULT trial duration is the GAP duration (the
        # unstimulated retention trial, G = 15 x 20 ms = 300 ms). Every
        # acquisition and probe trial passes the CHARACTERISED duration
        # explicitly, so the substrate's characterised retrieval regime is used
        # where it matters and the approved retention interval is untouched.
        icarus = load_real_icarus(run="run-007", seed=0,
                                  trial_duration_ms=config.gap_trial_duration_ms)
        # The ALS's per-seed BASE checkpoint is the preregistration's required
        # starting state ("the ALS's **base** checkpoint for the seed; the
        # pre-trained `checkpoint_reversed.pt` must never be used"). It is
        # loaded STRICTLY: a mismatch is an error, never a partial load.
        base_checkpoint = als_base_checkpoint_path(args.seed)
        if base_checkpoint is None:
            print(f"REFUSED no_base_checkpoint: the ALS's base checkpoint for "
                  f"seed {args.seed} is not available")
            return 2
        als = load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM,
                            seed=args.seed,
                            base_checkpoint=base_checkpoint,
                            use_base_architecture=True)
        driver = RealSubstrateDriver(icarus, als, num_nodes=8,
                                     feature_dim=ALS_BASE_NODE_FEATURE_DIM,
                                     seed=args.seed,
                                     substrate_trial_duration_ms=config.substrate_trial_duration_ms,
                                     gap_trial_duration_ms=config.gap_trial_duration_ms)
    else:
        from prototypes.sir_ice_harness import DoubleSubstrateDriver

        driver = DoubleSubstrateDriver(seed=args.seed)

    harness = Harness(config, driver, outdir)
    result = harness.run_cell_run(args.cell, args.seed, args.restart)

    # O3: the completion marker is written LAST, after the evidence, so a
    # partially written directory is never mistaken for a complete cell-run.
    (outdir / "cell_run.json").write_text(
        json.dumps(result, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8")
    (outdir / "COMPLETED").write_text(
        json.dumps({"cell": args.cell, "seed": args.seed, "restart": args.restart,
                    "status": result.get("status"),
                    "config_digest": config.config_digest(),
                    "substrates": "real" if args.real else "doubles"}) + "\n",
        encoding="utf-8")
    print(result.get("status"))
    return 0 if result.get("status") == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
