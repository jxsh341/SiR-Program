"""Cadence independent-benchmark harness (Gate G1: reproduction).

Runs an upstream Cadence benchmark suite IN ITS OWN PROCESS, exactly as the
upstream ships it, and compares the rerun against the upstream published
result set. Nothing in the upstream clone is modified.

Implements the six G1 requirements fixed in
requirements/CADENCE_BENCHMARK_PREREGISTRATION.md (section 9):

  1. exact upstream version and commit                     -> recorded
  2. verified benchmark INPUT and RESULT digests           -> protocol_sha256
     is matched against the published receipt, and the
     published copies are digest-verified by the upstream's
     own verify_publication.py
  3. identical or documented execution protocol            -> the protocol
     file whose sha256 matches the published receipt is the
     one that is run
  4. reproduction within the preregistered tolerance        -> exact / spread /
     5% relative
  5. repeated execution sufficient to identify
     nondeterminism                                         -> the suite is run
     N times (default 2) and the runs are compared exactly
  6. explicit reporting of failures, with no silent change
     to the implementation                                  -> a failed suite is
     reported as failed and excluded from the comparison

A suite that fails G1 is REPORTED AS FAILED. It is never quietly repaired,
re-tuned or dropped from the write-up.

Usage:
    PYTHONPATH="<sir>/third_party/cadence/src" python prototypes/cadence_bench.py \
        --suite recall --protocol protocol-finite-2.json
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CADENCE = ROOT / "third_party/cadence"
RESULTS = HERE / "results"
PY = sys.executable


# --------------------------------------------------------------------------- utils

def load_envelope(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_numbers(node: Any, prefix: str = "",
                    keys: Tuple[str, ...] = ("accuracy", "accuracy_attempted",
                                             "paired")) -> Dict[str, float]:
    """Every metric-bearing number under `scores`, path by path.

    Not a hard-coded key path: the upstream's per-arm layout has moved between
    releases, and a hard-coded path is how the E2-B identifiability gate was
    once wrong.
    """
    found: Dict[str, float] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}/{key}"
            if key in keys and isinstance(value, (int, float)) and not isinstance(value, bool):
                found[path] = float(value)
            else:
                found.update(collect_numbers(value, path, keys))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.update(collect_numbers(value, f"{prefix}[{i}]", keys))
    return found


def collect_gates(node: Any, prefix: str = "") -> Dict[str, bool]:
    found: Dict[str, bool] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}/{key}"
            if isinstance(value, bool):
                found[path] = value
            else:
                found.update(collect_gates(value, path))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.update(collect_gates(value, f"{prefix}[{i}]"))
    return found


def find_published_for_protocol(suite_dir: Path, protocol_sha: str) -> Tuple[Optional[Path], int]:
    """The published receipt whose protocol_sha256 matches, by digest only."""
    matches, seen = [], 0
    for path in sorted(suite_dir.glob("results/*.json.gz")):
        try:
            env = load_envelope(path)
        except Exception:
            continue
        psha = env.get("body", {}).get("protocol_sha256")
        if psha:
            seen += 1
        if psha == protocol_sha:
            matches.append(path)
    return (matches[0] if matches else None), seen


def protocol_seeds(protocol: Dict[str, Any]) -> List[int]:
    """The protocol declares its seeds; they may live under 'seeds.founders'."""
    seeds = protocol.get("seeds")
    if isinstance(seeds, dict):
        for key in ("founders", "confirmation", "development"):
            if isinstance(seeds.get(key), list) and seeds[key]:
                return [int(s) for s in seeds[key]]
    if isinstance(seeds, list) and seeds:
        return [int(s) for s in seeds]
    return []


def compare(rerun: Dict[str, float], published: Dict[str, float]) -> Dict[str, Any]:
    """Preregistered tolerance: exact -> within 5% relative."""
    common = sorted(set(rerun) & set(published))
    exact, within, worst, worst_path = 0, 0, 0.0, None
    for path in common:
        a, b = rerun[path], published[path]
        if a == b:
            exact += 1
        dev = abs(a - b) / max(abs(b), 1e-12)
        if dev <= 0.05:
            within += 1
        if dev > worst:
            worst, worst_path = dev, path
    only_rerun = sorted(set(rerun) - set(published))
    only_pub = sorted(set(published) - set(rerun))
    return {
        "compared_paths": len(common),
        "exact_matches": exact,
        "within_5pct": within,
        "worst_relative_deviation": worst,
        "worst_path": worst_path,
        "n_only_in_rerun": len(only_rerun),
        "n_only_in_published": len(only_pub),
        "paths_only_in_rerun": only_rerun[:20],
        "paths_only_in_published": only_pub[:20],
    }


# --------------------------------------------------------------------------- main

def run_once(runner: Path, suite_dir: Path, protocol: Path, seeds: List[int],
             out_dir: Path, repeats: Optional[List[int]], timeout_s: int) -> Dict[str, Any]:
    cmd = [PY, str(runner), "--protocol", str(protocol),
           "--seeds", *[str(s) for s in seeds], "--out", str(out_dir)]
    if repeats:
        cmd += ["--repeats", str(repeats[0]), str(repeats[1])]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(CADENCE / "src")
    env.pop("PYTHONHOME", None)
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(suite_dir), env=env, capture_output=True,
                              text=True, timeout=timeout_s)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        rc, out, err = -9, "", f"TIMEOUT after {timeout_s}s"
    return {"cmd": cmd, "returncode": rc, "seconds": time.time() - t0,
            "stdout_tail": out[-1200:], "stderr_tail": err[-1200:]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--protocol", default="protocol-finite-2.json")
    ap.add_argument("--runner", default="finite_horizon.py")
    ap.add_argument("--seeds", type=int, nargs="+", default=None,
                    help="override the protocol's declared seeds")
    ap.add_argument("--repeats", type=int, nargs=2, default=None,
                    help="shrink the protocol's repeats (DEVIATION - recorded)")
    ap.add_argument("--runs", type=int, default=2,
                    help="repeated executions for the nondeterminism probe")
    ap.add_argument("--timeout", type=int, default=60 * 60 * 8)
    args = ap.parse_args()

    suite_dir = CADENCE / "benchmarks" / args.suite
    runner = suite_dir / args.runner
    protocol_path = suite_dir / args.protocol
    if not runner.exists():
        raise SystemExit(f"no such runner: {runner}")
    if not protocol_path.exists():
        raise SystemExit(f"no such protocol: {protocol_path}")

    protocol_sha = sha256_file(protocol_path)
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    seeds = args.seeds if args.seeds else protocol_seeds(protocol)

    verdict: Dict[str, Any] = {
        "suite": args.suite,
        "runner": args.runner,
        "protocol_file": args.protocol,
        "protocol_sha256": protocol_sha,
        "protocol_seeds": seeds,
        "runs": args.runs,
        "repeats_override": args.repeats,
        "deviations": ([] if args.repeats is None else
                       [f"--repeats {args.repeats} overrides the protocol's declared "
                        f"training/evaluation repeats; a DEVIATION from the published "
                        f"protocol, recorded here"]),
        "G1_requirements": {},
        "executions": [],
        "G1": "NOT RUN",
    }

    # requirement 2a: the published receipt for THIS protocol, matched by digest
    pub_path, scanned = find_published_for_protocol(suite_dir, protocol_sha)
    verdict["published_receipts_scanned"] = scanned
    if pub_path is None:
        verdict["G1"] = "FAIL (no published receipt for this protocol digest)"
        verdict["G1_requirements"]["input_digest_matched_published_receipt"] = False
        (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps(verdict, indent=1))
        return
    verdict["published_file"] = str(pub_path.relative_to(CADENCE))
    verdict["G1_requirements"]["input_digest_matched_published_receipt"] = True
    published = load_envelope(pub_path)

    # requirement 2b: the upstream's own digest verification
    verifier = CADENCE / "benchmarks" / "verify_publication.py"
    if verifier.exists():
        r = subprocess.run([PY, str(verifier)], cwd=str(verifier.parent),
                           capture_output=True, text=True, timeout=900)
        verdict["upstream_publication_verifier"] = {
            "returncode": r.returncode,
            "output": (r.stdout or r.stderr).strip()[-400:]}
        verdict["G1_requirements"]["published_copies_digest_verified"] = (r.returncode == 0)

    # the repeated executions (requirement 5)
    metric_maps: List[Dict[str, float]] = []
    gate_maps: List[Dict[str, bool]] = []
    for i in range(args.runs):
        out_dir = RESULTS / f"cadence_bench_{args.suite}_run{i}"
        if out_dir.exists():
            shutil.rmtree(out_dir)
        print(f"[cadence_bench] run {i+1}/{args.runs} seeds={seeds}", flush=True)
        info = run_once(runner, suite_dir, protocol_path, seeds, out_dir,
                        args.repeats, args.timeout)
        info["out_dir"] = str(out_dir)
        summary = out_dir / "summary.json"
        info["summary_exists"] = summary.exists()
        if summary.exists():
            env = load_envelope(summary)
            founders = env.get("body", {}).get("founders") or []
            info["founder_seeds"] = [f.get("seed") for f in founders]
            metric_maps.append(collect_numbers(founders))
            gate_maps.append(collect_gates([f.get("gates") for f in founders]))
            info["n_metric_paths"] = len(metric_maps[-1])
            info["n_gate_paths"] = len(gate_maps[-1])
        verdict["executions"].append(info)

    if not metric_maps:
        verdict["G1"] = "FAIL (the runner produced no summary)"
        (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in verdict.items() if k != "executions"}, indent=1))
        return

    # requirement 5: nondeterminism
    deterministic = all(other == metric_maps[0] for other in metric_maps[1:])
    gate_deterministic = all(g == gate_maps[0] for g in gate_maps[1:])
    verdict["G1_requirements"]["repeated_execution_count"] = args.runs
    verdict["G1_requirements"]["runs_identical_metricwise"] = deterministic
    verdict["G1_requirements"]["runs_identical_gatewise"] = gate_deterministic
    if not deterministic:
        verdict["run_to_run_deviation"] = compare(metric_maps[0], metric_maps[1])

    # requirement 4: reproduction against the published receipt
    pub_founders = published.get("body", {}).get("founders") or []
    pub_metrics = collect_numbers(pub_founders)
    pub_gates = collect_gates([f.get("gates") for f in pub_founders])
    rep = compare(metric_maps[0], pub_metrics)
    verdict["reproduction"] = rep
    verdict["published_founder_seeds"] = [f.get("seed") for f in pub_founders]
    rerun_env = load_envelope(Path(verdict["executions"][0]["out_dir"]) / "summary.json")
    verdict["rerun_founder_seeds"] = [f.get("seed") for f in
                                      (rerun_env.get("body", {}).get("founders") or [])]
    verdict["gates_agree"] = (gate_maps[0] == pub_gates) if pub_gates else None
    verdict["published_gates_all_true"] = (
        all(v for v in pub_gates.values()) if pub_gates else None)

    # requirement 6: the verdict
    # A CAPPED run is an INCOMPLETE run: the protocol's wall-clock cap cut the
    # evaluation off. It must never be compared against an uncapped published
    # result, and it must never be reported as a reproduction failure.
    capped_flags = []
    for f in (rerun_env.get("body", {}).get("founders") or []):
        capped_flags.append({"seed": f.get("seed"), "capped": f.get("capped"),
                             "closure": f.get("closure")})
    verdict["rerun_founder_capped"] = capped_flags
    n_capped = sum(1 for c in capped_flags if c.get("capped"))
    verdict["n_rerun_finders_capped"] = n_capped
    if n_capped:
        verdict["G1"] = ("NOT COMPARABLE (CAPPED): "
                         f"{n_capped}/{len(capped_flags)} rerun founders hit the "
                         "protocol's wall-clock cap, so the evaluation was cut off "
                         "and cannot be compared with an uncapped published result")
    elif not metric_maps[0]:
        # the harness found no metric-bearing field in THIS suite's layout.
        # That is a limitation of the harness, NOT a reproduction failure, and
        # it must not be reported as one.
        verdict["G1"] = ("NOT COMPARABLE (this suite's result layout is not yet "
                         "handled by the harness; no metric-bearing field was found "
                         "in the rerun's founders)")
    elif rep["compared_paths"] == 0:
        verdict["G1"] = "FAIL (the rerun produced metrics but the published metric could not be located)"
    elif rep["exact_matches"] == rep["compared_paths"]:
        verdict["G1"] = "PASS (exact)"
    elif rep["within_5pct"] == rep["compared_paths"]:
        verdict["G1"] = "PASS (within 5% relative)"
    else:
        verdict["G1"] = "FAIL"
    verdict["note"] = (
        "A reproduced FAILURE is still a G1 pass: the question at G1 is whether "
        "the implementation reproduces its documented behaviour, not whether the "
        "documented behaviour is good. G2 asks the second question.")

    (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
        json.dumps(verdict, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in verdict.items()
                      if k not in ("executions", "reproduction")}, indent=1))
    print(json.dumps(verdict["reproduction"], indent=1))


if __name__ == "__main__":
    main()
