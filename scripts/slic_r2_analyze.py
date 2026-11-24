"""SLIC-R2 analysis: aggregate the failure decomposition.

Reads the frozen diagnostics, the constructed-suite results, the repeatability
record and (for context only) the benchmark labels. Writes analysis.json.

The labels are used to REPORT the diagnostic run's answers and to compute the
per-stratum context; the kernel and the analyzer never saw a label.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as R1
import slic_r1_labels as L
import slic_r2_harness as R2

PROTOCOL_DIR = SIR / "results/slic_r2_protocol"
DEFAULT_OUT = SIR / "results/slic_r2_run"
AUTHORIZATION_TEMPLATE = SIR / "authorization/slic_r2_execution_authorization_TEMPLATE_2026-11-25.json"


def read_frozen(run_dir: Path, name: str, arm: str,
                expected_sha256: Optional[str] = None) -> List[Dict[str, Any]]:
    """Read a frozen answer file, refusing unless its digest is proven.

    The digest must come from EITHER the file's own sidecar OR the executor's
    authoritative record (execution_log.json -> frozen_digests). The executor
    writes sidecars for the suite and null arms but records the three repeat
    passes in that log, so a reader that demanded a sidecar for every file
    would refuse validly-frozen evidence.
    """
    path = run_dir / name
    sidecar = run_dir / name.replace(".json", ".sha256")
    if not path.exists():
        raise SystemExit(f"REFUSED frozen_answers_present: {arm}")
    if sidecar.exists():
        expected = sidecar.read_text(encoding="utf-8").split()[0]
    elif expected_sha256 is not None:
        expected = expected_sha256
    else:
        raise SystemExit(f"REFUSED frozen_digest_source_absent: {arm}")
    actual = R1.file_sha256(path)
    if actual != expected:
        raise SystemExit(f"REFUSED frozen_digest_mismatch: {arm} record={actual} expected={expected}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    answers = payload["answers"]
    if payload.get("answers_sha256") != R1.digest(answers):
        raise SystemExit(f"REFUSED frozen_internal_digest: {arm}")
    if payload.get("arm") != arm:
        raise SystemExit(f"REFUSED frozen_arm_mismatch: {arm} payload={payload.get('arm')!r}")
    return answers


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> List[float]:
    if n == 0:
        return [0.0, 1.0]
    if successes <= 0:
        return [0.0, min(1.0, z * z / (n + z * z))]
    if successes >= n:
        return [max(0.0, n / (n + z * z)), 1.0]
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    spread = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return [max(0.0, centre - spread), min(1.0, centre + spread)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=str(AUTHORIZATION_TEMPLATE))
    parser.add_argument("--outdir", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    run_dir = Path(args.outdir)

    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))

    # the authorization must still match the package being analysed
    authorization_path = Path(args.authorization)
    if not authorization_path.exists():
        raise SystemExit("REFUSED authorization_present: no authorization record")
    auth = json.loads(authorization_path.read_text(encoding="utf-8"))
    sys.path.insert(0, str(SIR / "scripts"))
    import slic_r2_execute as EX
    expected = EX.expected_bindings(manifest, protocol)
    try:
        R2.verify_r2_authorization(auth, expected)
    except R1.AuthorizationRefused as exc:
        raise SystemExit(f"REFUSED {exc.check}: {exc.detail}")

    execution_log = json.loads((run_dir / "execution_log.json").read_text(encoding="utf-8"))
    frozen_digests = execution_log.get("frozen_digests", {})
    diagnostics = read_frozen(run_dir, "diagnostics_pass1.json", "diagnostic",
                              expected_sha256=frozen_digests.get("pass1"))
    suite = read_frozen(run_dir, "suite_frozen.json", "suite")
    null_records = read_frozen(run_dir, "null_frozen.json", "null_uncertain")
    repeatability = json.loads((run_dir / "repeatability.json").read_text(encoding="utf-8"))
    labels = L.load_labels()

    failures = [r for r in diagnostics if r.get("role") == "R1_FAILURE"]
    controls = [r for r in diagnostics if r.get("role") == "MATCHED_CONTROL"]

    cause_counts = Counter(r.get("cause") for r in failures)
    cause_by_stratum: Dict[str, Counter] = defaultdict(Counter)
    for record in failures:
        cause_by_stratum[record.get("stratum")][record.get("cause")] += 1

    defect_causes = protocol["taxonomy"]["defect_causes"]
    defect_hits = [r["id"] for r in diagnostics if r.get("cause") in defect_causes]
    unclassified = [r["id"] for r in failures if not r.get("cause")]
    multi_cause = [r["id"] for r in failures if r.get("cause") == "MIXED_BLOCKERS"]

    # soundness preservation (P3), re-verified on the diagnostic population
    unsupported = [r["id"] for r in diagnostics
                   if r.get("classification") == "PROMOTED" and r.get("answer")
                   and r.get("cause") in {"DERIVED", "COMPLEMENT_DERIVED"}
                   and r.get("answer") not in labels.get(r["id"], r.get("answer"))]
    conflicts = [r["id"] for r in diagnostics if r.get("answer") == "Conflict"]
    verified = sum(1 for r in diagnostics if r.get("verification_status") == "verified")
    promoted = sum(1 for r in diagnostics if r.get("classification") == "PROMOTED")
    refusals_with_judgment = [r["id"] for r in diagnostics
                              if r.get("classification") != "PROMOTED" and r.get("judgment")]
    state_leaks = [r["id"] for r in diagnostics
                   if r.get("classification") != "PROMOTED" and (r.get("trusted_state_entries") or 0)]
    soundness_violations = []
    for record in diagnostics:
        for name, ok in (record.get("soundness") or {}).items():
            if not ok:
                soundness_violations.append({"id": record["id"], "check": name})

    # per-stratum context: the diagnostic answers against the labels
    context: Dict[str, Dict[str, Any]] = {}
    for stratum in sorted({r.get("stratum") for r in failures if r.get("stratum")}):
        rows = [r for r in failures if r.get("stratum") == stratum]
        correct = sum(1 for r in rows if r.get("answer") == labels.get(r["id"]))
        dominant, dominant_n = (cause_by_stratum[stratum].most_common(1) or [(None, 0)])[0]
        context[stratum] = {
            "n_failures": len(rows),
            "n_still_answered_correctly": correct,
            "cause_counts": dict(cause_by_stratum[stratum]),
            "dominant_cause": dominant,
            "dominant_cause_fraction": (dominant_n / len(rows)) if rows else 0.0,
            "dominant_cause_is_defect": dominant in defect_causes,
        }

    suite_verdicts = [{
        "id": r["id"], "expected_judgment": r.get("expected_judgment"),
        "actual_judgment": r.get("answer"), "classification": r.get("classification"),
        "certificate_verified": r.get("verification_status") == "verified",
        "verdict": "PASS" if (r.get("classification") == "PROMOTED"
                              and r.get("answer") == r.get("expected_judgment")) else "FAIL",
    } for r in suite]
    suite_pass = sum(1 for v in suite_verdicts if v["verdict"] == "PASS")

    evaluated_fraction = (promoted / len(diagnostics)) if diagnostics else 0.0
    p1 = (not unclassified) and (not defect_hits)
    p2 = all(context[s]["dominant_cause"] and not context[s]["dominant_cause_is_defect"]
             for s in context)
    p3 = (not unsupported) and (not conflicts) and (verified == promoted) \
        and (not refusals_with_judgment) and (not state_leaks) and (not soundness_violations)
    p4 = repeatability["agreement_rate"] == 1.0
    p5 = suite_pass == len(suite_verdicts)
    completeness_causes = set(protocol["taxonomy"]["completeness_causes"])
    p6_misfiled = [{"id": r["id"], "cause": r.get("cause"), "execution_status": r.get("execution_status"),
                    "saturation_checked": r.get("saturation_checked")}
                   for r in diagnostics
                   if r.get("cause") in completeness_causes
                   and (r.get("execution_status") != "complete"
                        or r.get("saturation_checked") is not True)]
    p6_missing_counter = [{"id": r["id"], "execution_status": r.get("execution_status")}
                           for r in diagnostics
                           if r.get("execution_status") == "resource_limit" and not r.get("limit_counter")]
    p6 = (not p6_misfiled) and (not p6_missing_counter)

    if evaluated_fraction < protocol["endpoints"]["minimum_evaluated_fraction"]:
        verdict = "INCONCLUSIVE"
    elif not p1:
        verdict = "NOT_DEMONSTRATED"
    elif p1 and p2 and p3 and p4 and p5 and p6:
        verdict = "COMPLETENESS_LIMITS_CHARACTERIZED"
    elif p1:
        verdict = "PARTIAL"
    else:
        verdict = "NOT_DEMONSTRATED"

    analysis = {
        "schema": "slic-r2-analysis-v1",
        "protocol_version": protocol["protocol_version"],
        "verdict": verdict,
        "P1_CAUSE_DECOMPOSITION": {
            "passed": p1, "cause_counts": dict(sorted(cause_counts.items())),
            "cause_fractions": {k: (v / len(failures)) if failures else 0.0
                                for k, v in sorted(cause_counts.items())},
            "cause_wilson95": {k: wilson(v, len(failures)) for k, v in sorted(cause_counts.items())},
            "n_failures": len(failures), "n_controls": len(controls),
            "unclassified": unclassified, "defect_cause_hits": defect_hits,
            "mixed_cause_units": multi_cause,
            "control_cause_counts": dict(sorted(Counter(r.get("cause") for r in controls).items())),
        },
        "P2_D4_D5_ANALYSIS": {
            "passed": p2, "by_stratum": context,
            "d4": context.get("PW-D4"), "d5": context.get("PW-D5"),
        },
        "P3_SOUNDNESS_PRESERVATION": {
            "passed": p3, "n_promoted": promoted, "n_verified": verified,
            "unsupported_assertions": unsupported, "spurious_conflicts": conflicts,
            "refusals_carrying_a_judgment": refusals_with_judgment,
            "non_promoted_with_trusted_state": state_leaks,
            "certificate_soundness_violations": soundness_violations,
        },
        "P4_REPEATABILITY": {"passed": p4, **repeatability},
        "P6_RESOURCE_LIMIT_SEPARATION": {
            "passed": p6,
            "completeness_causes": sorted(completeness_causes),
            "completeness_cause_without_a_complete_saturated_execution": p6_misfiled,
            "resource_limit_units_without_a_limit_counter": p6_missing_counter,
        },
        "P5_CONSTRUCTED_SUITE": {
            "passed": p5, "n_cases": len(suite_verdicts), "n_pass": suite_pass,
            "verdicts": suite_verdicts,
        },
        "null_arm": {
            "n_units": len(null_records),
            "accuracy_end_to_end": sum(1 for r in null_records
                                       if r.get("answer") == labels.get(r["id"])) / len(null_records)
            if null_records else 0.0,
        },
        "cost_metrics": {
            "note": ("the certificate metric names are the ACTUAL kernel names (INC-2 corrected): "
                     "derived_literals, proof_steps, ground_rule_instances, body_matches, "
                     "body_binding_candidates, closure_iterations, closure_size"),
            "by_stratum": _cost_by_stratum(diagnostics),
        },
        "evaluated_fraction": evaluated_fraction,
        "minimum_evaluated_fraction": protocol["endpoints"]["minimum_evaluated_fraction"],
    }
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": verdict,
                      "P1": p1, "P2": p2, "P3": p3, "P4": p4, "P5": p5, "P6": p6,
                      "cause_counts": dict(sorted(cause_counts.items())),
                      "by_stratum": {s: v["dominant_cause"] for s, v in context.items()}},
                     indent=1))
    return 0


def _cost_by_stratum(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    buckets: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))
    for record in records:
        metrics = record.get("metrics") or {}
        for key, value in metrics.items():
            if isinstance(value, (int, float)):
                buckets[record.get("stratum")][key].append(value)
    out = {}
    for stratum, metrics in sorted(buckets.items()):
        out[stratum] = {key: {"n": len(values), "median": sorted(values)[len(values) // 2],
                               "max": max(values), "sum": sum(values)}
                         for key, values in sorted(metrics.items())}
    return out


if __name__ == "__main__":
    raise SystemExit(main())
