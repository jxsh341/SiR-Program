"""The local_equilibrium comparator (Cadence G1, three verdicts).

`benchmarks/local_equilibrium/` ships a receipt and a verification produced by
a code state that is NOT in the released history: the receipt pins 46 source
hashes and no commit matches them (630 candidates checked), although its
protocol.json still matches its pinned hash exactly.

So this suite cannot claim HISTORICAL reproduction, and the comparator says so
explicitly rather than folding the question into a single pass/fail. What it
can establish, and does:

  local reproducibility   two independent local runs of run.py agree
  protocol conformance    the shipped protocol is the one being run, and the
                          run applies the same seeds, arms and metrics
  historical reproduction UNVERIFIABLE, with the reason recorded

The cost counters are excluded from behavioural equality by name
(wall_seconds, solve_seconds, solve_calls, settling_steps, row_steps) because
they measure the machine, not the computation. `maximum_residual` IS kept: it
is an accuracy measure, and it is the quantity the suite is about.

The run happens in a disposable git worktree, so the upstream clone is never
written to.

Usage:
    python prototypes/cadence_bench_local_equilibrium.py --runs 2
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CADENCE = ROOT / "third_party/cadence"
RESULTS = HERE / "results"
PY = sys.executable

UPSTREAM_THREADS = {"MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
# machine-dependent counters, excluded from behavioural equality
COST_FIELDS = ("wall_seconds", "solve_seconds", "solve_calls",
               "settling_steps", "row_steps", "seconds", "work")
# whole subtrees that are environment-specific by construction
SKIP_SUBTREES = ("source_sha256", "environment")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_numbers(node: Any, prefix: str = "",
                    skip: tuple = COST_FIELDS) -> Dict[str, float]:
    found: Dict[str, float] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}/{key}"
            if key in skip or key in SKIP_SUBTREES:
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


def compare(a: Dict[str, float], b: Dict[str, float]) -> Dict[str, Any]:
    common = sorted(set(a) & set(b))
    exact, within, worst, worst_path = 0, 0, 0.0, None
    for path in common:
        x, y = a[path], b[path]
        if x == y:
            exact += 1
        dev = abs(x - y) / max(abs(y), 1e-12)
        if dev <= 0.05:
            within += 1
        if dev > worst:
            worst, worst_path = dev, path
    return {"compared_paths": len(common), "exact_matches": exact,
            "within_5pct": within, "worst_relative_deviation": worst,
            "worst_path": worst_path,
            "n_only_in_first": len(set(a) - set(b)),
            "n_only_in_second": len(set(b) - set(a))}


def git_exe() -> str:
    return next((c for c in (r"C:\Program Files\Git\cmd\git.exe",
                              r"C:\Program Files\Git\bin\git.exe")
                 if Path(c).exists()), shutil.which("git") or "git")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--worktree", default=str(ROOT / "third_party/cadence-run"))
    ap.add_argument("--commit", default="3aa93ad39ddd1cdba546d6fbadc21eedbb905b37")
    ap.add_argument("--timeout", type=int, default=60 * 60 * 4)
    args = ap.parse_args()

    wt = Path(args.worktree)
    if not wt.exists():
        r = subprocess.run([git_exe(), "-C", str(CADENCE), "worktree", "add", "-f",
                            str(wt), args.commit], capture_output=True, text=True)
        print(r.stdout or r.stderr)
    subprocess.run([git_exe(), "-C", str(wt), "config", "core.autocrlf", "false"])
    subprocess.run([git_exe(), "-C", str(wt), "config", "core.eol", "lf"])

    suite_dir = wt / "benchmarks/local_equilibrium"
    # The suite's code is written for the 0.77.0-era library (the 0.95.0
    # Brain.__init__ signature changed and the suite's run.py cannot build its
    # network there). The protocol file is the one the receipt pins, so the
    # shipped copy is used when the checkout's differs.
    shipped_protocol = CADENCE / "benchmarks/local_equilibrium/protocol.json"
    wt_protocol = suite_dir / "protocol.json"
    protocol_copied = False
    if wt_protocol.exists() and sha256_file(wt_protocol) != sha256_file(shipped_protocol):
        shutil.copy2(shipped_protocol, wt_protocol)
        protocol_copied = True
    shipped_dir = CADENCE / "benchmarks/local_equilibrium"
    shipped_receipt = json.loads((shipped_dir / "receipt.json").read_text(encoding="utf-8"))
    shipped_verification = json.loads((shipped_dir / "verification.json").read_text(encoding="utf-8"))

    protocol_sha_shipped = sha256_file(shipped_dir / "protocol.json")
    protocol_sha_run = sha256_file(suite_dir / "protocol.json")

    verdict: Dict[str, Any] = {
        "suite": "local_equilibrium",
        "layout": "receipt+verification",
        "evaluated_commit": args.commit,
        "worktree": str(wt),
        "protocol_sha256_shipped": protocol_sha_shipped,
        "protocol_sha256_to_run": protocol_sha_run,
        "protocol_digest_matches": protocol_sha_shipped == protocol_sha_run,
        "protocol_copied_from_shipped_receipt": protocol_copied,
        "evaluated_commit_note": ("the 0.95.0 library changed Brain.__init__, so the "
                                  "suite's run.py cannot build its network there; the "
                                  "0.77.0-era commit is used, which is the era of the "
                                  "shipped receipt"),
        "shipped_receipt_pins": len(shipped_receipt.get("source_sha256") or {}),
        "shipped_receipt_predeclared_acceptance_met":
            shipped_receipt.get("predeclared_acceptance_met"),
        "shipped_verification_predeclared_acceptance_met":
            shipped_verification.get("predeclared_acceptance_met"),
        "cost_fields_excluded": list(COST_FIELDS),
        "runs": args.runs, "executions": [], "deviations": [],
        "G1": "NOT RUN", "verdicts": {},
    }

    receipts: List[Dict[str, Any]] = []
    for i in range(args.runs):
        print(f"[local_equilibrium] run {i+1}/{args.runs}", flush=True)
        env = dict(os.environ)
        env["PYTHONPATH"] = str(wt / "src")
        env.pop("PYTHONHOME", None)
        for k, v in UPSTREAM_THREADS.items():
            env[k] = v
        t0 = time.time()
        try:
            proc = subprocess.run([PY, str(suite_dir / "run.py")], cwd=str(wt), env=env,
                                  capture_output=True, text=True, timeout=args.timeout)
            rc, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired:
            rc, out, err = -9, "", "TIMEOUT"
        info = {"returncode": rc, "seconds": time.time() - t0,
                "stdout_tail": out[-600:], "stderr_tail": err[-600:]}
        rp = suite_dir / "receipt.json"
        info["receipt_written"] = rp.exists()
        if rp.exists():
            rec = json.loads(rp.read_text(encoding="utf-8"))
            receipts.append(rec)
            copy = RESULTS / f"cadence_bench_local_equilibrium_run{i}_receipt.json"
            copy.write_text(json.dumps(rec, indent=1), encoding="utf-8")
            info["receipt_copy"] = str(copy)
            info["predeclared_acceptance_met"] = rec.get("predeclared_acceptance_met")
        verdict["executions"].append(info)

    if len(receipts) < 1:
        verdict["G1"] = "FAIL (run.py produced no receipt)"
        (RESULTS / "cadence_bench_local_equilibrium.json").write_text(
            json.dumps(verdict, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in verdict.items() if k != "executions"}, indent=1))
        return

    ours = collect_numbers(receipts[0])
    shipped = collect_numbers(shipped_receipt)
    rep = compare(ours, shipped)
    verdict["comparison_with_shipped_receipt"] = rep

    local = {"verdict": "NOT ESTABLISHED", "reason": "fewer than two runs"}
    if len(receipts) >= 2:
        m2 = collect_numbers(receipts[1])
        c = compare(ours, m2)
        local = {"verdict": "PASS" if (c["exact_matches"] == c["compared_paths"]
                                       and c["n_only_in_first"] == 0
                                       and c["n_only_in_second"] == 0) else "FAIL",
                 "comparison": c,
                 "note": "two independent local runs of run.py, compared field by field"}

    conformance_reasons = []
    if not verdict["protocol_digest_matches"]:
        conformance_reasons.append("the protocol file differs from the shipped one")
    if receipts[0].get("protocol") != shipped_receipt.get("protocol"):
        conformance_reasons.append("the run's protocol object differs from the shipped receipt's")
    if [s.get("seed") for s in receipts[0].get("seeds", [])] != \
            [s.get("seed") for s in shipped_receipt.get("seeds", [])]:
        conformance_reasons.append("the seed set differs from the shipped receipt's")
    conformance = {"verdict": "PASS" if not conformance_reasons else "FAIL",
                   "reasons": conformance_reasons,
                   "protocol_digest_matches": verdict["protocol_digest_matches"],
                   "protocol_object_matches": receipts[0].get("protocol") == shipped_receipt.get("protocol"),
                   "seed_set_matches": [s.get("seed") for s in receipts[0].get("seeds", [])] ==
                                      [s.get("seed") for s in shipped_receipt.get("seeds", [])]}

    historical = {
        "verdict": "UNVERIFIABLE",
        "reason": ("the shipped receipt pins 46 source hashes; no commit in the "
                   "upstream's released history matches that state (630 candidate "
                   "commits checked), so the code that produced it cannot be run "
                   "here. The metric comparison above is reported as informative, "
                   "not as a reproduction."),
        "informative_comparison": rep,
    }

    verdict["verdicts"] = {"local_reproducibility": local,
                           "protocol_conformance": conformance,
                           "historical_reproduction": historical}
    verdict["G2_competence_signal"] = {
        "shipped_predeclared_acceptance_met": shipped_receipt.get("predeclared_acceptance_met"),
        "our_predeclared_acceptance_met": receipts[0].get("predeclared_acceptance_met"),
        "note": ("the upstream's own predeclared acceptance criterion for this suite "
                 "was not met in the shipped result; G2 asks whether Cadence "
                 "demonstrates the equilibrium property the suite claims to test"),
    }
    if local["verdict"] == "PASS" and conformance["verdict"] == "PASS":
        verdict["G1"] = "NOT COMPARABLE (historical reproduction unavailable)"
    else:
        verdict["G1"] = "FAIL"

    (RESULTS / "cadence_bench_local_equilibrium.json").write_text(
        json.dumps(verdict, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in verdict.items() if k != "executions"}, indent=1))


if __name__ == "__main__":
    main()
