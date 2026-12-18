"""NEXT-1 real-workload concurrent capacity characterisation.

THIS IS A BOUNDED PERFORMANCE-CHARACTERISATION TOOL. It runs the REAL
ALS-Icarus workload at 1, 2 and 4 workers and records the measured resource
behaviour. It does NOT authorise or run a NEXT-1 unit, and it consumes no
preregistered outcome.

IT REFUSES TO RUN WITHOUT AN EXPLICIT PERFORMANCE-CHARACTERISATION AUTHORITY.
THE BOUNDARY IS ENFORCED **IN CODE**, NOT MERELY DESCRIBED IN DOCUMENTATION.
See `scripts/sir_next1_capacity_authority.py`. The gate requires a COMPLETE
authority schema, an explicit UNEXPIRED expiry, worker levels inside the
authority's permitted set, a plan inside the authority's execution ceiling,
and a live re-verification of EVERY bound identity — the protocol revision,
the protocol digest, the harness digest, the host identity digest, the
Icarus source commit, the Icarus dataset and connectivity digests, the ALS
source digest and all four ALS base checkpoint digests.

A MISMATCH INVALIDATES THE AUTHORITY. THE EXPECTED VALUE IS NEVER UPDATED
TO MATCH THE OBSERVED VALUE.

INSTRUMENTATION (R5-REQUIRED)
- CPU and process CPU utilisation, with primed counters.
- Per-process AND aggregate process-tree RSS.
- Available system memory, pagefile/swap utilisation.
- Per-process page-fault counters, explicitly labelled as soft+hard combined
  and therefore NOT sufficient on their own to establish active paging.
- SYSTEM-LEVEL paging I/O (page reads/sec, page writes/sec, pages in/sec,
  pages out/sec) from the Windows performance counters, which IS an
  independent indicator of actual disk-backed paging activity.
- GPU utilisation and VRAM, sampled independently of the workload.
- Storage I/O counters and derived rates.
- A per-stage baseline: ten samples over two seconds with NO workload running.
- Worker startup and shutdown overhead, and executor setup/teardown overhead.
- Checkpoint I/O (artefact inventory with digests), the checkpoint recovery
  path that actually ran (from the harness's own engineering telemetry), and
  cross-worker checkpoint collision detection.

NO WORKLOAD IS RUN BY `--instrumentation-self-test`. That mode exercises every
instrumentation channel against the workstation WITHOUT launching a single
workload execution.

Usage:
    python scripts/sir_next1_real_capacity_characterisation.py \
        --performance-characterisation-authority PATH \
        --workers 1 2 4 \
        --runs-per-worker 3 \
        --out results/sir_next1_real_capacity_characterisation

    python scripts/sir_next1_real_capacity_characterisation.py \
        --instrumentation-self-test \
        --out results/sir_next1_real_capacity_characterisation
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

THE_AUTHORITY_KIND = "sir-next1-performance-characterisation-authority-v1"
THE_AUTHORITY_SCOPE = "performance-characterisation"
THE_RESOURCE_SAMPLING_INTERVAL_S = 0.2
THE_BASELINE_SAMPLE_COUNT = 10
THE_BASELINE_INTERVAL_S = 0.2
THE_SUCCESSFUL_STATUS = "COMPLETE"
THE_TERMINATION_POLL_INTERVAL_S = 0.05
THE_TERMINATION_TIMEOUT_S = 60.0
THE_HARNESS_FILE = Path(__file__).resolve()

#: THE WINDOWS PERFORMANCE COUNTERS THAT MEASURE **ACTUAL** PAGING ACTIVITY.
#: `Page Reads/sec` and `Page Writes/sec` count pages moved between RAM AND
#: DISK. THAT IS THE HARD-PAGING SIGNAL. `Page Faults/sec` counts BOTH soft
#: and hard faults and is therefore NOT, BY ITSELF, EVIDENCE OF PAGING.
THE_PAGING_COUNTERS: Tuple[str, ...] = (
    "Page Reads/sec",
    "Page Writes/sec",
    "Pages Input/sec",
    "Pages Output/sec",
    "Page Faults/sec",
)


# --------------------------------------------------------------------------
# authority
#
# THE AUTHORITY GATE LIVES IN `scripts/sir_next1_capacity_authority.py`. IT
# ENFORCES THE COMPLETE BOUNDARY: SCHEMA, EXPIRY, WORKER LEVELS, EXECUTION
# CEILING AND EVERY BOUND IDENTITY.
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# digests
# --------------------------------------------------------------------------
def _the_sha256_file(path: Path) -> str:
    the_digest = hashlib.sha256()
    with open(path, "rb") as the_handle:
        for the_chunk in iter(lambda: the_handle.read(1024 * 1024), b""):
            the_digest.update(the_chunk)
    return the_digest.hexdigest()


def _the_sha256_tree(root: Path) -> str:
    """A directory digest: SHA-256 over the sorted `relative-path digest` lines."""
    the_lines = []
    for the_path in sorted(Path(root).rglob("*")):
        if the_path.is_file():
            the_relative = the_path.relative_to(root).as_posix()
            the_lines.append(f"{the_relative} {_the_sha256_file(the_path)}")
    return hashlib.sha256(("\n".join(the_lines) + "\n").encode("utf-8")).hexdigest()


def _the_git_revision(directory: Path) -> str:
    try:
        the_result = subprocess.run(
            ["git", "-C", str(directory), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=60)
        if the_result.returncode == 0:
            return the_result.stdout.strip()
    except Exception:
        pass
    return ""


# --------------------------------------------------------------------------
# checkpoint observation
# --------------------------------------------------------------------------
def _the_checkpoint_inventory(outdir: Path) -> Dict[str, Any]:
    """Every artefact the worker wrote, with sizes and digests.

    This is an OBSERVATION of the engineering artefacts. It reads no
    scientific endpoint.
    """
    the_outdir = Path(outdir)
    the_files: List[Dict[str, Any]] = []
    for the_path in sorted(the_outdir.rglob("*")):
        if the_path.is_file():
            the_files.append({
                "the_relative_path": the_path.relative_to(the_outdir).as_posix(),
                "the_bytes": int(the_path.stat().st_size),
                "the_sha256": _the_sha256_file(the_path),
            })
    the_checkpoint_files = [
        entry for entry in the_files
        if entry["the_relative_path"].startswith(("checkpoint/", "pristine_checkpoint/"))
    ]
    return {
        "the_outdir": str(the_outdir.resolve()),
        "the_file_count": len(the_files),
        "the_total_bytes": sum(entry["the_bytes"] for entry in the_files),
        "the_checkpoint_file_count": len(the_checkpoint_files),
        "the_checkpoint_bytes": sum(entry["the_bytes"] for entry in the_checkpoint_files),
        "the_files": the_files,
    }


def _the_collision_report(inventories: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Detect cross-worker artefact collisions and writes outside an outdir.

    **WHAT THIS DETECTOR CAN ESTABLISH**
    - Two workers claimed the SAME absolute artefact path.
    - An inventory entry resolves OUTSIDE its own worker's output directory
      (an absolute path, or a relative path that escapes it).

    **WHAT THIS DETECTOR CANNOT ESTABLISH**
    - It does NOT observe writes to arbitrary locations elsewhere on the
      filesystem. It is an INVENTORY-BASED DETECTOR over the workers' own
      output directories, not a system-wide write monitor. A write to a
      location outside those directories is INVISIBLE to it.
    - It does not prove that no other process wrote to the output root
      between the inventory and the comparison.

    The report states these limits in `the_observed_scope` so the output
    cannot be read as comprehensive write-isolation verification.
    """
    the_seen: Dict[str, List[str]] = {}
    the_outside: List[Dict[str, Any]] = []
    for the_inventory in inventories:
        the_outdir = Path(str(the_inventory.get("the_outdir", "")))
        for entry in the_inventory.get("the_files", []):
            the_relative = str(entry.get("the_relative_path", ""))
            the_absolute = str((the_outdir / the_relative).resolve())
            the_seen.setdefault(the_absolute, []).append(str(the_inventory.get("the_outdir")))
            # A FILE MUST RESOLVE **INSIDE** THE WORKER'S OWN OUTPUT
            # DIRECTORY. AN ABSOLUTE PATH, **OR **A RELATIVE PATH THAT
            # ESCAPES IT, IS AN OUT-OF-BOUND WRITE.
            try:
                the_resolved_outdir = the_outdir.resolve()
                the_is_inside = (Path(the_absolute).is_relative_to(the_resolved_outdir)
                                 if hasattr(Path, "is_relative_to")
                                 else str(the_absolute).startswith(
                                     str(the_resolved_outdir) + os.sep))
            except Exception:
                the_is_inside = False
            if not the_is_inside:
                the_outside.append({"the_path": the_absolute,
                                     "the_outdir": str(the_outdir),
                                     "the_relative_path": the_relative})
    the_collisions = [
        {"the_path": the_path, "the_outdirs": the_outdirs}
        for the_path, the_outdirs in the_seen.items() if len(the_outdirs) > 1
    ]
    return {
        "the_collision_count": len(the_collisions),
        "the_collisions": the_collisions,
        "the_out_of_bound_write_count": len(the_outside),
        "the_out_of_bound_writes": the_outside,
        "the_artefact_path_count": len(the_seen),
        "the_observed_scope": (
            "INVENTORY-BASED DETECTION over the workers' own output "
            "directories. It establishes that no two workers claimed the "
            "same absolute artefact path and that no inventory entry "
            "resolved outside its own worker's output directory. It does "
            "NOT observe writes to arbitrary locations elsewhere on the "
            "filesystem and is NOT a comprehensive write-isolation "
            "verification"),
    }


