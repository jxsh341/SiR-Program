"""SLIC-R3 repeat: reproducibility comparison against the original run.

THIS IS NOT AN ENDPOINT. It is a comparison between two evidence sets that are
never merged: the repeat (results/slic_r3_run_authorized/) and the original
run (results/slic_r3_run/, whose authorization status is UNRESOLVED and
unchanged by the repeat).

It reads each set independently and compares them unit by unit. Agreement here
is a reproducibility observation about R3; it is never a substitute for an
endpoint, and the endpoint verdicts come solely from the repeat's own analysis.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
ORIGINAL = SIR / "results/slic_r3_run"
REPEAT = SIR / "results/slic_r3_run_authorized"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_answers(run_dir: Path, name: str) -> Dict[str, Dict[str, Any]]:
    payload = json.loads((run_dir / name).read_text(encoding="utf-8"))
    return {record["id"]: record for record in payload["answers"]}


def main() -> int:
    if not (REPEAT / "diagnostics_pass1.json").exists():
        print("REFUSED repeat_evidence_absent")
        return 2
    if not (ORIGINAL / "diagnostics_pass1.json").exists():
        print("REFUSED original_evidence_absent")
        return 2

    original = load_answers(ORIGINAL, "diagnostics_pass1.json")
    repeat = load_answers(REPEAT, "diagnostics_pass1.json")

    # the unit sets must be identical for a comparison to mean anything
    only_original = sorted(set(original) - set(repeat))
    only_repeat = sorted(set(repeat) - set(original))

    fields = ["semantic_certificate_digest", "certificate_digest", "polarity_mechanism",
              "answer", "judgment", "classification", "r2_cause_retained",
              "verification_status", "reason_code", "promotion_digest"]
    agreement: Dict[str, Any] = {}
    disagreements: List[Dict[str, Any]] = []
    for field in fields:
        same = 0
        diffs: List[Dict[str, Any]] = []
        for unit_id in sorted(set(original) & set(repeat)):
            left = original[unit_id].get(field)
            right = repeat[unit_id].get(field)
            if left == right:
                same += 1
            else:
                diffs.append({"id": unit_id, "original": left, "repeat": right})
        agreement[field] = {"n_compared": len(set(original) & set(repeat)), "n_identical": same,
                            "n_different": len(diffs),
                            "differences": diffs[:10]}
        if diffs:
            disagreements.append({"field": field, "n_different": len(diffs),
                                  "examples": diffs[:5]})

    # WHY the raw certificate digest can differ while the semantic digest does not.
    # The raw digest hashes the certificate as-is, telemetry included; the semantic
    # view nulls elapsed_cpu_seconds and peak_memory_bytes and recomputes
    # certificate_bytes, so a run-to-run telemetry difference changes the raw
    # digest and leaves the semantic digest untouched. This is attributed from
    # the evidence, not assumed.
    telemetry_fields = {"elapsed_cpu_seconds", "peak_memory_bytes", "certificate_bytes"}
    cert_differing = [i for i in sorted(set(original) & set(repeat))
                      if original[i].get("certificate_digest") != repeat[i].get("certificate_digest")]
    differing_metric_fields = set()
    differing_without_telemetry = []
    for unit_id in cert_differing:
        left = original[unit_id].get("metrics") or {}
        right = repeat[unit_id].get("metrics") or {}
        diff = {k for k in set(left) | set(right) if left.get(k) != right.get(k)}
        differing_metric_fields |= diff
        if not (diff & telemetry_fields):
            differing_without_telemetry.append(unit_id)
    telemetry_attribution = {
        "n_units_with_differing_raw_certificate_digest": len(cert_differing),
        "n_units_where_semantic_digest_differs": agreement["semantic_certificate_digest"]["n_different"],
        "differing_metric_fields_across_those_units": sorted(differing_metric_fields),
        "differing_units_with_no_telemetry_difference": differing_without_telemetry,
        "explanation": ("the raw certificate digest covers the certificate as emitted, including the "
                        "run's telemetry; the semantic certificate digest is taken over a view that "
                        "nulls elapsed_cpu_seconds and peak_memory_bytes and recomputes "
                        "certificate_bytes. A difference in elapsed time therefore changes the raw "
                        "digest and the certificate's byte width, and leaves the semantic digest "
                        "unchanged. The two digests answer different questions."),
        "all_differences_are_telemetry_attributable": (not differing_without_telemetry
                                                       and differing_metric_fields <= telemetry_fields),
    }

    # the repeat's own three-pass repeatability, read from the repeat's evidence
    repeat_repeatability = json.loads((REPEAT / "repeatability.json").read_text(encoding="utf-8"))
    original_repeatability = json.loads((ORIGINAL / "repeatability.json").read_text(encoding="utf-8"))

    report = {
        "schema": "slic-r3-repeat-reproducibility-v1",
        "is_an_endpoint": False,
        "purpose": ("a reproducibility observation between two evidence sets that are NOT merged; "
                    "the repeat's endpoint verdicts come solely from its own analysis"),
        "evidence_sets": {
            "original": {"dir": str(ORIGINAL),
                         "authorization_status": "UNRESOLVED (unchanged by this repeat)",
                         "pass1_sha256": sha256(ORIGINAL / "diagnostics_pass1.json")},
            "repeat": {"dir": str(REPEAT), "authorization_status": "authorized under D24",
                       "pass1_sha256": sha256(REPEAT / "diagnostics_pass1.json")},
        },
        "population_comparison": {
            "n_original": len(original), "n_repeat": len(repeat),
            "unit_ids_identical": not only_original and not only_repeat,
            "only_in_original": only_original, "only_in_repeat": only_repeat,
        },
        "field_agreement": agreement,
        "n_fields_with_disagreement": len(disagreements),
        "disagreements": disagreements,
        "telemetry_attribution": telemetry_attribution,
        "within_run_repeatability": {
            "original_agreement_rate": original_repeatability.get("agreement_rate"),
            "repeat_agreement_rate": repeat_repeatability.get("agreement_rate"),
            "note": ("each run's own three-process repeatability, read from that run's evidence"),
        },
        "interpretation": (
            "Full agreement across every compared field would show that the D24 repeat reproduced "
            "the original run's per-unit results exactly. It would NOT change the original run's "
            "UNRESOLVED authorization status, and it is NOT an endpoint: the repeat's Q1-Q7 verdicts "
            "are established independently, on the repeat's own evidence."),
    }
    out = REPEAT / "reproducibility_vs_original.json"
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "unit_ids_identical": report["population_comparison"]["unit_ids_identical"],
        "n_original": len(original), "n_repeat": len(repeat),
        "fields_with_disagreement": len(disagreements),
        "field_agreement": {k: f"{v['n_identical']}/{v['n_compared']}"
                            for k, v in agreement.items()},
        "repeat_own_repeatability": repeat_repeatability.get("agreement_rate"),
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
