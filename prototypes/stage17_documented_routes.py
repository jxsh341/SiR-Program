"""STAGE 17 / E1 — the same E0 experiment, through the DOCUMENTED routes.

E0 used two INTERIM routes, because the documented ones did not exist:

  interim                          documented (this experiment)
  ------------------------------   ------------------------------------
  the Icarus's response in a       the ALS's `GraphData.activity_features`
  reserved node-feature column     port  (REQ-ALS-1)
  the Icarus driven one whole      the Icarus driven in BINS with the
  trial per ALS step                state carried  (REQ-ICA-1)

E1 asks: does the same experiment, through the documented routes, give the
same conclusion? If it does not, the difference is itself the finding - the
interim route and the documented route are not interchangeable, and that
must be known.

A SANDBOX, NOT A MODIFICATION
------------------------------
Neither external repository is touched. This script copies the ALS's
`src/` and the Icarus's `fly/` into the scratch directory, applies the
two PROVEN reference implementations there, and runs everything in the
sandbox as a subprocess (so the patched packages are the ones imported).

WHAT IS MEASURED
----------------
1. THE ICARUS ROUTE. All 120 responses are recomputed through the
   stateful, bin-wise route and compared against E0's cached ones. They
   must be IDENTICAL: the whole-trial route and the bin-wise route are
   the same substrate. This also re-confirms REQ-ICA-1's equivalence on
   the full 120-sample task, not just a 20 ms probe.
2. THE ALS ROUTE. The same four arms are re-run with the activity
   delivered through the ALS's documented `activity_features` port.
3. THE COMPARISON. E0's conclusion against E1's.

Phases:
    --phase task    recompute the responses through the stateful route
    --phase run     run the arms through the documented ALS port
    --phase merge   compare E1 against E0
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "prototypes/results"
SCRATCH = Path(r"C:\Users\user\AppData\Local\hermes\cache\scratch")
ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
REF_ICA = ROOT / "requirements/reference/lif_stateful.py"
PY = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"


def build_sandbox() -> Dict[str, Path]:
    """Copy both repositories into the scratch directory and apply the two
    PROVEN reference implementations. The originals are never written to."""
    work = SCRATCH / "sandbox_documented"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    # The edit paths begin with "src/", so the ALS's src/ must live
    # UNDER a directory that keeps that prefix intact.
    als_root = work / "als"
    als_root.mkdir()
    shutil.copytree(ALS_REPO / "src", als_root / "src")
    als_src = als_root / "src"
    spec = importlib.util.spec_from_file_location(
        "vreq", ROOT / "prototypes/verify_req_als_1.py")
    vreq = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vreq)
    for rel, old, new in vreq.EDITS:
        fp = als_root / rel
        txt = fp.read_text(encoding="utf-8")
        if old not in txt:
            raise SystemExit(f"the patch anchor is stale in {rel}")
        fp.write_text(txt.replace(old, new, 1), encoding="utf-8")

    ica_root = work / "icarus"
    ica_root.mkdir()
    shutil.copytree(ICARUS_REPO / "fly", ica_root / "fly")
    shutil.copy(REF_ICA, ica_root / "fly/dynamics/lif_stateful.py")

    shutil.copy(HERE / "stage17_worker.py", work / "worker.py")
    return {"work": work, "als_src": als_src, "icarus": ica_root}


def run_worker(box: Dict[str, Path], phase: str,
               extra: List[str]) -> Dict[str, Any]:
    work = box["work"]
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    env["PYTHONPATH"] = str(box["als_src"]) + os.pathsep + str(box["icarus"])
    cmd = [PY, "-u", str(work / "worker.py"), phase,
           str(RESULTS), str(box["icarus"])] + extra
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200, env=env)
    if r.returncode != 0:
        print(r.stdout[-4000:])
        print(r.stderr[-4000:])
        raise SystemExit(f"the E1 worker failed in phase {phase}")
    # The worker writes its result to a FILE; stdout is only a marker.
    # (Parsing stdout fails whenever the payload exceeds the worker's
    # printed slice, which truncates the JSON into something invalid.)
    art = RESULTS / f"e1_{phase}_result.json"
    if not art.exists():
        print(r.stdout[-2000:])
        raise SystemExit(f"the E1 worker wrote no result file for phase {phase}")
    return json.loads(art.read_text(encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('task', 'run', 'merge'), required=True)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--arm', default=None)
    ap.add_argument('--seed-start', type=int, default=42)
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--restarts', type=int, default=2)
    args = ap.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    box = build_sandbox()
    print(f"sandbox: {box['work']}")

    if args.phase == 'task':
        extra = ['--limit', str(args.limit)] if args.limit else []
        run_worker(box, 'task', extra)
        # The worker's stdout is a TRUNCATED JSON blob for this phase (the
        # artefact carries 120 responses), so the ARTEFACT is the source of
        # truth - not the console output.
        art = RESULTS / "e1_icarus_bins.json"
        out = json.loads(art.read_text(encoding="utf-8"))
        report = {k: v for k, v in out.items() if k != "responses"}
        cached = np.asarray(
            json.loads((RESULTS / "e0_task.json").read_text(encoding="utf-8"))
            ["icarus"]["responses"], dtype=float)
        new = np.asarray(out["responses"], dtype=float)
        n = new.shape[0]
        idx = out.get("orig_index") or list(range(n))
        report["compared_against_indices"] = idx
        report["responses_identical_to_e0_whole_trial_route"] = bool(
            np.array_equal(cached[idx], new))
        report["max_abs_difference"] = float(np.max(np.abs(cached[idx] - new)))
        report["n_samples"] = int(n)
        print(json.dumps(report, indent=1))
        (RESULTS / "e1_route_equivalence.json").write_text(
            json.dumps(report, indent=1), encoding="utf-8")
        return

    if args.phase == 'run':
        out = run_worker(box, 'run', [
            '--arm', args.arm, '--seed-start', str(args.seed_start),
            '--seeds', str(args.seeds), '--epochs', str(args.epochs),
            '--restarts', str(args.restarts)])
        print(json.dumps(out, indent=1))
        return

    out = run_worker(box, 'merge', [])
    print(json.dumps(out, indent=1))
    (RESULTS / "e1_merged.json").write_text(json.dumps(out, indent=1),
                                             encoding="utf-8")


if __name__ == "__main__":
    main()
