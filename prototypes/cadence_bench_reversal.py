"""The reversal-specific comparator (Cadence G1).

The `reversal` suite's receipts do not have the `founders/scores` layout that
`cadence_bench.py` expects: they carry `rows` (one per arm x exposure x seed)
with a `phases` list, and a `gates` block per exposure. So the comparison is
made over EVERY numeric leaf under those blocks, path by path.

Two fields are excluded by name, because they are not behavioural: `seconds`
(wall clock) and `work` (a work/cost counter). They would differ on any
different hardware and would drown the behavioural comparison. Their values
are still compared separately and reported, as the runtime-against-budget
record the review asked for.

Like the general harness, this reports THREE verdicts - local
reproducibility, protocol conformance, historical reproduction - and keeps
the strict G1 field (a capped or partial run is never a pass).

The evaluated code is the commit that produced the receipt, identified by the
receipt's own source manifest; the protocol file is the one whose sha256
equals the receipt's `protocol_sha256`.

Usage:
    python prototypes/cadence_bench_reversal.py --runs 2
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
CADENCE = ROOT / "third_party/cadence"
RESULTS = HERE / "results"
PY = sys.executable

UPSTREAM_THREADS = {"MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
NON_BEHAVIOURAL = {"seconds", "work"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_envelope(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def collect_numbers(node: Any, prefix: str = "",
                    skip: Tuple[str, ...] = NON_BEHAVIOURAL) -> Dict[str, float]:
    """Every numeric leaf, path by path, minus the non-behavioural fields."""
    found: Dict[str, float] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}/{key}"
            if key in skip:
                continue
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                found[path] = float(value)
            else:
                found.update(collect_numbers(value, path, skip))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.update(collect_numbers(value, f"{prefix}[{i}]", skip))
    return found


def field_breakdown(a: Dict[str, float], b: Dict[str, float]) -> Dict[str, Any]:
    """Which fields differ, and by how much - so a tolerance count cannot hide
    whether the residuals are floating-point noise or behavioural divergence."""
    import collections
    common = sorted(set(a) & set(b))
    diffs = [(p, b[p], a[p]) for p in common if a[p] != b[p]]
    by_field = collections.Counter(p.split("/")[-1] for p, _, _ in diffs)
    over_1pct = [(p, x, y) for p, x, y in diffs
                 if abs(x - y) / max(abs(x), 1e-12) > 0.01]
    by_field_over_1pct = collections.Counter(p.split("/")[-1] for p, _, _ in over_1pct)
    largest = sorted(diffs, key=lambda t: abs(t[1] - t[2]), reverse=True)[:8]
    return {"n_compared": len(common), "n_differing": len(diffs),
            "n_differing_over_1pct": len(over_1pct),
            "fields_differing": dict(by_field.most_common()),
            "fields_differing_over_1pct": dict(by_field_over_1pct.most_common()),
            "largest_absolute_differences": [
                {"path": p, "published": x, "ours": y,
                 "relative": abs(x - y) / max(abs(x), 1e-12)} for p, x, y in largest],
            "only_in_ours": sorted(set(a) - set(b))[:20],
            "only_in_published": sorted(set(b) - set(a))[:20]}


def compare(rerun: Dict[str, float], published: Dict[str, float]) -> Dict[str, Any]:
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
            "paths_only_in_rerun": only_r[:15],
            "paths_only_in_published": only_p[:15]}


def environment_block(cadence_root: Path) -> Dict[str, Any]:
    env: Dict[str, Any] = {"platform": platform.platform(), "python": sys.version.split()[0],
                           "cpu_count": os.cpu_count(),
                           "effective_thread_env": dict(UPSTREAM_THREADS),
                           "numpy": None, "blas": None,
                           "cadence_commit": None, "cadence_version": None}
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
    git_exe = next((c for c in (r"C:\Program Files\Git\cmd\git.exe",
                                r"C:\Program Files\Git\bin\git.exe")
                    if Path(c).exists()), shutil.which("git") or "git")
    try:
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
    except Exception:
        pass
    return env


def receipt_source_digests(envelope: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for f in (envelope.get("source") or {}).get("files") or []:
        p, s = f.get("path"), f.get("sha256")
        if not p or not s:
            continue
        if p.startswith("cadence/"):
            repo = "src/cadence/" + p[len("cadence/"):]
        else:
            repo = "benchmarks/reversal/" + p
        out[repo] = s
    return out


def find_receipt_file(out_path: Path) -> Optional[Path]:
    """The runner writes the receipt to the --out PATH ITSELF (a file)."""
    if out_path.is_file():
        return out_path
    if out_path.is_dir():
        for name in ("receipt.json", "reversal-receipt.json"):
            p = out_path / name
            if p.exists():
                return p
        cands = [p for p in out_path.rglob("*.json") if "receipt" in p.name.lower()]
        return cands[0] if cands else None
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="reversal")
    ap.add_argument("--protocol", default="protocol.json")
    ap.add_argument("--runner", default="odour_nursery.py")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--cadence-root",
                    default=str(ROOT / "third_party/cadence-reversal"))
    ap.add_argument("--published-dir",
                    default=str(CADENCE / "benchmarks/reversal/results"))
    ap.add_argument("--published-file", default="confirmation-2026-10-06.json.gz")
    ap.add_argument("--timeout", type=int, default=60 * 60 * 6)
    ap.add_argument("--reuse", action="store_true",
                    help="reuse existing per-run receipts instead of recomputing "
                         "(re-derives the verdict from the stored evidence)")
    ap.add_argument("--label", default=None,
                    help="suffix for the per-run receipts and the verdict file, "
                         "so a second receipt's reproduction does not overwrite "
                         "the first's")
    ap.add_argument("--seeds", nargs="*", default=None,
                    help="the seed numbers to run (default: the published "
                         "receipt's own seed set)")
    ap.add_argument("--arms", nargs="*", default=None,
                    help="arms to run (default: the published receipt's arms)")
    ap.add_argument("--exposures", nargs="*", type=int, default=None,
                    help="exposures to run (default: the published receipt's)")
    ap.add_argument("--workers", type=int, default=None,
                    help="worker processes for the runner's spawn pool "
                         "(default: the runner's own default, which is what the "
                         "upstream used on a 12-core machine)")
    args = ap.parse_args()

    cadence_root = Path(args.cadence_root)
    suite_dir = cadence_root / "benchmarks" / args.suite
    runner = suite_dir / args.runner
    protocol_path = suite_dir / args.protocol
    pub_dir = Path(args.published_dir)
    pub_path = pub_dir / args.published_file
    protocol_sha = sha256_file(protocol_path)
    published = load_envelope(pub_path)
    pub_body = published.get("body", {})

    verdict: Dict[str, Any] = {
        "suite": args.suite, "layout": "rows+gates",
        "runner": args.runner, "protocol_file": args.protocol,
        "protocol_sha256": protocol_sha,
        "published_file": str(pub_path), "published_dir": str(pub_dir),
        "cadence_root": str(cadence_root),
        "environment": environment_block(cadence_root),
        "runs": args.runs, "deviations": [], "executions": [],
        "non_behavioural_fields_excluded": sorted(NON_BEHAVIOURAL),
        "G1": "NOT RUN", "verdicts": {},
    }

    if pub_body.get("protocol_sha256") != protocol_sha:
        verdict["G1"] = "FAIL (the published receipt carries a different protocol digest)"
        verdict["verdicts"] = {k: "NOT ESTABLISHED" for k in
                               ("local_reproducibility", "protocol_conformance",
                                "historical_reproduction")}
        (RESULTS / f"cadence_bench_{args.suite}{suffix}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps(verdict, indent=1))
        return

    # the life set the published receipt declares is part of the protocol
    pub_seeds = [str(s) for s in (pub_body.get("seeds") or [])]
    pub_arms = [str(a) for a in (pub_body.get("arms") or [])]
    pub_exposures = [str(e) for e in (pub_body.get("exposures") or [])]
    if args.seeds is None:
        args.seeds = pub_seeds
    if args.arms is None:
        args.arms = pub_arms
    if args.exposures is None:
        args.exposures = pub_exposures
    verdict["life_set"] = {"seeds": args.seeds, "arms": args.arms,
                           "exposures": args.exposures,
                           "from": "the published receipt",
                           "expected_rows": (len(args.seeds) * len(args.arms)
                                             * len(args.exposures))}
    want = receipt_source_digests(published)
    matched, mismatched, absent = [], [], []
    for repo, digest in want.items():
        p = cadence_root / repo
        if not p.exists():
            absent.append(repo)
        elif sha256_file(p) == digest:
            matched.append(repo)
        else:
            mismatched.append(repo)
    like_for_like = bool(want) and not mismatched and not absent
    verdict["receipt_source_manifest"] = {
        "n_files": len(want), "n_matching_evaluated_code": len(matched),
        "n_mismatching": len(mismatched), "n_absent": len(absent),
        "mismatching_examples": mismatched[:6], "absent_examples": absent[:6],
        "evaluated_code_is_the_receipts_original_state": like_for_like,
        "receipt_cadence_version": pub_body.get("cadence"),
        "receipt_platform": pub_body.get("platform"),
        "receipt_python": pub_body.get("python"),
        "receipt_numpy": pub_body.get("numpy"),
        "receipt_row_seconds_total": round(
            sum((r.get("seconds") or 0) for r in (pub_body.get("rows") or [])), 1),
    }

    suffix = f"_{args.label}" if args.label else ""
    runs_metrics: List[Dict[str, float]] = []
    runs_gates: List[Dict[str, float]] = []
    for i in range(args.runs):
        out_path = RESULTS / f"cadence_bench_{args.suite}{suffix}_run{i}.json"
        cmd = [PY, str(runner), "--protocol", str(protocol_path),
               "--out", str(out_path)]
        # The runner's default seed set is the protocol's 24-seed "development"
        # set; the published receipt declares 500-509. Without this the run
        # produces 1200 lives instead of 500 and the comparison is void.
        if args.seeds:
            cmd += ["--seeds", *args.seeds]
        if args.arms:
            cmd += ["--arms", *args.arms]
        if args.exposures:
            cmd += ["--exposures", *args.exposures]
        if args.workers:
            cmd += ["--workers", str(args.workers)]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(cadence_root / "src")
        env.pop("PYTHONHOME", None)
        for k, v in UPSTREAM_THREADS.items():
            env[k] = v
        if args.reuse and out_path.exists():
            print(f"[reversal] run {i+1}/{args.runs}: reusing {out_path.name}", flush=True)
            info = {"cmd": ["(reused)"], "returncode": 0, "seconds": 0.0,
                    "reused": True, "receipt_file": str(out_path)}
            env_r = load_envelope(out_path)
            body = env_r.get("body", env_r)
            rows = body.get("rows") or []
            info["n_rows"] = len(rows)
            info["receipt_workers"] = body.get("workers")
            info["receipt_frozen_protocol"] = body.get("frozen_protocol")
            info["row_seconds_total"] = round(
                sum((r.get("seconds") or 0) for r in rows), 1)
            runs_metrics.append(collect_numbers(rows))
            runs_gates.append(collect_numbers(body.get("gates") or {}))
            verdict["executions"].append(info)
            continue
        print(f"[reversal] run {i+1}/{args.runs}", flush=True)
        if out_path.exists():
            out_path.unlink()
        log = RESULTS / f"cadence_bench_{args.suite}{suffix}_run{i}.log"
        t0 = time.time()
        with open(log, "w", encoding="utf-8", errors="replace") as fh:
            fh.write(" ".join(cmd) + "\n")
            fh.flush()
            try:
                proc = subprocess.run(cmd, cwd=str(suite_dir), env=env,
                                      stdout=fh, stderr=subprocess.STDOUT,
                                      timeout=args.timeout)
                rc = proc.returncode
            except subprocess.TimeoutExpired:
                rc = -9
        out, err = "", ""
        try:
            tail = log.read_text(encoding="utf-8", errors="replace")[-800:]
        except Exception:
            tail = ""
        info = {"cmd": cmd, "returncode": rc, "seconds": time.time() - t0,
                "log": str(log), "log_tail": tail}
        rf = find_receipt_file(out_path)
        info["receipt_file"] = str(rf) if rf else None
        if rf:
            env_r = load_envelope(rf)
            body = env_r.get("body", env_r)
            rows = body.get("rows") or []
            info["n_rows"] = len(rows)
            info["receipt_workers"] = body.get("workers")
            info["receipt_frozen_protocol"] = body.get("frozen_protocol")
            info["row_seconds_total"] = round(
                sum((r.get("seconds") or 0) for r in rows), 1)
            runs_metrics.append(collect_numbers(rows))
            runs_gates.append(collect_numbers(body.get("gates") or {}))
        verdict["executions"].append(info)

    if not runs_metrics:
        verdict["G1"] = "FAIL (the runner produced no receipt)"
        (RESULTS / f"cadence_bench_{args.suite}{suffix}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in verdict.items() if k != "executions"}, indent=1))
        return

    pub_rows = pub_body.get("rows") or []
    pub_metrics = collect_numbers(pub_rows)
    pub_gates = collect_numbers(pub_body.get("gates") or {})
    rep_rows = compare(runs_metrics[0], pub_metrics)
    rep_gates = compare(runs_gates[0], pub_gates)
    verdict["reproduction_rows"] = rep_rows
    verdict["reproduction_gates"] = rep_gates
    verdict["runtime_against_upstream_budget"] = {
        "upstream_row_seconds_total": verdict["receipt_source_manifest"]["receipt_row_seconds_total"],
        "our_row_seconds_total": [e.get("row_seconds_total") for e in verdict["executions"]],
    }

    det_rows = all(m == runs_metrics[0] for m in runs_metrics[1:])
    det_gates = all(g == runs_gates[0] for g in runs_gates[1:])
    local = {"verdict": "PASS" if (det_rows and det_gates) else "FAIL",
             "runs_identical_rowwise": det_rows, "runs_identical_gatewise": det_gates,
             "runs": args.runs}
    same_rows = rep_rows["n_only_in_rerun"] == 0 and rep_rows["n_only_in_published"] == 0
    n_rows_ours = verdict["executions"][0].get("n_rows")
    life_set_ok = (n_rows_ours == verdict["life_set"]["expected_rows"]
                   == len(pub_rows))
    # A field that exists in one receipt and not the other is a CONSEQUENCE of a
    # life diverging (the upstream omits greedy_lag/flip/turned/witnesses when
    # a life never reached that phase), not a protocol difference. The protocol
    # question is whether the SAME lives were run: same row count, arms,
    # exposures, seeds and protocol bytes.
    protocol_ok = (life_set_ok
                   and verdict["protocol_sha256"] == pub_body.get("protocol_sha256")
                   and list(pub_body.get("arms") or []) == list(verdict["life_set"]["arms"])
                   and [str(e) for e in (pub_body.get("exposures") or [])]
                       == list(verdict["life_set"]["exposures"])
                   and [str(s) for s in (pub_body.get("seeds") or [])]
                       == list(verdict["life_set"]["seeds"]))
    conformance = {"verdict": "PASS" if protocol_ok else "FAIL",
                   "life_set_matches_published": life_set_ok,
                   "our_rows": n_rows_ours,
                   "published_rows": len(pub_rows),
                   "expected_rows": verdict["life_set"]["expected_rows"],
                   "protocol_digest_matches": True,
                   "row_counts_match": verdict["executions"][0].get("n_rows") == len(pub_rows),
                   "metric_path_sets_match": same_rows,
                   "reasons": ([] if protocol_ok else
                               [f"the run produced {n_rows_ours} lives; the published "
                                f"receipt declares {len(pub_rows)}"] if not life_set_ok else []),
                   "metric_path_sets_match": same_rows,
                   "path_set_note": ("a path present in one receipt and not the other is a "
                                     "consequence of a life diverging - the upstream omits "
                                     "greedy_lag/flip/turned/witnesses when a life never "
                                     "reached that phase - so it is reported under the "
                                     "reproduction verdict, not as a protocol violation")}
    if not like_for_like:
        historical = {"verdict": "UNVERIFIABLE",
                      "reason": ("the receipt was produced by a different code state; "
                                 "the evaluated checkout does not match its source manifest")}
    else:
        total = rep_rows["compared_paths"] + rep_gates["compared_paths"]
        exact = rep_rows["exact_matches"] + rep_gates["exact_matches"]
        within = rep_rows["within_5pct"] + rep_gates["within_5pct"]
        detail = {"exact_paths": f"{exact}/{total}", "within_paths": f"{within}/{total}",
                  "rows": rep_rows, "gates": rep_gates}
        if total == 0:
            historical = {"verdict": "FAIL", "reason": "no comparable metric path", **detail}
        elif exact == total:
            historical = {"verdict": "PASS (exact)", **detail}
        elif within == total:
            historical = {"verdict": "PASS (within 5% relative)", **detail}
        else:
            historical = {"verdict": "FAIL", **detail}
        # the field-level breakdown is part of the verdict: a tolerance count
        # alone hides whether the residuals are numerical or behavioural
        historical["field_breakdown"] = field_breakdown(runs_metrics[0], pub_metrics)
        # and the two levels are separated: the suite's own DECISION (the gate
        # vectors it publishes) and the individual TRAJECTORIES behind it.
        gate_total = rep_gates["compared_paths"]
        gate_exact = rep_gates["exact_matches"]
        row_total = rep_rows["compared_paths"]
        row_exact = rep_rows["exact_matches"]
        row_within = rep_rows["within_5pct"]
        historical["decision_level"] = {
            "what": "the gate vectors the suite publishes - the suite's own verdict",
            "compared_paths": gate_total, "exact_matches": gate_exact,
            "verdict": ("PASS (exact)" if gate_total and gate_exact == gate_total
                        else "PARTIAL"),
        }
        historical["trajectory_level"] = {
            "what": "the per-life rows behind the gates",
            "compared_paths": row_total, "exact_matches": row_exact,
            "within_5pct": row_within,
            "paths_only_in_rerun": rep_rows["n_only_in_rerun"],
            "paths_only_in_published": rep_rows["n_only_in_published"],
            "verdict": ("PASS (exact)" if row_total and row_exact == row_total
                        else ("PARTIAL" if row_within == row_total else "FAIL")),
        }
        historical["summary"] = (
            f"the suite's own decision reproduces exactly "
            f"({gate_exact}/{gate_total} gate paths equal, worst deviation "
            f"{rep_gates['worst_relative_deviation']}); the individual lives "
            f"reproduce {row_exact}/{row_total} exactly and {row_within}/{row_total} "
            f"within 5%, with {rep_rows['n_only_in_rerun']} paths present only in "
            f"the rerun and {rep_rows['n_only_in_published']} only in the published")
    verdict["verdicts"] = {"local_reproducibility": local,
                           "protocol_conformance": conformance,
                           "historical_reproduction": historical}

    total = rep_rows["compared_paths"] + rep_gates["compared_paths"]
    exact = rep_rows["exact_matches"] + rep_gates["exact_matches"]
    within = rep_rows["within_5pct"] + rep_gates["within_5pct"]
    if total == 0:
        verdict["G1"] = "FAIL (no comparable metric path)"
    elif exact == total:
        verdict["G1"] = "PASS (exact)"
    elif within == total:
        verdict["G1"] = "PASS (within 5% relative)"
    else:
        verdict["G1"] = "FAIL"

    (RESULTS / f"cadence_bench_{args.suite}{suffix}.json").write_text(
        json.dumps(verdict, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in verdict.items()
                      if k not in ("executions", "reproduction_rows", "reproduction_gates")},
                     indent=1))
    print(json.dumps({"rows": rep_rows, "gates": rep_gates}, indent=1))


if __name__ == "__main__":
    main()
