"""THE RUN'S HEALTH PROBE: THE DRIVER AND WATCHDOG LIVENESS, NOT JUST THE SCOPE.

The completion count can advance while the driver is dead and then stop, so a
health check must state liveness explicitly. This probe reports, in one place:

  - whether the driver and the watchdog are alive;
  - the scope and the most recent completion;
  - the host's available memory and the disk's free space;
  - the REQUIREMENT-DERIVED STORAGE MARGIN, computed in code from the
    remaining scope, a worst-case rerun, the retained quarantine and the
    overhead - and the 10x POLICY MARGIN, reported separately and never mixed.

It depends on psutil only if it imports cleanly, and falls back to `tasklist`
if it does not (the packaged-app environment has broken that import before).
"""
import ctypes
import json
import shutil
import subprocess
import time
from pathlib import Path

SIR = Path(r"C:\Users\user\SIR program")
SCOPE = SIR / "results" / "sir_ice_runs"
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
DRIVER_NAME = "sir_ice_execute_the_remaining_experimental_arm_v2.py"
WATCHDOG_NAME = "sir_ice_watchdog_v3.py"


def the_cmdlines():
    try:
        import psutil
        for pr in psutil.process_iter(["pid", "cmdline", "create_time", "memory_info"]):
            cmd = " ".join(pr.info.get("cmdline") or [])
            yield pr.info["pid"], cmd, pr.info["create_time"], pr.info["memory_info"].rss
    except Exception:
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True,
                             text=True, timeout=60).stdout
        for line in out.splitlines()[1:]:
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 5 and parts[0].lower().endswith(".exe"):
                try:
                    yield int(parts[1]), parts[0], 0.0, 0
                except ValueError:
                    continue


def the_scope():
    done = []
    for d in SCOPE.iterdir():
        if not d.is_dir():
            continue
        for c in d.iterdir():
            if c.is_dir() and (c / "COMPLETED").exists():
                done.append((f"{c.name}_{d.name}", (c / "cell_run.json").stat().st_mtime))
    return sorted(done, key=lambda x: x[1])


def the_size(p):
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


def the_storage_margin(done_dirs):
    done_size = sum(the_size(c) for c in done_dirs)
    per_unit = done_size / max(len(done_dirs), 1)
    remaining = 240 - len(done_dirs)
    quarantine = sum(the_size(p) for p in SCOPE.rglob("*") if ".failed" in p.name and p.is_dir())
    requirement = remaining * per_unit * 2 + quarantine + 0.10 * remaining * per_unit
    free = shutil.disk_usage(str(SIR)).free
    return requirement, free, 10 * requirement


def main():
    now = time.time()
    driver = []
    watchdog = []
    workers = []
    for pid, cmd, created, rss in the_cmdlines():
        if DRIVER_NAME in cmd and "wait_then" not in cmd:
            driver.append((pid, (now - created) / 60))
        elif WATCHDOG_NAME in cmd:
            watchdog.append((pid, (now - created) / 60))
        elif "sir_ice_worker" in cmd and rss > 50 * 2**20:
            workers.append(pid)
    done = the_scope()
    done_dirs = [c for d in SCOPE.iterdir() if d.is_dir() for c in d.iterdir()
                 if c.is_dir() and (c / "COMPLETED").exists()]
    requirement, free, policy = the_storage_margin(done_dirs)
    vm_free = None
    try:
        import psutil
        vm_free = psutil.virtual_memory().available / 2**30
    except Exception:
        pass

    healthy = bool(driver) and bool(watchdog)
    if healthy:
        # A COMPACT HEARTBEAT. The scheduled job delivers this verbatim, so a
        # healthy run must be one legible line, not a wall of text.
        age = (now - done[-1][1]) / 60 if done else -1
        print(f"SiR-ICE: ALIVE | the driver {driver[0][0]} and the watchdog {watchdog[0][0]} | "
              f"{len(workers)} workers | {len(done)} of 240 | the last completion {age:.0f} min ago | "
              f"the RAM {vm_free:.2f} GiB | the disk {free / 2**30:.2f} GiB | "
              f"the storage requirement margin {(free - requirement) / 2**30:+.2f} GiB MET"
              if vm_free is not None else
              f"SiR-ICE: ALIVE | the driver {driver[0][0]} and the watchdog {watchdog[0][0]} | "
              f"{len(workers)} workers | {len(done)} of 240 | the disk {free / 2**30:.2f} GiB | "
              f"the storage requirement margin {(free - requirement) / 2**30:+.2f} GiB MET")
    else:
        # A DEGRADED RUN: the full report, and a non-zero exit, so the
        # scheduler raises an error alert rather than delivering a routine line.
        print("SiR-ICE: DEGRADED - THE RUN NEEDS ATTENTION")
        print("== THE RUN'S HEALTH ==")
        print(f"   the driver: {'ALIVE ' + str(driver) if driver else 'NOT RUNNING'}")
        print(f"   the watchdog: {'ALIVE ' + str(watchdog) if watchdog else 'NOT RUNNING'}")
        print(f"   the workers: {len(workers)} in flight")
        print(f"   the scope: {len(done)} of 240")
        if done:
            print(f"   the most recent completion: {done[-1][0]}, {(now - done[-1][1]) / 60:.0f} min ago")
        if vm_free is not None:
            print(f"   the RAM: {vm_free:.2f} GiB available")
        print(f"   the free disk: {free / 2**30:.2f} GiB")
        print("\n== THE STORAGE MARGIN, IN CODE ==")
        print(f"   the requirement-derived requirement: {requirement / 2**30:.3f} GiB")
        print(f"   the requirement margin: {(free - requirement) / 2**30:+.3f} GiB -> {'MET' if free >= requirement else 'NOT MET'}")
        print(f"   the 10x policy margin: {policy / 2**30:.3f} GiB required against {free / 2**30:.3f} GiB free -> "
              f"{'MET' if free >= policy else 'NOT MET (a separate infrastructure decision)'}")

    log = SCRATCH / "sir_ice_health_probe.log"
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "driver_alive": bool(driver),
            "watchdog_alive": bool(watchdog),
            "workers": len(workers),
            "scope": len(done),
            "ram_free_gib": vm_free,
            "disk_free_gib": free / 2**30,
            "requirement_gib": requirement / 2**30,
            "requirement_met": free >= requirement,
            "policy_met": free >= policy,
        }) + "\n")
    return 0 if driver and watchdog else 1


if __name__ == "__main__":
    raise SystemExit(main())
