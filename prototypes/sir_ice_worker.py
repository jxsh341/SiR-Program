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
    args = parser.parse_args()

    config = DEFAULT_CONFIG
    if args.config_digest and args.config_digest != config.config_digest():
        print(f"REFUSED config_digest_mismatch: the worker runs configuration "
              f"{config.config_digest()} but was invoked with {args.config_digest()}")
        return 2

    if args.real:
        from prototypes.sir_ice_harness import RealSubstrateDriver
        from src.integration.als_real import load_real_als
        from src.integration.icarus_real import load_real_icarus

        icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
        als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                            state_dim=64, seed=0)
        driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6,
                                     seed=args.seed)
    else:
        driver = DoubleSubstrateDriver(seed=args.seed)

    harness = Harness(config, driver, Path(args.outdir))
    result = harness.run_cell_run(args.cell, args.seed, args.restart)
    (Path(args.outdir) / "COMPLETED").write_text(
        json.dumps({"cell": args.cell, "seed": args.seed, "restart": args.restart,
                    "status": result.get("status"),
                    "config_digest": config.config_digest()}) + "\n", encoding="utf-8")
    print(result.get("status"))
    return 0 if result.get("status") == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
