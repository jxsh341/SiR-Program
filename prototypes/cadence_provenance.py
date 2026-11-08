"""Cadence provenance record.

Records the provenance of the upstream Cadence dependency as a machine-readable
artefact, so that any future reproduction or licensing review has the facts
without having to re-derive them:

  * the repository URL and the exact commit evaluated;
  * the version, and the digest of the file that declares it;
  * the licence: its SPDX classifier, the digest of the upstream LICENSE file,
    and a preserved copy of that text inside this project;
  * the digest of every benchmark protocol file, and of every published
    receipt, with the protocol-to-receipt mapping by digest;
  * the output of the upstream's own publication verifier;
  * the checkout configuration that made the bytes exact (core.autocrlf=false).

The standing rule this implements: VERIFY THE BYTES BEING EVALUATED, not
merely the repository's reported version. A clone on a Windows host with
core.autocrlf=true silently rewrites LF->CRLF and changes published file
sizes (3030 -> 3082 bytes in this dependency), which breaks every digest.

Run:
    python prototypes/cadence_provenance.py
"""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CADENCE = ROOT / "third_party/cadence"
PROV = ROOT / "provenance"
RESULTS = HERE / "results"

REPO_URL = "https://github.com/muellerberndt/cadence"


def git(*args: str) -> str:
    exe = None
    for cand in (r"C:\Program Files\Git\cmd\git.exe", r"C:\Program Files\Git\bin\git.exe"):
        if Path(cand).exists():
            exe = cand
            break
    exe = exe or shutil.which("git") or "git"
    r = subprocess.run([exe, "-C", str(CADENCE), *args], capture_output=True,
                       text=True, timeout=120)
    return (r.stdout or r.stderr).strip()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    PROV.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)

    commit = git("rev-parse", "HEAD")
    record: Dict[str, Any] = {
        "dependency": "cadence",
        "repository_url": REPO_URL,
        "commit": commit,
        "commit_subject": git("log", "-1", "--pretty=%s"),
        "commit_date": git("log", "-1", "--pretty=%cI"),
        "checkout_config": {
            "core.autocrlf": git("config", "--get", "core.autocrlf") or "(unset)",
            "core.eol": git("config", "--get", "core.eol") or "(unset)",
            "why": "core.autocrlf=true rewrites LF->CRLF on checkout and changes "
                   "published file bytes; the upstream digest verifier then fails "
                   "on a clone that is otherwise byte-for-byte the upstream release",
        },
        "pyproject": {"sha256": sha256_file(CADENCE / "pyproject.toml"),
                      "path": "third_party/cadence/pyproject.toml"},
        "version": None,
        "licence": {},
        "protocols": [],
        "published_receipts": [],
        "protocol_to_receipt": {},
        "upstream_publication_verifier": {},
        "integrity_receipts": [],
    }

    # version + licence, read from the files themselves
    pp = (CADENCE / "pyproject.toml").read_text(encoding="utf-8")
    for line in pp.splitlines():
        s = line.strip()
        if s.startswith("version ") and record["version"] is None:
            record["version"] = s.split("=", 1)[1].strip().strip('"')
        if s.lstrip('"').startswith("License :: "):
            record["licence"]["spdx_classifier"] = \
                s.strip('", ').split("::", 1)[1].strip().strip('"')

    lic = CADENCE / "LICENSE"
    if lic.exists():
        text = lic.read_text(encoding="utf-8", errors="replace")
        head = "\n".join(text.splitlines()[:4])
        copy = PROV / "cadence_LICENSE.txt"
        shutil.copyfile(lic, copy)
        record["licence"].update({
            "upstream_file": "third_party/cadence/LICENSE",
            "upstream_sha256": sha256_file(lic),
            "preserved_copy": "provenance/cadence_LICENSE.txt",
            "preserved_copy_sha256": sha256_file(copy),
            "first_lines": head,
            "is_gpl_v3": "GNU GENERAL PUBLIC LICENSE" in text.upper()
                        and "Version 3" in text,
        })

    # protocols and published receipts, by digest
    for suite_dir in sorted((CADENCE / "benchmarks").glob("*/")):
        suite = suite_dir.name
        for p in sorted(suite_dir.glob("protocol*.json")):
            record["protocols"].append({
                "suite": suite, "file": str(p.relative_to(CADENCE)),
                "sha256": sha256_file(p)})
        for p in sorted((suite_dir / "results").glob("*.json.gz")) if (suite_dir / "results").exists() else []:
            raw = gzip.decompress(p.read_bytes())
            try:
                env = json.loads(raw.decode("utf-8"))
            except Exception:
                continue
            psha = env.get("body", {}).get("protocol_sha256")
            entry = {"suite": suite, "file": str(p.relative_to(CADENCE)),
                     "gzip_sha256": sha256_file(p), "raw_sha256": sha256_bytes(raw),
                     "protocol_sha256": psha}
            record["published_receipts"].append(entry)
            if psha:
                record["protocol_to_receipt"].setdefault(psha, []).append(entry["file"])
            founders = env.get("body", {}).get("founders") or []
            if founders:
                entry["founder_seeds"] = [f.get("seed") for f in founders
                                          if isinstance(f, dict)]

    # the upstream's own verification of the published copies
    verifier = CADENCE / "benchmarks" / "verify_publication.py"
    if verifier.exists():
        r = subprocess.run([sys.executable, str(verifier)], cwd=str(verifier.parent),
                           capture_output=True, text=True, timeout=900)
        out = (r.stdout or r.stderr).strip()
        record["upstream_publication_verifier"] = {
            "returncode": r.returncode, "output": out[-400:]}
        record["integrity_receipts"].append({
            "what": "upstream published benchmark copies",
            "verified": r.returncode == 0, "evidence": out[-200:]})

    # map each shipped protocol to the receipts it produced
    for prot in record["protocols"]:
        prot["published_receipts_for_this_digest"] = \
            record["protocol_to_receipt"].get(prot["sha256"], [])

    (RESULTS / "cadence_provenance.json").write_text(
        json.dumps(record, indent=1), encoding="utf-8")

    # a human-readable companion
    lines = [
        "# Provenance - Cadence (upstream research dependency)",
        "",
        f"**Repository:** {REPO_URL}",
        f"**Commit:** `{commit}`",
        f"**Commit date:** {record['commit_date']}",
        f"**Version:** {record['version']}",
        f"**Licence:** {record['licence'].get('spdx_classifier', 'unknown')} "
        f"- GPLv3: {record['licence'].get('is_gpl_v3')}",
        f"**Licence text:** preserved at `provenance/cadence_LICENSE.txt` "
        f"(sha256 `{record['licence'].get('preserved_copy_sha256', '?')}`)",
        f"**Upstream LICENSE sha256:** `{record['licence'].get('upstream_sha256', '?')}`",
        "",
        "## Checkout configuration (this is part of the provenance)",
        "",
        f"- `core.autocrlf = {record['checkout_config']['core.autocrlf']}`",
        f"- `core.eol = {record['checkout_config']['core.eol']}`",
        "",
        f"> {record['checkout_config']['why']}",
        "",
        "## Integrity receipts",
        "",
    ]
    for rec in record["integrity_receipts"]:
        lines.append(f"- **{rec['what']}** - verified: **{rec['verified']}** "
                     f"(`{rec['evidence'].strip()}`)")
    lines += ["", "## Protocol -> published receipt, by digest", "",
              "| protocol file | sha256 | published receipts for this digest |",
              "|---|---|---|"]
    for prot in record["protocols"]:
        receipts = prot["published_receipts_for_this_digest"]
        lines.append(f"| `{prot['file']}` | `{prot['sha256'][:16]}...` | "
                     f"{', '.join('`' + r.split('/')[-1] + '`' for r in receipts) or '-'} |")
    lines += ["", "## Notes", "",
              "- The upstream paper describes version 0.91.0 (29 October 2026). The "
              "evaluated commit is a later release; every claim about the code is "
              "verified against this commit, not against the paper.",
              "- Separate processes do not by themselves settle the GPL question. "
              "Licensing advice is required before any integrated product is "
              "distributed.",
              "- Machine-readable record: `prototypes/results/cadence_provenance.json`.",
              ""]
    (PROV / "CADENCE_PROVENANCE.md").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({
        "commit": commit[:12],
        "version": record["version"],
        "licence": record["licence"].get("spdx_classifier"),
        "gpl_v3": record["licence"].get("is_gpl_v3"),
        "n_protocols": len(record["protocols"]),
        "n_receipts": len(record["published_receipts"]),
        "verifier": record["upstream_publication_verifier"].get("output"),
        "protocols_with_receipts": sum(
            1 for p in record["protocols"] if p["published_receipts_for_this_digest"]),
    }, indent=1))


if __name__ == "__main__":
    main()
