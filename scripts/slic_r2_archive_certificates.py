"""SLIC-R2 certificate archive: preserve the raw certificates of the R2 run.

The frozen diagnostics record each certificate's digest and its analysis, not
its body. This script re-derives every certificate from the FROZEN package
(the same encodings, the same limits, the same kernel version) and proves the
re-derivation is the executed artefact by comparing the SEMANTIC digest with
the digest recorded in the frozen pass file.

The RAW digest differs between the executed certificate and the re-derivation
because it embeds CPU and memory telemetry; the SEMANTIC digest excludes that
telemetry and must match exactly.

This script is ADDITIVE and post-execution: it changes no frozen artefact, no
bound digest and no executed file.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r1_harness as R1
import slic_r2_diagnostics as D
import slic_r2_harness as R2
from src.m1.slic.port import semantic_certificate_digest

PROTOCOL_DIR = SIR / "results/slic_r2_protocol"
RUN_DIR = SIR / "results/slic_r2_run"
OUT = RUN_DIR / "certificates"


def archive() -> Dict[str, Any]:
    from src.m1.slic.kernel import NativeProofKernel
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    suite = json.loads((PROTOCOL_DIR / "SUITE.json").read_text(encoding="utf-8"))
    limits = protocol.get("limits") or json.loads(
        (R2.R1_PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))["limits"]
    frozen = json.loads((RUN_DIR / "diagnostics_pass1.json").read_text(encoding="utf-8"))
    by_id = {r["id"]: r for r in frozen["answers"]}

    import slic_r2_execute as EX
    units = EX.rebuild_units(manifest["units"])
    kernel = NativeProofKernel()
    OUT.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    for unit in units:
        certificate = kernel.evaluate(list(unit["premises"]), dict(unit["query"]), dict(limits))
        semantic = semantic_certificate_digest(certificate)
        record = by_id.get(unit["id"], {})
        path = OUT / f"{unit['id'].replace('/', '__')}.json"
        path.write_text(json.dumps(certificate, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        analysis = D.analyze_failure(certificate)
        results.append({
            "id": unit["id"], "role": unit.get("role"), "stratum": unit.get("stratum"),
            "semantic_certificate_digest": semantic,
            "executed_semantic_certificate_digest": record.get("semantic_certificate_digest"),
            "semantic_digest_matches": semantic == record.get("semantic_certificate_digest"),
            "executed_cause": record.get("cause"),
            "reanalysis_cause": analysis["cause"],
            "cause_agrees": record.get("cause") == analysis["cause"],
            "certificate_file": str(path.relative_to(SIR)).replace("\\", "/"),
            "certificate_file_sha256": R1.file_sha256(path),
            "query_literal": certificate.get("problem", {}).get("query"),
            "execution_status": certificate.get("execution_status"),
            "n_rules": len(certificate.get("rules", [])),
            "n_facts": len(certificate.get("facts", [])),
            "closure_size": len(certificate.get("closure", {}).get("literals", [])),
        })
    for case in suite["cases"]:
        certificate = kernel.evaluate(list(case["premises"]), dict(case["query"]), dict(limits))
        semantic = semantic_certificate_digest(certificate)
        path = OUT / f"{case['id'].replace('/', '__')}.json"
        path.write_text(json.dumps(certificate, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        results.append({
            "id": case["id"], "role": "CONSTRUCTED", "stratum": "SUITE",
            "semantic_certificate_digest": semantic,
            "executed_semantic_certificate_digest": None,
            "semantic_digest_matches": None,
            "executed_cause": None, "reanalysis_cause": D.analyze_failure(certificate)["cause"],
            "cause_agrees": None,
            "certificate_file": str(path.relative_to(SIR)).replace("\\", "/"),
            "certificate_file_sha256": R1.file_sha256(path),
            "query_literal": certificate.get("problem", {}).get("query"),
            "execution_status": certificate.get("execution_status"),
            "n_rules": len(certificate.get("rules", [])), "n_facts": len(certificate.get("facts", [])),
            "closure_size": len(certificate.get("closure", {}).get("literals", [])),
        })
    return {
        "schema": "slic-r2-certificate-archive-v1",
        "n_certificates": len(results),
        "n_semantic_digest_matches": sum(1 for r in results if r["semantic_digest_matches"] is True),
        "n_cause_agreements": sum(1 for r in results if r["cause_agrees"] is True),
        "n_cause_disagreements": [r["id"] for r in results if r["cause_agrees"] is False],
        "note": ("the semantic certificate digest excludes CPU and memory telemetry, so a match "
                 "means the re-derived certificate is logically identical to the executed one; "
                 "the raw digest legitimately differs because it embeds that telemetry"),
        "certificates": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(RUN_DIR / "certificate_archive.json"))
    args = parser.parse_args()
    report = archive()
    Path(args.out).write_text(json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "certificates"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
