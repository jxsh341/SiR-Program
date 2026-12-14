"""NEXT-1 duration characterisation.

THIS IS A BOUNDED PERFORMANCE-CHARACTERISATION TOOL, NOT A NEXT-1 EXECUTION.
It reads the REAL historical telemetry, and it runs a small double-driver
rehearsal at 1/2/4 workers to measure orchestration scaling only. It does NOT
establish that four REAL ALS-Icarus workloads scale the same way, and it does
NOT authorise or run a NEXT-1 unit.

Usage:
    python scripts/sir_next1_duration_characterisation.py \
        --workers 1 2 4 --runs-per-worker 4 --out results/sir_next1_duration_characterisation
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))
REAL_RUNS = SIR / "results" / "sir_ice_runs"
HISTORICAL_WORKER_MEASUREMENT = (SIR / "results" / "sir_ice_runs" /
                                 "CONTROL_EXECUTION_SUMMARY.json")
COST_MODEL = SIR / "results" / "sir_ice_cost_model" / "COST_MODEL.json"


def _the_cell_condition(the_telemetry_path: Path) -> str:
    """The cell condition from the telemetry file's directory."""
    return the_telemetry_path.parent.name


def _the_seed_restart(the_telemetry_path: Path) -> Tuple[int, int]:
    """The seed and restart from the telemetry file's parent directory."""
    parent = the_telemetry_path.parent.parent.name
    seed = int(parent[len("seed:"):parent.index("_restart")])
    restart = int(parent[parent.index("_restart") + len("_restart"):])
    return seed, restart


def _the_stage_wall_seconds(payload: Mapping[str, Any]) -> float:
    """The cell-run's measured wall time, from the telemetry's own totals."""
    totals = payload.get("the_totals") or {}
    wall = totals.get("wall_s")
    if wall is not None:
        return float(wall)
    stages = payload.get("the_stages") or {}
    return float(sum(stage.get("wall_s", 0.0) for stage in stages.values()))


def _the_stage_cpu_seconds(payload: Mapping[str, Any]) -> float:
    """The cell-run's measured CPU time, from the telemetry's own totals."""
    totals = payload.get("the_totals") or {}
    cpu = totals.get("cpu_s")
    if cpu is not None:
        return float(cpu)
    stages = payload.get("the_stages") or {}
    return float(sum(stage.get("cpu_s", 0.0) for stage in stages.values()))


