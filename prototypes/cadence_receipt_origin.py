"""Find the producing commit of a published Cadence receipt, by digest.

The same procedure used for the recall and reversal receipts, applied to the
2026-10-05 reversal confirmation receipt - the second receipt that carries the
same `cadence: 0.74.0` identifier as the 2026-10-06 one but pins four
different source digests.

The identity a receipt carries is: version + producing commit + source-manifest
digests + protocol digest + execution environment. The version is the weakest
part of it, and this script demonstrates why by resolving the commit that the
digests actually identify.

Usage:
    python prototypes/cadence_receipt_origin.py --receipt confirmation-2026-10-05.json.gz
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CADENCE = ROOT / "third_party/cadence"
RESULTS = HERE / "results"
GIT = next((c for c in (r"C:\Program Files\Git\cmd\git.exe",
                         r"C:\Program Files\Git\bin\git.exe")
            if Path(c).exists()), "git")


def git(*args: str) -> str:
    proc = subprocess.run([GIT, "-C", str(CADENCE), *args],
                          capture_output=True, text=True)
    return (proc.stdout or proc.stderr).strip()


def load_envelope(path: Path) -> dict:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def receipt_paths(receipt: dict, suite: str) -> Dict[str, str]:
    """Map the receipt's own source paths to repository paths."""
    out: Dict[str, str] = {}
    for entry in (receipt.get("source") or {}).get("files") or []:
        path, digest = entry.get("path"), entry.get("sha256")
        if not path or not digest:
            continue
        if path.startswith("cadence/"):
            repo = "src/cadence/" + path[len("cadence/"):]
        elif path.endswith(".json"):
            repo = f"benchmarks/{suite}/{path}"
        else:
            repo = f"benchmarks/{suite}/{path}"
        out[repo] = digest
    return out


def find_commit(want: Dict[str, str], suite: str) -> List[Tuple[str, int, int]]:
    """Every commit whose files match the manifest exactly.

    The candidate set is every commit that touched ANY pinned file, so the
    scan is not narrowed to one directory by accident. The comparison is on
    FULL sha256 digests, not truncated prefixes.
    """
    candidates = set()
    for repo_path in want:
        candidates.update(git("log", "--format=%H", "--all", "--", repo_path).split())
    print(f"candidate commits: {len(candidates)}")
    hits = []
    for sha in sorted(candidates):
        matched = 0
        for repo_path, digest in want.items():
            blob = subprocess.run([GIT, "-C", str(CADENCE), "show", f"{sha}:{repo_path}"],
                                  capture_output=True)
            if blob.returncode != 0:
                break
            if hashlib.sha256(blob.stdout).hexdigest() == digest:
                matched += 1
            else:
                break
        else:
            hits.append((sha, matched, len(want)))
    return hits


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--receipt", default="confirmation-2026-10-05.json.gz")
    ap.add_argument("--suite", default="reversal")
    ap.add_argument("--compare-to", default="confirmation-2026-10-06.json.gz",
                    help="a second receipt to compare the manifests against")
    args = ap.parse_args()

    suite_dir = CADENCE / "benchmarks" / args.suite / "results"
    path = suite_dir / args.receipt
    receipt = load_envelope(path)
    body = receipt.get("body", {})
    want = receipt_paths(receipt, args.suite)

    other_path = suite_dir / args.compare_to
    comparison = None
    if other_path.exists():
        other = load_envelope(other_path)
        other_want = receipt_paths(other, args.suite)
        differing = [k for k in sorted(set(want) | set(other_want))
                     if want.get(k) != other_want.get(k)]
        comparison = {"other_receipt": other_path.name,
                      "other_version": (other.get("body") or {}).get("cadence"),
                      "n_files": len(other_want),
                      "n_identical": len(set(want) & set(other_want)) - len(differing),
                      "n_differing": len(differing),
                      "differing_files": differing}

    print(f"receipt: {path.name}")
    print(f"  declared version: {body.get('cadence')}  platform: {body.get('platform')}")
    print(f"  protocol digest: {str(body.get('protocol_sha256'))[:24]}")
    print(f"  pinned files: {len(want)}")
    if comparison:
        print(f"  against {comparison['other_receipt']} (also {comparison['other_version']}): "
              f"{comparison['n_identical']}/{comparison['n_files']} identical, "
              f"{comparison['n_differing']} differing -> {comparison['differing_files']}")

    hits = find_commit(want, args.suite)
    print(f"\ncommits matching the manifest exactly: {len(hits)}")
    result = {"receipt": str(path), "declared_version": body.get("cadence"),
              "platform": body.get("platform"), "python": body.get("python"),
              "numpy": body.get("numpy"), "n_pinned_files": len(want),
              "manifest_comparison": comparison, "matches": []}
    for sha, matched, total in hits:
        info = git("log", "-1", "--format=%H %cI %s", sha)
        tags = git("tag", "--contains", sha).split()
        print(f"  {info}")
        print(f"     first tags: {tags[:4]}")
        result["matches"].append({"commit": sha, "files_matched": matched,
                                   "files_total": total, "log": info,
                                   "first_tags": tags[:6]})
    if not result["matches"]:
        result["verdict"] = "NO COMMIT IN THE RELEASED HISTORY MATCHES THIS MANIFEST"
        print("  VERDICT: no commit in the released history matches this manifest")
    else:
        result["verdict"] = "RESOLVED"
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"cadence_receipt_origin_{path.name.split('.')[0]}.json"
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"\nwritten: {out}")


if __name__ == "__main__":
    main()
