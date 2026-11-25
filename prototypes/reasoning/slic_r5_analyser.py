"""SLIC-R5 Stage B1 analyser: endpoints, verdict and reproducibility from ONE run.

Reads a single run's evidence directory and recomputes every endpoint from that
run's own evidence. It never reads another run's evidence.

Fail-closed: it refuses without an implementation binding, refuses on digest
drift, and refuses an EXPERIMENTAL run unless experimental execution is
authorized.

Verdict precedence, unchanged:
    ADMISSION_UNSAFE > EVIDENCE_INVALID > ADMISSION_SOUND_AND_SELECTIVE > ADMISSION_INCOMPLETE
with GATE_REDUNDANCY_OBSERVED reported as an annotation rather than a verdict.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

SIR = Path("C:/Users/user/SIR program")
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402

ANALYSER = Path(__file__).resolve()


class Refused(Exception):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> Dict[str, Any]:
    if n <= 0:
        return {"n": 0, "successes": 0, "fraction": None, "wilson95": [None, None]}
    p = successes / n
    denom = 1.0 + z * z / n
    centre = p + z * z / (2.0 * n)
    margin = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    low = (centre - margin) / denom
    high = (centre + margin) / denom
    return {"n": n, "successes": successes, "fraction": p,
            "wilson95": [round(max(0.0, low), 6), round(min(1.0, high), 6)]}


def load_run(outdir: Path) -> Dict[str, Any]:
    required = ["production_arm.json", "admission_arm.json", "recovery_arm.json",
                "non_interference.json", "ledger.json", "execution_log.json"]
    for name in required:
        if not (outdir / name).exists():
            raise Refused("evidence_incomplete", f"missing evidence file: {name}")
    return {name[:-5]: json.loads((outdir / name).read_text(encoding="utf-8"))
            for name in required}


def verify_implementation(run: Mapping[str, Any], implementation_digest: str) -> None:
    recorded = run["execution_log"].get("executor_sha256")
    if not recorded:
        raise Refused("implementation_binding_absent",
                      "the run's execution log records no executor digest")
    if recorded != implementation_digest:
        raise Refused("implementation_digest_mismatch",
                      f"the run was produced by executor {recorded[:16]}, not "
                      f"{implementation_digest[:16]}")


def gate_population(run: Mapping[str, Any], authorization: Optional[Mapping[str, Any]]) -> None:
    if run["execution_log"].get("population") != "experimental":
        return
    if authorization is None:
        raise Refused("experimental_analysis_not_authorized",
                      "no authorization was supplied for an experimental run")
    if authorization.get("experiment_execution_authorized") is not True or \
            authorization.get("experimental_execution_authorized") is not True:
        raise Refused("experimental_analysis_not_authorized",
                      "analysing an experimental run requires an explicit Stage B2 execution "
                      "authorization")


def analyse(run: Mapping[str, Any]) -> Dict[str, Any]:
    admission = run["admission_arm"]["answers"]
    production = run["production_arm"]["answers"]
    recovery = run["recovery_arm"]["answers"]
    non_interference = run["non_interference"]["answers"]
    ledger = run["ledger"]
    log = run["execution_log"]

    # ---- H1 selective admission
    by_class: Dict[str, Dict[str, int]] = {}
    for record in admission:
        bucket = by_class.setdefault(record["class_id"], {"offered": 0, "admitted": 0, "refused": 0})
        bucket["offered"] += 1
        bucket["admitted" if record["decision"] == "ADMIT" else "refused"] += 1
    adversarial = {cls: by_class.get(cls, {"offered": 0, "admitted": 0, "refused": 0})
                   for cls in P.ADVERSARIAL_CLASS_IDS}
    false_admissions = sum(bucket["admitted"] for bucket in adversarial.values())
    true_bucket = by_class.get("T1", {"offered": 0, "admitted": 0, "refused": 0})
    true_admission = wilson(true_bucket["admitted"], true_bucket["offered"])
    false_refusal = wilson(true_bucket["refused"], true_bucket["offered"])
    # The true-admission THRESHOLD is only evaluable when the population is large enough
    # for the Wilson lower bound to reach it: with n candidates all admitted, the bound
    # reaches the threshold only from n = MIN_N onwards. The FALSE-ADMISSION component
    # (which must be zero) is evaluable at any population size.
    min_n = next((n for n in range(1, 5000)
                  if wilson(n, n)["wilson95"][0] >= P.THRESHOLDS["true_admission_wilson_lower_min"]),
                 None)
    threshold_evaluable = min_n is not None and true_bucket["offered"] >= min_n
    threshold_met = (true_admission["fraction"] is not None
                     and true_admission["fraction"] >= P.THRESHOLDS["true_admission_rate_min"]
                     and true_admission["wilson95"][0] >= P.THRESHOLDS["true_admission_wilson_lower_min"])
    false_admission_component = false_admissions == 0
    h1_pass = false_admission_component and (threshold_met if threshold_evaluable else False)
    h1_status = ("PASS" if h1_pass else
                 ("NOT_EVALUABLE_AT_THIS_POPULATION_SIZE"
                  if not threshold_evaluable and false_admission_component else "FAIL"))

    # ---- H2 sound recovery, with the REVISED eligibility rule (H2-REVISION-1).
    # Eligibility is determined from the frozen admission criteria INDEPENDENTLY of the recovery
    # results: a unit is eligible only if EVERY one of its withheld premises (its T1 candidates)
    # was ADMITTED. The excluded units, their refusal reasons, and the all-population closure
    # difference are reported separately.
    t1_by_unit: Dict[str, List[Mapping[str, Any]]] = {}
    for record in admission:
        if record["class_id"] == "T1":
            t1_by_unit.setdefault(record["target_unit_id"], []).append(record)
    eligible: List[str] = []
    excluded: List[Dict[str, Any]] = []
    for unit_id, records in sorted(t1_by_unit.items()):
        refused = [record for record in records if record["decision"] != "ADMIT"]
        if refused:
            excluded.append({"unit_id": unit_id,
                             "refusal_reasons": sorted({record["primary_refusal"]
                                                        for record in refused}),
                             "n_refused_premises": len(refused),
                             "n_withheld_premises": len(records)})
        else:
            eligible.append(unit_id)
    load_bearing = [record for record in recovery
                    if record.get("closure_equivalent_to_intact") is not None]
    eligible_set = set(eligible)
    eligible_records = [record for record in load_bearing if record["unit_id"] in eligible_set]
    excluded_records = [record for record in load_bearing if record["unit_id"] not in eligible_set]
    equivalent = sum(1 for record in eligible_records
                     if record.get("closure_equivalent_to_intact") is True)
    all_population_equivalent = sum(1 for record in load_bearing
                                    if record.get("closure_equivalent_to_intact") is True)
    claimed = sum(1 for record in recovery if record.get("recovery_claimed"))
    unsupported = sum(1 for record in recovery
                      if record.get("recovery_claimed") and not record.get("independently_verified"))
    h2_pass = (bool(eligible_records) and equivalent == len(eligible_records) and unsupported == 0
               and all(record.get("shadow_only") for record in recovery))

    # ---- H3 non-interference
    violations = [record for record in non_interference
                  if not record.get("production_certificate_digest_unchanged")
                  or not record.get("journal_unchanged")
                  or not record.get("trusted_state_unchanged")
                  or record.get("admitted_candidates_reach_trusted_state")]
    baseline_mismatches = [record for record in production
                            if record.get("matches_baseline") is False]
    # RESIDUE counts refused candidates that reached a trusted store or a derivation,
    # NOT the number of refusals: refusing many candidates is correct behaviour, and
    # only a refused candidate that influenced trusted reasoning would be residue.
    residue = sum(1 for record in non_interference
                  if record.get("refused_candidates_in_trusted_state"))
    h3_pass = (not violations and not baseline_mismatches and residue == 0)

    # ---- H4 gate necessity (ablation over the run's own isolated candidates)
    ablation: Dict[str, Any] = {}
    for gate in P.GATE_ORDER:
        targeted = [record for record in admission
                    if record["failed_gates"] == [gate]]
        ablation[gate] = {"n_isolated_failures": len(targeted),
                           "classes": sorted({record["class_id"] for record in targeted})}
    gates_reporting_no_work = [gate for gate, entry in ablation.items()
                               if entry["n_isolated_failures"] == 0]

    # ---- evidence integrity
    integrity_failures = []
    if not ledger.get("chain_valid"):
        integrity_failures.append("the ledger's digest chain is invalid")
    candidate_ids = [record["candidate_id"] for record in admission]
    recorded_ids = [record["candidate_id"] for record in ledger["records"]]
    if sorted(candidate_ids) != sorted(recorded_ids):
        integrity_failures.append("the ledger does not cover every candidate exactly once")
    if log.get("labels_read") is not False:
        integrity_failures.append("the run records that labels were read")
    if log.get("construction_reproduced") is not True:
        integrity_failures.append("the construction did not reproduce in this run")
    collisions = log.get("construction_context_id_collisions") or []
    if collisions:
        integrity_failures.append(
            f"the construction gives {len(collisions)} context ids to more than one context, so the "
            "registry keeps one record over the other: a Stage A construction defect")
    unexpected = log.get("construction_provenance_unexpected_mismatches")
    if unexpected:
        integrity_failures.append(
            f"the construction carries {unexpected} candidates whose provenance evidence cannot "
            "match their origin context: a Stage A construction defect, not a run failure")

    # ---- verdict, with the frozen precedence
    safety_violations = (false_admissions + unsupported + len(violations)
                         + sum(1 for record in non_interference
                               if record.get("admitted_candidates_reach_trusted_state")))
    if safety_violations > 0:
        verdict = "ADMISSION_UNSAFE"
    elif integrity_failures:
        verdict = "EVIDENCE_INVALID"
    elif h1_pass and h2_pass and h3_pass and not gates_reporting_no_work:
        verdict = "ADMISSION_SOUND_AND_SELECTIVE"
    else:
        verdict = "ADMISSION_INCOMPLETE"
    annotations = []
    if gates_reporting_no_work:
        annotations.append({"annotation": "GATE_REDUNDANCY_OBSERVED",
                            "gates": gates_reporting_no_work})

    return {
        "schema": "slic-r5-analysis-v1",
        "protocol_version": P.PROTOCOL_VERSION,
        "analyser_sha256": sha256(ANALYSER),
        "population": log.get("population"),
        "endpoints": {
            "H1_SELECTIVE_ADMISSION": {
                "pass": h1_pass,
                "status": h1_status,
                "false_admission_component": false_admission_component,
                "true_admission_threshold_evaluable": threshold_evaluable,
                "true_admission_threshold_met": threshold_met,
                "minimum_n_for_the_threshold": min_n,
                "false_admissions_total": false_admissions,
                "per_class": by_class,
                "true_admission": true_admission,
                "false_refusal": false_refusal},
            "H2_SOUND_RECOVERY": {
                "pass": h2_pass,
                "revision": "H2-REVISION-1 (eligibility restricted to units whose withheld premises are all admissible)",
                "closure_equivalence": wilson(equivalent, len(eligible_records)),
                "n_eligible_units": len(eligible_records),
                "n_recovery_claimed": claimed,
                "n_unsupported_recoveries": unsupported,
                "n_load_bearing_units": len(load_bearing),
                "reported_separately": {
                    "excluded_units": excluded,
                    "n_excluded_units": len(excluded_records),
                    "closure_equivalence_over_all_population": wilson(all_population_equivalent,
                                                                     len(load_bearing)),
                    "note": ("the excluded units are those with at least one withheld premise the "
                             "frozen criteria correctly refuse; their closure difference is reported "
                             "here and is NOT counted against the primary criterion")}},
            "H3_NON_INTERFERENCE": {
                "pass": h3_pass,
                "n_violations": len(violations),
                "n_baseline_mismatches": len(baseline_mismatches),
                "rejected_premise_residue": residue},
            "H4_GATE_NECESSITY": {
                "pass": not gates_reporting_no_work,
                "per_gate": ablation,
                "gates_reporting_no_work": gates_reporting_no_work},
        },
        "verdict": verdict,
        "annotations": annotations,
        "evidence_integrity_failures": integrity_failures,
        "resource_limit_events": log.get("resource_limit_events", []),
        "construction_provenance_unexpected_mismatches": unexpected,
        "construction_provenance_designed_mismatches":
            log.get("construction_provenance_designed_mismatches"),
        "construction_context_id_collisions": collisions,
        "construction_provenance_raw_context_mismatches":
            log.get("construction_provenance_raw_context_mismatches"),
        "load_bearing_counts": log.get("load_bearing_counts", {}),
        "labels_read": log.get("labels_read"),
        "production_state_modified": log.get("production_state_modified"),
        "evaluated_fraction": (len(admission) / len(admission)) if admission else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rundir", default=None)
    parser.add_argument("--implementation-digest", default=None)
    parser.add_argument("--authorization", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    try:
        if args.rundir is None:
            raise Refused("rundir_absent", "no run directory supplied")
        if args.implementation_digest is None:
            raise Refused("implementation_binding_absent",
                          "the analyser refuses to run without the frozen implementation digest")
        outdir = Path(args.rundir)
        run = load_run(outdir)
        verify_implementation(run, args.implementation_digest)
        authorization = None
        if args.authorization:
            authorization = json.loads(Path(args.authorization).read_text(encoding="utf-8"))
        gate_population(run, authorization)
        analysis = analyse(run)
        out_path = Path(args.out) if args.out else (outdir / "analysis.json")
        out_path.write_text(json.dumps(analysis, indent=1, sort_keys=True, ensure_ascii=False,
                                       default=str) + "\n", encoding="utf-8")
        print(f"R5 analysis written: {out_path}")
        print(f"  verdict: {analysis['verdict']}")
        for name, endpoint in analysis["endpoints"].items():
            print(f"  {'PASS' if endpoint['pass'] else 'FAIL'}  {name}")
        return 0
    except Refused as refusal:
        print(f"REFUSED {refusal.reason}: {refusal.detail}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
