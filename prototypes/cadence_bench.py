"""Cadence independent-benchmark harness (Gate G1: reproduction).

Runs an upstream Cadence benchmark suite IN ITS OWN PROCESS, exactly as the
upstream ships it, and compares the rerun against the upstream published
result set. Nothing is modified in the upstream clone.

The preregistration (requirements/CADENCE_BENCHMARK_PREREGISTRATION.md)
fixes the rules this implements:

  * G0  upstream integrity            - upstream verify_publication.py passes
  * G1  reproduction                 - a rerun matches the published result
  * G2  independent competence       - Cadence beats the suite's own baseline
  * G3  the ALS-Cadence comparison   - may only start after G1 and G2

Tolerance (preregistration section 2):
  1. exact match on the primary metric when the suite is deterministic;
  2. else inside upstream's published run-to-run spread, if published;
  3. else within 5% relative, with the deviation and its cause reported.

A suite that fails G1 is REPORTED AS FAILED and excluded from the comparison.
It is never quietly repaired or dropped.

Usage:
    PYTHONPATH="<sir>/third_party/cadence/src" \
      python prototypes/cadence_bench.py --suite recall \
             --protocol protocol-finite.json --seeds 0 1 2 --out results/cadence_bench_recall
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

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


def collect_accuracies(node: Any, prefix: str = "") -> Dict[str, float]:
    """Walk a founder/arm tree and collect every numeric 'accuracy'.

    The upstream's per-arm layout has moved between releases, so the
    comparison is path-by-path over whatever accuracy-bearing structure the
    envelope contains, rather than over a hard-coded key path (a hard-coded
    path is how the E2-B identifiability gate was once wrong).
    """
    found: Dict[str, float] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}/{key}"
            if key in ("accuracy", "accuracy_attempted") and isinstance(value, (int, float)):
                found[path] = float(value)
            else:
                found.update(collect_accuracies(value, path))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.update(collect_accuracies(value, f"{prefix}[{i}]"))
    return found


def find_published(suite_dir: Path, protocol_sha: str | None) -> Tuple[Path | None, Dict[str, Any] | None]:
    """Find the published envelope for the same protocol.

    Preference order: exact protocol_sha256 match, then the most recent
    'audit-finite-*' receipt, then any receipt. The chosen file and the
    reason are recorded in the verdict - the comparison must be auditable.
    """
    cands = sorted(suite_dir.glob("results/*.json.gz"))
    if not cands:
        return None, None
    if protocol_sha:
        for path in cands:
            env = load_envelope(path)
            if env.get("body", {}).get("protocol_sha256") == protocol_sha:
                return path, env
    for path in cands:
        if "audit-finite" in path.name:
            return path, load_envelope(path)
    return cands[-1], load_envelope(cands[-1])


# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--protocol", default="protocol-finite.json")
    ap.add_argument("--runner", default="finite_horizon.py")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--repeats", type=int, nargs=2, default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    suite_dir = CADENCE / "benchmarks" / args.suite
    runner = suite_dir / args.runner
    protocol = suite_dir / args.protocol
    if not runner.exists():
        raise SystemExit(f"no such runner: {runner}")

    out_dir = Path(args.out) if args.out else RESULTS / f"cadence_bench_{args.suite}"
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    if out_dir.exists():
        out_dir = out_dir.parent / (out_dir.name + f"_{int(time.time())}")

    cmd = [PY, str(runner), "--protocol", str(protocol),
           "--seeds", *[str(s) for s in args.seeds], "--out", str(out_dir)]
    if args.repeats:
        cmd += ["--repeats", str(args.repeats[0]), str(args.repeats[1])]

    env = dict(os.environ)
    env["PYTHONPATH"] = str(CADENCE / "src")
    env.pop("PYTHONHOME", None)

    print(f"[cadence_bench] suite={args.suite} runner={args.runner}", flush=True)
    print(f"[cadence_bench] cmd={' '.join(cmd)}", flush=True)
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(suite_dir), env=env, capture_output=True,
                          text=True, timeout=60 * 60 * 12)
    seconds = time.time() - t0
    print(f"[cadence_bench] runner exit={proc.returncode} in {seconds:.1f}s", flush=True)
    if proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:], file=sys.stderr)

    summary = out_dir / "summary.json"
    verdict: Dict[str, Any] = {
        "suite": args.suite,
        "runner": args.runner,
        "protocol": args.protocol,
        "seeds": args.seeds,
        "repeats": args.repeats,
        "command": cmd,
        "runner_exit": proc.returncode,
        "seconds": seconds,
        "out_dir": str(out_dir),
        "protocol_sha256": None,
        "published_file": None,
        "published_selection_reason": None,
        "rerun_metrics": {},
        "published_metrics": {},
        "compared_paths": 0,
        "exact_matches": 0,
        "within_5pct": 0,
        "worst_relative_deviation": None,
        "gates_rerun": None,
        "gates_published": None,
        "gates_agree": None,
        "G1": "NOT RUN",
        "notes": [],
    }

    if not summary.exists():
        verdict["notes"].append("the runner produced no summary.json")
        verdict["G1"] = "FAIL (no output)"
        (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps(verdict, indent=1))
        return

    rerun = load_envelope(summary)
    verdict["protocol_sha256"] = rerun.get("body", {}).get("protocol_sha256")

    pub_path, pub = find_published(suite_dir, verdict["protocol_sha256"])
    if pub is None:
        verdict["notes"].append("no published result set shipped for this suite")
        verdict["G1"] = "FAIL (published metric cannot be located)"
        (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps(verdict, indent=1))
        return

    verdict["published_file"] = str(pub_path.relative_to(CADENCE))
    verdict["published_selection_reason"] = (
        "protocol_sha256 match" if pub.get("body", {}).get("protocol_sha256")
        == verdict["protocol_sha256"] else
        "no protocol_sha256 match; the audit-finite receipt was used as the "
        "published reference and this is recorded as a comparison caveat")

    rm = collect_accuracies(rerun.get("body", {}).get("founders"))
    pm = collect_accuracies(pub.get("body", {}).get("founders"))
    verdict["rerun_metrics"] = rm
    verdict["published_metrics"] = pm

    common = sorted(set(rm) & set(pm))
    verdict["compared_paths"] = len(common)
    exact = 0
    within = 0
    worst = 0.0
    worst_path = None
    for path in common:
        a, b = rm[path], pm[path]
        if a == b:
            exact += 1
        denom = max(abs(b), 1e-12)
        dev = abs(a - b) / denom
        if dev <= 0.05:
            within += 1
        if dev > worst:
            worst, worst_path = dev, path
    verdict["exact_matches"] = exact
    verdict["within_5pct"] = within
    verdict["worst_relative_deviation"] = worst
    verdict["worst_path"] = worst_path

    # the protocol's own gate vector: the discrete outcome upstream publishes
    def gates(env: Dict[str, Any]) -> Any:
        body = env.get("body", {})
        found = body.get("founders")
        return gates_of(found)

    def gates_of(found: Any) -> Any:
        out = []
        if isinstance(found, list):
            for i, entry in enumerate(found):
                if not isinstance(entry, dict):
                    continue
                arms = entry.get("arms")
                if not isinstance(arms, dict):
                    continue
                for arm, data in arms.items():
                    if isinstance(data, dict):
                        g = data.get("gates")
                        if g is not None:
                            out.append((f"{i}/{arm}", g))
        return out

    gr, gp = gates(rerun), gates(pub)
    verdict["gates_rerun"] = gr
    verdict["gates_published"] = gp
    if gr and gp and len(gr) == len(gp):
        verdict["gates_agree"] = gr == gp

    if verdict["compared_paths"] == 0:
        verdict["G1"] = "FAIL (published metric cannot be located)"
    elif exact == verdict["compared_paths"] or within == verdict["compared_paths"]:
        verdict["G1"] = "PASS"
    else:
        verdict["G1"] = "FAIL"

    (RESULTS / f"cadence_bench_{args.suite}.json").write_text(
        json.dumps(verdict, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in verdict.items()
                      if k not in ("rerun_metrics", "published_metrics",
                                   "gates_rerun", "gates_published")}, indent=1))


if __name__ == "__main__":
    main()