def _the_checkpoint_recovery_observation(outdir: Path) -> Dict[str, Any]:
    """The checkpoint recovery path that ACTUALLY RAN, from engineering telemetry.

    `telemetry.json` is the harness's own ENGINEERING EVIDENCE: stage timings,
    call counts and bytes written. It is not the scientific evidence and no
    value here is an experimental endpoint.
    """
    the_path = Path(outdir) / "telemetry.json"
    if not the_path.exists():
        return {"the_available": False,
                "the_reason": "telemetry.json was not written by this run"}
    try:
        the_payload = json.loads(the_path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return {"the_available": False, "the_reason": repr(the_error)}
    the_stages = the_payload.get("the_stages", {})
    the_observation: Dict[str, Any] = {
        "the_available": True,
        "the_kind_of_evidence": the_payload.get("the_kind_of_evidence"),
    }
    for the_stage in ("checkpoint_serialise", "checkpoint_restore"):
        the_entry = the_stages.get(the_stage)
        the_observation[the_stage] = {
            "the_ran": bool(the_entry),
            "the_n_calls": int(the_entry.get("n_calls", 0)) if the_entry else 0,
            "the_wall_s": the_entry.get("wall_s") if the_entry else None,
            "the_cpu_s": the_entry.get("cpu_s") if the_entry else None,
            "the_bytes_written": int(the_entry.get("bytes_written", 0)) if the_entry else 0,
        }
    the_observation["the_recovery_path_ran"] = bool(
        the_observation["checkpoint_restore"]["the_ran"])
    return the_observation


# --------------------------------------------------------------------------
# the real workload unit
# --------------------------------------------------------------------------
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

    the_start = time.perf_counter()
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
    the_startup_s = time.perf_counter() - the_start

    the_workload_start = time.perf_counter()
    result = run.run_cell_run(str(task["the_cell"]), int(task["the_seed"]),
                              int(task["the_restart"]))
    the_workload_end = time.perf_counter()
    the_workload_s = the_workload_end - the_workload_start

    the_inventory = _the_checkpoint_inventory(outdir)
    the_recovery = _the_checkpoint_recovery_observation(outdir)
    the_end = time.perf_counter()
    # `the_post_run_processing_s` IS THE INVENTORY AND TELEMETRY WORK. IT IS
    # NOT WORKER-PROCESS TERMINATION. TERMINATION IS OBSERVED BY THE PARENT,
    # WHICH SEES THE WORKER PROCESS DISAPPEAR, AND IS REPORTED SEPARATELY.
    return {
        "the_cell": result.get("cell"),
        "the_seed": result.get("seed"),
        "the_restart": result.get("restart"),
        "the_status": result.get("status"),
        "the_pid": os.getpid(),
        "the_wall_s": the_end - the_start,
        "the_startup_s": the_startup_s,
        "the_workload_s": the_workload_s,
        "the_post_run_processing_s": the_end - the_workload_end,
        "the_outdir": str(outdir),
        "the_checkpoint_inventory": the_inventory,
        "the_checkpoint_recovery": the_recovery,
    }


def _the_worker_termination_observer(the_pids: Sequence[int]) -> Dict[str, Any]:
    """Observe when the worker PROCESSES actually terminate.

    THE C1 TIMING NAMED THE INTERVAL AFTER THE WORKLOAD FINISHED AS
    "SHUTDOWN". THAT INTERVAL IS THE INVENTORY AND TELEMETRY WORK; IT IS NOT
    PROCESS TERMINATION. TERMINATION IS OBSERVED HERE, IN THE PARENT, BY
    WATCHING THE WORKER PROCESSES DISAPPEAR FROM THE PROCESS TABLE.

    The observer polls at `THE_TERMINATION_POLL_INTERVAL_S` and records the
    wall-clock instant at which EACH worker process was first seen to be
    gone. The resolution of the measurement is that poll interval.
    """
    import psutil

    the_watch: Dict[int, Any] = {}
    for the_pid in the_pids:
        try:
            the_watch[int(the_pid)] = psutil.Process(int(the_pid))
        except Exception:
            the_watch[int(the_pid)] = None
    the_start = time.perf_counter()
    the_terminated: Dict[int, float] = {}
    while len(the_terminated) < len(the_watch):
        for the_pid, the_process in the_watch.items():
            if the_pid in the_terminated:
                continue
            if the_process is None:
                the_terminated[the_pid] = time.perf_counter() - the_start
                continue
            try:
                if not the_process.is_running():
                    the_terminated[the_pid] = time.perf_counter() - the_start
            except Exception:
                the_terminated[the_pid] = time.perf_counter() - the_start
        if len(the_terminated) >= len(the_watch):
            break
        if time.perf_counter() - the_start > THE_TERMINATION_TIMEOUT_S:
            break
        time.sleep(THE_TERMINATION_POLL_INTERVAL_S)
    the_end = time.perf_counter()
    the_values = list(the_terminated.values())
    return {
        "the_pids_watched": list(the_pids),
        "the_terminated_count": len(the_terminated),
        "the_watched_count": len(the_watch),
        "the_termination_s_by_pid": {
            str(the_pid): the_seconds
            for the_pid, the_seconds in the_terminated.items()},
        "the_termination_s_max": max(the_values) if the_values else None,
        "the_termination_s_mean": (
            statistics.mean(the_values) if the_values else None),
        "the_observer_elapsed_s": the_end - the_start,
        "the_poll_interval_s": THE_TERMINATION_POLL_INTERVAL_S,
        "the_timeout_s": THE_TERMINATION_TIMEOUT_S,
        "the_semantics": (
            "the wall-clock interval from the moment the last workload "
            "result was collected until the worker PROCESS was no longer "
            "present in the process table, observed by the parent. This is "
            "ACTUAL WORKER-PROCESS TERMINATION, and it is distinct from the "
            "worker's own post-run inventory and telemetry processing"),
    }


def _the_classify_payloads(payloads: Sequence[Mapping[str, Any]],
                           execution_exceptions: Sequence[Mapping[str, Any]]
                           ) -> Dict[str, List[Any]]:
    """Successful completions, returned failures and execution exceptions.

    ONLY a returned payload whose status is exactly `COMPLETE` counts as a
    successful workload completion.
    """
    the_successful: List[Any] = []
    the_returned_failures: List[Any] = []
    for the_payload in payloads:
        if the_payload.get("the_status") == THE_SUCCESSFUL_STATUS:
            the_successful.append(the_payload)
        else:
            the_returned_failures.append(the_payload)
    return {
        "the_successful_units": the_successful,
        "the_returned_failures": the_returned_failures,
        "the_execution_exceptions": list(execution_exceptions),
    }


# --------------------------------------------------------------------------
# resource sampler
# --------------------------------------------------------------------------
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
        page_faults_total = 0
        the_process_entries: List[Dict[str, Any]] = []
        for process in processes:
            try:
                if process.pid not in self._known_pids:
                    self._prime_process(process)
                    unprimed_processes += 1
                    process_cpu_percent = 0.0
                else:
                    process_cpu_percent = float(process.cpu_percent(None))
                cpu_percent += process_cpu_percent
                the_memory = process.memory_info()
                the_rss = int(the_memory.rss)
                rss_bytes += the_rss
                the_faults = int(getattr(the_memory, "num_page_faults", 0) or 0)
                page_faults_total += the_faults
                the_process_read = 0
                the_process_write = 0
                try:
                    io = process.io_counters()
                    the_process_read = int(io.read_bytes)
                    the_process_write = int(io.write_bytes)
                    read_bytes += the_process_read
                    write_bytes += the_process_write
                except Exception:
                    pass
                the_process_entries.append({
                    "the_pid": int(process.pid),
                    "the_name": process.name(),
                    "rss_bytes": the_rss,
                    "cpu_percent": process_cpu_percent,
                    "the_page_faults_total": the_faults,
                    "read_bytes": the_process_read,
                    "write_bytes": the_process_write,
                })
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
            "the_page_faults_total": int(page_faults_total),
            "the_available_memory_bytes": int(vm.available),
            "the_total_memory_bytes": int(vm.total),
            "the_memory_percent": float(vm.percent),
            "the_swap_total_bytes": int(swap.total),
            "the_swap_used_bytes": int(swap.used),
            "the_swap_free_bytes": int(swap.free),
            "the_swap_percent": float(swap.percent),
            "the_processes": the_process_entries,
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
            "the_page_fault_semantics": (
                "per-process page-fault counters are CUMULATIVE and include "
                "SOFT faults; they are NOT sufficient on their own to "
                "establish active paging"),
            "the_read_bytes_per_s_mean": None,
            "the_write_bytes_per_s_mean": None,
        }
    primed_cpu_values = [
        float(sample["cpu_percent"])
        for sample in samples
        if int(sample["the_unprimed_process_count"]) == 0
    ]
    read_rates: List[float] = []
    write_rates: List[float] = []
    page_fault_rates: List[float] = []
    for previous, current in zip(samples, samples[1:]):
        delta_s = float(current["at"]) - float(previous["at"])
        if delta_s <= 0.0:
            continue
        read_delta = int(current["read_bytes"]) - int(previous["read_bytes"])
        write_delta = int(current["write_bytes"]) - int(previous["write_bytes"])
        fault_delta = (int(current.get("the_page_faults_total", 0))
                       - int(previous.get("the_page_faults_total", 0)))
        read_rates.append(max(0.0, read_delta / delta_s))
        write_rates.append(max(0.0, write_delta / delta_s))
        page_fault_rates.append(max(0.0, fault_delta / delta_s))
    the_per_process_peak: Dict[str, Dict[str, Any]] = {}
    for the_sample in samples:
        for the_entry in the_sample.get("the_processes", []):
            the_key = str(the_entry.get("the_pid"))
            the_current = the_per_process_peak.get(the_key)
            if the_current is None or int(the_entry.get("rss_bytes", 0)) > int(the_current["rss_bytes"]):
                the_per_process_peak[the_key] = {
                    "the_pid": the_entry.get("the_pid"),
                    "the_name": the_entry.get("the_name"),
                    "rss_bytes": int(the_entry.get("rss_bytes", 0)),
                    "the_page_faults_total": int(the_entry.get("the_page_faults_total", 0)),
                }
    return {
        "the_n_samples": len(samples),
        "the_sampling_interval_s": sampling_interval_s,
        "the_io_rate_semantics": (
            "the I/O counters are cumulative; rates are derived from "
            "consecutive samples"),
        "the_cpu_percent_semantics": (
            "percent of one logical CPU since the previous sample; samples "
            "with newly primed processes are excluded from the peak"),
        "the_page_fault_semantics": (
            "per-process page-fault counters are CUMULATIVE and include SOFT "
            "faults; they are NOT sufficient on their own to establish active "
            "paging. The SYSTEM paging I/O counters are the paging evidence"),
        "the_rss_bytes_peak": max(int(s["rss_bytes"]) for s in samples),
        "the_per_process_rss_peak": list(the_per_process_peak.values()),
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
        "the_page_faults_total_max": max(
            int(s.get("the_page_faults_total", 0)) for s in samples),
        "the_page_faults_per_s_peak": (
            max(page_fault_rates) if page_fault_rates else None),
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


def _the_baseline(sampler: _ResourceSampler, the_sample_count: int,
                  the_interval_s: float) -> Dict[str, Any]:
    """Capture a baseline with NO workload running.

    R5: ten samples over two seconds immediately before each worker level,
    recording the median of each measured quantity.
    """
    the_samples: List[Dict[str, Any]] = []
    for _ in range(the_sample_count):
        the_samples.append(sampler.snapshot())
        time.sleep(the_interval_s)
    the_summary = _the_resource_summary(the_samples, the_interval_s)
    the_baseline = {
        "the_sample_count": len(the_samples),
        "the_interval_s": the_interval_s,
        "the_duration_s": len(the_samples) * the_interval_s,
        "the_workload_running": False,
        "the_available_memory_bytes_median": statistics.median(
            int(s["the_available_memory_bytes"]) for s in the_samples),
        "the_swap_percent_median": statistics.median(
            float(s["the_swap_percent"]) for s in the_samples),
        "the_swap_used_bytes_median": statistics.median(
            int(s["the_swap_used_bytes"]) for s in the_samples),
        "the_memory_percent_median": statistics.median(
            float(s["the_memory_percent"]) for s in the_samples),
        "the_page_faults_total_median": statistics.median(
            int(s.get("the_page_faults_total", 0)) for s in the_samples),
        "the_read_bytes_median": statistics.median(
            int(s["read_bytes"]) for s in the_samples),
        "the_write_bytes_median": statistics.median(
            int(s["write_bytes"]) for s in the_samples),
        "the_resource_summary": the_summary,
        "the_samples": the_samples,
    }
    return the_baseline


# --------------------------------------------------------------------------
# GPU recorder
# --------------------------------------------------------------------------
def _the_gpu_command() -> List[str]:
    return ["nvidia-smi",
            "--query-gpu=index,name,utilization.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits", "-l", "1"]


def _the_gpu_rows(text: str) -> List[Dict[str, Any]]:
    """Parse `nvidia-smi` CSV rows into structured records."""
    the_rows: List[Dict[str, Any]] = []
    for the_line in text.splitlines():
        the_line = the_line.strip()
        if not the_line:
            continue
        try:
            the_fields = next(csv.reader(io.StringIO(the_line)))
        except Exception:
            continue
        if len(the_fields) < 5:
            continue
        try:
            the_rows.append({
                "the_index": int(the_fields[0]),
                "the_name": the_fields[1].strip(),
                "the_utilisation_percent": float(the_fields[2]),
                "the_memory_used_bytes": int(float(the_fields[3])) * 1024 * 1024,
                "the_memory_total_bytes": int(float(the_fields[4])) * 1024 * 1024,
            })
        except Exception:
            continue
    return the_rows


class _GpuRecorder:
    """Sample GPU utilisation and VRAM INDEPENDENTLY of the workload."""

    def __init__(self) -> None:
        self._process: Any = None
        self._text = ""
        self._error = ""

    def start(self) -> None:
        try:
            self._process = subprocess.Popen(
                _the_gpu_command(), stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True,
                creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0)
                               if os.name == "nt" else 0))
        except Exception as the_error:
            self._error = repr(the_error)

    def stop(self) -> None:
        if self._process is None:
            return
        try:
            self._process.terminate()
            the_stdout, the_stderr = self._process.communicate(timeout=30)
            self._text = the_stdout or ""
            if the_stderr:
                self._error = the_stderr.strip()[-400:]
        except Exception as the_error:
            self._error = repr(the_error)
        finally:
            try:
                if self._process.poll() is None:
                    self._process.kill()
            except Exception:
                pass
            self._process = None

    def summary(self) -> Dict[str, Any]:
        the_rows = _the_gpu_rows(self._text)
        if not the_rows:
            return {
                "the_available": False,
                "the_reason": self._error or "nvidia-smi returned no rows",
                "the_sample_count": 0,
            }
        return {
            "the_available": True,
            "the_sample_count": len(the_rows),
            "the_gpus": the_rows[0],
            "the_utilisation_percent_peak": max(
                row["the_utilisation_percent"] for row in the_rows),
            "the_memory_used_bytes_peak": max(
                row["the_memory_used_bytes"] for row in the_rows),
            "the_memory_total_bytes": max(
                row["the_memory_total_bytes"] for row in the_rows),
            "the_sampling_interval_s": 1.0,
            "the_semantics": (
                "GPU utilisation and VRAM sampled once per second by "
                "nvidia-smi, independently of the workload's own sampling"),
        }


