"""NEXT-1 real-workload concurrent capacity characterisation.

THIS IS A BOUNDED PERFORMANCE-CHARACTERISATION TOOL. It runs the REAL
ALS-Icarus workload at 1, 2 and 4 workers and records the measured resource
behaviour. It does NOT authorise or run a NEXT-1 unit, and it consumes no
preregistered outcome.

IT REFUSES TO RUN WITHOUT AN EXPLICIT PERFORMANCE-CHARACTERISATION AUTHORITY.
The authority must be a JSON file whose `the_kind` is exactly
`sir-next1-performance-characterisation-authority-v1`, whose
`the_real_substrate_workload` is true, whose `the_scope` is
`performance-characterisation`, and whose `the_next1_units_consumed` is 0.

Usage:
    python scripts/sir_next1_real_capacity_characterisation.py \
        --performance-characterisation-authority PATH \
        --workers 1 2 4 \
        --runs-per-worker 1 \
        --out results/sir_next1_real_capacity_characterisation
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, Mapping, Sequence

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

THE_AUTHORITY_KIND = "sir-next1-performance-characterisation-authority-v1"
THE_AUTHORITY_SCOPE = "performance-characterisation"
THE_RESOURCE_SAMPLING_INTERVAL_S = 0.2
THE_SUCCESSFUL_STATUS = "COMPLETE"


def the_authority_is_valid(path: Path) -> tuple[bool, str]:
    """Fail closed unless the authority is explicit, separate and bounded."""
    if not path.exists():
        return False, f"the performance-characterisation authority {path} does not exist"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return False, f"the authority is not readable JSON: {the_error}"
    if payload.get("the_kind") != THE_AUTHORITY_KIND:
        return False, f"the authority's kind is not {THE_AUTHORITY_KIND!r}"
    if payload.get("the_real_substrate_workload") is not True:
        return False, "the authority does not explicitly authorise the real substrate workload"
    if payload.get("the_scope") != THE_AUTHORITY_SCOPE:
        return False, f"the authority's scope is not {THE_AUTHORITY_SCOPE!r}"
    if int(payload.get("the_next1_units_consumed", -1)) != 0:
        return False, "the authority must consume zero NEXT-1 units"
    return True, ""


def _the_real_workload_unit(task: Mapping[str, Any]) -> Dict[str, Any]:
    """Run ONE real ALS-Icarus cell-run in its own worker process.

    This is a PERFORMANCE-CHARACTERISATION run. It does not run a NEXT-1 unit
    and it does not read or produce a preregistered endpoint.
    """
    from prototypes.sir_ice_harness import (Harness, RealSubstrateDriver,
                                            DEFAULT_CONFIG)
    from src.integration.als_real import (ALS_BASE_NODE_FEATURE_DIM,
                                          als_base_checkpoint_path,
                                          load_real_als)
    from src.integration.icarus_real import load_real_icarus

    start = time.perf_counter()
    config = replace(
        DEFAULT_CONFIG,
        sequences_per_seed=10,
        split={"train": 10, "validation": 0, "test": 0},
        acquisition_episodes=1,
        probe_trials_per_sequence=1,
        retention_gap_trials=0)
    icarus = load_real_icarus(run="run-007", seed=0,
                              trial_duration_ms=config.gap_trial_duration_ms)
    base_checkpoint = als_base_checkpoint_path(int(task["the_seed"]))
    if base_checkpoint is None:
        raise RuntimeError(
            f"the ALS's base checkpoint for seed {task['the_seed']} is not available")
    als = load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM,
                        seed=int(task["the_seed"]),
                        base_checkpoint=base_checkpoint,
                        use_base_architecture=True)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8,
                                 feature_dim=ALS_BASE_NODE_FEATURE_DIM,
                                 seed=int(task["the_seed"]),
                                 substrate_trial_duration_ms=config.substrate_trial_duration_ms,
                                 gap_trial_duration_ms=config.gap_trial_duration_ms)
    outdir = Path(task["the_outdir"])
    outdir.mkdir(parents=True, exist_ok=True)
    run = Harness(config, driver, outdir)
    result = run.run_cell_run(str(task["the_cell"]), int(task["the_seed"]),
                              int(task["the_restart"]))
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


class _ResourceSampler:
    """Sample the process tree with explicit CPU priming and cumulative I/O.

    `psutil.Process.cpu_percent(None)` returns the CPU use since the previous
    call, so the first reading for a newly observed process is not meaningful.
    A newly observed process is primed once and its first CPU value is recorded
    as 0.0 and excluded from the peak.
    """

    def __init__(self) -> None:
        import psutil

        self._psutil = psutil
        self._process = psutil.Process()
        self._known_pids: set[int] = set()
        self._prime_process(self._process)

    def _prime_process(self, process: Any) -> None:
        try:
            process.cpu_percent(None)
            self._known_pids.add(process.pid)
        except Exception:
            pass

    def snapshot(self) -> Dict[str, Any]:
        import psutil

        processes = [self._process]
        processes.extend(self._process.children(recursive=True))
        rss_bytes = 0
        cpu_percent = 0.0
        unprimed_processes = 0
        read_bytes = 0
        write_bytes = 0
        for process in processes:
            try:
                if process.pid not in self._known_pids:
                    self._prime_process(process)
                    unprimed_processes += 1
                    process_cpu_percent = 0.0
                else:
                    process_cpu_percent = float(process.cpu_percent(None))
                cpu_percent += process_cpu_percent
                rss_bytes += int(process.memory_info().rss)
                try:
                    io = process.io_counters()
                    read_bytes += int(io.read_bytes)
                    write_bytes += int(io.write_bytes)
                except Exception:
                    pass
            except psutil.Error:
                continue
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "at": time.time(),
            "the_process_count": len(processes),
            "rss_bytes": int(rss_bytes),
            "cpu_percent": float(cpu_percent),
            "the_unprimed_process_count": int(unprimed_processes),
            "read_bytes": int(read_bytes),
            "write_bytes": int(write_bytes),
            "the_available_memory_bytes": int(vm.available),
            "the_total_memory_bytes": int(vm.total),
            "the_memory_percent": float(vm.percent),
            "the_swap_total_bytes": int(swap.total),
            "the_swap_used_bytes": int(swap.used),
            "the_swap_free_bytes": int(swap.free),
            "the_swap_percent": float(swap.percent),
        }


def _the_resource_summary(samples: Sequence[Mapping[str, Any]],
                          sampling_interval_s: float) -> Dict[str, Any]:
    """Peak concurrent resource usage and derived I/O rates.

    I/O counters are cumulative, so the peak values below are the largest
    observed totals, not peak I/O rates. Rates are derived from consecutive
    samples and are reported separately.
    """
    if not samples:
        return {
            "the_n_samples": 0,
            "the_sampling_interval_s": sampling_interval_s,
            "the_io_rate_semantics": (
                "the I/O counters are cumulative; rates are derived from "
                "consecutive samples"),
            "the_cpu_percent_semantics": (
                "percent of one logical CPU since the previous sample; samples "
                "with newly primed processes are excluded from the peak"),
            "the_read_bytes_per_s_mean": None,
            "the_write_bytes_per_s_mean": None,
        }
    primed_cpu_values = [
        float(sample["cpu_percent"])
        for sample in samples
        if int(sample["the_unprimed_process_count"]) == 0
    ]
    read_rates: list[float] = []
    write_rates: list[float] = []
    for previous, current in zip(samples, samples[1:]):
        delta_s = float(current["at"]) - float(previous["at"])
        if delta_s <= 0.0:
            continue
        read_delta = int(current["read_bytes"]) - int(previous["read_bytes"])
        write_delta = int(current["write_bytes"]) - int(previous["write_bytes"])
        read_rates.append(max(0.0, read_delta / delta_s))
        write_rates.append(max(0.0, write_delta / delta_s))
    return {
        "the_n_samples": len(samples),
        "the_sampling_interval_s": sampling_interval_s,
        "the_io_rate_semantics": (
            "the I/O counters are cumulative; rates are derived from "
            "consecutive samples"),
        "the_cpu_percent_semantics": (
            "percent of one logical CPU since the previous sample; samples "
            "with newly primed processes are excluded from the peak"),
        "the_rss_bytes_peak": max(int(s["rss_bytes"]) for s in samples),
        "the_cpu_percent_peak": max(primed_cpu_values) if primed_cpu_values else None,
        "the_unprimed_sample_count": sum(
            1 for s in samples if int(s["the_unprimed_process_count"]) > 0),
        "the_read_bytes_max": max(int(s["read_bytes"]) for s in samples),
        "the_write_bytes_max": max(int(s["write_bytes"]) for s in samples),
        "the_read_bytes_per_s_mean": (
            statistics.mean(read_rates) if read_rates else None),
        "the_write_bytes_per_s_mean": (
            statistics.mean(write_rates) if write_rates else None),
        "the_read_bytes_per_s_peak": (
            max(read_rates) if read_rates else None),
        "the_write_bytes_per_s_peak": (
            max(write_rates) if write_rates else None),
        "the_available_memory_bytes_min": min(
            int(s["the_available_memory_bytes"]) for s in samples),
        "the_memory_percent_peak": max(
            float(s["the_memory_percent"]) for s in samples),
        "the_swap_used_bytes_peak": max(
            int(s["the_swap_used_bytes"]) for s in samples),
        "the_swap_percent_peak": max(
            float(s["the_swap_percent"]) for s in samples),
        "the_process_count_peak": max(int(s["the_process_count"]) for s in samples),
    }


def _the_real_capacity(workers: Sequence[int], runs_per_worker: int,
                       out_root: Path) -> Dict[str, Any]:
    """Measure the real workload's throughput at 1/2/4 workers."""
    cells = ("C0", "C1", "C2", "C3")
    results: Dict[str, Any] = {}
    for worker_count in workers:
        worker_count = int(worker_count)
        n_runs = max(1, worker_count * int(runs_per_worker))
        tasks: list[Dict[str, Any]] = []
        for index in range(n_runs):
            cell = cells[index % len(cells)]
            outdir = out_root / f"real_capacity_w{worker_count:02d}" / \
                f"run{index:03d}_{cell}"
            tasks.append({
                "the_cell": cell,
                "the_seed": index % 4,
                "the_restart": 0,
                "the_outdir": str(outdir),
            })
        start = time.perf_counter()
        sampler = _ResourceSampler()
        samples: list[Dict[str, Any]] = []
        with ProcessPoolExecutor(max_workers=worker_count) as pool:
            futures = [pool.submit(_the_real_workload_unit, task) for task in tasks]
            while not all(future.done() for future in futures):
                samples.append(sampler.snapshot())
                time.sleep(0.2)
            samples.append(sampler.snapshot())
            successful_units = []
            returned_failures = []
            execution_exceptions = []
            for future in futures:
                try:
                    payload = future.result()
                except Exception as the_error:
                    execution_exceptions.append({"the_error": repr(the_error)})
                    continue
                if payload.get("the_status") == THE_SUCCESSFUL_STATUS:
                    successful_units.append(payload)
                else:
                    returned_failures.append(payload)
        elapsed = time.perf_counter() - start
        walls = [payload["the_wall_s"] for payload in successful_units]
        all_payloads = successful_units + returned_failures
        results[str(worker_count)] = {
            "workers": worker_count,
            "n_units_attempted": len(tasks),
            "n_units_succeeded": len(successful_units),
            "n_units_returned_failure": len(returned_failures),
            "n_units_exception": len(execution_exceptions),
            "wall_s_total": elapsed,
            "wall_s_mean": statistics.mean(walls) if walls else None,
            "wall_s_sd": statistics.stdev(walls) if len(walls) > 1 else 0.0,
            "throughput_units_per_s": (
                len(successful_units) / elapsed if elapsed else None),
            "throughput_units_per_hour": (
                len(successful_units) / (elapsed / 3600.0)
                if elapsed else None),
            "pids": sorted({payload["the_pid"] for payload in successful_units}),
            "the_returned_failures": returned_failures,
            "the_execution_exceptions": execution_exceptions,
            "the_resource_summary": _the_resource_summary(
                samples, THE_RESOURCE_SAMPLING_INTERVAL_S),
            "the_resource_samples": samples,
            "the_units": all_payloads,
        }
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--performance-characterisation-authority", required=True)
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--runs-per-worker", type=int, default=3)
    parser.add_argument("--out", default="results/sir_next1_real_capacity_characterisation")
    args = parser.parse_args(argv)

    the_authority_path = Path(args.performance_characterisation_authority)
    the_valid, the_reason = the_authority_is_valid(the_authority_path)
    if not the_valid:
        print("REFUSED performance_characterisation_authority")
        print(f"  - {the_reason}")
        return 2

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    the_capacity = _the_real_capacity(args.workers, args.runs_per_worker, out_root)
    report = {
        "the_schema": "sir-next1-real-capacity-characterisation-v1",
        "the_kind_of_evidence": "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE",
        "the_workload": ("REAL ALS-Icarus substrate workload. THIS IS NOT THE "
                         "COMPLETE NEXT-1 EXECUTION PATH: it does not run the "
                         "NEXT-1 runner, D3/D5 acquisition capture or the "
                         "independence gate."),
        "the_boundary": ("this is performance characterisation only; it runs no "
                         "NEXT-1 unit, grants nothing and consumes no "
                         "preregistered outcome"),
        "the_performance_characterisation_authority": {
            "the_path": str(the_authority_path),
            "the_kind": THE_AUTHORITY_KIND,
            "the_scope": THE_AUTHORITY_SCOPE,
            "the_next1_units_consumed": 0,
        },
        "the_repetitions": {
            "the_workers": list(args.workers),
            "the_runs_per_worker": int(args.runs_per_worker),
        },
        "the_host": {
            "the_platform": sys.platform,
            "the_logical_cpus": os.cpu_count(),
        },
        "the_real_capacity": the_capacity,
    }
    out_path = out_root / "sir_next1_real_capacity_characterisation.json"
    out_path.write_text(json.dumps(report, indent=1, sort_keys=True,
                                   default=str) + "\n", encoding="utf-8")
    print(f"the real-capacity report: {out_path}")
    print(json.dumps({
        str(worker): {
            "throughput_units_per_hour": data["throughput_units_per_hour"],
            "wall_s_mean": data["wall_s_mean"],
            "pids": data["pids"],
        }
        for worker, data in the_capacity.items()
    }, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
