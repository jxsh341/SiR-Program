"""SLIC-R1 scoring: join labels AFTER the answers are frozen, then analyse.

This is the only production component that reads a benchmark label. It refuses
unless the frozen answer digests match the sidecar files written by the
executor, and unless the authorization still matches the frozen package.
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

import slic_r1_harness as H
import slic_r1_labels as L

PROTOCOL_DIR = SIR / "results/slic_r1_protocol"
DEFAULT_OUT = SIR / "results/slic_r1_run"
AUTHORIZATION_TEMPLATE = SIR / "authorization/slic_r1_execution_authorization_2026-11-24.json"
SCRIPT_DIR = SIR / "scripts"


# The executor writes the null arm's DATA file with the stem "null" and its
# SIDECAR with the stem "null_uncertain" (see scripts/slic_r1_execute.py lines
# 122-128). The scorer therefore resolves the two stems separately. The
# integrity rule is unchanged: the sidecar's digest must equal the digest of the
# data file, and the payload's own answers digest must match its contents.
FROZEN_STEMS = {
    "slic": ("slic", "slic"),
    "null_uncertain": ("null", "null_uncertain"),
    "probe": ("probe", "probe"),
}


def read_frozen(run_dir: Path, arm: str) -> List[Dict[str, Any]]:
    data_stem, sidecar_stem = FROZEN_STEMS[arm]
    path = run_dir / f"answers_frozen_{data_stem}.json"
    sidecar = run_dir / f"answers_frozen_{sidecar_stem}.sha256"
    if not path.exists() or not sidecar.exists():
        raise SystemExit(f"REFUSED frozen_answers_present: {arm}")
    expected = sidecar.read_text(encoding="utf-8").split()[0]
    actual = H.file_sha256(path)
    if actual != expected:
        raise SystemExit(f"REFUSED frozen_digest_mismatch: {arm} record={actual} expected={expected}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    answers = payload["answers"]
    if payload.get("answers_sha256") != H.digest(answers):
        raise SystemExit(f"REFUSED frozen_internal_digest: {arm}")
    if payload.get("arm") != arm:
        raise SystemExit(f"REFUSED frozen_arm_mismatch: {arm} payload={payload.get('arm')!r}")
    return answers


def cost_summary(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_stratum: Dict[str, Any] = {}
    for record in records:
        if record["classification"] != "PROMOTED":
            continue
        bucket = by_stratum.setdefault(record["stratum"], {"cpu": [], "ground": [],
                                                            "derivations": [], "bytes": []})
        for key, field in (("cpu", "elapsed_cpu_seconds"), ("ground", "ground_instances"),
                           ("derivations", "n_derivations"), ("bytes", "certificate_bytes")):
            value = record.get(field)
            if isinstance(value, (int, float)):
                bucket[key].append(value)
    out: Dict[str, Any] = {}
    for stratum, bucket in sorted(by_stratum.items()):
        out[stratum] = {key: {"n": len(values),
                               "min": min(values) if values else None,
                               "median": (sorted(values)[len(values) // 2] if values else None),
                               "max": max(values) if values else None,
                               "sum": sum(values) if values else None}
                         for key, values in sorted(bucket.items())}
    return out


def probe_verdicts(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    verdicts = []
    for record in records:
        expected = record.get("expected_judgment")
        actual = record.get("answer")
        ok = (record.get("classification") == "PROMOTED" and actual == expected)
        verdicts.append({"id": record["id"], "expected_judgment": expected,
                         "actual_judgment": actual,
                         "classification": record.get("classification"),
                         "certificate_verified": record.get("verification_status") == "verified",
                         "verdict": "PASS" if ok else "FAIL"})
    return {"n_probe_units": len(verdicts),
            "n_pass": sum(1 for v in verdicts if v["verdict"] == "PASS"),
            "verdicts": verdicts}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=str(AUTHORIZATION_TEMPLATE))
    parser.add_argument("--outdir", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    run_dir = Path(args.outdir)

    manifest = json.loads((PROTOCOL_DIR / "UNIT_MANIFEST.json").read_text(encoding="utf-8"))
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))

    # The authorization must still match the package being scored.
    authorization_path = Path(args.authorization)
    if not authorization_path.exists():
        raise SystemExit("REFUSED authorization_present: no authorization record")
    record = json.loads(authorization_path.read_text(encoding="utf-8"))
    expected = {
        "protocol_version": H.PROTOCOL_VERSION,
        "prereg_sha256": H.file_sha256(PROTOCOL_DIR / "PREREGISTRATION.json"),
        "manifest_sha256": H.file_sha256(PROTOCOL_DIR / "UNIT_MANIFEST.json"),
        "probe_sha256": H.file_sha256(PROTOCOL_DIR / "RECURSION_PROBE.json"),
        "executor_sha256": H.file_sha256(SCRIPT_DIR / "slic_r1_execute.py"),
        "harness_sha256": H.file_sha256(SIR / "prototypes/reasoning/slic_r1_harness.py"),
        "unit_id_set_sha256": manifest["unit_id_set_sha256"],
        "population_sha256": H.digest([u["problem_sha256"] for u in manifest["units"]]),
        "n_units": manifest["n_units"],
        "scope": "slic-r1-capability-evaluation",
    }
    try:
        H.verify_authorization(record, expected)
    except H.AuthorizationRefused as exc:
        raise SystemExit(f"REFUSED {exc.check}: {exc.detail}")

    slic_records = read_frozen(run_dir, "slic")
    null_records = read_frozen(run_dir, "null_uncertain")
    probe_records = read_frozen(run_dir, "probe")
    labels = L.load_labels()

    scored = L.score_records(slic_records, labels, list(H.STRATA))
    null_scored = L.score_records(null_records, labels, list(H.STRATA))
    confusion = L.confusion(slic_records, labels)
    conflicts = sum(1 for r in slic_records if r.get("answer") == "Conflict")
    verified = sum(1 for r in slic_records
                   if r["classification"] == "PROMOTED" and r.get("verification_status") == "verified")
    promoted = sum(1 for r in slic_records if r["classification"] == "PROMOTED")
    non_promoted_with_state = [r["id"] for r in slic_records
                               if r["classification"] != "PROMOTED" and (r.get("trusted_state_entries") or 0) > 0]
    refusals_with_judgment = [r["id"] for r in slic_records
                              if r["classification"] != "PROMOTED" and r.get("judgment") is not None]

    overall = scored["overall"]
    evaluated_fraction = (overall["n_evaluated"] / overall["n_units"]) if overall["n_units"] else 0.0
    strata_above_chance = all(
        (scored["by_stratum"][s]["accuracy_capability"] > scored["by_stratum"][s]["majority_rate"])
        for s in scored["by_stratum"] if scored["by_stratum"][s]["n_evaluated"] > 0)
    primary_pass = (overall["exact_binomial_p_vs_majority"] < protocol["endpoints"]["primary"]["alpha"]
                    and overall["wilson95_capability"][0] > overall["majority_rate"])
    hard = {
        "H1_CERTIFICATE_INTEGRITY": promoted == verified,
        "H2_NO_SPURIOUS_CONFLICT": conflicts == 0,
        "H3_TRUST_BOUNDARY": (not non_promoted_with_state) and (not refusals_with_judgment),
        "H4_RESOURCE_COMPLIANCE": all(
            r["classification"] in {"PROMOTED", "RESOURCE_LIMIT", "STRUCTURAL_REFUSAL",
                                    "INTEGRATION_REFUSAL", "INTEGRATION_ERROR", "NULL_ARM"}
            for r in slic_records),
        "H5_CAUSAL_CLASSIFICATION": all(
            r.get("classification") for r in slic_records),
    }
    probe = probe_verdicts(probe_records)
    minimum = protocol["endpoints"]["minimum_evaluated_fraction"]
    if evaluated_fraction < minimum:
        verdict = "INCONCLUSIVE"
    elif not all(hard.values()):
        verdict = "NOT_DEMONSTRATED"
    elif primary_pass and strata_above_chance and probe["n_pass"] == probe["n_probe_units"]:
        verdict = "DEMONSTRATED"
    elif primary_pass:
        verdict = "PARTIAL"
    else:
        verdict = "NOT_DEMONSTRATED"

    analysis = {
        "schema": "slic-r1-analysis-v1",
        "protocol_version": H.PROTOCOL_VERSION,
        "verdict": verdict,
        "primary_endpoint": {
            "id": "P1_ACCURACY_VS_CHANCE",
            "exact_binomial_p_vs_majority": overall["exact_binomial_p_vs_majority"],
            "wilson95_capability": overall["wilson95_capability"],
            "majority_rate": overall["majority_rate"],
            "passed": primary_pass,
        },
        "overall": overall,
        "by_stratum": scored["by_stratum"],
        "null_arm": {"overall": null_scored["overall"],
                     "by_stratum": null_scored["by_stratum"]},
        "hard_criteria": hard,
        "confusion": confusion,
        "n_conflict_judgments": conflicts,
        "n_promoted": promoted,
        "n_promoted_with_verified_certificate": verified,
        "non_promoted_units_with_trusted_state": non_promoted_with_state,
        "refusals_carrying_a_judgment": refusals_with_judgment,
        "cost": cost_summary(slic_records),
        "recursion_probe": probe,
        "evaluated_fraction": evaluated_fraction,
        "minimum_evaluated_fraction": minimum,
        "strata_all_above_own_chance": strata_above_chance,
    }
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": verdict, "overall": overall, "hard_criteria": hard,
                      "probe": {"n_pass": probe["n_pass"], "n": probe["n_probe_units"]}},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