# --------------------------------------------------------------------------
# paging I/O recorder
# --------------------------------------------------------------------------
def _the_paging_command(the_output_file: Path) -> List[str]:
    """`typeperf` writes CSV to a FILE, not to stdout.

    When CSV is written to stdout, `typeperf` also writes its console
    progress messages to stdout, which corrupts the CSV stream. The `-o`
    form writes a clean CSV file.
    """
    return (["typeperf"]
            + [f"\\Memory\\{counter}" for counter in THE_PAGING_COUNTERS]
            + ["-si", "1", "-o", str(the_output_file), "-f", "CSV"])


def _the_paging_rows(text: str) -> List[Dict[str, Any]]:
    """Parse `typeperf` CSV output into structured records.

    The first line is the counter header. Each later line is a timestamp
    followed by one value per counter. Blank values (the first sample) are
    skipped.
    """
    the_lines = [line for line in text.splitlines() if line.strip()]
    if not the_lines:
        return []
    the_reader = csv.reader(io.StringIO("\n".join(the_lines)))
    the_rows: List[Dict[str, Any]] = []
    try:
        next(the_reader)
    except StopIteration:
        return []
    for the_fields in the_reader:
        if len(the_fields) < 1 + len(THE_PAGING_COUNTERS):
            continue
        the_record: Dict[str, Any] = {"the_timestamp": the_fields[0]}
        the_valid = True
        for the_offset, the_counter in enumerate(THE_PAGING_COUNTERS):
            the_raw = the_fields[1 + the_offset].strip()
            if not the_raw:
                the_valid = False
                break
            try:
                the_record[the_counter] = float(the_raw)
            except ValueError:
                the_valid = False
                break
        if the_valid:
            the_rows.append(the_record)
    return the_rows


class _PagingIoRecorder:
    """Sample the SYSTEM paging I/O counters independently of the workload.

    `Page Reads/sec` and `Page Writes/sec` count pages moved between RAM and
    DISK: that is actual paging activity, and it is the paging evidence R5
    requires. `Page Faults/sec` counts soft AND hard faults and is reported
    separately so it is never mistaken for the hard-paging signal.
    """

    def __init__(self) -> None:
        self._process: Any = None
        self._text = ""
        self._error = ""
        self._output_file = Path(os.environ.get("TMPDIR", str(Path.home()))) / \
            f"the_paging_io_{os.getpid()}_{int(time.time() * 1000)}.csv"

    def start(self) -> None:
        try:
            self._process = subprocess.Popen(
                _the_paging_command(self._output_file),
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0)
                               if os.name == "nt" else 0))
        except Exception as the_error:
            self._error = repr(the_error)

    def stop(self) -> None:
        if self._process is not None:
            try:
                self._process.terminate()
                the_stdout, the_stderr = self._process.communicate(timeout=30)
                if the_stderr:
                    self._error = the_stderr.strip()[-400:]
            except Exception as the_error:
                self._error = repr(the_error)
            finally:
                try:
                    if self._process.poll() is None:
                        self._process.kill()
                except Exception:
                    pass
                self._process = None
        try:
            if self._output_file.exists():
                self._text = self._output_file.read_text(encoding="utf-8",
                                                         errors="replace")
        except Exception as the_error:
            self._error = repr(the_error)
        finally:
            try:
                if self._output_file.exists():
                    self._output_file.unlink()
            except Exception:
                pass

    def summary(self, the_baseline_row_count: int = 0) -> Dict[str, Any]:
        """Summarise the paging counters, SPLIT against the baseline window.

        `the_baseline_row_count` is how many of the leading samples were
        taken during the no-workload baseline. The remaining samples are the
        WORKLOAD PERIOD. The report therefore states the workload-period
        ELEVATION over the baseline, and how LONG an elevated level
        persisted, rather than only a peak.
        """
        the_rows = _the_paging_rows(self._text)
        if not the_rows:
            return {
                "the_available": False,
                "the_reason": self._error or "typeperf returned no usable rows",
                "the_sample_count": 0,
                "the_baseline_row_count": the_baseline_row_count,
                "the_workload_row_count": 0,
                "the_semantics": (
                    "SYSTEM-level paging I/O, not process-attributed. When the "
                    "workstation is otherwise idle, activity in the workload "
                    "window is attributable TO IT BY INFERENCE, not by direct "
                    "measurement"),
            }
        the_baseline_count = max(0, min(int(the_baseline_row_count), len(the_rows)))
        the_baseline_rows = the_rows[:the_baseline_count]
        the_workload_rows = the_rows[the_baseline_count:]
        the_report: Dict[str, Any] = {
            "the_available": True,
            "the_sample_count": len(the_rows),
            "the_baseline_row_count": the_baseline_count,
            "the_workload_row_count": len(the_workload_rows),
            "the_page_reads_per_s_peak": max(
                row["Page Reads/sec"] for row in the_rows),
            "the_page_writes_per_s_peak": max(
                row["Page Writes/sec"] for row in the_rows),
            "the_pages_input_per_s_peak": max(
                row["Pages Input/sec"] for row in the_rows),
            "the_pages_output_per_s_peak": max(
                row["Pages Output/sec"] for row in the_rows),
            "the_page_faults_per_s_peak": max(
                row["Page Faults/sec"] for row in the_rows),
            "the_sampling_interval_s": 1.0,
            "the_semantics": (
                "SYSTEM-level paging I/O: `Page Reads/sec` and "
                "`Page Writes/sec` count pages moved between RAM and DISK and "
                "are the active-paging evidence. `Page Faults/sec` counts soft "
                "AND hard faults and is NOT, by itself, paging evidence"),
        }
        if not the_baseline_rows:
            the_report["the_baseline_comparison"] = {
                "the_available": False,
                "the_reason": ("no paging sample was captured during the "
                               "no-workload baseline, so no baseline "
                               "comparison is possible"),
            }
            return the_report
        the_baseline_median_reads = statistics.median(
            row["Page Reads/sec"] for row in the_baseline_rows)
        the_baseline_median_writes = statistics.median(
            row["Page Writes/sec"] for row in the_baseline_rows)
        the_report["the_baseline_comparison"] = {
            "the_available": True,
            "the_baseline_page_reads_per_s_median": the_baseline_median_reads,
            "the_baseline_page_writes_per_s_median": the_baseline_median_writes,
            "the_baseline_page_faults_per_s_median": statistics.median(
                row["Page Faults/sec"] for row in the_baseline_rows),
        }
        if not the_workload_rows:
            the_report["the_baseline_comparison"].update({
                "the_workload_page_reads_per_s_peak": None,
                "the_workload_page_writes_per_s_peak": None,
                "the_page_reads_elevation_per_s": None,
                "the_page_writes_elevation_per_s": None,
                "the_elevated_sample_count": 0,
                "the_elevated_duration_s": 0.0,
                "the_reason": ("no paging sample was captured during the "
                               "workload period"),
            })
            return the_report
        the_workload_reads_peak = max(
            row["Page Reads/sec"] for row in the_workload_rows)
        the_workload_writes_peak = max(
            row["Page Writes/sec"] for row in the_workload_rows)
        # ELEVATED MEANS: THE ACTUAL DISK PAGING SIGNAL IS ABOVE THE
        # BASELINE MEDIAN. THE THRESHOLD IS THE BASELINE ITSELF, NOT AN
        # INVENTED CONSTANT.
        the_elevated = [
            row for row in the_workload_rows
            if (row["Page Reads/sec"] > the_baseline_median_reads
                or row["Page Writes/sec"] > the_baseline_median_writes)]
        the_longest_run = 0
        the_current_run = 0
        for the_row in the_workload_rows:
            if (the_row["Page Reads/sec"] > the_baseline_median_reads
                    or the_row["Page Writes/sec"] > the_baseline_median_writes):
                the_current_run += 1
                the_longest_run = max(the_longest_run, the_current_run)
            else:
                the_current_run = 0
        the_report["the_baseline_comparison"].update({
            "the_workload_page_reads_per_s_peak": the_workload_reads_peak,
            "the_workload_page_writes_per_s_peak": the_workload_writes_peak,
            "the_page_reads_elevation_per_s": (
                the_workload_reads_peak - the_baseline_median_reads),
            "the_page_writes_elevation_per_s": (
                the_workload_writes_peak - the_baseline_median_writes),
            "the_elevated_sample_count": len(the_elevated),
            "the_elevated_duration_s": len(the_elevated) * 1.0,
            "the_longest_elevated_run_s": the_longest_run * 1.0,
            "the_elevation_semantics": (
                "elevated means the ACTUAL DISK PAGING SIGNAL (page reads/sec "
                "or page writes/sec) EXCEEDED THE BASELINE MEDIAN during the "
                "workload period; the duration is the count of elevated "
                "1-second samples, so it is resolved to 1 second"),
        })
        return the_report


