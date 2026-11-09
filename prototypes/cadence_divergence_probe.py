"""Controlled diagnosis of the `reversal` trajectory divergence.

Preregistered in requirements/CADENCE_BENCHMARK_PREREGISTRATION.md section 9.7.
This script runs the DIVERGENT slice under different execution environments
and different worker counts, and applies the decision rules fixed in advance.

The slice is arm `defaults`, seeds 500-509, exposures 100 and 3000 - 20 lives,
137 s of published row-time - and every divergent row at both exposures lies
inside it (rows 100-109 and 130-139).

Factors:
  environment   A = python 3.11 + numpy 2.4.3 (ours)
                B = python 3.13 + numpy 2.5.3 (the upstream's pair)
  parallelism   workers 1 and 11

Rows are compared by their (arm, exposure, seed) key, not by index, because a
slice run contains only the requested lives.

Usage:
    python prototypes/cadence_divergence_probe.py --python <exe> --label B --workers 11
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
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / "results"
CADENCE = ROOT / "third_party/cadence-reversal"
RUNNER = CADENCE / "benchmarks/reversal/odour_nursery.py"
PROTOCOL = CADENCE / "benchmarks/reversal/protocol.json"
# the published receipts live in the main clone; the reproduction worktree has
# no results/ directory of its own
PUBLISHED_DIR = ROOT / "third_party/cadence/benchmarks/reversal/results"
DEFAULT_PUBLISHED = PUBLISHED_DIR / "confirmation-2026-10-06.json.gz"

UPSTREAM_THREADS = {"MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
COST_FIELDS = ("seconds", "work")


def sha256_file(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def collect_numbers(node: Any, prefix: str = "") -> Dict[str, float]:
    found: Dict[str, float] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            if key in COST_FIELDS or isinstance(value, bool):
                continue
            path = f"{prefix}/{key}"
            if isinstance(value, (int, float)):
                found[path] = float(value)
            else:
                found.update(collect_numbers(value, path))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.update(collect_numbers(value, f"{prefix}[{i}]"))
    return found


def row_key(row: Dict[str, Any]) -> Tuple[str, int, int]:
    return (str(row.get("arm")), int(row.get("exposure")), int(row.get("seed")))


def compare_slice(rows: List[Dict[str, Any]], pub_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare the slice's rows with the published receipt's rows for the SAME
    lives, keyed by (arm, exposure, seed)."""
    pub_by_key = {row_key(r): r for r in pub_rows}
    exact_rows, differing_rows, missing = 0, [], []
    fields: Dict[str, int] = {}
    for row in rows:
        key = row_key(row)
        if key not in pub_by_key:
            missing.append(key)
            continue
        a = collect_numbers(row)
        b = collect_numbers(pub_by_key[key])
        common = sorted(set(a) & set(b))
        diffs = [(p, b[p], a[p]) for p in common if a[p] != b[p]]
        only_a = sorted(set(a) - set(b))
        only_b = sorted(set(b) - set(a))
        if not diffs and not only_a and not only_b:
            exact_rows += 1
        else:
            differing_rows.append({
                "life": key,
                "n_differing": len(diffs),
                "n_only_in_ours": len(only_a),
                "n_only_in_published": len(only_b),
                "largest": [{"path": p, "published": x, "ours": y,
                             "relative": abs(x - y) / max(abs(x), 1e-12)}
                            for p, x, y in sorted(diffs, key=lambda t: abs(t[1] - t[2]),
                                                  reverse=True)[:6]],
            })
        for p, _, _ in diffs:
            fields[p.split("/")[-1]] = fields.get(p.split("/")[-1], 0) + 1
    return {"n_lives_compared": len(rows), "exact_lives": exact_rows,
            "n_differing_lives": len(differing_rows),
            "differing_lives": differing_rows[:12],
            "fields_differing": dict(sorted(fields.items(), key=lambda kv: -kv[1])),
            "lives_missing_from_published": missing,
            "matches_published_exactly": (exact_rows == len(rows) and not missing)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", required=True, help="the interpreter to run under")
    ap.add_argument("--label", required=True, help="config label, e.g. A or B")
    ap.add_argument("--workers", type=int, required=True)
    ap.add_argument("--arms", nargs="*", default=["defaults"])
    ap.add_argument("--seeds", nargs="*", type=int, default=list(range(500, 510)))
    ap.add_argument("--exposures", nargs="*", type=int, default=[100, 3000])
    ap.add_argument("--timeout", type=int, default=60 * 90)
    ap.add_argument("--published-file", default=None,
                    help="the published receipt to compare against "
                         "(default: confirmation-2026-10-06.json.gz)")
    ap.add_argument("--reuse", action="store_true",
                    help="reuse an existing receipt instead of recomputing it")
    args = ap.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"cadence_divergence_{args.label}_w{args.workers}.json"
    log = RESULTS / f"cadence_divergence_{args.label}_w{args.workers}.log"

    env = dict(os.environ)
    env["PYTHONPATH"] = str(CADENCE / "src")
    env.pop("PYTHONHOME", None)
    for k, v in UPSTREAM_THREADS.items():
        env[k] = v

    cmd = [args.python, str(RUNNER), "--protocol", str(PROTOCOL),
           "--out", str(out), "--arms", *args.arms,
           "--seeds", *[str(s) for s in args.seeds],
           "--exposures", *[str(e) for e in args.exposures],
           "--workers", str(args.workers)]

    if args.reuse and out.exists():
        rc, seconds = 0, 0.0
    else:
        started = time.time()
        with open(log, "w", encoding="utf-8", errors="replace") as fh:
            fh.write(" ".join(cmd) + "\n")
            fh.flush()
            rc = subprocess.run(cmd, cwd=str(RUNNER.parent), env=env, stdout=fh,
                                stderr=subprocess.STDOUT, timeout=args.timeout).returncode
        seconds = time.time() - started

    record: Dict[str, Any] = {
        "label": args.label, "workers": args.workers,
        "python": args.python, "returncode": rc,
        "seconds": round(seconds, 1), "cmd": cmd, "log": str(log),
        "slice": {"arms": args.arms, "seeds": args.seeds, "exposures": args.exposures},
    }
    if out.exists():
        envr = load_json(out)
        body = envr.get("body", envr)
        record["receipt"] = str(out)
        record["receipt_sha256"] = sha256_file(out)
        record["environment_reported_by_the_receipt"] = {
            "python": body.get("python"), "numpy": body.get("numpy"),
            "platform": body.get("platform"), "cadence": body.get("cadence"),
            "frozen_protocol": body.get("frozen_protocol"),
            "protocol_sha256": body.get("protocol_sha256"),
        }
        try:
            import numpy as np
            record["numpy_here"] = np.__version__
        except Exception:
            pass
        published_path = (PUBLISHED_DIR / args.published_file) if args.published_file else DEFAULT_PUBLISHED
        record["published_file"] = str(published_path)
        pub = load_json(published_path)["body"]
        record["comparison_with_published"] = compare_slice(body.get("rows") or [],
                                                            pub.get("rows") or [])
        record["gates_with_published"] = compare_slice(
            [{"arm": "gates", "exposure": 0, "seed": 0,
              "phases": body.get("gates") or {}}], [])
    else:
        record["error"] = "no receipt was written"
    (RESULTS / f"cadence_divergence_{args.label}_w{args.workers}.verdict.json").write_text(
        json.dumps(record, indent=1), encoding="utf-8")
    print(json.dumps(record, indent=1))


if __name__ == "__main__":
    main()
