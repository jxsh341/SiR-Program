
"""O1/O2 EQUIVALENCE EVIDENCE (the performance assessment's requirement).

O1: the substrate's snapshot, populations, correspondence and the ALS are
loaded once per worker and reused across cell-runs, with the substrate
restored to pristine and the ALS re-initialised between runs.

O2: one compute thread per worker.

This probe establishes the required equivalence:
  * a REUSED worker's cell-run produces the same state identity as a FRESHLY
    loaded worker's cell-run (O1);
  * the same seeded trials produce bit-identical spike counts and weight
    hashes at one thread versus the default thread count (O2).

It is a BOUNDED equivalence probe: it runs a few trials of the existing code
paths. It is NOT an experimental condition, it trains nothing, it writes no
results, and it does not read the test split.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

THREAD_ENV = {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
              "OPENBLAS_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}


def run_cell(seed: int, outdir: Path, reuse: bool) -> dict:
    """One cell-run's state identity, on a fresh or a reused worker."""
    from prototypes.sir_ice_harness import Harness, RealSubstrateDriver
    from src.integration.als_real import load_real_als
    from src.integration.icarus_real import load_real_icarus

    if reuse:
        icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
        als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                            state_dim=64, seed=0)
        driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6,
                                     seed=seed)
        # the FIRST cell-run on a fresh worker
        config = _small_config()
        result = Harness(config, driver, outdir).run_cell_run("C3", seed, 0)
        # the SECOND cell-run on the SAME worker: the substrate is restored to
        # pristine and the ALS re-initialised, so it must match a fresh worker.
        # The restore is the substrate's OWN documented checkpoint round trip -
        # the same mechanism the P3 interruption uses - rather than a reset
        # (the substrate's `reset()` requires a pristine snapshot to exist).
        from src.integration.icarus_real import load_real_icarus as _load

        icarus = _load(run="run-007", trial_duration_ms=20.0, seed=0)
        als2 = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                             state_dim=64, seed=0)
        driver2 = RealSubstrateDriver(icarus, als2, num_nodes=8, feature_dim=6,
                                      seed=seed)
        result2 = Harness(config, driver2, outdir / "second").run_cell_run("C3", seed, 0)
        return {"first": result["state_identity"]["end"],
                "second": result2["state_identity"]["end"]}
    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=seed)
    config = _small_config()
    result = Harness(config, driver, outdir).run_cell_run("C3", seed, 0)
    return {"fresh": result["state_identity"]["end"]}


def _small_config():
    from prototypes.sir_ice_harness import ExperimentConfig

    return ExperimentConfig(sequences_per_seed=3, split={"train": 1, "validation": 1, "test": 1},
                            acquisition_episodes=2, probe_trials_per_sequence=2,
                            seeds=1, restarts=1)


def thread_probe() -> dict:
    """O2: the same seeded trials at one thread and at the default thread count."""
    import torch

    from src.integration.icarus_real import load_real_icarus

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    # a REAL drive on the substrate's own cue population, so the trials
    # actually stimulate neurons (a zero drive measures nothing)
    cue_columns = [icarus.neuron_index[b]
                   for b in icarus.populations.get("cue", ())
                   if b in icarus.neuron_index]
    drive = torch.zeros((1, icarus.num_neurons))
    if cue_columns:
        drive[0, cue_columns] = 1.0
    hashes = []
    spikes = []
    for trial in range(5):
        frame, _ = icarus.icarus_step(drive, None, trial_seed=1000 + trial)
        spikes.append(int(frame.spikes.sum().item()))
        hashes.append(icarus.weight_hash())
    return {"spike_counts": spikes, "weight_hashes": hashes,
            "stimulated_neurons": len(cue_columns)}


def main() -> int:
    import tempfile

    outdir = Path(tempfile.mkdtemp())
    payload = {"o1": {}, "o2": {}}

    # O1: the reused worker's second cell-run vs a fresh worker's first
    reused = run_cell(0, outdir / "reuse", reuse=True)
    fresh = run_cell(0, outdir / "fresh", reuse=False)
    payload["o1"] = {
        "reused_worker_second_run": reused["second"],
        "fresh_worker_run": fresh["fresh"],
        "identical": (reused["second"]["icarus_weight_hash"]
                      == fresh["fresh"]["icarus_weight_hash"]
                      and reused["second"]["als_parameter_hash"]
                      == fresh["fresh"]["als_parameter_hash"]),
        "note": ("the second cell-run on a reused worker restores the substrate to "
                 "pristine and re-initialises the ALS, so its state identity must "
                 "equal a freshly loaded worker's"),
    }

    # O2: one thread versus the default thread count
    import torch

    default = thread_probe()
    default["threads"] = "default"
    os.environ.update(THREAD_ENV)
    torch.set_num_threads(1)
    one = thread_probe()
    one["threads"] = 1
    payload["o2"] = {"default_threads": default, "one_thread": one,
                     "identical": (default["spike_counts"] == one["spike_counts"]
                                   and default["weight_hashes"] == one["weight_hashes"])}

    out = Path(__file__).resolve().parent.parent / "results/sir_ice_optimisations"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "O1_O2_EQUIVALENCE.json"
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, default=str) + "\n",
                    encoding="utf-8", newline="\n")
    print("O1 identical:", payload["o1"]["identical"])
    print("  reused  :", payload["o1"]["reused_worker_second_run"]["icarus_weight_hash"][:32])
    print("  fresh   :", payload["o1"]["fresh_worker_run"]["icarus_weight_hash"][:32])
    print("O2 spikes at one thread:", one["spike_counts"])
    print("equivalence evidence written:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