# --------------------------------------------------------------------------
# the live enforcement signals
# --------------------------------------------------------------------------
def _the_current_gpu_vram_bytes(the_gpu_recorder: Any) -> Optional[int]:
    """**THE GPU VRAM IN USE RIGHT NOW, OR NONE IF IT CANNOT BE READ.**

    THE VRAM HARD STOP MUST BE ENFORCED **WHILE THE RUN HAPPENS**, SO THIS
    READS THE LIVE `nvidia-smi` OUTPUT RATHER THAN THE SUMMARY, WHICH IS
    ONLY AVAILABLE AFTER THE RECORDER IS STOPPED.

    **IF THE PLATFORM CANNOT REPORT IT, `None` IS RETURNED AND THE VRAM STOP
    IS NOT EVALUATED** — THE PROTOCOL REQUIRES A QUANTITY THE PLATFORM
    CANNOT REPORT TO BE SAID SO EXPLICITLY, NOT TO BE GUESSED.
    """
    the_process = getattr(the_gpu_recorder, "_process", None)
    if the_process is None:
        return None
    try:
        the_rows = _the_gpu_rows(the_process.stdout.readline() or "")
        if not the_rows:
            return None
        return int(the_rows[0]["the_memory_used_bytes"])
    except Exception:
        return None


def _the_active_paging_evidence(the_paging_recorder: Any,
                                 the_baseline_row_count: int) -> bool:
    """**IS THERE ACTIVE PAGING EVIDENCE RIGHT NOW?**

    **THE ACTIVE-PAGING SIGNAL IS THE SYSTEM'S `Page Reads/sec` OR
    `Page Writes/sec`**, WHICH COUNT PAGES MOVED BETWEEN RAM AND DISK. THE
    PROCESS PAGE-FAULT COUNTER INCLUDES SOFT FAULTS AND IS **NOT** SUFFICIENT
    ON ITS OWN, SO IT IS NOT USED HERE.

    **IF THE COUNTERS CANNOT BE READ, THE ANSWER IS FALSE** — UNSAFE PAGING
    THEN REQUIRES THE OTHER CORROBORATION (SUSTAINED MEMORY PRESSURE), AND
    A MISSING COUNTER IS NEVER TREATED AS EVIDENCE OF PAGING.
    """
    the_output_file = getattr(the_paging_recorder, "_output_file", None)
    if the_output_file is None or not Path(the_output_file).exists():
        return False
    try:
        the_text = Path(the_output_file).read_text(encoding="utf-8",
                                                    errors="replace")
    except Exception:
        return False
    the_rows = _the_paging_rows(the_text)
    if not the_rows:
        return False
    # THE WORKLOAD WINDOW IS THE ROWS AFTER THE BASELINE.
    the_workload_rows = the_rows[max(0, min(int(the_baseline_row_count),
                                             len(the_rows))):]
    if not the_workload_rows:
        return False
    the_latest = the_workload_rows[-1]
    return bool(float(the_latest.get("Page Reads/sec", 0.0)) > 0.0
                or float(the_latest.get("Page Writes/sec", 0.0)) > 0.0)


# --------------------------------------------------------------------------
# the persistent execution ledger
# --------------------------------------------------------------------------
def _the_execution_ledger_path(out_root: Path, the_authority_digest: str) -> Path:
    """WHERE THE EXECUTION LEDGER FOR AN AUTHORITY LIVES.

    **THE LEDGER LIVES BESIDE THE OUTPUT ROOT, NOT INSIDE IT.** THE OUTPUT
    ROOT IS THE ENGINEERING OUTPUT AND MAY BE DELETED AND REGENERATED; **A
    LEDGER INSIDE IT WOULD BE DELETED WITH IT, AND THE ALLOWANCE WOULD RESET
    WITH IT.** THE LEDGER IS THE AUTHORITY's SPENDING RECORD, SO IT LIVES
    BESIDE THE OUTPUT.

    **THE LEDGER IS NAMED BY THE AUTHORITY's OWN DIGEST**, SO A RENEWED
    AUTHORITY — A DIFFERENT FILE, A DIFFERENT DIGEST — GETS ITS OWN
    ALLOWANCE, AND THE SAME AUTHORITY ALWAYS FINDS THE SAME LEDGER.
    """
    the_root = Path(out_root).resolve()
    the_ledger_dir = the_root.parent / f"{the_root.name}_execution_ledger"
    return the_ledger_dir / f"the_execution_ledger_{the_authority_digest}.jsonl"