def _the_resource_extremes(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """The observed RSS and I/O extremes from the run's resource samples."""
    samples = payload.get("the_resource_samples") or []
    rss = [int(sample["rss_bytes"]) for sample in samples
           if sample.get("rss_bytes") is not None]
    peak_rss = [int(sample["rss_peak_bytes"]) for sample in samples
                if sample.get("rss_peak_bytes") is not None]
    write = [int(sample.get("write_bytes") or 0) for sample in samples]
    return {
        "n_samples": len(samples),
        "rss_bytes_min": min(rss) if rss else None,
        "rss_bytes_max": max(rss) if rss else None,
        "rss_peak_bytes_max": max(peak_rss) if peak_rss else None,
        "write_bytes_total_max": max(write) if write else None,
    }


def the_existing_timing_evidence() -> Dict[str, Any]:
    """Extract the measured per-cell-condition timing evidence that exists."""
    by_condition: Dict[str, Dict[str, Any]] = {}
    for path in sorted(REAL_RUNS.glob("**/telemetry.json")):
        if path.parent.name.endswith(".failed"):
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as the_error:
            by_condition.setdefault("__unreadable__", {})[str(path)] = str(the_error)
            continue
        condition = _the_cell_condition(path)
        record = {
            "path": str(path.relative_to(SIR)),
            "seed": _the_seed_restart(path)[0],
            "restart": _the_seed_restart(path)[1],
            "wall_s": _the_stage_wall_seconds(payload),
            "cpu_s": _the_stage_cpu_seconds(payload),
            **_the_resource_extremes(payload),
        }
        by_condition.setdefault(condition, {"runs": []})["runs"].append(record)

    summary: Dict[str, Any] = {}
    for condition, data in sorted(by_condition.items()):
        if condition == "__unreadable__":
            summary[condition] = data
            continue
        runs = data["runs"]
        walls = [run["wall_s"] for run in runs]
        cpus = [run["cpu_s"] for run in runs]
        summary[condition] = {
            "n_runs": len(runs),
            "wall_s_mean": statistics.mean(walls) if walls else None,
            "wall_s_sd": statistics.stdev(walls) if len(walls) > 1 else 0.0,
            "wall_s_min": min(walls) if walls else None,
            "wall_s_max": max(walls) if walls else None,
            "cpu_s_mean": statistics.mean(cpus) if cpus else None,
            "cpu_s_sd": statistics.stdev(cpus) if len(cpus) > 1 else 0.0,
            "cpu_wall_ratio_mean": (
                statistics.mean(cpus) / statistics.mean(walls)
                if walls and statistics.mean(walls) else None),
            "rss_bytes_max": max((run["rss_bytes_max"] or 0 for run in runs), default=None),
            "rss_peak_bytes_max": max(
                (run["rss_peak_bytes_max"] or 0 for run in runs), default=None),
            "write_bytes_total_max": max(
                (run["write_bytes_total_max"] or 0 for run in runs), default=None),
            "runs": sorted(runs, key=lambda run: (run["seed"], run["restart"])),
        }
    return summary


def _the_host_memory() -> Dict[str, Any]:
    """The host's actual memory, when psutil is available."""
    try:
        import psutil
    except Exception:
        return {"the_psutil_available": False}
    memory = psutil.virtual_memory()
    return {
        "the_psutil_available": True,
        "the_total_bytes": int(memory.total),
        "the_available_bytes": int(memory.available),
    }


def _the_host_capacity_estimate(existing: Mapping[str, Any]) -> Dict[str, Any]:
    """An estimate of concurrent real-worker capacity from historical peaks.

    THIS IS NOT A CONCURRENT REAL-WORKLOAD MEASUREMENT. It is a conservative
    bound derived from the highest real-run RSS peak already recorded. It is
    not a substitute for an actual 1/2/4-worker real-run capacity test.
    """
    the_memory = _the_host_memory()
    the_peaks = [float(v.get("rss_peak_bytes_max") or 0)
                 for v in existing.values() if isinstance(v, Mapping)]
    the_max_peak = max(the_peaks, default=0.0)
    return {
        "the_kind_of_evidence": "ESTIMATE FROM HISTORICAL PEAKS, NOT A CONCURRENT TEST",
        "the_host_memory": the_memory,
        "the_max_real_run_rss_peak_bytes": the_max_peak,
        "the_estimated_2_worker_rss_bytes": the_max_peak * 2,
        "the_estimated_4_worker_rss_bytes": the_max_peak * 4,
        "the_estimated_4_worker_rss_fits_in_total_memory": (
            the_memory.get("the_total_bytes") is not None
            and the_max_peak * 4 <= the_memory["the_total_bytes"]),
    }


def _the_worker_scaling_measurement() -> Dict[str, Any]:
    """The measured 3-worker control execution, if it exists."""
    if not HISTORICAL_WORKER_MEASUREMENT.exists():
        return {"exists": False}
    payload = json.loads(HISTORICAL_WORKER_MEASUREMENT.read_text(encoding="utf-8"))
    return {
        "exists": True,
        "path": str(HISTORICAL_WORKER_MEASUREMENT.relative_to(SIR)),
        "workers": payload.get("the_workers"),
        "elapsed_hours": payload.get("the_elapsed_hours"),
        "n_units": payload.get("the_completed"),
        "units_per_worker_hour": (
            payload.get("the_completed") / (payload.get("the_workers") *
                                            payload.get("the_elapsed_hours"))
            if payload.get("the_workers") and payload.get("the_elapsed_hours") else None),
    }


def _the_cost_model_worker_measurements() -> Dict[str, Any]:
    """The measured per-trial and worker-overhead numbers from the cost model."""
    if not COST_MODEL.exists():
        return {"exists": False}
    payload = json.loads(COST_MODEL.read_text(encoding="utf-8"))
    return {
        "exists": True,
        "path": str(COST_MODEL.relative_to(SIR)),
        "measurements": payload.get("measurements"),
        "memory": payload.get("memory"),
        "four_worker_throughput": payload.get("four_worker_throughput"),
    }


# ---------------------------------------------------------------------------
# The controlled orchestration benchmark (test doubles only)
# ---------------------------------------------------------------------------

def _the_benchmark_config():
    """A deliberately tiny config: enough phases to exercise orchestration."""
    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    return replace(DEFAULT_CONFIG,
                   sequences_per_seed=2,
                   split={"train": 1, "validation": 1, "test": 0},
                   acquisition_episodes=2,
                   probe_trials_per_sequence=1,
                   retention_gap_trials=0)


def _the_benchmark_one_unit(task: Mapping[str, Any]) -> Dict[str, Any]:
    """Run ONE tiny double-driver cell-run in its own worker process."""
    from prototypes.sir_ice_harness import DoubleSubstrateDriver, Harness, PhaseTelemetry

    start = time.perf_counter()
    outdir = Path(task["the_outdir"])
    driver = DoubleSubstrateDriver(num_neurons=15, num_nodes=5, feature_dim=6,
                                   seed=int(task["the_seed"]))
    run = Harness(_the_benchmark_config(), driver, outdir,
                  telemetry=PhaseTelemetry(enabled=False))
    result = run.run_cell_run(
        str(task["the_cell"]), int(task["the_seed"]), int(task["the_restart"]))
    end = time.perf_counter()
    return {
        "the_cell": result.get("cell"),
        "the_seed": result.get("seed"),
        "the_restart": result.get("restart"),
        "the_status": result.get("status"),
        "the_pid": os.getpid(),
        "the_wall_s": end - start,
        "the_outdir": str(outdir),
    }


def _the_orchestration_scaling(workers: Sequence[int], runs_per_worker: int,
                               out_root: Path) -> Dict[str, Any]:
    """Measure the orchestration's throughput at 1/2/4 workers."""
    cells = ("C0", "C1", "C2", "C3")
    results: Dict[str, Any] = {}
    for worker_count in workers:
        worker_count = int(worker_count)
        n_runs = max(1, worker_count * int(runs_per_worker))
        tasks: List[Dict[str, Any]] = []
        for index in range(n_runs):
            cell = cells[index % len(cells)]
            seed = index % 4
            restart = 0
            outdir = out_root / f"orchestration_w{worker_count:02d}" / (
                f"run{index:03d}_{cell}")
            tasks.append({
                "the_cell": cell,
                "the_seed": seed,
                "the_restart": restart,
                "the_outdir": str(outdir),
            })
        start = time.perf_counter()
        with ProcessPoolExecutor(max_workers=worker_count) as pool:
            payloads = list(pool.map(_the_benchmark_one_unit, tasks))
        elapsed = time.perf_counter() - start
        walls = [payload["the_wall_s"] for payload in payloads]
        results[str(worker_count)] = {
            "workers": worker_count,
            "n_units": len(payloads),
            "wall_s_total": elapsed,
            "wall_s_mean": statistics.mean(walls) if walls else None,
            "wall_s_sd": statistics.stdev(walls) if len(walls) > 1 else 0.0,
            "throughput_units_per_s": len(payloads) / elapsed if elapsed else None,
            "throughput_units_per_hour": len(payloads) / (elapsed / 3600.0)
                if elapsed else None,
            "pids": sorted({payload["the_pid"] for payload in payloads}),
            "the_units": payloads,
        }
    return results


# ---------------------------------------------------------------------------
# The 336-unit forecast, built from measured evidence only
# ---------------------------------------------------------------------------

def _the_next1_conditions() -> List[str]:
    """The 13 NEXT-1 cell-conditions, in the manifest's order."""
    return [
        "C0", "C1", "C2", "C3",
        "C3__full_content_shuffle", "C3__scale_matched_noise",
        "C3__stateless_substrate", "C3__pristine_restore",
        "C3__ideal_drive", "C3__misaligned_drive",
        "C3__identity_dissociation", "C3__outcome_blind_drive",
        "C1__identity_dissociation",
    ]


def _the_condition_runtime(condition: str,
                           existing: Mapping[str, Any]) -> Dict[str, Any]:
    """The measured runtime for a condition, or the closest measured analog.

    The analog is explicit. It is a PROJECTION, not a measurement, and the
    report names it as such.
    """
    if condition in existing:
        data = existing[condition]
        return {"kind": "measured", **{k: v for k, v in data.items()
                                        if k != "runs"}}
    analog = {
        "C3__full_content_shuffle": "C3__shuffled_response",
        "C3__scale_matched_noise": "C3__random_channel",
        "C3__identity_dissociation": "C3",
        "C3__outcome_blind_drive": "C3",
        "C1__identity_dissociation": "C1",
    }.get(condition)
    if analog and analog in existing:
        data = existing[analog]
        return {"kind": "measured_analog", "analog": analog,
                **{k: v for k, v in data.items() if k != "runs"}}
    return {"kind": "missing", "wall_s_mean": None, "cpu_s_mean": None}


def _the_serial_forecast(existing: Mapping[str, Any],
                         audit_seed_indices: Sequence[int]) -> Dict[str, Any]:
    """Build the 336-unit serial forecast from the measured per-cell data."""
    conditions = _the_next1_conditions()
    per_condition = {}
    total_wall_s = 0.0
    total_cpu_s = 0.0
    for condition in conditions:
        runtime = _the_condition_runtime(condition, existing)
        if runtime["wall_s_mean"] is None:
            per_condition[condition] = runtime
            continue
        n_units = 24
        per_condition[condition] = {
            **runtime,
            "n_units_in_next1": n_units,
            "wall_s_total": runtime["wall_s_mean"] * n_units,
            "cpu_s_total": runtime["cpu_s_mean"] * n_units,
        }
        total_wall_s += per_condition[condition]["wall_s_total"]
        total_cpu_s += per_condition[condition]["cpu_s_total"]
    # The 24-unit reproducibility audit, exactly as the protocol allocates it:
    # one per cell-condition (13), two extra for each of the four
    # attribution-critical arms (8), two extra for C3 intact (2), and one extra
    # for the C1 dissociation floor (1). The timing model uses the same mean
    # wall/CPU time per condition as the main run.
    audit_counts = {condition: 1 for condition in conditions}
    for condition in ("C3__full_content_shuffle", "C3__scale_matched_noise",
                      "C3__identity_dissociation", "C3__outcome_blind_drive"):
        audit_counts[condition] = audit_counts.get(condition, 0) + 2
    audit_counts["C3"] = audit_counts.get("C3", 0) + 2
    audit_counts["C1__identity_dissociation"] = \
        audit_counts.get("C1__identity_dissociation", 0) + 1
    audit_units = sum(audit_counts.values())
    audit_wall_s = 0.0
    audit_cpu_s = 0.0
    for condition in conditions:
        runtime = per_condition[condition]
        if runtime.get("wall_s_mean") is None:
            continue
        n_audit_units = audit_counts.get(condition, 0)
        audit_wall_s += runtime["wall_s_mean"] * n_audit_units
        audit_cpu_s += runtime["cpu_s_mean"] * n_audit_units
    return {
        "schema": "sir-next1-duration-forecast-v1",
        "the_kind_of_evidence": "ENGINEERING FORECAST, NOT SCIENTIFIC EVIDENCE",
        "the_basis": ("measured per-condition telemetry from the completed "
                      "240-run real set; missing conditions use the closest "
                      "measured analog, which is declared and never hidden"),
        "the_conditions": per_condition,
        "the_main_units": 312,
        "the_audit_units": audit_units,
        "the_audit_allocation": audit_counts,
        "the_total_units": 312 + audit_units,
        "the_serial_wall_s": total_wall_s + audit_wall_s,
        "the_serial_cpu_s": total_cpu_s + audit_cpu_s,
        "the_serial_wall_hours": (total_wall_s + audit_wall_s) / 3600.0,
        "the_serial_cpu_hours": (total_cpu_s + audit_cpu_s) / 3600.0,
        "the_audit_seed_indices": list(audit_seed_indices),
    }


def _the_parallel_forecast(serial: Mapping[str, Any],
                           orchestration: Mapping[str, Any],
                           historical_worker: Mapping[str, Any],
                           cost_model: Mapping[str, Any]) -> Dict[str, Any]:
    """Project the 336-unit wall time from measured scaling evidence.

    THIS IS A MODEL. It is built from measured serial per-condition times and
    measured orchestration throughput. It is NOT a claim that the experiment
    has run.
    """
    out: Dict[str, Any] = {
        "schema": "sir-next1-duration-forecast-parallel-v1",
        "the_kind_of_evidence": "ENGINEERING FORECAST, NOT SCIENTIFIC EVIDENCE",
        "the_basis": ("measured serial per-condition times, measured 3-worker "
                      "control execution, and measured 1/2/4-worker "
                      "orchestration throughput on the test doubles"),
        "the_serial_wall_hours": serial.get("the_serial_wall_hours"),
        "the_worker_scaling": orchestration,
        "the_historical_3_worker_measurement": historical_worker,
        "the_cost_model_worker_measurements": cost_model,
    }
    # The actual scaling efficiency is measured on the DOUBLE-DRIVER
    # orchestration only. It is NOT demonstrated real-substrate efficiency.
    if "1" in orchestration and "4" in orchestration:
        t1 = orchestration["1"]["throughput_units_per_s"]
        t4 = orchestration["4"]["throughput_units_per_s"]
        if t1 and t4:
            out["the_measured_double_driver_4_worker_speedup"] = t4 / t1
            out["the_measured_double_driver_4_worker_efficiency"] = (t4 / t1) / 4.0
    if "1" in orchestration and "2" in orchestration:
        t1 = orchestration["1"]["throughput_units_per_s"]
        t2 = orchestration["2"]["throughput_units_per_s"]
        if t1 and t2:
            out["the_measured_double_driver_2_worker_speedup"] = t2 / t1
            out["the_measured_double_driver_2_worker_efficiency"] = (t2 / t1) / 2.0
    # The forecast uses the measured double-driver 4-worker efficiency when
    # available. That is a PROJECTION, not a validated real-substrate schedule.
    efficiency = out.get("the_measured_double_driver_4_worker_efficiency")
    if efficiency:
        workers = 4
        serial_hours = serial.get("the_serial_wall_hours")
        out["the_projected_parallel_forecast"] = {
            "workers": workers,
            "the_efficiency_basis": "measured double-driver orchestration scaling",
            "efficiency": efficiency,
            "wall_hours": serial_hours / (workers * efficiency)
                if serial_hours else None,
            "wall_days": (serial_hours / (workers * efficiency) / 24.0)
                if serial_hours else None,
        }
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--runs-per-worker", type=int, default=4)
    parser.add_argument("--out", default="results/sir_next1_duration_characterisation")
    args = parser.parse_args(argv)

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    existing = the_existing_timing_evidence()
    historical_worker = _the_worker_scaling_measurement()
    cost_model = _the_cost_model_worker_measurements()
    orchestration = _the_orchestration_scaling(args.workers, args.runs_per_worker,
                                               out_root)
    serial = _the_serial_forecast(existing, audit_seed_indices=range(24))
    parallel = _the_parallel_forecast(serial, orchestration, historical_worker,
                                      cost_model)
    report = {
        "the_schema": "sir-next1-duration-characterisation-v1",
        "the_kind_of_evidence": "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE",
        "the_boundary": ("this is performance characterisation only; it runs no "
                         "NEXT-1 unit, grants nothing and consumes no "
                         "preregistered outcome"),
        "the_host": {
            "the_platform": sys.platform,
            "the_logical_cpus": os.cpu_count(),
            "the_host_capacity_estimate": _the_host_capacity_estimate(existing),
        },
        "the_existing_timing_evidence": existing,
        "the_historical_3_worker_measurement": historical_worker,
        "the_cost_model_worker_measurements": cost_model,
        "the_controlled_orchestration_scaling": orchestration,
        "the_serial_forecast": serial,
        "the_parallel_forecast": parallel,
    }
    out_path = out_root / "sir_next1_duration_characterisation.json"
    out_path.write_text(json.dumps(report, indent=1, sort_keys=True,
                                   default=str) + "\n", encoding="utf-8")
    print(f"the duration-characterisation report: {out_path}")
    print(json.dumps({
        "the_serial_wall_hours": serial.get("the_serial_wall_hours"),
        "the_serial_cpu_hours": serial.get("the_serial_cpu_hours"),
        "the_measured_double_driver_4_worker_efficiency":
            parallel.get("the_measured_double_driver_4_worker_efficiency"),
        "the_projected_parallel_wall_hours":
            (parallel.get("the_projected_parallel_forecast") or {}).get("wall_hours"),
    }, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
