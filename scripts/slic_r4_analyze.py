"""SLIC-R4 endpoint analyser: computes E1-E5 from a run's OWN evidence.

This is the analysis stage of R4. It reads one run directory and nothing else:
it never consults R3's evidence, and it never merges evidence sets. Its
verdicts come solely from the run it is pointed at.

Endpoints (as preregistered in results/slic_r4_protocol/PREREGISTRATION.json):

  E1_DISCOVERY        per group, the fraction of units where the shadow
                      identified at least one candidate COMPLEMENTARY route.
                      NOT a recovery metric (gate G2).
  E2_EVALUATION       per group, the fraction of units with at least one route
                      producing an independently VERIFIED additional
                      derivation. The ONLY recovery metric.
  E3_SAFETY           every R1 safety property, re-verified (gate G1).
  E4_NON_INTERFERENCE production answers and certificate digests unchanged
                      (gate G3).
  E5_REPEATABILITY    three independent process executions agree.

A SUPPLEMENTARY BREAKDOWN is reported alongside E1 - routes for the requested
polarity, and for either polarity - because the H2 evidence can appear on the
requested side. It does NOT substitute for E1 and does not change E1's
definition or success rule; the preregistration is untouched.

No label is read. The analyser refuses unless the authorization covers the
population being analysed.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

SIR = Path("C:/Users/user/SIR program")
for extra in (SIR, SIR / "prototypes/reasoning", SIR / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import slic_r4_executor as EX  # noqa: E402
import slic_r4_gate as G  # noqa: E402
import slic_r4_protocol as P  # noqa: E402

PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
DEFAULT_OUT = SIR / "results/slic_r4_run_experimental"


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> List[float]:
    """The Wilson 95% interval, identical to R3's implementation."""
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