# --------------------------------------------------------------------------
# the staged measurement
# --------------------------------------------------------------------------
def _the_real_capacity(workers: Sequence[int], runs_per_worker: int,
                       out_root: Path,
                       the_permit: Any = None) -> Dict[str, Any]:
    """Measure the real workload's throughput at the permitted worker levels.

    **THIS FUNCTION REQUIRES AN AUTHENTIC EXECUTION PERMIT.** The permit is
    minted by the complete authority gate and is the ONLY way to reach the
    real workload. There is no flag, no default and no fallback: without a
    genuine permit this function REFUSES.

    THE PERMIT ALSO BINDS THE PLAN AND THE OUTPUT ROOT, so the caller cannot
    substitute a different plan or a different output location after the gate
    has spoken.
    """
    from sir_next1_capacity_authority import (AuthorityBoundError,
                                              THE_APPROVED_MAXIMUM_EXECUTIONS)
    from sir_next1_capacity_enforcement import (
        the_StopMonitor, the_HardStopTriggered, the_StageNotPassed,
        the_evaluate_stage_progression, the_stage_progression_is_satisfied,
        the_ledger_append, the_ledger_head, the_ledger_is_exhausted,
        the_ledger_state, the_trust_store_root)

    if the_permit is None:
        raise AuthorityBoundError(
            "the real workload requires an execution permit from the complete "
            "authority gate; there is no path to the workload that skips the "
            "gate")
    if not getattr(the_permit, "the_is_authentic", lambda: False)():
        raise AuthorityBoundError(
            "the supplied execution permit is not authentic; it was not minted "
            "by the complete authority gate")

    cells = ("C0", "C1", "C2", "C3")
    the_requested = tuple(sorted({int(the_level) for the_level in workers}))
    the_plan = the_permit.the_plan
    if tuple(the_plan.the_worker_levels) != the_requested:
        raise AuthorityBoundError(
            f"the validated plan covers worker levels "
            f"{list(the_plan.the_worker_levels)}, but the run requested "
            f"{list(the_requested)}")
    if the_plan.the_total_executions > THE_APPROVED_MAXIMUM_EXECUTIONS:
        raise AuthorityBoundError(
            f"the validated plan would run "
            f"{the_plan.the_total_executions} workload executions, which "
            f"exceeds the approved maximum of "
            f"{THE_APPROVED_MAXIMUM_EXECUTIONS}")
    if the_plan.the_repetitions_per_level != int(runs_per_worker):
        raise AuthorityBoundError(
            f"the validated plan uses "
            f"{the_plan.the_repetitions_per_level} repetitions per level, "
            f"but the run requested {int(runs_per_worker)}")

    # ----------------------------------------------------------------------
    # THE PERSISTENT, SINGLE-USE EXECUTION LEDGER
    #
    # **THIS IS CHECKED BEFORE ANY WORKER PROCESS IS CREATED.** THE LEDGER IS
    # THE AUTHORITY'S SPENDING RECORD AND IT SPANS EVERY INVOCATION. A SECOND
    # INVOCATION OF THE SAME AUTHORITY FINDS THE ALLOWANCE ALREADY SPENT AND
    # IS REFUSED HERE.
    #
    # **THE LEDGER LIVES BESIDE THE OUTPUT ROOT, NOT INSIDE IT**, SO THAT
    # DELETING THE OUTPUT DIRECTORY DOES NOT RESET THE ALLOWANCE. IT IS
    # NAMED BY THE AUTHORITY'S OWN DIGEST, SO A RENEWED AUTHORITY (A
    # DIFFERENT FILE, A DIFFERENT DIGEST) GETS ITS OWN ALLOWANCE.
    # ----------------------------------------------------------------------
    the_ledger_path = _the_execution_ledger_path(out_root,
                                                  the_permit.the_authority_digest)
    # **THE PROTECTED TRUST STORE IS WHERE THE ANCHOR LIVES.** IT IS
    # RESOLVED FROM THE ENVIRONMENT, NOT FROM THE OUTPUT TREE, SO **DELETING
    # THE OUTPUT TREE OR THE LEDGER DIRECTORY CANNOT ERASE THE ACCOUNTING
    # EVIDENCE.** THE STORE IS NEVER CREATED BY THE RUNTIME.
    the_trust_root = the_trust_store_root()
    the_ledger = the_ledger_state(the_ledger_path,
                                   the_plan.the_total_executions,
                                   the_trust_root,
                                   the_permit.the_authority_digest)
    if the_ledger["the_exhausted"]:
        raise AuthorityBoundError(
            f"the execution ledger {the_ledger_path} already records "
            f"{the_ledger['the_spent_executions']} spent workload executions, "
            f"which exhausts this authority's allowance of "
            f"{the_ledger['the_maximum_executions']}. "
            f"**THIS AUTHORITY IS SINGLE-USE: IT HAS ALREADY BEEN SPENT.** "
            f"A NEW INVOCATION REQUIRES A RENEWED AUTHORITY.")
    if not the_ledger["the_chain_intact"]:
        raise AuthorityBoundError(
            f"the execution ledger {the_ledger_path} is NOT INTACT: "
            f"{the_ledger['the_chain_verification'].get('the_reason')}. "
            f"**AN ALTERED LEDGER MEANS THE ALLOWANCE CANNOT BE TRUSTED, SO "
            f"THE RUN IS REFUSED.**")
    # **DEFECT 3: A MISSING, ALTERED, TRUNCATED OR UNVERIFIABLE LEDGER IS
    # REFUSED, NEVER TREATED AS A FRESH ALLOWANCE.** THE INDEPENDENT ANCHOR
    # FILE IS WHAT DETECTS A VALID SUFFIX TRUNCATION AND THE DELETION OF THE
    # WHOLE LEDGER, WHICH A HASH CHAIN ALONE CANNOT.
    if not the_ledger["the_verifiable"]:
        raise AuthorityBoundError(
            f"the execution ledger {the_ledger_path} CANNOT BE VERIFIED: "
            f"{the_ledger['the_verification_reason']}. "
            f"**AN UNVERIFIABLE LEDGER IS REFUSED, NEVER TREATED AS A FRESH "
            f"ALLOWANCE, SO THE RUN IS REFUSED.**")

    # THE OUTPUT ROOT THE PERMIT BINDS IS THE OUTPUT ROOT THE WORKLOAD USES.
    the_bound_root = Path(the_permit.the_output_root).resolve()
    the_requested_root = Path(out_root).resolve()
    if the_bound_root != the_requested_root:
        raise AuthorityBoundError(
            f"the permit binds the output root {the_bound_root}, but the run "
            f"requested {the_requested_root}")
    the_execution_budget = the_plan.the_total_executions
    the_executions_used = 0
    #: THE PREVIOUS STAGE's THROUGHPUT, FOR THE PROGRESSION RULE. `None` FOR
    #: THE FIRST STAGE, WHICH HAS NO PREVIOUS LEVEL TO COMPARE AGAINST.
    the_previous_throughput: Optional[float] = None
    results: Dict[str, Any] = {}
    for worker_count in the_requested:
        worker_count = int(worker_count)
        n_runs = worker_count * int(runs_per_worker)
        if the_executions_used + n_runs > the_execution_budget:
            raise AuthorityBoundError(
                f"the stage at {worker_count} workers needs {n_runs} "
                f"executions, which would take the total past the "
                f"authorised budget of {the_execution_budget}")
        tasks: List[Dict[str, Any]] = []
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

        the_gpu_recorder = _GpuRecorder()
        the_paging_recorder = _PagingIoRecorder()
        the_gpu_recorder.start()
        the_paging_recorder.start()

        sampler = _ResourceSampler()
        the_baseline = _the_baseline(sampler, THE_BASELINE_SAMPLE_COUNT,
                                     THE_BASELINE_INTERVAL_S)
        # THE PAGING RECORDER RUNS ACROSS BOTH WINDOWS. THE BASELINE
        # OCCUPIES THE LEADING SAMPLES; THE WORKLOAD PERIOD IS THE REST.
        # THE BOUNDARY IS ESTABLISHED BY COUNTING THE SAMPLES TAKEN DURING
        # THE BASELINE, WHICH IS KNOWN EXACTLY: THE BASELINE IS TEN
        # SAMPLES OVER TWO SECONDS AND THE RECORDER SAMPLES AT 1 Hz.
        the_baseline_paging_seconds = int(
            round(THE_BASELINE_SAMPLE_COUNT * THE_BASELINE_INTERVAL_S))
        the_baseline_paging_rows = max(0, the_baseline_paging_seconds)

        start = time.perf_counter()
        samples: List[Dict[str, Any]] = []
        the_executor_setup_start = time.perf_counter()
        pool = ProcessPoolExecutor(max_workers=worker_count)

        # ------------------------------------------------------------------
        # DEFECT 2: THE SPEND IS RESERVED **BEFORE** THE EXECUTION IS LAUNCHED
        #
        # **THE PREVIOUS REVISION APPENDED THE EXECUTION ENTRIES ONLY AFTER
        # EVERY FUTURE IN THE STAGE HAD FINISHED.** A CRASH DURING A STAGE
        # THEREFORE LOST THE ACCOUNTING FOR EXECUTIONS THAT HAD ALREADY
        # LAUNCHED, AND THE ALLOWANCE COULD BE UNDERCOUNTED.
        #
        # **NOW EVERY EXECUTION IS RESERVED IN THE LEDGER IMMEDIATELY BEFORE
        # IT IS SUBMITTED.** THE RESERVATION IS THE SPEND. THE COMMIT FOLLOWS
        # WHEN THE EXECUTION RETURNS. A CRASH CAN THEREFORE NEVER
        # UNDERCOUNT: THE LEDGER SHOWS THE RESERVATIONS THAT WERE MADE,
        # WHETHER OR NOT THE EXECUTION THAT FOLLOWED THEM COMPLETED.
        #
        # **THE RESERVATION IS IMMEDIATELY BEFORE THE `pool.submit` CALL**,
        # SO THE LEDGER'S SPEND IS THE EXECUTION'S SPEND EVEN IF THE PROCESS
        # DIES BETWEEN THE RESERVATION AND THE COMPLETION.
        # ------------------------------------------------------------------
        the_stage_started_at = datetime.now(timezone.utc).isoformat()
        the_ledger_append(the_ledger_path, {
            "the_kind": "the_stage_started",
            "the_worker_count": worker_count,
            "the_planned_executions": n_runs,
            "the_at": the_stage_started_at,
        })

        futures = []
        for the_index, the_task in enumerate(tasks):
            # **RESERVE, THEN SUBMIT.** THE SPEND IS DURABLE BEFORE THE
            # EXECUTION CAN POSSIBLY START.
            the_ledger_append(the_ledger_path, {
                "the_kind": "the_execution_reserved",
                "the_execution_id": f"{worker_count:02d}-{the_index:03d}",
                "the_worker_count": worker_count,
                "the_index": the_index,
                "the_cell": the_task["the_cell"],
                "the_seed": the_task["the_seed"],
                "the_outdir": the_task["the_outdir"],
                "the_outcome": "the_execution_reserved_before_launch",
            }, the_trust_root, the_permit.the_authority_digest)
            futures.append(pool.submit(_the_real_workload_unit, the_task))
        the_executor_setup_s = time.perf_counter() - the_executor_setup_start

        # ------------------------------------------------------------------
        # THE AUTOMATIC HARD-STOP MONITOR
        #
        # **THE MONITOR IS DRIVEN BY THIS SAMPLING LOOP.** EVERY SNAPSHOT IS
        # CHECKED AGAINST THE FROZEN HARD-STOP THRESHOLDS, AND WHEN ONE
        # FIRES THE **WORKERS ARE TERMINATED IMMEDIATELY**. THE RUN IS NOT
        # ALLOWED TO CONTINUE PAST A HARD STOP AND REPORT IT AFTERWARDS.
        # ------------------------------------------------------------------
        the_stop_monitor = the_StopMonitor(
            the_baseline_swap_percent=the_baseline.get("the_swap_percent"))
        the_hard_stop: Optional[Dict[str, Any]] = None
        try:
            while not all(future.done() for future in futures):
                the_sample = sampler.snapshot()
                samples.append(the_sample)
                the_gpu_vram = _the_current_gpu_vram_bytes(the_gpu_recorder)
                the_active_paging = _the_active_paging_evidence(
                    the_paging_recorder, the_baseline_paging_rows)
                the_stop_monitor.the_check(
                    the_sample,
                    the_gpu_vram_bytes=the_gpu_vram,
                    the_active_paging_evidence=the_active_paging)
                time.sleep(THE_RESOURCE_SAMPLING_INTERVAL_S)
            samples.append(sampler.snapshot())
        except the_HardStopTriggered as the_stop:
            # **THE HARD STOP TERMINATES THE WORKLOAD.** THE RUNNING FUTURES
            # ARE CANCELLED AND THE POOL IS TORN DOWN BEFORE THE EXCEPTION
            # LEAVES THIS FUNCTION, SO NO WORKLOAD UNIT KEEPS RUNNING AFTER
            # THE STOP.
            the_hard_stop = {
                "the_condition": the_stop.the_condition,
                "the_detail": the_stop.the_detail,
                "at": the_stop.the_at,
            }
            for the_future in futures:
                the_future.cancel()
            pool.shutdown(wait=False, cancel_futures=True)
            the_gpu_recorder.stop()
            the_paging_recorder.stop()
            # **THE LEDGER RECORDS THE STOP.** THE EXECUTION RESERVATIONS
            # WERE **ALREADY WRITTEN BEFORE THE EXECUTIONS WERE LAUNCHED**
            # (DEFECT 2), SO THE SPEND IS DURABLE AND **CANNOT BE
            # UNDERCOUNTED BY THE CRASH THAT THE HARD STOP CAUSES.** **NO
            # ADDITIONAL EXECUTION ENTRIES ARE WRITTEN HERE**, BECAUSE
            # WRITING MORE WOULD DOUBLE-SPEND THE SAME EXECUTIONS.
            the_ledger_append(the_ledger_path, {
                "the_kind": "the_stage_stopped_at_hard_stop",
                "the_worker_count": worker_count,
                "the_planned_executions": n_runs,
                "the_hard_stop": the_hard_stop,
            }, the_trust_root, the_permit.the_authority_digest)
            raise the_StageNotPassed(
                worker_count,
                ["no hard-stop condition occurred"],
                {"the_hard_stop": the_hard_stop,
                 "the_stop_monitor": the_stop_monitor.the_summary()})

        payloads: List[Dict[str, Any]] = []
        execution_exceptions: List[Dict[str, Any]] = []
        for future in futures:
            try:
                payloads.append(future.result())
            except Exception as the_error:
                execution_exceptions.append({"the_error": repr(the_error)})
        the_tasks_done = time.perf_counter()
        # THE WORKER PROCESSES ARE OBSERVED **BEFORE** THE POOL IS SHUT
        # DOWN, SO THE MEASUREMENT IS THEIR ACTUAL TERMINATION AND NOT THE
        # EXECUTOR'S OWN TEARDOWN BOOKKEEPING.
        the_worker_pids = sorted({payload["the_pid"] for payload in payloads})
        the_termination = _the_worker_termination_observer(the_worker_pids)
        pool.shutdown()
        the_executor_teardown_s = time.perf_counter() - the_tasks_done
        elapsed = time.perf_counter() - start
        the_executions_used += n_runs

        the_gpu_recorder.stop()
        the_paging_recorder.stop()

        the_classified = _the_classify_payloads(payloads, execution_exceptions)
        successful_units = the_classified["the_successful_units"]
        returned_failures = the_classified["the_returned_failures"]
        walls = [payload["the_wall_s"] for payload in successful_units]
        the_inventories = [payload["the_checkpoint_inventory"]
                           for payload in payloads
                           if "the_checkpoint_inventory" in payload]
        the_collisions = _the_collision_report(the_inventories)
        all_payloads = successful_units + returned_failures

        # ------------------------------------------------------------------
        # THE COMMIT HALF OF THE RESERVE / COMMIT PROTOCOL
        #
        # **DEFECT 2.** THE RESERVATIONS WERE WRITTEN **BEFORE** THE
        # EXECUTIONS WERE LAUNCHED (ABOVE), SO THE SPEND IS ALREADY DURABLE.
        # THE COMMIT RECORDS THE OUTCOME AND **DOES NOT COUNT AGAIN**:
        # `the_ledger_spent_count` COUNTS **DISTINCT `the_execution_id`s**, SO
        # A RESERVATION AND ITS COMMIT COUNT ONCE, NOT TWICE.
        #
        # **THE STAGE MARKERS ARE NOT SPENDS.** `the_stage_started` AND
        # `the_stage_failed_progression` ARE NOT IN THE SPENDING KINDS, SO
        # (DEFECT 4) THEY DO NOT COUNT AGAINST THE 21-EXECUTION ALLOWANCE.
        # ------------------------------------------------------------------
        for the_index, the_task in enumerate(tasks):
            the_ledger_append(the_ledger_path, {
                "the_kind": "the_execution_committed",
                "the_execution_id": f"{worker_count:02d}-{the_index:03d}",
                "the_worker_count": worker_count,
                "the_index": the_index,
                "the_cell": the_task["the_cell"],
                "the_seed": the_task["the_seed"],
                "the_outdir": the_task["the_outdir"],
                "the_outcome": "the_execution_completed",
            }, the_trust_root, the_permit.the_authority_digest)

        # ------------------------------------------------------------------
        # THE STAGE PROGRESSION GATE
        #
        # **THE STAGE IS EVALUATED AGAINST THE FROZEN PROGRESSION RULES, AND
        # THE NEXT WORKER LEVEL DOES NOT START UNLESS IT PASSED.** THE
        # PROTOCOL'S 'EACH STAGE MUST COMPLETE AND BE REVIEWED BEFORE THE
        # NEXT STAGE STARTS' IS A GATE IN CODE, NOT A PROCEDURAL REQUIREMENT.
        # ------------------------------------------------------------------
        the_throughput = (len(successful_units) / elapsed if elapsed else None)
        the_stage_for_review = {
            "the_hard_stop": the_hard_stop,
            "the_execution_exception_count": len(execution_exceptions),
            "the_returned_failure_count": len(returned_failures),
            "the_safe_headroom_maintained": (
                not any(observation.get("the_memory_pressure")
                        for observation in the_stop_monitor.the_observations)),
            "the_unsafe_paging_occurred": bool(
                the_stop_monitor.the_triggered is not None
                and "paging" in str(the_stop_monitor.the_triggered.get(
                    "the_condition", ""))),
            "the_worker_isolation_held": not the_collisions.get(
                "the_collision_detected", False),
            "the_throughput_units_per_s": the_throughput,
        }
        the_progression = the_evaluate_stage_progression(
            the_stage_for_review, the_previous_throughput)
        the_progression["the_worker_count"] = worker_count
        the_progression["the_stop_monitor"] = the_stop_monitor.the_summary()
        the_progression["the_ledger_state"] = the_ledger_state(
            the_ledger_path, the_execution_budget, the_trust_root,
            the_permit.the_authority_digest)

        results[str(worker_count)] = {
            "workers": worker_count,
            "n_units_attempted": len(tasks),
            "n_units_succeeded": len(successful_units),
            "n_units_returned_failure": len(returned_failures),
            "n_units_exception": len(execution_exceptions),
            "the_stage_progression": the_progression,
            "the_stop_monitor": the_stop_monitor.the_summary(),
            "wall_s_total": elapsed,
            "wall_s_mean": statistics.mean(walls) if walls else None,
            "wall_s_sd": statistics.stdev(walls) if len(walls) > 1 else 0.0,
            "throughput_units_per_s": (
                len(successful_units) / elapsed if elapsed else None),
            "throughput_units_per_hour": (
                len(successful_units) / (elapsed / 3600.0)
                if elapsed else None),
            "pids": sorted({payload["the_pid"] for payload in successful_units}),
            "the_baseline": the_baseline,
            "the_gpu": the_gpu_recorder.summary(),
            "the_paging_io": the_paging_recorder.summary(
                the_baseline_row_count=the_baseline_paging_rows),
            "the_timing": {
                "the_executor_setup_s": the_executor_setup_s,
                "the_executor_teardown_s": the_executor_teardown_s,
                "the_worker_startup_s_total": sum(
                    payload.get("the_startup_s", 0.0) for payload in payloads),
                "the_worker_startup_s_mean": (
                    statistics.mean([payload.get("the_startup_s", 0.0)
                                     for payload in payloads]) if payloads else None),
                "the_worker_post_run_processing_s_total": sum(
                    payload.get("the_post_run_processing_s", 0.0)
                    for payload in payloads),
                "the_worker_post_run_processing_s_mean": (
                    statistics.mean([payload.get("the_post_run_processing_s", 0.0)
                                     for payload in payloads]) if payloads else None),
                "the_worker_termination": the_termination,
                "the_workload_s_total": sum(
                    payload.get("the_workload_s", 0.0) for payload in payloads),
                "the_timing_semantics": (
                    "STARTUP is the substrate load and harness construction. "
                    "WORKLOAD is the `run_cell_run` duration. POST-RUN "
                    "PROCESSING is the worker's own checkpoint inventory and "
                    "telemetry observation. WORKER TERMINATION is the parent-"
                    "observed interval until the worker process left the "
                    "process table. EXECUTOR SETUP AND TEARDOWN are the "
                    "parent's pool bookkeeping. THESE ARE FIVE DISTINCT "
                    "QUANTITIES AND ARE NOT INTERCHANGEABLE"),
            },
            "the_checkpoint_collision": the_collisions,
            "the_returned_failures": returned_failures,
            "the_execution_exceptions": execution_exceptions,
            "the_resource_summary": _the_resource_summary(
                samples, THE_RESOURCE_SAMPLING_INTERVAL_S),
            "the_resource_samples": samples,
            "the_units": all_payloads,
        }

        # ------------------------------------------------------------------
        # THE PROGRESSION GATE, IN CODE
        #
        # **THE NEXT WORKER LEVEL DOES NOT START UNLESS THIS STAGE PASSED.**
        # THE PROTOCOL'S PROGRESSION RULES ARE EVALUATED HERE, AGAINST THE
        # FROZEN RULE SET, AND A FAILED STAGE **STOPS THE RUN** RATHER THAN
        # BEING REPORTED FOR A LATER REVIEW.
        # ------------------------------------------------------------------
        if not the_stage_progression_is_satisfied(the_progression):
            the_ledger_append(the_ledger_path, {
                "the_kind": "the_stage_failed_progression",
                "the_worker_count": worker_count,
                "the_failed_rules": the_progression["the_failed_rules"],
            }, the_trust_root, the_permit.the_authority_digest)
            raise the_StageNotPassed(
                worker_count,
                the_progression["the_failed_rules"],
                the_progression["the_detail"])

        # THE PREVIOUS STAGE's THROUGHPUT BECOMES THE COMPARISON POINT FOR
        # THE NEXT STAGE.
        the_previous_throughput = the_throughput
    return results


