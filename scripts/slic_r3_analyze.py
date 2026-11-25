"""SLIC-R3 analysis: aggregate the polarity-aware diagnostic results.

Reads the frozen diagnostics, the repeatability record, the non-interference
record and the null arm. Writes analysis.json.

INC-3 CARRY-FORWARD: the reader accepts the frozen digest from the sidecar OR
from the executor's authoritative record, and refuses on any mismatch.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))
sys.path.insert(0, str(SIR / "prototypes/reasoning"))
sys.path.insert(0, str(SIR / "scripts"))

import slic_r1_harness as R1
import slic_r3_harness as R3

PROTOCOL_DIR = SIR / "results/slic_r3_protocol"
DEFAULT_OUT = SIR / "results/slic_r3_run"
AUTHORIZATION_TEMPLATE = SIR / "authorization/slic_r3_execution_authorization_TEMPLATE_2026-07-25.json"


def read_frozen(run_dir: Path, name: str, arm: str,
                expected_sha256: Optional[str] = None) -> List[Dict[str, Any]]:
    """Read a frozen answer file, refusing unless its digest is proven.

    The digest must come from EITHER the file's own sidecar OR the executor's
    authoritative record (execution_log.json -> frozen_digests). This is the
    INC-3 correction, carried forward.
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
    authorization_path = Path(args.authorization)
    if not authorization_path.exists():
        raise SystemExit("REFUSED authorization_present: no authorization record")
    auth = json.loads(authorization_path.read_text(encoding="utf-8"))
    import slic_r3_execute as EX
    expected = EX.expected_bindings(manifest, protocol)
    try:
        R3.verify_worker_authorization(auth, expected)
    except R1.AuthorizationRefused as exc:
        raise SystemExit(f"REFUSED {exc.check}: {exc.detail}")

    execution_log = json.loads((run_dir / "execution_log.json").read_text(encoding="utf-8"))
    frozen_digests = execution_log.get("frozen_digests", {})
    diagnostics = read_frozen(run_dir, "diagnostics_pass1.json", "polarity",
                              expected_sha256=frozen_digests.get("pass1"))
    null_records = read_frozen(run_dir, "null_frozen.json", "null_uncertain")
    repeatability = json.loads((run_dir / "repeatability.json").read_text(encoding="utf-8"))
    interference = json.loads((run_dir / "non_interference.json").read_text(encoding="utf-8"))

    # The diagnostic records are group-agnostic: the R3 group is a SELECTION
    # property of the population, and its authority is the frozen, digest-bound
    # manifest. Join it on the unit id, and fail closed if any record is
    # unmatched (a silently dropped unit would empty a group).
    group_of = {u["id"]: u["group"] for u in manifest["units"]}
    unmatched = [r["id"] for r in diagnostics if r["id"] not in group_of]
    if unmatched:
        raise SystemExit(f"REFUSED unit_group_join: {len(unmatched)} record(s) are absent from "
                         f"the frozen manifest: {unmatched[:5]}")
    groups = {name: [r for r in diagnostics if group_of[r["id"]] == name]
              for name in ("A_CORE", "B_CONTRAST", "C_CONTROL")}
    defect_mechanisms = set(protocol["mechanisms"]["defect_mechanisms"])

    mechanism_counts = Counter(r.get("polarity_mechanism") for r in diagnostics)
    by_group: Dict[str, Any] = {}
    for name, rows in groups.items():
        counts = Counter(r.get("polarity_mechanism") for r in rows)
        dominant, dominant_n = (counts.most_common(1) or [(None, 0)])[0]
        by_group[name] = {
            "n": len(rows),
            "mechanism_counts": dict(sorted(counts.items())),
            "dominant_mechanism": dominant,
            "dominant_fraction": (dominant_n / len(rows)) if rows else 0.0,
            "dominant_is_defect": dominant in defect_mechanisms,
            "r2_cause_counts_retained": dict(sorted(Counter(r.get("r2_cause") for r in rows).items())),
        }
    unclassified = [r["id"] for r in diagnostics if not r.get("polarity_mechanism")]
    defect_hits = [r["id"] for r in diagnostics if r.get("polarity_mechanism") in defect_mechanisms]

    flips = [r for r in diagnostics if (r.get("polarity_analysis") or {}).get(
        "counterfactual_changes_answer")]
    by_group_flips = Counter(group_of[r["id"]] for r in flips)

    verified = sum(1 for r in diagnostics if r.get("verification_status") == "verified")
    promoted = sum(1 for r in diagnostics if r.get("classification") == "PROMOTED")
    conflicts = [r["id"] for r in diagnostics if r.get("answer") == "Conflict"]
    refusals_with_judgment = [r["id"] for r in diagnostics
                              if r.get("classification") != "PROMOTED" and r.get("judgment")]
    state_leaks = [r["id"] for r in diagnostics
                   if r.get("classification") != "PROMOTED" and (r.get("trusted_state_entries") or 0)]
    soundness_violations = []
    for record in diagnostics:
        for name, ok in (record.get("soundness") or {}).items():
            if not ok:
                soundness_violations.append({"id": record["id"], "check": name})

    evaluated_fraction = (promoted / len(diagnostics)) if diagnostics else 0.0
    q1 = (not unclassified) and (not defect_hits)
    q2 = (all(by_group[name]["n"] > 0 for name in ("A_CORE", "B_CONTRAST", "C_CONTROL"))
          and all(by_group[name]["dominant_mechanism"]
                  and not by_group[name]["dominant_is_defect"] for name in by_group))
    # the counterfactual is REPORTED, never applied: it must carry the diagnostic
    # label and a concrete judgment for every unit whose answer would change
    counterfactual_status = protocol.get("counterfactual", {}).get("status", "")
    flips_without_judgment = [r["id"] for r in flips
                              if not (r.get("polarity_analysis") or {}).get("counterfactual_judgment")]
    q3 = (counterfactual_status.startswith("DIAGNOSTIC UPPER BOUND ONLY")
          and not flips_without_judgment)
    q4 = interference["agreement_rate"] == 1.0
    q5 = (not conflicts) and (verified == promoted) and (not refusals_with_judgment) \
        and (not state_leaks) and (not soundness_violations)
    q6 = repeatability["agreement_rate"] == 1.0
    group_c = groups["C_CONTROL"]
    group_c_disagreements = []
    for record in group_c:
        mechanism = record.get("polarity_mechanism")
        r2_cause = record.get("r2_cause") or record.get("r2_cause_retained")
        if mechanism != "DERIVED" or r2_cause not in {"DERIVED", "COMPLEMENT_DERIVED"}:
            group_c_disagreements.append({"id": record["id"], "r3_mechanism": mechanism,
                                           "r2_cause": r2_cause})
    q7 = (not group_c_disagreements) and len(group_c) == 36

    if evaluated_fraction < protocol["endpoints"]["minimum_evaluated_fraction"]:
        verdict = "INCONCLUSIVE"
    elif not q1:
        verdict = "NOT_DEMONSTRATED"
    elif q1 and q2 and q3 and q4 and q5 and q6 and q7:
        verdict = "COMPLETENESS_OBSTACLES_CHARACTERIZED"
    elif q1:
        verdict = "PARTIAL"
    else:
        verdict = "NOT_DEMONSTRATED"

    analysis = {
        "schema": "slic-r3-analysis-v1",
        "protocol_version": protocol["protocol_version"],
        "verdict": verdict,
        "Q1_POLARITY_CHARACTERISATION": {
            "passed": q1, "mechanism_counts": dict(sorted(mechanism_counts.items())),
            "mechanism_fractions": {k: (v / len(diagnostics)) if diagnostics else 0.0
                                    for k, v in sorted(mechanism_counts.items())},
            "mechanism_wilson95": {k: wilson(v, len(diagnostics))
                                   for k, v in sorted(mechanism_counts.items())},
            "n_units": len(diagnostics), "unclassified": unclassified,
            "defect_mechanism_hits": defect_hits,
        },
        "Q2_MECHANISM_MIX": {
            "passed": q2, "by_group": by_group,
            "core_vs_contrast": {
                "core_dominant": by_group["A_CORE"]["dominant_mechanism"],
                "contrast_dominant": by_group["B_CONTRAST"]["dominant_mechanism"],
                "core_dominant_wilson95": wilson(
                    by_group["A_CORE"]["mechanism_counts"].get(
                        by_group["A_CORE"]["dominant_mechanism"], 0), by_group["A_CORE"]["n"]),
                "contrast_dominant_wilson95": wilson(
                    by_group["B_CONTRAST"]["mechanism_counts"].get(
                        by_group["B_CONTRAST"]["dominant_mechanism"], 0), by_group["B_CONTRAST"]["n"]),
            },
        },
        "Q3_COUNTERFACTUAL_GAIN": {
            "passed": q3,
            "n_units_whose_judgment_would_change": len(flips),
            "fraction": (len(flips) / len(diagnostics)) if diagnostics else 0.0,
            "wilson95": wilson(len(flips), len(diagnostics)),
            "by_group": dict(sorted(by_group_flips.items())),
            "status": ("DIAGNOSTIC UPPER BOUND ONLY: the production kernel was not modified, "
                       "nothing was re-run with altered inputs, and no answer was changed"),
        },
        "Q4_NON_INTERFERENCE": {"passed": q4, **interference},
        "Q5_SOUNDNESS_PRESERVATION": {
            "passed": q5, "n_promoted": promoted, "n_verified": verified,
            "spurious_conflicts": conflicts, "refusals_carrying_a_judgment": refusals_with_judgment,
            "non_promoted_with_trusted_state": state_leaks,
            "certificate_soundness_violations": soundness_violations,
        },
        "Q6_REPEATABILITY": {"passed": q6, **repeatability},
        "Q7_GROUP_C_EXACT_AGREEMENT": {
            "passed": q7, "n_units": len(group_c),
            "n_exact_agreement": len(group_c) - len(group_c_disagreements),
            "required": "36 of 36 exact agreement; a percentage threshold is not acceptable",
            "disagreements": group_c_disagreements},
        "r2_causes_retained": dict(sorted(Counter(r.get("r2_cause") for r in diagnostics).items())),
        "null_arm": {
            "n_units": len(null_records),
            "answers": dict(sorted(Counter(r.get("answer") for r in null_records).items())),
        },
        "group_join": {"source": "the frozen, digest-bound UNIT_MANIFEST.json (by unit id)",
                       "n_matched": len(diagnostics), "n_unmatched": len(unmatched),
                       "group_sizes": {k: v["n"] for k, v in by_group.items()}},
        "evaluated_fraction": evaluated_fraction,
        "minimum_evaluated_fraction": protocol["endpoints"]["minimum_evaluated_fraction"],
    }
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": verdict, "Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4, "Q5": q5, "Q6": q6, "Q7": q7,
                      "mechanism_counts": dict(sorted(mechanism_counts.items())),
                      "by_group_dominant": {k: v["dominant_mechanism"] for k, v in by_group.items()},
                      "counterfactual_flips": len(flips)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
