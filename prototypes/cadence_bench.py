"""Cadence independent-benchmark harness (Gate G1).

Runs an upstream Cadence benchmark suite IN ITS OWN PROCESS, exactly as the
upstream ships it, and compares the rerun against the upstream published
result set. Nothing in the upstream clone is modified.

REPORTS THREE SEPARATE VERDICTS, because they answer different questions and
can have different answers (the review's point):

  local_reproducibility   do independent local runs produce consistent
                          results?
  protocol_conformance    is the same protocol, with the same conditions,
                          metrics and gate definitions, being applied?
  historical_reproduction does the evaluated code reproduce the published
                          receipt from the receipt's ORIGINAL code state?

The first two can pass while the third is UNVERIFIABLE - for example when the
receipt was produced by a code state that is not the evaluated checkout. The
primary `G1` field keeps the strict reading: a capped run is NOT COMPARABLE
and is never reported as a pass.

Also implemented (the review's requirements):
  * exact upstream version and commit recorded;
  * benchmark INPUT and RESULT digests verified (the protocol file's sha256
    against the receipt's protocol_sha256; the receipt's source manifest
    against the evaluated code);
  * identical or documented execution protocol;
  * reproduction within the preregistered tolerance (exact -> published spread
    -> 5% relative);
  * repeated execution to identify nondeterminism;
  * explicit reporting of failures, with no silent change to the
    implementation;
  * the environment recorded: CPU, memory, BLAS implementation, thread count,
    and actual execution time against the upstream's budget.

Usage:
    PYTHONPATH="<sir>/third_party/cadence/src" python prototypes/cadence_bench.py \
        --suite recall --protocol protocol-finite-2.json --cadence-root <path>
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_CADENCE = ROOT / "third_party/cadence"
RESULTS = HERE / "results"
PY = sys.executable

# the upstream's declared thread configuration (its receipt declares all four
# set to 1); matching it is a configuration change, not a maths change
UPSTREAM_THREADS = {"MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}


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
    """Every metric-bearing number under `scores`, path by path."""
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
    only_r = sorted(set(rerun) - set(published))
    only_p = sorted(set(published) - set(rerun))
    return {"compared_paths": len(common), "exact_matches": exact,
            "within_5pct": within, "worst_relative_deviation": worst,
            "worst_path": worst_path, "n_only_in_rerun": len(only_r),
            "n_only_in_published": len(only_p),
            "paths_only_in_rerun": only_r[:20],
            "paths_only_in_published": only_p[:20]}


def receipt_source_digests(envelope: Dict[str, Any]) -> Dict[str, str]:
    """The receipt's own source manifest: repo path -> sha256."""
    out: Dict[str, str] = {}
    for f in (envelope.get("source") or {}).get("files") or []:
        p, s = f.get("path"), f.get("sha256")
        if not p or not s:
            continue
        if p.startswith("source/cadence/"):
            repo = "src/cadence/" + p[len("source/cadence/"):]
        elif p.startswith("source/"):
            repo = "benchmarks/recall/" + p[len("source/"):]
        else:
            continue
        out[repo] = s
    return out