# --------------------------------------------------------------------------
# the non-workload instrumentation self test
# --------------------------------------------------------------------------
def _the_instrumentation_self_test(out_root: Path) -> Dict[str, Any]:
    """Exercise EVERY instrumentation channel WITHOUT running a workload."""
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    the_scratch = out_root / "instrumentation_self_test"
    the_scratch.mkdir(parents=True, exist_ok=True)

    the_gpu = _GpuRecorder()
    the_gpu.start()
    the_paging = _PagingIoRecorder()
    the_paging.start()

    the_sampler = _ResourceSampler()
    the_baseline = _the_baseline(the_sampler, 3, 0.2)
    the_samples = [the_sampler.snapshot() for _ in range(3)]
    time.sleep(0.5)
    the_samples.append(the_sampler.snapshot())

    time.sleep(1.5)
    the_gpu.stop()
    the_paging.stop()

    # A SYNTHETIC ARTEfact TREE: NO WORKLOAD, NO SUBSTRATE, NO CHECKPOINT
    # FROM A REAL RUN. IT EXERCISES THE INVENTORY AND COLLISION DETECTION.
    the_worker_a = the_scratch / "worker_a"
    the_worker_b = the_scratch / "worker_b"
    (the_worker_a / "checkpoint").mkdir(parents=True, exist_ok=True)
    (the_worker_b / "checkpoint").mkdir(parents=True, exist_ok=True)
    (the_worker_a / "checkpoint" / "als.pt").write_bytes(b"synthetic-a")
    (the_worker_b / "checkpoint" / "als.pt").write_bytes(b"synthetic-b")
    the_inventory_a = _the_checkpoint_inventory(the_worker_a)
    the_inventory_b = _the_checkpoint_inventory(the_worker_b)
    the_collision = _the_collision_report([the_inventory_a, the_inventory_b])

    # A COLLISION MUST BE DETECTED WHEN TWO WORKERS CLAIM THE SAME PATH.
    the_colliding = _the_collision_report([the_inventory_a, {
        "the_outdir": str(the_worker_a.resolve()),
        "the_files": the_inventory_a["the_files"]}])

    the_summary = _the_resource_summary(the_samples, THE_RESOURCE_SAMPLING_INTERVAL_S)
    the_gpu_summary = the_gpu.summary()
    the_paging_summary = the_paging.summary()

    the_checks = {
        "the_cpu_channel": the_summary["the_cpu_percent_peak"] is not None,
        "the_per_process_rss_channel": bool(the_summary["the_per_process_rss_peak"]),
        "the_available_memory_channel": (
            the_summary["the_available_memory_bytes_min"] is not None),
        "the_page_fault_channel": "the_page_faults_total_max" in the_summary,
        "the_paging_io_channel": bool(the_paging_summary.get("the_available")),
        "the_gpu_channel": bool(the_gpu_summary.get("the_available")),
        "the_storage_io_channel": (
            the_summary["the_read_bytes_max"] is not None
            and the_summary["the_write_bytes_max"] is not None),
        "the_baseline_channel": bool(the_baseline["the_samples"]),
        "the_checkpoint_inventory_channel": (
            the_inventory_a["the_checkpoint_file_count"] == 1),
        "the_collision_detection_channel": (the_collision["the_collision_count"] == 0
                                            and the_colliding["the_collision_count"] >= 1),
    }
    return {
        "the_schema": "sir-next1-capacity-instrumentation-self-test-v1",
        "the_workload_executions": 0,
        "the_next1_units_consumed": 0,
        "the_checks": the_checks,
        "the_all_checks_passed": all(the_checks.values()),
        "the_resource_summary": the_summary,
        "the_baseline": the_baseline,
        "the_gpu": the_gpu_summary,
        "the_paging_io": the_paging_summary,
        "the_checkpoint_inventory": the_inventory_a,
        "the_collision_report": the_collision,
        "the_deliberate_collision_report": the_colliding,
    }


