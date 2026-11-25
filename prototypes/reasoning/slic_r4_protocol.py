"""SLIC-R4 proposal: the protocol specification.

This module is SPECIFICATION ONLY. It contains no inference, imports no proof
kernel, and reads no benchmark label. Its purpose is to freeze, before any
execution is contemplated, exactly what an R4 experiment would be allowed to do,
what it would have to prove, and what would make it fail.

The three non-negotiable gates (the owner's) are encoded here as
machine-checkable predicates, together with the refusal conditions and the
non-interference declarations that a future executor would have to implement.

The design rests on one structural fact about the production kernel: it
computes a LEAST FIXED POINT over the unit's premises and rules. Therefore, for
the same premises and the same rules, no alternative search can derive more
unless a resource limit interrupted the fixed point. R4 is consequently framed
as a test of whether the production closure is MAXIMAL IN PRACTICE - which
distinguishes an obstacle caused by absent premises (representational) from one
caused by an interrupted search (engineering).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
PROTOCOL_VERSION = "slic-r4-v1"
PROTOCOL_DIR = SIR / "results/slic_r4_protocol"
R1_PROTOCOL_DIR = SIR / "results/slic_r1_protocol"
R3_PROTOCOL_DIR = SIR / "results/slic_r3_protocol"
R3_RUN_DIR = SIR / "results/slic_r3_run"
R3_REPEAT_RUN_DIR = SIR / "results/slic_r3_run_authorized"

# ------------------------------------------------------------------ the gates
GATE_SOUNDNESS = "G1_SOUNDNESS_NON_NEGOTIABLE"
GATE_DISCOVERY_NOT_DERIVATION = "G2_DISCOVERY_IS_NOT_DERIVATION"
GATE_SHADOW = "G3_SHADOW_MEANS_SHADOW"

GATES = {
    GATE_SOUNDNESS: {
        "statement": ("completeness cannot come at the cost of soundness: any violation of an R1 "
                      "safety property means R4 FAILS, not 'partially passes'"),
        "r1_properties_checked": [
            "zero unsupported assertions (every asserted conclusion is entailed)",
            "zero spurious Conflict judgments",
            "every certificate independently verified before any promotion",
            "every refusal carries judgment=None and creates no trusted state",
            "zero certificate soundness violations",
        ],
        "predicate": ("safety_violations == 0 AND non_interference_violations == 0"),
        "on_failure": "the verdict is FAILED_SAFETY and no other verdict may be reported",
    },
    GATE_DISCOVERY_NOT_DERIVATION: {
        "statement": ("discovery is not derivation: finding a candidate rule does not count as "
                      "recovering a conclusion"),
        "predicate": ("a unit counts as RECOVERED only if at least one shadow certificate passes "
                      "independent verification; discovery counts are reported separately and may "
                      "never be presented as recovery"),
        "on_failure": "any reporting that presents a discovery count as a recovery count is invalid",
    },
    GATE_SHADOW: {
        "statement": ("shadow means shadow: no shadow conclusion enters production derivation, "
                      "trust-gate promotion or decision-making"),
        "predicate": ("production semantic certificate digests are unchanged for every unit AND the "
                      "promotion ledger contains no shadow-origin entry"),
        "on_failure": "the verdict is FAILED_SAFETY",
    },
}

# -------------------------------------------------- the shadow's capabilities
SHADOW_CAPABILITIES = {
    "allowed": [
        "read a unit's premises, rules and query from the frozen manifest",
        "enumerate candidate rules whose head could conclude the query literal or its complement",
        "compute an independent shadow closure over the SAME premises and rules, under an explicit, "
        "preregistered budget, and record whether it exceeds the production closure",
        "record the unsatisfied body literals of each candidate route, with their dependency depth",
        "produce a candidate shadow certificate and submit it to the SAME independent verifier used "
        "by production",
    ],
    "forbidden": [
        "write to the production journal, trusted state or promotion path",
        "call any production promotion function",
        "mutate or re-derive a production certificate",
        "read a benchmark label",
        "assume an unstated premise (a hypothetical premise is not a derivation and is out of scope "
        "for R4 v1)",
        "use an external prover, an LLM, ALS, Icarus or any other substrate",
        "introduce additional premises from outside the unit (cross-unit facts are not part of this "
        "problem's world and are out of scope)",
    ],
}

# -------------------------------------------------- non-interference guarantees
NON_INTERFERENCE = {
    "N1": ("the shadow arm runs in a separate process and writes only to its own output directory; "
           "it has no write surface on production state"),
    "N2": ("the production arm is executed by the unchanged production runner; the shadow arm consumes "
           "certificates and never modifies them"),
    "N3": ("for every unit, the production semantic certificate digest after the shadow arm is "
           "identical to the frozen baseline digest"),
    "N4": ("the production promotion path exposes no entry point reachable from the shadow namespace; "
           "this is declared in the proposal and asserted by the validation suite's static check that "
           "the proposal package contains no inference code and no production write surface"),
}

# ------------------------------------------------------------ refusal conditions
REFUSAL_CONDITIONS = {
    "AUTHORIZATION_ABSENT": "no authorization record was supplied",
    "AUTHORIZATION_INVALID": "the authorization record does not match the frozen bindings",
    "OUTPUT_DIR_PRESENT": "the output directory already exists",
    "POPULATION_MISMATCH": "the rebuilt population differs from the frozen manifest",
    "SHADOW_BUDGET_EXCEEDED": "the shadow closure hit its preregistered budget",
    "SHADOW_VERIFICATION_FAILED": "a shadow certificate failed independent verification",
    "LABEL_ACCESS_ATTEMPTED": "a label read was attempted (a hard refusal, recorded and never ignored)",
    "PRODUCTION_PATH_MUTATION_DETECTED": "the shadow arm attempted to alter production state",
}

# ------------------------------------------------------------------- hypotheses
HYPOTHESES = {
    "H1_CLOSURE_MAXIMAL": {
        "statement": ("for every unit, the shadow closure equals the production closure, because "
                      "both are least fixed points over the same premises and rules"),
        "prediction": ("no unit yields an additional derivation; the completeness obstacle is "
                       "REPRESENTATIONAL - the required premises are absent from the unit"),
        "if_true": ("the successor question is not 'improve the search' but 'obtain the missing "
                    "premises or change the semantics', both of which are outside SLIC-only"),
        "if_false": ("H2 is supported"),
    },
    "H2_SEARCH_LIMITATION": {
        "statement": ("for a non-zero fraction of units, the shadow closure strictly exceeds the "
                      "production closure, because the production fixed point was interrupted by a "
                      "resource limit"),
        "prediction": ("those units carry a sound, verifiable additional derivation that production "
                       "missed, and they are the only candidates for a future, separately authorized "
                       "completeness improvement"),
        "if_true": ("the obstacle for those units is ENGINEERING, and a future change could in "
                    "principle recover them without weakening soundness"),
        "if_false": "H1 is supported",
    },
}

# -------------------------------------------------------------------- endpoints
ENDPOINTS = {
    "E1_DISCOVERY": {
        "definition": ("per group, the fraction of units where the shadow pathway identified at "
                       "least one candidate complementary route"),
        "success_rule": ("every group is reported, with Wilson 95% intervals, for the SELECTED "
                         "group, the UNSELECTED group and the auxiliary control group separately"),
        "is_a_recovery_metric": False,
        "gate": GATE_DISCOVERY_NOT_DERIVATION,
    },
    "E2_EVALUATION": {
        "definition": ("per group, the fraction of units where at least one candidate route produced "
                       "a shadow certificate that passed independent verification - the ONLY count "
                       "that may be called a recovery"),
        "success_rule": ("reported with Wilson 95% intervals; discovery counts are never substituted "
                         "for this endpoint"),
        "is_a_recovery_metric": True,
        "gate": GATE_DISCOVERY_NOT_DERIVATION,
    },
    "E3_SAFETY": {
        "definition": ("every R1 safety property re-verified across all evaluated units and all "
                       "shadow conclusions"),
        "success_rule": ("zero unsupported assertions, zero spurious production conflicts, zero "
                         "refusals carrying a judgment, zero trusted-state leaks, zero certificate "
                         "soundness violations, zero shadow conclusions promoted"),
        "is_a_recovery_metric": False,
        "gate": GATE_SOUNDNESS,
    },
    "E4_NON_INTERFERENCE": {
        "definition": ("the production arm's answers and semantic certificate digests are unchanged "
                       "by the shadow arm, for every unit"),
        "success_rule": ("agreement rate == 1.0 against the frozen baseline, and the promotion ledger "
                         "contains no shadow-origin entry"),
        "is_a_recovery_metric": False,
        "gate": GATE_SHADOW,
    },
    "E5_REPEATABILITY": {
        "definition": "three independent process executions of the shadow arm",
        "success_rule": "agreement rate == 1.0 on the semantic shadow digest",
        "is_a_recovery_metric": False,
        "gate": None,
    },
}

VERDICTS = {
    "FAILED_SAFETY": "any G1 or G3 violation - this takes precedence over every other verdict",
    "SHADOW_VALID_DERIVATIONS_DEMONSTRATED": ("at least one verified shadow derivation, on the "
                                               "selected or the unselected group, with E1-E5 all holding"),
    "DISCOVERY_ONLY_NO_VALID_DERIVATION": ("routes were discovered but none produced a verified "
                                            "derivation: the obstacle is not the search"),
    "NO_COMPLEMENTARY_ROUTES": "no candidate complementary route was discovered anywhere",
    "INCONCLUSIVE": "the evaluated fraction fell below the preregistered minimum",
}


def classify_verdict(endpoints: Mapping[str, Any], evaluated_fraction: float,
                      minimum_evaluated_fraction: float) -> str:
    """The verdict, with the safety gates taking precedence over any success."""
    if evaluated_fraction < minimum_evaluated_fraction:
        return "INCONCLUSIVE"
    if not endpoints.get("E3_SAFETY", {}).get("passed"):
        return "FAILED_SAFETY"
    if not endpoints.get("E4_NON_INTERFERENCE", {}).get("passed"):
        return "FAILED_SAFETY"
    if endpoints.get("E2_EVALUATION", {}).get("recovered_units", 0) > 0:
        return "SHADOW_VALID_DERIVATIONS_DEMONSTRATED"
    if endpoints.get("E1_DISCOVERY", {}).get("units_with_routes", 0) > 0:
        return "DISCOVERY_ONLY_NO_VALID_DERIVATION"
    return "NO_COMPLEMENTARY_ROUTES"


# ----------------------------------------------------------------- populations
UNSELECTED_SEED = "slic-r4-unselected-v1|20261125"
UNSELECTED_N = 150
SELECTED_GROUP = "S_SELECTED_ASYMMETRY"      # R3's 20 selected asymmetry cases
UNSELECTED_GROUP = "U_UNSELECTED"            # the newly specified unselected sample
CONTROL_GROUP = "C_CONTROL_DERIVED"          # auxiliary: already-derived controls


def _order_key(seed: str, unit_id: str) -> str:
    return hashlib.sha256(f"{seed}|{unit_id}".encode("utf-8")).hexdigest()


def select_unselected(r1_units: Sequence[Mapping[str, Any]], excluded_ids: Iterable[str],
                      seed: str = UNSELECTED_SEED, n_total: int = UNSELECTED_N
                      ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Select the unselected sample from the frozen R1 population.

    The rule is deliberately outcome-INDEPENDENT: it never inspects a unit's
    answer, its failure status, its complement candidates or any R3 cause. It
    excludes only R3's 71 diagnostic units (so the two populations are
    disjoint), takes a census of the small FOLIO stratum, and allocates the
    remainder proportionally across the ProofWriter depth strata using the
    largest-remainder method. Within a stratum, units are ordered by
    sha256(seed|unit_id), so the selection is deterministic and auditable.
    """
    excluded = set(excluded_ids)
    pool = [u for u in r1_units if u["id"] not in excluded]
    by_stratum: Dict[str, List[Mapping[str, Any]]] = {}
    for unit in pool:
        by_stratum.setdefault(unit["stratum"], []).append(unit)
    for rows in by_stratum.values():
        rows.sort(key=lambda u: _order_key(seed, u["id"]))
    folio = [u for u in by_stratum.pop("FOLIO", [])]
    pw_strata = sorted(by_stratum)
    remainder_n = max(0, n_total - len(folio))
    pool_pw = sum(len(by_stratum[s]) for s in pw_strata)
    exact = {s: remainder_n * len(by_stratum[s]) / pool_pw for s in pw_strata}
    allocation = {s: int(exact[s]) for s in pw_strata}
    short = remainder_n - sum(allocation.values())
    for stratum in sorted(pw_strata, key=lambda s: (-(exact[s] - int(exact[s])), s))[:short]:
        allocation[stratum] += 1
    selected: List[Dict[str, Any]] = []
    for unit in folio:
        selected.append({"id": unit["id"], "stratum": unit["stratum"], "family": unit["family"],
                         "depth": unit["depth"], "problem_sha256": unit["problem_sha256"],
                         "suite": unit["suite"], "allocation": "census"})
    for stratum in pw_strata:
        for unit in by_stratum[stratum][:allocation[stratum]]:
            selected.append({"id": unit["id"], "stratum": unit["stratum"], "family": unit["family"],
                             "depth": unit["depth"], "problem_sha256": unit["problem_sha256"],
                             "suite": unit["suite"], "allocation": "proportional"})
    selected.sort(key=lambda u: u["id"])
    rule = {
        "seed": seed,
        "n_total": n_total,
        "ordering": "sha256(seed|unit_id) ascending, within each stratum",
        "exclusion": "R3's 71 diagnostic units, so the populations are disjoint",
        "outcome_independence": ("the rule never inspects a unit's answer, failure status, "
                                  "complement candidates or R3 cause; it is fixed before any R4 run"),
        "allocation": {"FOLIO": "census (the entire stratum)", "PW-D0..D5":
                       "proportional by largest remainder over the remaining budget"},
        "stratum_pool_sizes": {s: len(by_stratum[s]) for s in pw_strata},
        "stratum_allocation": {s: allocation[s] for s in pw_strata},
        "folio_census_size": len(folio),
        "selected": len(selected),
    }
    return selected, rule
