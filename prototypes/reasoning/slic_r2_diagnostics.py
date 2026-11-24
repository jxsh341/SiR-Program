"""SLIC-R2 diagnostics: decompose WHY a conclusion was not derived.

Pure functions over a certificate. Standard library only. This module never
touches labels, never re-implements the kernel's semantics, and never changes
what the kernel concluded: it reads the certificate the kernel produced and
explains the gap between "the label says a conclusion holds" and "the closure
does not contain it".

The analyzer answers the R2 question directly:

  What prevents SLIC from deriving a conclusion that its premises support?

Taxonomy (preregistered in docs/SLIC_R2_PREREGISTRATION.md):

  DERIVED                     the query literal IS in the closure
  COMPLEMENT_DERIVED          the complement is in the closure (a False answer)
  CLOSURE_INCOMPLETENESS      one-step derivable, yet absent from the closure
                              -- a CONSISTENCY defect, never expected
  MISSING_FACT                a blocking literal is a stated fact that is not
                              in the closure -- a SOUNDNESS defect, never expected
  CHAIN_BROKEN                the blocking literal is itself a rule head whose
                              own support failed (multi-step / deep chain)
  UNSUPPORTED_LITERAL         the blocking literal has no fact and no rule that
                              could ever produce it (representation gap)
  NO_CANDIDATE_RULE           no rule could ever produce the query (the
                              conclusion is not reachable through the rule set)
  RESOURCE_LIMIT              the execution hit a preregistered resource limit
                              (computational exhaustion, NOT a completeness limit)
  SATURATION_INCOMPLETE       the execution completed but the saturation record does
                              not certify a complete closure (the closure cannot be
                              trusted, so no completeness cause may be assigned)
  STRUCTURAL_REFUSAL          the unit is outside the accepted fragment or malformed
  EXECUTION_NOT_COMPLETE      the execution ended in some other non-complete state
  MALFORMED_CERTIFICATE       the certificate lacks the fields the analyzer needs
  MIXED_BLOCKERS              more than one distinct blocking cause

The resource-limit and saturation conditions are checked BEFORE any completeness
analysis, so computational exhaustion is never forced into a completeness
category. This ordering is the answer to the reviewer's pre-authorization
question, and it is enforced by validation checks on injected and real limit
certificates.
"""
from __future__ import annotations

import itertools
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

MAX_GROUNDINGS_PER_RULE = 512

# Literal identity in the kernel's JSON form: {"neg": bool, "pred": str,
# "args": [{"c": name} | {"v": name}]}
Literal = Tuple[bool, str, Tuple[str, ...]]


def literal_key(value: Mapping[str, Any]) -> Literal:
    """Ground literal -> comparable key. Variables are rendered as '?name'."""
    args = []
    for argument in value.get("args", []):
        if "c" in argument:
            args.append(str(argument["c"]))
        else:
            args.append(f"?{argument.get('v')}")
    return (bool(value.get("neg")), str(value.get("pred")), tuple(args))


def literal_json(neg: bool, pred: str, args: Sequence[str]) -> Dict[str, Any]:
    return {"neg": neg, "pred": pred, "args": [{"c": a} for a in args]}


def complement_key(literal: Literal) -> Literal:
    return (not literal[0], literal[1], literal[2])