# --------------------------------------------------------------------------
# the identity paths and the authority gate
# --------------------------------------------------------------------------
def _the_trust_store_root() -> Path:
    """WHERE THE PROTECTED TRUST STORE LIVES ON THIS WORKSTATION.

    **IT IS OUTSIDE THE REPOSITORY AND OUTSIDE THE OUTPUT TREE**, BESIDE
    THE APPROVER's TRUST MATERIAL, BECAUSE **A LEDGER DIRECTORY IS DELETABLE
    ENGINEERING OUTPUT AND AN ANCHOR BESIDE IT DIES WITH IT.**
    """
    the_configured = os.environ.get(
        "SIR_NEXT1_CAPACITY_TRUST_STORE", "").strip()
    if the_configured:
        return Path(the_configured).expanduser().resolve()
    return (Path.home() / ".sir" / "next1-capacity" /
            "ledger-trust").resolve()


def _the_identity_paths() -> Dict[str, Path]:
    """Where each bound identity lives on THIS workstation.

    The protocol binds these paths; the authority binds their digests. The
    gate recomputes the digest at the bound path and compares it.
    """
    the_icarus_repo = Path(r"C:\Users\user\fly-cognition")
    the_snapshot = the_icarus_repo / "data" / "processed" / \
        "neuprint_snapshots" / "run-007"
    the_als_source = Path(
        r"C:\Users\user\Artificial Learning System\artificial_cns\src")
    the_paths: Dict[str, Path] = {
        "repository": SIR,
        "approved_binding": SIR / "docs" /
                            "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json",
        # THE TRUSTED APPROVER PUBLIC KEY. IT IS PROVISIONED **OUTSIDE THE
        # REPOSITORY**: A KEY INSIDE THE REPOSITORY COULD BE REPLACED
        # ALONGSIDE THE RECORD IT IS SUPPOSED TO ANCHOR.
        "approved_binding_public_key": Path.home() / ".sir" / "approver" /
                                       "approved_binding_public_key.pem",
        "authority_module": SIR / "scripts" /
                            "sir_next1_capacity_authority.py",
        # **THE PROTECTED TRUST STORE.** THE ANCHOR LIVES HERE, OUTSIDE THE
        # LEDGER DIRECTORY AND OUTSIDE THE REPOSITORY, SO DELETING THE
        # OUTPUT TREE OR THE LEDGER DIRECTORY CANNOT ERASE THE ACCOUNTING
        # EVIDENCE. **ITS IDENTITY IS A BOUND IDENTITY OF THE AUTHORITY**, SO
        # A STORE THAT IS DELETED AND RE-PROVISIONED INVALIDATES THE
        # AUTHORITY INSTEAD OF SILENTLY RESTORING A FRESH ALLOWANCE.
        "ledger_trust_store": _the_trust_store_root(),
        # THE ENFORCEMENT MODULE. **IT IS BOUND FOR THE SAME REASON THE
        # AUTHORITY MODULE IS:** IT CONTAINS THE HARD-STOP MONITOR, THE STAGE
        # PROGRESSION GATE AND THE PERSISTENT LEDGER. AN AUTHORITY THAT BINDS
        # THE HARNESS BUT NOT THE ENFORCEMENT CODE WOULD LEAVE THE LIMITS
        # UNBOUND, SO A TAMPERED ENFORCEMENT MODULE WOULD GO UNDETECTED.
        "enforcement_module": SIR / "scripts" /
                              "sir_next1_capacity_enforcement.py",
        "protocol": SIR / "docs" /
                    "SIR_NEXT1_CAPACITY_CHARACTERISATION_PROTOCOL.md",
        "harness": THE_HARNESS_FILE,
        "icarus_repo": the_icarus_repo,
        "icarus_dataset": the_snapshot,
        "icarus_matrix": the_snapshot / "connectivity_matrix_signed.npz",
        "icarus_nodes": the_snapshot / "connectivity_nodes.npy",
        "als_source": the_als_source,
    }
    for the_seed in range(4):
        the_paths[f"als_checkpoint_{the_seed}"] = (
            SIR / "results" / "sir_ice_als_base_checkpoints" /
            f"seed_{the_seed:03d}.pt")
    return the_paths


def _the_check_authority(the_authority_path: Path,
                         the_paths: Dict[str, Path],
                         the_workers: Sequence[int],
                         the_runs_per_worker: int,
                         the_output_root: Path) -> Any:
    """The COMPLETE authority gate. See `sir_next1_capacity_authority`.

    **THERE IS NO BYPASS PARAMETER.** Identity verification, the output-root
    binding and the revision bindings are not optional on this path.
    """
    from sir_next1_capacity_authority import the_check_authority

    return the_check_authority(
        the_authority_path, the_paths, the_workers, the_runs_per_worker,
        the_output_root)


