"""SIR-ICE - one cell-run, in its own process.

    python prototypes/sir_ice_worker.py --cell C3 --seed 0 --restart 0 --outdir DIR

The scheduler invokes this. It runs ONE cell-run of the four-phase protocol and
writes its evidence to its own directory. It never touches another unit's
directory, and it never runs more than the one unit it was given.

THE GATE IS ENFORCED HERE, NOT ONLY IN THE SCHEDULER
-----------------------------------------------------
The six-run incident of 2026-11-27 02:39-03:18 happened because the
scheduler's grant gate checked almost nothing, and because this worker - the
actual execution boundary - checked NOTHING at all: it compared a config
digest and otherwise ran whatever it was told to run. A gate that is only
checked by a preparatory process is not an execution gate.

So a REAL cell-run now REQUIRES, in this process:
  - an authorization record whose implementation_authorized,
    execution_authorized and experimental_execution_authorized flags are each
    true, checked SEPARATELY;
  - the complete Section 4 gate PASSING (nine check groups, fail-closed);
  - the authorization-bound digests verifying against the LIVE files;
  - the Section 4 gate record NOT recording a STOP;
  - the run scope NOT exhausted.

A cell-run that cannot satisfy those does not run. The doubles path is a
REHEARSAL: it consumes no experiment scope, so it does not need the
authorization, but it must write under a directory whose path names it a
rehearsal, so a rehearsal can never be mistaken for an experiment unit.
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
    parser.add_argument("--grant", default=None,
                        help="the execution authorization record; REQUIRED for a "
                             "real cell-run")
    parser.add_argument("--gate", default=None,
                        help="the Section 4 gate status record; execution is "
                             "refused while it records a STOP")
    parser.add_argument("--results-root", default=None,
                        help="the run set's root, used to enforce the run scope")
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

    if args.real:
        # THE EXECUTION BOUNDARY. Everything below this point is a real
        # substrate and a real ALS, so the authorization must be established
        # HERE, in this process, before any of it is loaded.
        from prototypes.sir_ice_execution_gate import (AUTH_RECORD, GATE_RECORD,
                                                       check_execution_gate,
                                                       format_results,
                                                       gate_failures)
        grant_path = Path(args.grant) if args.grant else AUTH_RECORD
        gate_path = Path(args.gate) if args.gate else GATE_RECORD
        if not args.grant:
            print("REFUSED no_grant: a real cell-run requires an explicit "
                  "--grant; the worker does not fall back to a default grant")
            return 2
        if not grant_path.exists():
            print(f"REFUSED no_grant: the execution authorization record "
                  f"{grant_path} does not exist")
            return 2
        # THE MEMORY GUARD IS CHECKED AT THIS WORKER'S OWN COUNT. A single
        # cell-run needs one worker's memory (0.80 GiB), so it is checked
        # against ONE worker's requirement - not the batch's four. The
        # scheduler checks the batch's requirement at the real worker count,
        # live, when it starts the batch. So the resource is guarded at
        # every level that consumes it, and neither inherits the other's
        # reading.
        gate_results = check_execution_gate(
            config, auth=grant_path, gate=gate_path,
            include_memory=True, workers=1)
        failures = gate_failures(gate_results)
        if failures:
            print("REFUSED execution_gate: the Section 4 execution gate failed; "
                  "the cell-run does not run")
            print(format_results(gate_results))
            for failure in failures:
                print(f"  - {failure}")
            return 2
        # the run scope is enforced at N
        if args.results_root:
            from prototypes.sir_ice_execution_gate import check_run_count_consumption
            count_results = check_run_count_consumption(Path(args.results_root),
                                                        grant_path)
            count_failures = gate_failures(count_results)
            if count_failures:
                print("REFUSED run_scope_exhausted: the cell-run does not run")
                for failure in count_failures:
                    print(f"  - {failure}")
                return 2
        print("the Section 4 execution gate PASSES at the worker boundary")
    else:
        # A REHEARSAL consumes no experiment scope, so it needs no
        # authorization - but it must be unmistakably a rehearsal, so it can
        # never be mistaken for an experiment unit.
        if "rehearsal" not in str(outdir).lower():
            print("REFUSED rehearsal_not_marked: a doubles cell-run writes under "
                  "a directory whose path must contain 'rehearsal', so it can "
                  "never be mistaken for an experiment unit")
            return 2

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

    # THE SUBSTRATE PATH, IN THE EVIDENCE ITSELF. The completion marker
    # records it too, but the marker is a SEPARATE FILE: it can be absent, and
    # the evidence must stand on its own. Without this, the pre-flight's
    # verifier could not establish whether it was assessing the real
    # substrates or the doubles - and it would have to GUESS, from a receipt
    # field the doubles populate identically to the real substrate.
    result["substrates"] = "real" if args.real else "doubles"
    result["scope"] = "experiment" if args.real else "rehearsal"

    # O3: the completion marker is written LAST, after the evidence, so a
    # partially written directory is never mistaken for a complete cell-run.
    (outdir / "cell_run.json").write_text(
        json.dumps(result, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    (outdir / "COMPLETED").write_text(
        json.dumps({"cell": args.cell, "seed": args.seed, "restart": args.restart,
                    "status": result.get("status"),
                    "config_digest": config.config_digest(),
                    "scope": "experiment" if args.real else "rehearsal",
                    "substrates": "real" if args.real else "doubles"}) + "\n",
        encoding="utf-8")
    print(result.get("status"))
    return 0 if result.get("status") == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