def _args_of(value: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """[(kind, name)] where kind is 'const' or 'var'."""
    out = []
    for argument in value.get("args", []):
        if "c" in argument:
            out.append(("const", str(argument["c"])))
        else:
            out.append(("var", str(argument.get("v"))))
    return out


def _unify_head_with_query(head: Mapping[str, Any], query: Mapping[str, Any]
                            ) -> List[Dict[str, str]]:
    """Every substitution under which `head` can produce `query`.

    The query must be ground. A head constant must equal the query constant; a
    head variable binds to the query constant at that position.
    """
    head_args = _args_of(head)
    query_args = _args_of(query)
    if len(head_args) != len(query_args):
        return []
    if bool(head.get("neg")) != bool(query.get("neg")):
        return []
    if head.get("pred") != query.get("pred"):
        return []
    substitution: Dict[str, str] = {}
    for (h_kind, h_name), (q_kind, q_name) in zip(head_args, query_args):
        if q_kind != "const":
            return []          # a variable query is not a ground conclusion
        if h_kind == "const":
            if h_name != q_name:
                return []
        else:
            previous = substitution.get(h_name)
            if previous is None:
                substitution[h_name] = q_name
            elif previous != q_name:
                return []
    return [substitution]


def _ground_body(body: Sequence[Mapping[str, Any]], substitution: Mapping[str, str],
                 domain: Sequence[str]) -> List[Literal]:
    """Ground a rule body under a substitution, enumerating free variables."""
    free = sorted({name for literal in body for kind, name in _args_of(literal)
                   if kind == "var" and name not in substitution})
    assignments: Iterable[Dict[str, str]] = (
        [{}] if not free else
        (dict(zip(free, combo)) for combo in itertools.product(domain, repeat=len(free))))
    out: List[Literal] = []
    for extra in assignments:
        combined = {**substitution, **extra}
        for literal in body:
            args = []
            ok = True
            for kind, name in _args_of(literal):
                if kind == "const":
                    args.append(name)
                elif name in combined:
                    args.append(combined[name])
                else:
                    ok = False
                    break
            if ok:
                out.append((bool(literal.get("neg")), str(literal.get("pred")), tuple(args)))
    return out


def _head_candidates(rules: Sequence[Mapping[str, Any]], query: Mapping[str, Any]
                     ) -> List[Tuple[str, Dict[str, str]]]:
    out: List[Tuple[str, Dict[str, str]]] = []
    for rule in rules:
        body = rule.get("rule", {}).get("body", [])
        head = rule.get("rule", {}).get("head", {})
        for substitution in _unify_head_with_query(head, query):
            out.append((str(rule.get("rule_id")), substitution))
    return out


def analyze_failure(certificate: Mapping[str, Any]) -> Dict[str, Any]:
    """Classify the failure mode of one unit from its certificate alone.

    Returns a record with the cause, the blocking evidence and the depth of the
    shortest derivation that would have been needed.
    """
    # ---- 1. non-complete executions are classified BEFORE any completeness work
    execution_status = certificate.get("execution_status")
    if execution_status == "resource_limit":
        return {"cause": "RESOURCE_LIMIT", "blocking": [], "n_candidate_rules": 0,
                "chain_depth": None,
                "evidence": {"limit_counter": certificate.get("reason"),
                             "limit_detail": certificate.get("detail"),
                             "execution_status": execution_status}}
    if execution_status in {"unsupported", "malformed"}:
        return {"cause": "STRUCTURAL_REFUSAL", "blocking": [], "n_candidate_rules": 0,
                "chain_depth": None,
                "evidence": {"reason": certificate.get("reason"),
                             "detail": certificate.get("detail"),
                             "execution_status": execution_status}}
    if execution_status != "complete":
        return {"cause": "EXECUTION_NOT_COMPLETE", "blocking": [], "n_candidate_rules": 0,
                "chain_depth": None,
                "evidence": {"reason": certificate.get("reason"),
                             "detail": certificate.get("detail"),
                             "execution_status": execution_status}}

    # ---- 2. a closure that is not certified saturated cannot be analysed
    saturation = certificate.get("saturation", {})
    if not saturation.get("checked", False):
        return {"cause": "SATURATION_INCOMPLETE", "blocking": [], "n_candidate_rules": 0,
                "chain_depth": None,
                "evidence": {"saturation": saturation,
                             "execution_status": execution_status}}

    problem = certificate.get("problem", {})
    query = problem.get("query")
    if not isinstance(query, Mapping):
        return {"cause": "MALFORMED_CERTIFICATE", "blocking": [],
                "n_candidate_rules": 0, "chain_depth": None, "evidence": {}}

    closure = {literal_key(l) for l in certificate.get("closure", {}).get("literals", [])}
    facts = {literal_key(f["literal"]) for f in certificate.get("facts", [])
             if isinstance(f, Mapping) and "literal" in f}
    rules = certificate.get("rules", [])
    domain = certificate.get("domain", {}).get("constants", [])
    metrics = certificate.get("metrics", {})

    query_key = literal_key(query)
    complement = complement_key(query_key)

    if query_key in closure:
        return {"cause": "DERIVED", "blocking": [], "n_candidate_rules": 0,
                "chain_depth": 0, "evidence": {}}
    if complement in closure:
        return {"cause": "COMPLEMENT_DERIVED", "blocking": [], "n_candidate_rules": 0,
                "chain_depth": 0, "evidence": {}}
    candidates = _head_candidates(rules, query)
    blocking_causes: List[str] = []
    blocking_literals: List[Dict[str, Any]] = []
    one_step_derivable = False
    chain_depth: Optional[int] = None

    for rule_id, substitution in candidates:
        rule = next(r for r in rules if r.get("rule_id") == rule_id)
        body_literals = _ground_body(rule.get("rule", {}).get("body", []), substitution, domain)
        missing = [l for l in body_literals if l not in closure]
        if not missing:
            one_step_derivable = True
            continue
        for literal in missing:
            if literal in facts:
                blocking_causes.append("MISSING_FACT")
                blocking_literals.append({"literal": literal, "cause": "MISSING_FACT",
                                          "rule_id": rule_id})
                continue
            nested = _head_candidates(rules, literal_json(*literal))
            if nested:
                blocking_causes.append("CHAIN_BROKEN")
                depth = _shortest_support_depth(literal, rules, closure, domain, facts, depth_limit=6)
                chain_depth = depth if depth is not None else chain_depth
                blocking_literals.append({"literal": literal, "cause": "CHAIN_BROKEN",
                                          "rule_id": rule_id,
                                          "n_candidate_rules": len(nested),
                                          "support_depth": depth})
            else:
                blocking_causes.append("UNSUPPORTED_LITERAL")
                blocking_literals.append({"literal": literal, "cause": "UNSUPPORTED_LITERAL",
                                          "rule_id": rule_id})

    if one_step_derivable:
        cause = "CLOSURE_INCOMPLETENESS"
    elif not candidates:
        cause = "NO_CANDIDATE_RULE"
    else:
        distinct = sorted(set(blocking_causes))
        cause = distinct[0] if len(distinct) == 1 else "MIXED_BLOCKERS"

    return {
        "cause": cause,
        "blocking": blocking_literals,
        "blocking_causes": sorted(set(blocking_causes)),
        "n_candidate_rules": len(candidates),
        "n_blocking_literals": len(blocking_literals),
        "chain_depth": chain_depth,
        "evidence": {
            "closure_size": len(closure),
            "n_facts": len(facts),
            "n_rules": len(rules),
            "domain_size": len(domain),
            "closure_iterations": metrics.get("closure_iterations"),
            "derived_literals": metrics.get("derived_literals"),
            "proof_steps": metrics.get("proof_steps"),
            "body_matches": metrics.get("body_matches"),
            "ground_rule_instances": metrics.get("ground_rule_instances"),
            "body_binding_candidates": metrics.get("body_binding_candidates"),
        },
    }


def _shortest_support_depth(literal: Literal, rules: Sequence[Mapping[str, Any]],
                            closure: set, domain: Sequence[str], facts: set,
                            depth_limit: int = 6) -> Optional[int]:
    """How many further derivation steps would be needed for `literal`.

    0 means it is already in the closure, 1 means one rule application away.
    Returns None when no support is found within `depth_limit`.
    """
    if literal in closure:
        return 0
    if literal in facts:
        return 0
    target = literal_json(*literal)
    frontier = [target]
    seen = {literal}
    for depth in range(1, depth_limit + 1):
        next_frontier = []
        for node in frontier:
            for rule_id, substitution in _head_candidates(rules, node):
                rule = next(r for r in rules if r.get("rule_id") == rule_id)
                body_literals = _ground_body(rule.get("rule", {}).get("body", []),
                                             substitution, domain)
                if body_literals and all(l in closure for l in body_literals):
                    return depth
                for body_literal in body_literals:
                    if body_literal in closure or body_literal in seen:
                        continue
                    seen.add(body_literal)
                    next_frontier.append(literal_json(*body_literal))
        frontier = next_frontier
        if not frontier:
            return None
    return None


def soundness_checks(certificate: Mapping[str, Any], analysis: Mapping[str, Any]) -> Dict[str, bool]:
    """Invariants that must hold on EVERY certificate, promoted or not."""
    closure = {literal_key(l) for l in certificate.get("closure", {}).get("literals", [])}
    facts = {literal_key(f["literal"]) for f in certificate.get("facts", [])
             if isinstance(f, Mapping) and "literal" in f}
    query = certificate.get("problem", {}).get("query")
    checks = {
        "all_facts_in_closure": facts <= closure,
        "no_missing_fact": analysis.get("cause") != "MISSING_FACT",
        "no_closure_incompleteness": analysis.get("cause") != "CLOSURE_INCOMPLETENESS",
        "judgment_consistent_with_closure": _judgment_consistent(certificate, closure, query),
    }
    return checks


def _judgment_consistent(certificate: Mapping[str, Any], closure: set,
                          query: Optional[Mapping[str, Any]]) -> bool:
    if not isinstance(query, Mapping):
        return False
    key = literal_key(query)
    in_closure = key in closure
    complement_in = complement_key(key) in closure
    expected = ("Conflict" if in_closure and complement_in else
                "True" if in_closure else
                "False" if complement_in else "Uncertain")
    return certificate.get("judgment") == expected