# --------------------------------------------------------------------------
# the report
# --------------------------------------------------------------------------
def _the_harness_identity() -> Dict[str, Any]:
    return {
        "the_harness_file": str(THE_HARNESS_FILE),
        "the_harness_file_sha256": _the_sha256_file(THE_HARNESS_FILE),
        "the_repository_revision": _the_git_revision(SIR),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--performance-characterisation-authority")
    parser.add_argument("--instrumentation-self-test", action="store_true",
                        help="exercise every instrumentation channel WITHOUT "
                             "running any workload")
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--runs-per-worker", type=int, default=3)
    parser.add_argument("--out", default="results/sir_next1_real_capacity_characterisation")
    args = parser.parse_args(argv)

    out_root = Path(args.out).resolve()

    # THE INSTRUMENTATION SELF-TEST IS A SEPARATE, EXPLICITLY NON-WORKLOAD
    # PATH. IT CREATES ITS OWN DIRECTORY; IT RUNS NO WORKLOAD AND CONSUMES NO
    # UNIT, SO IT NEEDS NO AUTHORITY.
    if args.instrumentation_self_test:
        out_root.mkdir(parents=True, exist_ok=True)
        the_report = _the_instrumentation_self_test(out_root)
        the_report["the_harness_identity"] = _the_harness_identity()
        out_path = out_root / "sir_next1_capacity_instrumentation_self_test.json"
        out_path.write_text(json.dumps(the_report, indent=1, sort_keys=True,
                                       default=str) + "\n", encoding="utf-8")
        print(f"the instrumentation self-test report: {out_path}")
        print(json.dumps(the_report["the_checks"], indent=1, sort_keys=True))
        return 0 if the_report["the_all_checks_passed"] else 1

    if not args.performance_characterisation_authority:
        print("REFUSED performance_characterisation_authority")
        print("  - no authority was supplied")
        return 2
    the_authority_path = Path(args.performance_characterisation_authority)

    # THE GATE. THE PLAN IS COMPUTED AND THE BOUNDARY IS CHECKED **BEFORE**
    # ANY WORKER PROCESS IS CREATED AND BEFORE ANY TASK IS SUBMITTED.
    #
    # THE REQUESTED OUTPUT ROOT IS PASSED TO THE GATE, WHICH REQUIRES IT TO
    # RESOLVE TO EXACTLY THE ROOT THE AUTHORITY BINDS. THE AUTHORITY CANNOT
    # BIND ONE LOCATION WHILE THE WORKLOAD WRITES TO ANOTHER.
    the_check = _the_check_authority(
        the_authority_path,
        _the_identity_paths(),
        args.workers,
        args.runs_per_worker,
        out_root)
    if not the_check.the_valid:
        print("REFUSED performance_characterisation_authority")
        for the_line in str(the_check.the_reason).splitlines():
            print(f"  - {the_line}")
        return 2
    the_plan = the_check.the_plan
    the_permit = the_check.the_execution_permit
    if the_permit is None:
        # DEFENSIVE. THE GATE REFUSES WITHOUT A PERMIT, SO THIS IS
        # UNREACHABLE — BUT THE WORKLOAD MUST NEVER RUN WITHOUT ONE.
        print("REFUSED performance_characterisation_authority")
        print("  - the authority gate issued no execution permit")
        return 2

    # THE OUTPUT DIRECTORY IS CREATED **ONLY NOW**, AFTER THE COMPLETE GATE
    # HAS PASSED. A REFUSED INVOCATION MUST NOT LEAVE A DIRECTORY BEHIND
    # OUTSIDE THE AUTHORITY-BOUND LOCATION.
    out_root.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------------------
    # THE ENFORCEMENT FAILURES ARE REPORTED, NOT SWALLOWED.
    #
    # **A HARD STOP OR A FAILED PROGRESSION GATE STOPS THE RUN, AND THE RUN
    # IS NOT REPORTED AS IF IT COMPLETED.** The report records WHAT STOPPED
    # IT AND WHICH RULES FAILED.
    # ----------------------------------------------------------------------
    from sir_next1_capacity_enforcement import (the_HardStopTriggered,
                                                the_StageNotPassed)
    the_enforcement_stop: Optional[Dict[str, Any]] = None
    try:
        the_capacity = _the_real_capacity(args.workers, args.runs_per_worker,
                                           out_root, the_permit=the_permit)
    except (the_HardStopTriggered, the_StageNotPassed) as the_stop:
        the_enforcement_stop = {
            "the_kind": type(the_stop).__name__,
            "the_message": str(the_stop),
            "the_detail": dict(getattr(the_stop, "the_detail", {}) or {}),
        }
        the_capacity = {}
        the_report = {
            "the_schema": "sir-next1-real-capacity-characterisation-v1",
            "the_kind_of_evidence": "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE",
            "the_run_was_stopped_by_the_enforcement": the_enforcement_stop,
            "the_boundary": ("this is performance characterisation only; it "
                             "runs no NEXT-1 unit, grants nothing and consumes "
                             "no preregistered outcome"),
            "the_next1_units_consumed": 0,
            "the_capacity_executions_completed": 0,
            "the_harness_identity": _the_harness_identity(),
        }
        the_out_path = out_root / "sir_next1_capacity_report.json"
        the_out_path.write_text(
            json.dumps(the_report, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8")
        print("STOPPED by the runtime enforcement")
        for the_line in str(the_stop).splitlines():
            print(f"  - {the_line}")
        print(f"the report: {the_out_path}")
        return 3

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
            "the_path": str(the_authority_path.resolve()),
            "the_kind": THE_AUTHORITY_KIND,
            "the_scope": THE_AUTHORITY_SCOPE,
            "the_next1_units_consumed": 0,
            "the_expiry": the_check.the_authority.get("the_expiry"),
            "the_maximum_workload_executions": the_check.the_authority.get(
                "the_maximum_workload_executions"),
            "the_permitted_worker_counts": the_check.the_authority.get(
                "the_permitted_worker_counts"),
            "the_protocol_revision": the_check.the_authority.get(
                "the_protocol_revision"),
            "the_harness_revision": the_check.the_authority.get(
                "the_harness_revision"),
            "the_execution_permit_issued": True,
        },
        "the_identity_verification": {
            "the_results": the_check.the_identity_results,
            "the_all_identities_match": all(
                the_result["the_matches"]
                for the_result in the_check.the_identity_results)
            if the_check.the_identity_results else None,
            "the_verification_semantics": (
                "every bound identity was RECOMPUTED on this workstation and "
                "COMPARED against the authority's recorded value. A mismatch "
                "INVALIDATES the authority; the expected value is never "
                "updated to match the observed value"),
        },
        "the_revision_bindings": {
            "the_results": the_check.the_revision_results,
            "the_all_bindings_match": all(
                the_result["the_matches"]
                for the_result in the_check.the_revision_results)
            if the_check.the_revision_results else None,
            "the_verification_semantics": (
                "each bound revision was checked against the REPOSITORY, NOT "
                "merely against a file digest: the revision must name a real "
                "commit in this repository, it must be in the current history, "
                "and the bound file AT that commit must hash to the recorded "
                "digest. A matching digest does not substitute for a "
                "mismatched commit identity"),
        },
        "the_output_root_binding": {
            "the_bound_root": str(the_permit.the_output_root),
            "the_requested_root": str(Path(args.out).resolve()),
            "the_exact_match": True,
            "the_semantics": (
                "the authority binds ONE exact output location and the "
                "workload writes only inside it; a requested root that "
                "resolves differently is REFUSED before any worker is created"),
        },
        "the_execution_plan": the_plan.as_dict() if the_plan else None,
        "the_runtime_enforcement": {
            "the_module": "scripts/sir_next1_capacity_enforcement.py",
            "the_module_digest": the_check.the_authority.get(
                "the_enforcement_module_digest"),
            "the_automatic_hard_stop": (
                "**ENFORCED IN CODE WHILE THE RUN HAPPENS.** THE SAMPLING "
                "LOOP CHECKS EVERY SNAPSHOT AGAINST THE FROZEN HARD-STOP "
                "THRESHOLDS AND TERMINATES THE WORKERS WHEN ONE FIRES. A "
                "CONDITION IS NEVER DEFERRED TO A LATER REVIEW."),
            "the_stage_progression_gate": (
                "**ENFORCED IN CODE.** EACH COMPLETED STAGE IS EVALUATED "
                "AGAINST THE FROZEN PROGRESSION RULES, AND THE NEXT WORKER "
                "LEVEL IS NOT STARTED UNLESS THE STAGE PASSED."),
            "the_persistent_execution_ledger": (
                "**ENFORCED IN CODE.** EVERY WORKLOAD EXECUTION IS **RESERVED** "
                "IN AN APPEND-ONLY, DIGEST-CHAINED LEDGER **BEFORE IT IS "
                "LAUNCHED** AND **COMMITTED** WHEN IT FINISHES, SO A CRASH "
                "CANNOT UNDERCOUNT THE ALLOWANCE. ONLY RESERVED AND COMMITTED "
                "EXECUTIONS COUNT; THE STAGE MARKERS DO NOT. THE LEDGER IS "
                "COUNTED ACROSS EVERY INVOCATION, IS VERIFIED AGAINST AN "
                "INDEPENDENT ANCHOR FILE, AND ITS UPDATES ARE SERIALISED "
                "ACROSS PROCESSES. THE AUTHORITY IS SINGLE-USE."),
            "the_hard_page_fault_measurement": (
                "**THE DECLARED 100-HARD-FAULTS-PER-SECOND THRESHOLD IS NOT "
                "ENFORCED FROM A PROCESS COUNTER, AND THIS REPORT SAYS SO "
                "EXPLICITLY.** ON WINDOWS, `psutil`'s PER-PROCESS "
                "`num_page_faults` COUNTS SOFT AND HARD FAULTS TOGETHER, SO "
                "THE PLATFORM CANNOT REPORT HARD FAULTS SEPARATELY FOR A "
                "PROCESS. R6 SECTION 8.1's FALLBACK CLAUSE THEREFORE APPLIES: "
                "THE STOP DECISION RESTS ON SUSTAINED MEMORY-PRESSURE "
                "EVIDENCE INSTEAD. **THIS IS A FORMAL PROTOCOL INCONSISTENCY "
                "THAT NEEDS THE OWNER's DECISION: EITHER THE THRESHOLD IS "
                "DROPPED OR A RELIABLE HARD-FAULT MEASUREMENT IS NAMED AND "
                "IMPLEMENTED.**"),
            "the_stage_verdicts": {
                the_level: the_stage.get("the_stage_progression")
                for the_level, the_stage in the_capacity.items()
            },
            "the_stop_monitors": {
                the_level: the_stage.get("the_stop_monitor")
                for the_level, the_stage in the_capacity.items()
            },
        },
        "the_repetitions": {
            "the_workers": list(args.workers),
            "the_runs_per_worker": int(args.runs_per_worker),
            "the_accounting_note": (
                "ONE REPETITION IS ONE CONCURRENT BATCH. The individual "
                "workload executions inside that batch are counted "
                "separately. `the_execution_plan` states both counts"),
        },
        "the_host": {
            "the_platform": sys.platform,
            "the_logical_cpus": os.cpu_count(),
        },
        "the_harness_identity": _the_harness_identity(),
        "the_instrumentation": {
            "the_resource_sampling_interval_s": THE_RESOURCE_SAMPLING_INTERVAL_S,
            "the_baseline_sample_count": THE_BASELINE_SAMPLE_COUNT,
            "the_baseline_interval_s": THE_BASELINE_INTERVAL_S,
            "the_baseline_duration_s": THE_BASELINE_SAMPLE_COUNT * THE_BASELINE_INTERVAL_S,
            "the_page_fault_semantics": (
                "per-process page-fault counters include soft faults; the "
                "SYSTEM paging I/O counters are the active-paging evidence"),
            "the_gpu_sampling_interval_s": 1.0,
            "the_paging_sampling_interval_s": 1.0,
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
