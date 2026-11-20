"""Queue the PyG G2 and G3 gates to run when the machine goes idle.

Why this exists: both gates are timing-sensitive (G2 measures speed; G3 reports wall
time and peak memory per arm), and the machine-load rule makes timings taken while the
V3 experiment runs INADMISSIBLE. Rather than poll from the agent, this watcher waits for
the V3 experiment process to disappear and then runs both gates in sequence on an idle
machine.

It never starts the V3 experiment, never touches ALS/Icarus/the hybrid prototype, and
never changes any frozen threshold. If the machine is still busy when it fires, the
gates' own load guard records the run as inadmissible — they do not emit a timing
verdict under contention.

Run:  .venvs/pyg-recon/Scripts/python.exe prototypes/pyg/queue_gates.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "prototypes" / "pyg"))

from load_guard import experiment_running, heavy_job_running  # noqa: E402

PY = str(ROOT / ".venvs" / "pyg-recon" / "Scripts" / "python.exe")
LOG_DIR = ROOT / "prototypes" / "results" / "logs"
V3_MARKER = "src.m1.stage3_matrix_v2"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / "pyg_gate_queue.log"
    state = {"started_at": _now(), "events": []}

    def note(msg: str) -> None:
        line = f"[{_now()}] {msg}"
        state["events"].append(line)
        print(line, flush=True)
        with log.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    note("waiting for the V3 experiment to exit")
    waited = 0
    while experiment_running(V3_MARKER):
        time.sleep(30)
        waited += 30
        if waited % 300 == 0:
            note(f"still waiting ({waited // 60} min)")
    note("V3 experiment is no longer running")

    # let the OS settle, then confirm the machine is idle before spending the budgets
    time.sleep(20)
    busy = heavy_job_running()
    note(f"load check before the gates: heavy_job_running={busy}")

    gates = [
        ("G2", [PY, str(ROOT / "prototypes" / "pyg" / "pyg_b2.py")],
         LOG_DIR / "pyg_G2_run.log"),
        ("G3", [PY, str(ROOT / "prototypes" / "pyg" / "b3" / "run_g3.py")],
         LOG_DIR / "pyg_G3_run.log"),
    ]
    for name, cmd, out in gates:
        note(f"starting {name}")
        t0 = time.time()
        with out.open("w", encoding="utf-8") as fh:
            proc = subprocess.run(cmd, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT)
        note(f"{name} finished rc={proc.returncode} in {time.time() - t0:.0f}s -> {out}")

    state["finished_at"] = _now()
    (LOG_DIR / "pyg_gate_queue.json").write_text(json.dumps(state, indent=1))
    note("both gates complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
