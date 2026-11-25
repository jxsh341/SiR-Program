"""SLIC-R3 polarity-aware derivation analysis.

Reads a certificate and examines BOTH polarities of the requested literal: the
literal that was asked for, and its complement.

Why this exists: SLIC-R2's analyser reasoned only about rules whose head
matches the QUERY literal, including its polarity. For a negated conclusion it
therefore reported NO_CANDIDATE_RULE whenever the theory's rules carried the
opposite polarity, without ever examining the complement's rule set. That is
INC-4, and it is preserved as a record in R2 -- this module does not repair or
rewrite R2's taxonomy or results.

What this module adds:

  * a per-polarity analysis (candidates, satisfaction, blocking literals);
  * an R3 mechanism classification that distinguishes CANDIDATE DISCOVERY from
    RULE SATISFACTION from CHAIN CONSTRUCTION;
  * a DIAGNOSTIC counterfactual: whether the conclusion's judgment would change
    IF the blocking premises were available. The counterfactual is computed by
    this module alone -- the production kernel is not modified, not re-run with
    different inputs, and no answer is changed.

The candidate-matching logic is imported from the R2 diagnostics module rather
than reimplemented, so the two analyses cannot silently diverge; a test asserts
that they agree on candidate counts for the same certificates.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
if str(SIR / "prototypes/reasoning") not in sys.path:
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r2_diagnostics as D

Literal = D.Literal

# R3 mechanisms
CANDIDATE_DISCOVERY = "CANDIDATE_DISCOVERY"        # neither polarity has any rule
RULE_SATISFACTION = "RULE_SATISFIED"                 # candidates exist; their bodies are not derivable
CHAIN_CONSTRUCTION = "CHAIN_CONSTRUCTION"            # a candidate's bodies ARE derivable, yet the head is absent
POLARITY_ASYMMETRY = "POLARITY_ASYMMETRY"            # only the opposite polarity has rules
NO_CANDIDATE_EITHER = "NO_CANDIDATE_EITHER"          # neither polarity has any rule (explicit alias)
DERIVED_SIDE = "DERIVED"                             # this polarity is already in the closure
DEFECT_CAUSES = (CHAIN_CONSTRUCTION,)

MECHANISMS = (CANDIDATE_DISCOVERY, RULE_SATISFACTION, CHAIN_CONSTRUCTION,
               POLARITY_ASYMMETRY, NO_CANDIDATE_EITHER, DERIVED_SIDE)


def analyse_polarity(certificate: Mapping[str, Any], target: Literal) -> Dict[str, Any]:
    """Analyse one polarity of the requested literal against the certificate."""
    closure = {D.literal_key(l) for l in certificate.get("closure", {}).get("literals", [])}
    facts = {D.literal_key(f["literal"]) for f in certificate.get("facts", [])
             if isinstance(f, Mapping) and "literal" in f}
    rules = certificate.get("rules", [])
    domain = certificate.get("domain", {}).get("constants", [])
    target_json = D.literal_json(*target)
    candidates = D._head_candidates(rules, target_json)
    blocking: List[Dict[str, Any]] = []
    one_step_derivable = False
    for rule_id, substitution in candidates:
        rule = next(r for r in rules if r.get("rule_id") == rule_id)
        body_literals = D._ground_body(rule.get("rule", {}).get("body", []), substitution, domain)
        missing = [l for l in body_literals if l not in closure]
        if not missing:
            one_step_derivable = True
            continue
        for literal in missing:
            if literal in facts:
                kind = "FACT_NOT_IN_CLOSURE"
            elif D._head_candidates(rules, D.literal_json(*literal)):
                kind = "RULE_HEAD_NOT_DERIVED"
            else:
                kind = "UNSUPPORTED_LITERAL"
            blocking.append({"literal": literal, "kind": kind, "rule_id": rule_id})
    if target in closure:
        status = DERIVED_SIDE
    elif not candidates:
        status = "NO_CANDIDATE_RULE"
    elif one_step_derivable:
        status = CHAIN_CONSTRUCTION
    else:
        status = "BODY_NOT_SATISFIED"
    return {
        "target": D.literal_json(*target),
        "status": status,
        "n_candidate_rules": len(candidates),
        "n_blocking_literals": len(blocking),
        "blocking": blocking,
        "blocking_kinds": sorted({b["kind"] for b in blocking}),
    }


def analyse_certificate(certificate: Mapping[str, Any]) -> Dict[str, Any]:
    """Both-polarity analysis, the R3 mechanism, and the diagnostic counterfactual."""
    problem = certificate.get("problem", {})
    query = problem.get("query")
    if not isinstance(query, Mapping):
        return {"mechanism": "MALFORMED_CERTIFICATE", "query": None, "complement": None,
                "counterfactual_judgment": None, "counterfactual_changes_answer": False,
                "evidence": {}}
    query_literal = D.literal_key(query)
    complement_literal = D.complement_key(query_literal)
    query_side = analyse_polarity(certificate, query_literal)
    complement_side = analyse_polarity(certificate, complement_literal)

    query_has_candidates = query_side["n_candidate_rules"] > 0
    complement_has_candidates = complement_side["n_candidate_rules"] > 0
    either_derivable = query_side["status"] == DERIVED_SIDE or complement_side["status"] == DERIVED_SIDE
    defect = CHAIN_CONSTRUCTION in (query_side["status"], complement_side["status"])

    if either_derivable:
        mechanism = DERIVED_SIDE
    elif defect:
        mechanism = CHAIN_CONSTRUCTION
    elif query_has_candidates and complement_has_candidates:
        # rules exist for both polarities; both sides are unsatisfied
        mechanism = RULE_SATISFACTION
    elif complement_has_candidates and not query_has_candidates:
        # ONLY THE OPPOSITE polarity has rules: the INC-4 case
        mechanism = POLARITY_ASYMMETRY
    elif query_has_candidates and not complement_has_candidates:
        # the requested polarity's own rules exist but are unsatisfied
        mechanism = RULE_SATISFACTION
    else:
        mechanism = NO_CANDIDATE_EITHER

    # ---- DIAGNOSTIC counterfactual -------------------------------------
    # If the blocking premises of the OPPOSITE polarity's rules were
    # available, that polarity would be derivable and the judgment would be
    # the opposite of what it is now. Nothing is changed; this is an upper
    # bound on what a completeness improvement could recover.
    current = certificate.get("judgment")
    counterfactual_judgment = None
    changes = False
    if mechanism in {POLARITY_ASYMMETRY, RULE_SATISFACTION}:
        # The counterfactual concerns the polarity that HAS unsatisfied rules:
        # if the COMPLEMENT were derivable the judgment would be False; if the
        # REQUESTED literal were derivable it would be True.
        if complement_has_candidates and complement_side["status"] == "BODY_NOT_SATISFIED":
            counterfactual_judgment = "False"
        elif query_has_candidates and query_side["status"] == "BODY_NOT_SATISFIED":
            counterfactual_judgment = "True"
        changes = counterfactual_judgment is not None and counterfactual_judgment != current
    return {
        "mechanism": mechanism,
        "query": query_side,
        "complement": complement_side,
        "query_has_candidates": query_has_candidates,
        "complement_has_candidates": complement_has_candidates,
        "current_judgment": current,
        "counterfactual_judgment": counterfactual_judgment,
        "counterfactual_changes_answer": changes,
        "evidence": {
            "closure_size": len(certificate.get("closure", {}).get("literals", [])),
            "n_rules": len(certificate.get("rules", [])),
            "n_facts": len(certificate.get("facts", [])),
        },
    }


def mechanism_of(certificate: Mapping[str, Any]) -> str:
    return analyse_certificate(certificate)["mechanism"]
