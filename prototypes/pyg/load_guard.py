"""Machine-load guard for the PyG reconnaissance gates (G2, G3).

Why this exists: the first G2 execution ran while the V3 experiment was running and was
correctly marked INADMISSIBLE. But the original detector counted EVERY `python.exe`
process on the host — including the Hermes agent's own gateway and gateway-client
processes — so it would have reported "a heavy job is running" even on a completely idle
machine, permanently refusing to emit a timing verdict.

Two independent signals are therefore used:

1. `experiment_running(marker)` — a HARD gate: is a process whose command line contains
   the marker still alive? (e.g. "src.m1.stage3_matrix_v2" for the V3 experiment.)
2. `heavy_job_running()` — a SOFT gate: is any other python process ACTIVELY COMPUTING?
   CPU time is sampled twice over a short window; a sleeping watcher script is not
   flagged, a running experiment is.

Excluded from both: this process, its ancestors, and the Hermes agent's own
gateway/gateway-client processes (cmdline markers: "hermes_cli", "gateway_client",
"NousResearchInc").
"""
from __future__ import annotations

import os
import time

AGENT_CMDLINE_MARKERS = ("hermes_cli", "gateway_client", "NousResearchInc")


def _cmdline(proc) -> str:
    try:
        return " ".join(proc.cmdline())
    except Exception:
        return ""


def _is_agent_process(cmd: str) -> bool:
    return any(m in cmd for m in AGENT_CMDLINE_MARKERS)


def _ancestor_pids():
    out = set()
    try:
        import psutil
        p = psutil.Process(os.getpid())
        for anc in p.parents():
            out.add(anc.pid)
    except Exception:
        pass
    return out


def _candidates():
    """Python processes that are neither this process, its ancestors, nor the agent."""
    try:
        import psutil
    except Exception:
        return []
    skip = {os.getpid()} | _ancestor_pids()
    out = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            if proc.info["pid"] in skip:
                continue
            name = (proc.info["name"] or "").lower()
            if not name.startswith("python"):
                continue
            cmd = _cmdline(proc)
            if _is_agent_process(cmd):
                continue
            out.append((proc, cmd))
        except Exception:
            continue
    return out


def experiment_running(marker: str) -> bool:
    """True if a process whose command line contains `marker` is alive."""
    for _proc, cmd in _candidates():
        if marker in cmd:
            return True
    return False


def heavy_job_running(samples: int = 3, interval: float = 0.25,
                      cpu_threshold_s: float = 0.05) -> bool:
    """True if some other python process is actively consuming CPU.

    A process must burn more than `cpu_threshold_s` seconds of CPU across the sampling
    window to count, so idle/sleeping helper processes do not trigger it.
    """
    cands = _candidates()
    if not cands:
        return False
    for _ in range(max(1, samples)):
        t0 = {p.pid: p.cpu_times().user + p.cpu_times().system for p, _ in cands}
        time.sleep(interval)
        burned = 0.0
        for p, _cmd in cands:
            try:
                ct = p.cpu_times()
                burned += (ct.user + ct.system) - t0.get(p.pid, 0.0)
            except Exception:
                continue
        if burned > cpu_threshold_s:
            return True
    return False


def describe() -> dict:
    """Diagnostic snapshot recorded with every run."""
    cands = _candidates()
    return {"candidate_python_processes": [{"pid": p.pid, "cmdline": cmd[:200]}
                                           for p, cmd in cands],
            "v3_experiment_running": experiment_running("src.m1.stage3_matrix_v2")}