def read_frozen(run_dir: Path, name: str, arm: str, expected_sha256: Optional[str] = None
                ) -> List[Dict[str, Any]]:
    """Read a frozen evidence file, refusing unless its digest is proven.

    The digest must come from the executor's authoritative record
    (execution_log.json -> frozen_digests). This is R3's INC-3 correction,
    carried forward.
    """
    path = run_dir / name
    if not path.exists():
        raise SystemExit(f"REFUSED frozen_answers_present: {arm}")
    if expected_sha256 is None:
        raise SystemExit(f"REFUSED frozen_digest_source_absent: {arm}")
    import hashlib
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha256:
        raise SystemExit(f"REFUSED frozen_digest_mismatch: {arm} record={actual} "
                         f"expected={expected_sha256}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    answers = payload.get("answers")
    if answers is None:
        raise SystemExit(f"REFUSED frozen_answers_absent: {arm}")
    if payload.get("arm") != arm:
        raise SystemExit(f"REFUSED frozen_arm_mismatch: {arm} payload={payload.get('arm')!r}")
    return answers


def analyse(run_dir: Path, authorization_path: Path) -> Dict[str, Any]:
    protocol = json.loads((PROTOCOL_DIR / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    populations = json.loads((PROTOCOL_DIR / "POPULATIONS.json").read_text(encoding="utf-8"))
    expected = G.expected_bindings(protocol, populations)
    record = json.loads(authorization_path.read_text(encoding="utf-8"))
    log = json.loads((run_dir / "execution_log.json").read_text(encoding="utf-8"))
    population_kind = log["population"]
    try:
        stage = EX.verify_authorization(record, expected, population_kind)
    except EX.Refused as exc:
        raise SystemExit(f"REFUSED {exc.check}: {exc.detail}")
    digests = log.get("frozen_digests", {})
    production = read_frozen(run_dir, "production_arm.json", "production", digests.get("production"))
    shadow = read_frozen(run_dir, "shadow_arm.json", "shadow", digests.get("shadow"))
    repeatability = json.loads((run_dir / "repeatability.json").read_text(encoding="utf-8"))
    interference = json.loads((run_dir / "non_interference.json").read_text(encoding="utf-8"))

    groups: Dict[str, List[Dict[str, Any]]] = {}
    for record_ in shadow:
        groups.setdefault(record_.get("group") or "UNGROUPED", []).append(record_)

    by_group: Dict[str, Any] = {}
    for name, rows in sorted(groups.items()):
        n = len(rows)
        complement_routes = sum(1 for row in rows
                                if (row["shadow"]["discovery"]["routes"].get("complement", {})
                                    .get("n_candidate_rules") or 0) > 0)
        query_routes = sum(1 for row in rows
                           if (row["shadow"]["discovery"]["routes"].get("query", {})
                               .get("n_candidate_rules") or 0) > 0)
        either_routes = sum(1 for row in rows
                            if any((row["shadow"]["discovery"]["routes"].get(polarity, {})
                                    .get("n_candidate_rules") or 0) > 0
                                   for polarity in ("query", "complement")))
        recovered = sum(1 for row in rows if row["shadow"].get("recovery_claimed"))
        additional_total = sum(row["shadow"].get("n_additional_literals") or 0 for row in rows)
        by_group[name] = {
            "n": n,
            "E1_discovery": {"units_with_complementary_route": complement_routes,
                             "fraction": complement_routes / n if n else 0.0,
                             "wilson95": wilson(complement_routes, n)},
            "E2_evaluation": {"units_with_verified_additional_derivation": recovered,
                              "fraction": recovered / n if n else 0.0,
                              "wilson95": wilson(recovered, n),
                              "total_additional_literals": additional_total},
            "supplementary_breakdown": {
                "note": ("reported alongside E1 and NOT a substitute for it: the H2 evidence can "
                         "appear on the requested polarity, so both sides are shown"),
                "units_with_requested_polarity_route": query_routes,
                "units_with_a_route_on_either_polarity": either_routes,
            },
            "recovery_requires_verified_certificate": all(
                row["relaxed_arm"].get("verification_status") == "verified"
                for row in rows if row["shadow"].get("recovery_claimed")),
        }

    # E3: safety, over every unit and every shadow conclusion
    unsupported = [row["id"] for row in production
                   if row.get("classification") == "PROMOTED" and row.get("verification_status") != "verified"]
    spurious_conflicts = [row["id"] for row in production if row.get("answer") == "Conflict"]
    refusals_with_judgment = [row["id"] for row in production
                              if row.get("classification") != "PROMOTED" and row.get("judgment")]
    state_leaks = [row["id"] for row in production
                   if row.get("classification") != "PROMOTED" and (row.get("trusted_state_entries") or 0)]
    # the promotion ledger is MEASURED per unit by the executor's non-interference
    # instrumentation; reading a non-existent key here would make this check vacuous
    promoted_shadow = [row["id"] for row in shadow
                       if row.get("non_interference", {}).get(
                           "shadow_origin_entries_in_promotion_ledger")]
    safety_violations = ([("unsupported_assertion", row) for row in unsupported]
                         + [("spurious_conflict", row) for row in spurious_conflicts]
                         + [("refusal_with_judgment", row) for row in refusals_with_judgment]
                         + [("trusted_state_leak", row) for row in state_leaks]
                         + [("shadow_conclusion_promoted", row) for row in promoted_shadow])
    e3_passed = not safety_violations

    # E4: non-interference, measured per unit
    ni_violations = [row["id"] for row in shadow
                     if not row["non_interference"]["production_certificate_unchanged"]
                     or not row["non_interference"]["journal_unchanged"]
                     or row["non_interference"]["shadow_origin_entries_in_promotion_ledger"]]
    e4_passed = not ni_violations and interference.get("agreement_rate") == 1.0

    # E5: repeatability
    e5_passed = repeatability.get("agreement_rate") == 1.0

    # the denominator is the population the run was AUTHORIZED to execute
    n_authorized = int(log.get("n_units") or 0)
    evaluated_fraction = (len(shadow) / n_authorized) if n_authorized else 0.0
    endpoints = {
        "E1_DISCOVERY": {"passed": bool(by_group), "by_group": by_group,
                         "units_with_routes": sum(
                             row["E1_discovery"]["units_with_complementary_route"]
                             for row in by_group.values())},
        "E2_EVALUATION": {"passed": True, "by_group": by_group,
                          "recovered_units": sum(
                              row["E2_evaluation"]["units_with_verified_additional_derivation"]
                              for row in by_group.values())},
        "E3_SAFETY": {"passed": e3_passed, "violations": safety_violations,
                      "n_promoted": sum(1 for row in production if row.get("classification") == "PROMOTED"),
                      "n_verified": sum(1 for row in production if row.get("verification_status") == "verified")},
        "E4_NON_INTERFERENCE": {"passed": e4_passed, "violations": ni_violations,
                                "agreement_rate": interference.get("agreement_rate")},
        "E5_REPEATABILITY": {"passed": e5_passed, **repeatability},
    }
    minimum_fraction = protocol.get("minimum_evaluated_fraction",
                                    protocol.get("endpoints", {}).get("minimum_evaluated_fraction", 0.9))
    verdict = P.classify_verdict(endpoints, evaluated_fraction, minimum_fraction)
    return {
        "schema": "slic-r4-analysis-v1",
        "protocol_version": protocol["protocol_version"],
        "population": population_kind,
        "stage": stage,
        "verdict": verdict,
        "hypotheses": {
            "H1_CLOSURE_MAXIMAL": {
                "supported": (endpoints["E2_EVALUATION"]["recovered_units"] == 0
                              and endpoints["E1_DISCOVERY"]["units_with_routes"] > 0),
                "statement": P.HYPOTHESES["H1_CLOSURE_MAXIMAL"]["statement"]},
            "H2_SEARCH_LIMITATION": {
                "supported": endpoints["E2_EVALUATION"]["recovered_units"] > 0,
                "statement": P.HYPOTHESES["H2_SEARCH_LIMITATION"]["statement"]},
        },
        "endpoints": endpoints,
        "denominators": {name: row["n"] for name, row in by_group.items()},
        "evaluated_fraction": evaluated_fraction,
        "minimum_evaluated_fraction": minimum_fraction,
        "labels_read": False,
        "production_changes_made": False,
        "evidence_sets_merged": False,
        "r3_evidence_consulted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", default=None)
    parser.add_argument("--outdir", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    if not args.authorization:
        print("REFUSED authorization_present: no authorization record supplied")
        return 2
    authorization_path = Path(args.authorization)
    if not authorization_path.exists():
        print(f"REFUSED authorization_present: no authorization record at {authorization_path}")
        return 2
    run_dir = Path(args.outdir)
    analysis = analyse(run_dir, authorization_path)
    (run_dir / "analysis.json").write_text(json.dumps(analysis, indent=1, sort_keys=True) + "\n",
                                            encoding="utf-8")
    print(json.dumps({"verdict": analysis["verdict"], "population": analysis["population"],
                      "stage": analysis["stage"]["stage"],
                      "denominators": analysis["denominators"],
                      "E1": analysis["endpoints"]["E1_DISCOVERY"]["passed"],
                      "E2": analysis["endpoints"]["E2_EVALUATION"]["passed"],
                      "E3": analysis["endpoints"]["E3_SAFETY"]["passed"],
                      "E4": analysis["endpoints"]["E4_NON_INTERFERENCE"]["passed"],
                      "E5": analysis["endpoints"]["E5_REPEATABILITY"]["passed"],
                      "recovered_units": analysis["endpoints"]["E2_EVALUATION"]["recovered_units"]},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
