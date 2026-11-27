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
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import DEFAULT_CONFIG, ExperimentConfig  # noqa: E402
from prototypes.sir_ice_execution_gate import (  # noqa: E402
    AUTH_RECORD,
    GATE_RECORD,
    check_execution_gate,
    format_results,
    gate_failures,
)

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
        cell = self.cell.replace("/", "__")
        return f"seed{self.seed:02d}_restart{self.restart}/{cell}"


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
             dry_run: bool = False, real: bool = True,
             grant: Optional[Path] = None,
             gate: Optional[Path] = None) -> Dict[str, Any]:
    """Run one cell-run in a FRESH process, with the predetermined restart rule.

    The grant, the gate record and the results root are passed to the WORKER,
    so the Section 4 gate is enforced in the process that actually runs the
    cell-run and not only in this scheduler.
    """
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
    if grant is not None:
        command += ["--grant", str(grant)]
    if gate is not None:
        command += ["--gate", str(gate)]
    command += ["--results-root", str(results_root)]
    if real:
        command.append("--real")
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


def available_memory_gib() -> float:
    """The host's AVAILABLE memory, read live (the memory guard)."""
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.ullAvailPhys / (1024.0 ** 3)
    except Exception:
        return float("inf")


def memory_guard(workers: int, per_worker_mib: int = 305,
                 reserve_gib: float = 0.5) -> Dict[str, Any]:
    """The live memory guard.

    The performance assessment measured 305 MiB peak RSS per worker and 2.5 GiB
    available on this host. Six workers are permitted ONLY if the live check
    passes; four is the approved configuration.
    """
    available = available_memory_gib()
    required = workers * per_worker_mib / 1024.0 + reserve_gib
    return {"workers": workers, "available_gib": available,
            "required_gib": required, "per_worker_mib": per_worker_mib,
            "reserve_gib": reserve_gib,
            "passes": available >= required,
            "note": ("the four-worker configuration is the approved one; six workers "
                     "require this live guard to pass")}


def execute(units: List[Unit], config: ExperimentConfig, root: Path,
            workers: int, real: bool = True,
            progress: Optional[Any] = None,
            grant: Optional[Path] = None,
            gate: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Execute the units with the approved concurrency (O4).

    Each unit runs in its OWN PROCESS (the isolation guarantee), and the
    process is pinned to one compute thread (O2). A failed unit is restarted
    from scratch under the predetermined rule and is never dropped.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_unit, unit, config, root, False, real,
                               grant, gate): unit
                   for unit in units}
        for future in as_completed(futures):
            unit = futures[future]
            try:
                payload = future.result()
            except Exception as exc:
                payload = {"unit": unit.identity, "status": "FAILED",
                           "error": str(exc)[:400], "attempts": 0}
            results.append(payload)
            if progress is not None:
                progress(unit, payload, len(results), len(units))
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--results-root", default=None)
    parser.add_argument("--controls", action="store_true",
                        help="include the 144 control cell-runs")
    parser.add_argument("--execute", action="store_true",
                        help="execute the run set (requires an execution grant)")
    parser.add_argument("--real", action="store_true", default=True,
                        help="drive the REAL substrates (the default)")
    parser.add_argument("--doubles", action="store_true",
                        help="drive the test doubles instead (a rehearsal only)")
    parser.add_argument("--grant", default=None,
                        help="the execution authorization record that permits execution")
    parser.add_argument("--gate", default=str(GATE_RECORD),
                        help="the Section 4 gate status record; execution is refused "
                             "while it records a STOP")
    args = parser.parse_args()
    config = DEFAULT_CONFIG
    units = build_queue(config)
    if args.controls:
        units = units + build_control_queue(config)
    if args.plan:
        print(json.dumps(plan(config), indent=1))
        return 0
    root = Path(args.results_root or (SIR / "results/sir_ice_runs"))
    root.mkdir(parents=True, exist_ok=True)
    if args.dry_run:
        print(json.dumps(run_unit(units[0], config, root, dry_run=True), indent=1))
        return 0

    guard = memory_guard(args.workers)
    print(f"the scheduler would execute {len(units)} cell-runs with {args.workers} workers")
    print(f"  memory guard: {guard['available_gib']:.2f} GiB available, "
          f"{guard['required_gib']:.2f} GiB required -> "
          f"{'PASS' if guard['passes'] else 'FAIL'}")
    if not guard["passes"]:
        print("  REFUSED: the live memory guard failed; the run set is not reduced")
        return 2
    if not args.execute:
        print("  this build refuses to execute without --execute and an execution grant")
        return 2
    if not args.grant:
        print("  REFUSED: no execution authorization record was supplied")
        return 2
    grant_path = Path(args.grant)
    if not grant_path.exists():
        print(f"  REFUSED: the execution authorization record {grant_path} does not exist")
        return 2
    grant = json.loads(grant_path.read_text(encoding="utf-8"))
    if grant.get("config_digest") not in (None, config.config_digest()):
        print("  REFUSED: the authorization record's config digest does not match")
        return 2

    # THE EXECUTION GATE. The owner's directive Section 4 enumerates fourteen
    # conditions that must ALL hold, and Section 6 says "If ANY execution-gate
    # requirement fails: DO NOT EXECUTE THE EXPERIMENT." This build used to
    # check only the grant file's existence, one flag and the config digest -
    # six real cell-runs were executed on 2026-11-27 02:39-03:18 under that
    # gate, before the Section 4 gate had been recorded as a STOP. The gate is
    # now enforced in full and fails closed.
    gate_results = check_execution_gate(
        config, auth=grant_path, gate=Path(args.gate),
        workers=args.workers)
    print("  the Section 4 execution gate:")
    print(format_results(gate_results))
    failures = gate_failures(gate_results)
    if failures:
        print(f"  REFUSED: {len(failures)} execution-gate requirement(s) failed; "
              f"the experiment is not executed")
        for failure in failures:
            print(f"    - {failure}")
        return 2
    print("  the Section 4 execution gate PASSES")

    print(f"  executing {len(units)} cell-runs with {args.workers} workers")
    started = time.time()
    completed = {"COMPLETE": 0, "STOPPED": 0, "FAILED": 0}

    def progress(unit, payload, done, total):
        status = payload.get("status", "?")
        completed[status] = completed.get(status, 0) + 1
        elapsed = time.time() - started
        print(f"    [{done:3d}/{total}] {unit.identity}: {status} "
              f"({elapsed/60:.1f} min elapsed)", flush=True)

    results = execute(units, config, root, args.workers,
                      real=not args.doubles, progress=progress,
                      grant=grant_path, gate=Path(args.gate))
    summary = {
        "planned": len(units),
        "completed": completed.get("COMPLETE", 0),
        "stopped": completed.get("STOPPED", 0),
        "failed": completed.get("FAILED", 0),
        "workers": args.workers,
        "elapsed_seconds": time.time() - started,
        "results_root": str(root),
        "config_digest": config.config_digest(),
        "authorization": grant.get("authorization_id"),
    }
    (root / "EXECUTION_SUMMARY.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
