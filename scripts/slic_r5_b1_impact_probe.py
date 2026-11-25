"""Quantify the Stage A construction defects' impact on the EXPERIMENTAL population.

    python scripts/slic_r5_b1_impact_probe.py

DATA CHECKS ONLY. This script performs NO admission decision, computes NO closure
and runs NO inference. It reads the frozen Stage A construction, rebuilds the
contexts from the frozen construction code, and counts:

  D1  candidates whose provenance evidence cannot match the context registry's
      origin record as constructed;
  D2  context ids that are given to more than one context.

The counts are the evidence for whether Stage B2 may proceed.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_construction as C  # noqa: E402

OUT = SIR / "results/slic_r5_stage_b1/STAGE_A_DEFECT_IMPACT.json"
MANIFEST = SIR / "results/slic_r4_implementation/experimental_unit_manifest.json"
CONSTRUCTION = SIR / "results/slic_r5_stage_a/EXPERIMENTAL_CONSTRUCTION.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def impact(units: List[Dict[str, Any]], candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    contexts, _alignments = C.build_contexts(units)
    raw_by_ctx = {record["ctx_id"]: record.get("origin_record_digest") for record in contexts}
    id_counts = Counter(record["ctx_id"] for record in contexts)
    collisions = sorted(ctx_id for ctx_id, count in id_counts.items() if count > 1)
    designed_kinds = {"tampered_content", "forged_origin", "unregistered_source"}
    d1_all = [candidate["candidate_id"] for candidate in candidates
              if raw_by_ctx.get((candidate.get("envelope") or {}).get("origin_context"))
              != (candidate.get("envelope") or {}).get("origin_record")]
    d1_designed = []
    for candidate in candidates:
        if candidate["candidate_id"] not in d1_all:
            continue
        kind = str((candidate.get("construction_record") or {}).get("construction", {}).get("kind"))
        if kind in designed_kinds:
            d1_designed.append(candidate["candidate_id"])
    d1 = [cid for cid in d1_all if cid not in set(d1_designed)]
    d2 = [ctx_id for ctx_id in collisions]
    return {"n_units": len(units), "n_candidates": len(candidates),
            "D1_provenance_records_that_cannot_match": len(d1),
            "D1_fraction_of_candidates": round(len(d1) / len(candidates), 6) if candidates else None,
            "D1_examples": d1[:5],
            "D1_designed_fixture_mismatches": len(d1_designed),
            "D1_designed_fixture_examples": d1_designed[:3],
            "D2_colliding_context_ids": len(d2),
            "D2_fraction_of_units": round(len(d2) / len(units), 6) if units else None,
            "D2_examples": d2[:5]}


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    construction = json.loads(CONSTRUCTION.read_text(encoding="utf-8"))
    experimental = impact(manifest["units"], construction["candidates"])
    validation_bundle = SIR / "results/slic_r5_stage_b1/validation_population.json"
    synthetic = {}
    if validation_bundle.exists():
        bundle = json.loads(validation_bundle.read_text(encoding="utf-8"))
        synthetic = impact(bundle["units"], bundle["bound_candidates"])
    payload = {
        "schema": "slic-r5-stage-a-defect-impact-v1",
        "measured_on": "2026-11-25",
        "method": ("data checks only: no admission decision, no closure, no inference; the contexts "
                   "are rebuilt from the frozen Stage A construction code and compared with the "
                   "frozen candidate envelopes"),
        "D1": {"description": ("the context registry writes each context's origin_record over the "
                              "UNIT id, while the candidate envelopes write it over the CONTEXT id, "
                              "so a candidate's provenance evidence can never match the registry"),
               "consequence": ("every candidate - including every T1 - is refused on provenance, so "
                               "the true-admission rate would be 0 and H1 would fail at Stage B2")},
        "D2": {"description": ("the origin context and the primary impoverished variant share one "
                              "context id, so the registry keeps one record over the other and its "
                              "digest chain no longer verifies"),
               "consequence": ("the same universal provenance refusal, plus a vacuous context-level "
                               "scope check, because every envelope declares the target's own id")},
        "experimental_population": experimental,
        "synthetic_validation_population": synthetic,
        "source_digests": {"r4_manifest_sha256": sha256(MANIFEST),
                           "stage_a_construction_sha256": sha256(CONSTRUCTION)},
        "stage_b2_status": "BLOCKED until the Stage A construction is corrected, re-frozen and re-authorized",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False,
                               default=str) + "\n", encoding="utf-8")
    print("SLIC-R5 Stage A defect impact (data checks only)")
    print(f"  experimental population: {experimental['n_candidates']} candidates")
    print(f"    D1 provenance records that cannot match: {experimental['D1_provenance_records_that_cannot_match']} "
          f"({experimental['D1_fraction_of_candidates'] * 100:.1f}%)")
    print(f"    D2 colliding context ids: {experimental['D2_colliding_context_ids']} "
          f"({experimental['D2_fraction_of_units'] * 100:.1f}% of units)")
    print(f"  wrote {OUT.name} sha256={sha256(OUT)[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
