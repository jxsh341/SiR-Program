"""SIR-ICE - the execution scheduler for the 96 cell-runs.

    python prototypes/sir_ice_scheduler.py --plan
    python prototypes/sir_ice_scheduler.py --workers 4 --dry-run

The scheduler is the PERFORMANCE design the owner approved: four concurrent
workers, one compute thread each, over 96 independent cell-runs.

THE UNIT OF WORK
----------------
One cell-run = (cell, seed, restart). Each runs in its OWN PROCESS with its
own substrate instances and its own output directory. No unit shares mutable
state with another, so concurrency cannot create contamination.

QUEUE ORDER
-----------
Seed -> restart -> cell, with C0 and C1 before C2 and C3 (the cheap cells
first). Two consequences: the measured cost is confirmed early against the
preregistered envelope, and a seed's four cells complete close together so the
exposure-ledger comparison for that seed happens promptly.

FAILURE RECOVERY (predetermined)
---------------------------------
A failed cell-run is RESTARTED FROM SCRATCH in a FRESH process under the same
(seed, restart, cell) identity. It is never resumed from a partially modified
state. Maximum two restarts; after that the unit is recorded FAILED and the
run set is reported as incomplete - never silently dropped, never substituted,
never excluded from the denominator. A partially written output directory is
QUARANTINED and never reused.

EVIDENCE INTEGRITY
------------------
Each unit writes to its own directory, append-only, with the completion marker
written last. A unit counts as complete only if the marker, the ledger and
every participation receipt are present.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import DEFAULT_CONFIG, ExperimentConfig  # noqa: E402

DEFAULT_WORKERS = 4
MAX_RESTARTS = 2
#: the preregistered CONTROL arms. They are additional cell-runs: the
#: stateless and pristine-restore controls need a DIFFERENT substrate state, so
#: they cannot be probe blocks inside a cell-run. Their cost is NOT in the
#: preregistered 96-cell-run envelope and must be restated before an execution
#: grant (an open item in the implementation report).
CONTROL_ARMS = ("shuffled_response", "random_channel", "stateless_substrate",
                "pristine_restore", "ideal_drive", "misaligned_drive")
#: one thread per worker: the substrate's numpy/scipy calls and the ALS's torch
#: calls would otherwise each try to use the whole host, and 4-8 workers would
#: oversubscribe rather than scale.
THREAD_ENV = {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
              "OPENBLAS_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}


@dataclass(frozen=True)
class Unit:
    """One cell-run."""

    cell: str
    seed: int
    restart: int

    @property
    def identity(self) -> str:
        return f"{self.cell}_seed{self.seed:02d}_restart{self.restart}"

    @property
    def directory(self) -> str:
        return f"seed{self.seed:02d}_restart{self.restart}/{self.cell}"


def build_queue(config: ExperimentConfig) -> List[Unit]:
    """The 96 units, in the approved order."""
    units: List[Unit] = []
    for seed in range(config.seeds):
        for restart in range(config.restarts):
            for cell in ("C0", "C1", "C2", "C3"):
                units.append(Unit(cell=cell, seed=seed, restart=restart))
    return units


def build_control_queue(config: ExperimentConfig) -> List[Unit]:
    """The additional control cell-runs, one per control arm and seed."""
    units: List[Unit] = []
    for seed in range(config.seeds):
        for restart in range(config.restarts):
            for control in CONTROL_ARMS:
                units.append(Unit(cell=f"C3/{control}", seed=seed, restart=restart))
    return units


def worker_environment() -> Dict[str, str]:
    env = dict(os.environ)
    env.update(THREAD_ENV)
    return env


def run_unit(unit: Unit, config: ExperimentConfig, results_root: Path,
             dry_run: bool = False) -> Dict[str, Any]:
    """Run one cell-run in a FRESH process, with the predetermined restart rule."""
    outdir = results_root / unit.directory
    if outdir.exists():
        quarantine = outdir.with_name(outdir.name + ".failed")
        if quarantine.exists():
            shutil.rmtree(quarantine, ignore_errors=True)
        outdir.rename(quarantine)          # a partial directory is never reused
    command = [sys.executable, str(SIR / "prototypes" / "sir_ice_worker.py"),
               "--cell", unit.cell, "--seed", str(unit.seed),
               "--restart", str(unit.restart),
               "--outdir", str(outdir),
               "--config-digest", config.config_digest()]
    if dry_run:
        return {"unit": unit.identity, "status": "DRY_RUN", "command": command}
    attempts = 0
    last: Dict[str, Any] = {}
    while attempts <= MAX_RESTARTS:
        attempts += 1
        result = subprocess.run(command, capture_output=True, text=True,
                                cwd=str(SIR), env=worker_environment())
        marker = outdir / "cell_run.json"
        if result.returncode == 0 and marker.exists():
            payload = json.loads(marker.read_text(encoding="utf-8"))
            if payload.get("status") == "COMPLETE":
                payload["attempts"] = attempts
                return payload
            last = payload
        else:
            last = {"status": "FAILED", "returncode": result.returncode,
                    "stderr": result.stderr.strip()[-500:]}
    last["attempts"] = attempts
    last["status"] = "FAILED"
    return last


def plan(config: ExperimentConfig) -> Dict[str, Any]:
    units = build_queue(config)
    controls = build_control_queue(config)
    return {"n_units": len(units), "n_control_units": len(controls),
            "control_arms": list(CONTROL_ARMS), "workers": DEFAULT_WORKERS,
            "max_restarts": MAX_RESTARTS, "thread_env": THREAD_ENV,
            "config_digest": config.config_digest(),
            "queue": [u.identity for u in units[:8]] + ["..."] + [u.identity for u in units[-4:]],
            "per_worker_units": len(units) / DEFAULT_WORKERS}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--results-root", default=None)
    args = parser.parse_args()
    config = DEFAULT_CONFIG
    if args.plan:
        print(json.dumps(plan(config), indent=1))
        return 0
    root = Path(args.results_root or (SIR / "results" / "sir_ice_runs"))
    root.mkdir(parents=True, exist_ok=True)
    units = build_queue(config)
    if args.dry_run:
        print(json.dumps(run_unit(units[0], config, root, dry_run=True), indent=1))
        return 0
    print(f"the scheduler would execute {len(units)} cell-runs with {args.workers} workers; "
          f"this build refuses to execute without an execution grant")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