def environment_block(cadence_root: Path) -> Dict[str, Any]:
    env: Dict[str, Any] = {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
        "parent_thread_env": {k: os.environ.get(k) for k in UPSTREAM_THREADS},
        "effective_thread_env": dict(UPSTREAM_THREADS),
        "thread_env": dict(UPSTREAM_THREADS),
        "numpy": None, "blas": None,
        "cadence_commit": None, "cadence_version": None,
    }
    try:
        import numpy as np
        env["numpy"] = np.__version__
        try:
            d = np.__config__.show(mode="dicts")
            b = d.get("Build Dependencies", {}).get("blas", {})
            env["blas"] = f"{b.get('name')} {b.get('version')}"
        except Exception:
            pass
    except Exception:
        pass
    try:
        git_exe = next((c for c in (r"C:\Program Files\Git\cmd\git.exe",
                                    r"C:\Program Files\Git\bin\git.exe")
                        if Path(c).exists()), shutil.which("git") or "git")
        r = subprocess.run([git_exe, "-C", str(cadence_root), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=60)
        env["cadence_commit"] = (r.stdout or r.stderr).strip() or None
    except Exception:
        pass
    init = cadence_root / "src/cadence/__init__.py"
    if init.exists():
        for line in init.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("__version__"):
                env["cadence_version"] = line.split("=", 1)[1].strip().strip('"')
                break
    try:
        import psutil
        vm = psutil.virtual_memory()
        env["ram_total_gb"] = round(vm.total / 2**30, 1)
        env["ram_available_gb"] = round(vm.available / 2**30, 1)
    except Exception:
        pass
    return env


def find_published_for_protocol(pub_dir: Path, protocol_sha: str) -> Tuple[Optional[Path], int]:
    """`pub_dir` is the directory that HOLDS the receipts (.json.gz)."""
    matches, seen = [], 0
    for path in sorted(pub_dir.glob("*.json.gz")):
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
    seeds = protocol.get("seeds")
    if isinstance(seeds, dict):
        for key in ("founders", "confirmation", "development"):
            if isinstance(seeds.get(key), list) and seeds[key]:
                return [int(s) for s in seeds[key]]
    if isinstance(seeds, list) and seeds:
        return [int(s) for s in seeds]
    return []


# --------------------------------------------------------------------------- main

def run_once(runner: Path, suite_dir: Path, protocol: Path, seeds: List[int],
             out_dir: Path, repeats: Optional[List[int]], timeout_s: int,
             cadence_root: Path) -> Dict[str, Any]:
    cmd = [PY, str(runner), "--protocol", str(protocol),
           "--seeds", *[str(s) for s in seeds], "--out", str(out_dir)]
    if repeats:
        cmd += ["--repeats", str(repeats[0]), str(repeats[1])]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(cadence_root / "src")
    env.pop("PYTHONHOME", None)
    for k, v in UPSTREAM_THREADS.items():
        env[k] = v                      # the upstream's declared configuration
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
    ap.add_argument("--seeds", type=int, nargs="+", default=None)
    ap.add_argument("--repeats", type=int, nargs=2, default=None)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=60 * 60 * 8)
    ap.add_argument("--cadence-root", default=str(DEFAULT_CADENCE))
    ap.add_argument("--label", default=None,
                    help="suffix for the verdict file, e.g. a budget label")
    ap.add_argument("--published-file", default=None,
                    help="the specific published receipt to compare against "
                         "(default: the first whose protocol_sha256 matches)")
    ap.add_argument("--published-dir", default=None,
                    help="where the upstream's published receipts live (default: "
                         "<cadence-root>/benchmarks/<suite>/results)")
    args = ap.parse_args()

    cadence_root = Path(args.cadence_root)
    suite_dir = cadence_root / "benchmarks" / args.suite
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
        "label": args.label,
        "runner": args.runner,
        "protocol_file": args.protocol,
        "protocol_sha256": protocol_sha,
        "protocol_seeds": seeds,
        "runs": args.runs,
        "repeats_override": args.repeats,
        "cadence_root": str(cadence_root),
        "environment": environment_block(cadence_root),
        "deviations": ([] if args.repeats is None else
                       [f"--repeats {args.repeats} overrides the protocol's declared "
                        f"training/evaluation repeats; a DEVIATION, recorded here"]),
        "executions": [],
        "G1": "NOT RUN",
        "verdicts": {},
    }

    # --- requirement 2a: the published receipt for THIS protocol, by digest ---
    # the receipts live in the release tree; the code being evaluated may be a
    # different checkout (the receipt's own producing commit), so the two paths
    # are separate inputs.
    pub_dir = Path(args.published_dir) if args.published_dir else (suite_dir / "results")
    if not pub_dir.exists():
        raise SystemExit(f"no published-results directory: {pub_dir}")
    verdict["published_dir"] = str(pub_dir)
    pub_path, scanned = find_published_for_protocol(pub_dir, protocol_sha)
    if args.published_file:
        candidate = Path(args.published_file)
        if not candidate.is_absolute():
            candidate = pub_dir / candidate.name
        if candidate.exists():
            chosen = load_envelope(candidate)
            if chosen.get("body", {}).get("protocol_sha256") == protocol_sha:
                pub_path = candidate
                verdict["published_selection"] = (
                    f"explicitly selected {candidate.name}; its protocol_sha256 "
                    f"matches the protocol being run")
            else:
                verdict["published_selection"] = (
                    f"{candidate.name} does NOT carry the protocol digest "
                    f"{protocol_sha[:16]}...; falling back to the digest match")
        else:
            verdict["published_selection"] = f"{candidate} not found; using the digest match"
    verdict["published_receipts_scanned"] = scanned
    if pub_path is None:
        verdict["G1"] = "FAIL (no published receipt for this protocol digest)"
        verdict["verdicts"] = {"local_reproducibility": "NOT ESTABLISHED",
                               "protocol_conformance": "NOT ESTABLISHED",
                               "historical_reproduction": "NOT ESTABLISHED"}
        (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps(verdict, indent=1))
        return
    verdict["published_file"] = str(pub_path)
    published = load_envelope(pub_path)
    pub_body = published.get("body", {})
    pub_decl = pub_body.get("declaration") or {}

    # --- requirement 2b: the upstream's own digest verification ---
    verifier = cadence_root / "benchmarks" / "verify_publication.py"
    if verifier.exists():
        r = subprocess.run([PY, str(verifier)], cwd=str(verifier.parent),
                           capture_output=True, text=True, timeout=900)
        verdict["upstream_publication_verifier"] = {
            "returncode": r.returncode,
            "output": (r.stdout or r.stderr).strip()[-400:]}

    # --- is the evaluated code the receipt's ORIGINAL code state? ---
    want = receipt_source_digests(published)
    matched, mismatched, absent = [], [], []
    for repo_path, digest in want.items():
        p = cadence_root / repo_path
        if not p.exists():
            absent.append(repo_path)
        elif sha256_file(p) == digest:
            matched.append(repo_path)
        else:
            mismatched.append(repo_path)
    like_for_like = (len(want) > 0 and not mismatched and not absent)
    verdict["receipt_source_manifest"] = {
        "n_files": len(want), "n_matching_evaluated_code": len(matched),
        "n_mismatching": len(mismatched), "n_absent": len(absent),
        "mismatching_examples": mismatched[:6], "absent_examples": absent[:6],
        "evaluated_code_is_the_receipts_original_state": like_for_like,
        "receipt_cadence_version": pub_decl.get("cadence_version"),
        "receipt_platform": pub_decl.get("platform"),
        "receipt_python": pub_decl.get("python"),
        "receipt_numpy": pub_decl.get("numpy"),
        "receipt_threads": pub_decl.get("threads"),
        "receipt_total_seconds": pub_body.get("seconds"),
        "receipt_founder_seconds": [f.get("seconds") for f in (pub_body.get("founders") or [])],
    }

    # --- the repeated executions (requirement 5) ---
    metric_maps: List[Dict[str, float]] = []
    gate_maps: List[Dict[str, bool]] = []
    for i in range(args.runs):
        out_dir = RESULTS / f"cadence_bench_{args.suite}_run{i}"
        if out_dir.exists():
            shutil.rmtree(out_dir)
        print(f"[cadence_bench] run {i+1}/{args.runs} seeds={seeds}", flush=True)
        info = run_once(runner, suite_dir, protocol_path, seeds, out_dir,
                        args.repeats, args.timeout, cadence_root)
        info["out_dir"] = str(out_dir)
        summary = out_dir / "summary.json"
        info["summary_exists"] = summary.exists()
        if summary.exists():
            env = load_envelope(summary)
            founders = env.get("body", {}).get("founders") or []
            info["founder_seeds"] = [f.get("seed") for f in founders]
            info["founder_seconds"] = [f.get("seconds") for f in founders]
            info["founder_capped"] = [f.get("capped") for f in founders]
            metric_maps.append(collect_numbers(founders))
            gate_maps.append(collect_gates([f.get("gates") for f in founders]))
        verdict["executions"].append(info)

    if not metric_maps:
        verdict["G1"] = "FAIL (the runner produced no summary)"
        (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in verdict.items() if k != "executions"}, indent=1))
        return

    rerun_env = load_envelope(Path(verdict["executions"][0]["out_dir"]) / "summary.json")
    rerun_founders = rerun_env.get("body", {}).get("founders") or []
    capped_flags = [{"seed": f.get("seed"), "capped": f.get("capped"),
                     "seconds": f.get("seconds")} for f in rerun_founders]
    n_capped = sum(1 for c in capped_flags if c.get("capped"))
    verdict["rerun_founder_capped"] = capped_flags
    verdict["n_rerun_finders_capped"] = n_capped

    # --- the three verdicts ---
    deterministic_metrics = all(m == metric_maps[0] for m in metric_maps[1:])
    deterministic_gates = all(g == gate_maps[0] for g in gate_maps[1:])
    if n_capped:
        local = {"verdict": "NOT ESTABLISHED",
                 "reason": (f"{n_capped}/{len(capped_flags)} founders hit the protocol's "
                            f"wall-clock cap; a capped run is an incomplete run and the "
                            f"runs are not comparable"),
                 "runs_identical_metricwise": deterministic_metrics,
                 "runs_identical_gatewise": deterministic_gates}
    elif args.runs < 2:
        local = {"verdict": "NOT ESTABLISHED",
                 "reason": "fewer than two independent local runs"}
    else:
        local = {"verdict": "PASS" if (deterministic_metrics and deterministic_gates)
                 else "FAIL",
                 "runs_identical_metricwise": deterministic_metrics,
                 "runs_identical_gatewise": deterministic_gates}

    pub_founders = pub_body.get("founders") or []
    pub_metrics = collect_numbers(pub_founders)
    pub_gates = collect_gates([f.get("gates") for f in pub_founders])
    rep = compare(metric_maps[0], pub_metrics)
    verdict["reproduction"] = rep
    verdict["published_founder_seeds"] = [f.get("seed") for f in pub_founders]
    verdict["rerun_founder_seeds"] = [f.get("seed") for f in rerun_founders]
    verdict["gates_agree"] = (gate_maps[0] == pub_gates) if pub_gates else None

    same_seeds = verdict["rerun_founder_seeds"] == verdict["published_founder_seeds"]
    same_paths = (rep["n_only_in_rerun"] == 0 and rep["n_only_in_published"] == 0)
    conformance_reasons = []
    if protocol_sha != pub_body.get("protocol_sha256"):
        conformance_reasons.append("the protocol digest does not match the receipt's")
    if not same_seeds:
        conformance_reasons.append(
            f"founder seeds differ (rerun {verdict['rerun_founder_seeds']} vs "
            f"published {verdict['published_founder_seeds']})")
    if not same_paths:
        conformance_reasons.append(
            f"the metric-path sets differ ({rep['n_only_in_rerun']} only in the rerun, "
            f"{rep['n_only_in_published']} only in the published)")
    if n_capped:
        conformance_reasons.append("the rerun was capped, so not all conditions completed")
    conformance = {
        "verdict": "PASS" if not conformance_reasons else "FAIL",
        "reasons": conformance_reasons,
        "protocol_digest_matches": protocol_sha == pub_body.get("protocol_sha256"),
        "founder_seeds_match": same_seeds,
        "metric_path_sets_match": same_paths,
    }

    if not like_for_like:
        historical = {
            "verdict": "UNVERIFIABLE",
            "reason": ("the receipt was produced by a different code state "
                       f"(cadence {pub_decl.get('cadence_version')}, "
                       f"{pub_decl.get('platform')}), and the evaluated checkout is "
                       f"cadence {verdict['environment'].get('cadence_version')} at "
                       f"{str(verdict['environment'].get('cadence_commit'))[:12]}; "
                       "the receipt's source manifest does not match the evaluated "
                       "code, so a like-for-like historical comparison is not "
                       "available from this checkout"),
            "metric_comparison": rep,
            "gates_agree": verdict["gates_agree"],
            "receipt_source_mismatches": len(mismatched) + len(absent),
        }
    else:
        if rep["compared_paths"] == 0:
            historical = {"verdict": "FAIL", "reason": "the published metric could not be located"}
        elif rep["exact_matches"] == rep["compared_paths"]:
            historical = {"verdict": "PASS (exact)", "metric_comparison": rep}
        elif rep["within_5pct"] == rep["compared_paths"]:
            historical = {"verdict": "PASS (within 5% relative)", "metric_comparison": rep}
        else:
            historical = {"verdict": "FAIL", "metric_comparison": rep,
                          "gates_agree": verdict["gates_agree"]}

    verdict["verdicts"] = {
        "local_reproducibility": local,
        "protocol_conformance": conformance,
        "historical_reproduction": historical,
    }

    # --- the primary, strict G1 field ---
    if n_capped:
        verdict["G1"] = ("NOT COMPARABLE (CAPPED): "
                         f"{n_capped}/{len(capped_flags)} rerun founders hit the "
                         "protocol's wall-clock cap, so the evaluation was cut off "
                         "and cannot be compared with an uncapped published result")
    elif not metric_maps[0]:
        verdict["G1"] = ("NOT COMPARABLE (this suite's result layout is not yet "
                         "handled by the harness)")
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
        "documented behaviour is good. G2 asks the second question. And the three "
        "verdicts are separate: local reproducibility and protocol conformance can "
        "pass while historical reproduction is UNVERIFIABLE.")

    name = f"cadence_bench_{args.suite}" + (f"_{args.label}" if args.label else "")
    (RESULTS / f"{name}.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in verdict.items()
                      if k not in ("executions", "reproduction")}, indent=1))
    print(json.dumps(verdict["reproduction"], indent=1))


if __name__ == "__main__":
    main()
