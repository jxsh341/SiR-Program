"""SLIC-R4 shadow pathway: an independent cross-check of production completeness.

This module answers one question per unit: **is production's closure maximal
under the unit's own premises and rules?**

It has two independent arms, neither of which touches production state:

  ARM A (RELAXED BUDGET). The unchanged production pipeline is run again with a
  relaxed resource budget. If the closure GROWS, production's fixed point was
  interrupted by a limit - that is H2, a search limitation.

  ARM B (BACKWARD PROOF SEARCH). The shadow grounds the unit's rules itself and
  searches BACKWARD from the target literal for a proof. If backward finds a
  proof for a literal the forward closure lacks, the forward engine is
  incomplete - the stronger form of H2. Arm B is a genuinely different search
  strategy, not a re-run with different numbers.

Nothing here writes to the production journal, trusted state or promotion path,
and nothing here reads a label. The shadow's findings are returned as a record
for the shadow ledger; the caller decides what to do with them, and under
Stage A that caller is the validation suite, not the experimental population.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

Literal = Dict[str, Any]

# the relaxed budget for ARM A: generous, and preregistered
RELAXED_LIMITS: Dict[str, Any] = {
    "max_closure_iterations": 2000,
    "max_body_binding_candidates": 2000000,
    "max_derivations": 2000000,
    "max_ground_instances": 200000,
    "max_cpu_seconds": 300,
    "max_peak_memory_bytes": 4294967296,
    "max_certificate_bytes": 64000000,
}

MAX_BACKWARD_DEPTH = 64


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def literal_key(literal: Mapping[str, Any]) -> str:
    """A canonical string key for a literal."""
    args = []
    for arg in literal.get("args", []):
        if "c" in arg:
            args.append(("c", str(arg["c"])))
        elif "v" in arg:
            args.append(("v", str(arg["v"])))
        else:
            args.append(("?", json.dumps(arg, sort_keys=True)))
    return json.dumps([str(literal.get("pred")), bool(literal.get("neg")), args],
                      separators=(",", ":"), sort_keys=True)


def complement_literal(literal: Mapping[str, Any]) -> Literal:
    return {"pred": literal.get("pred"), "neg": not bool(literal.get("neg")),
            "args": literal.get("args", [])}


# ------------------------------------------------------------------ grounding
def _substitute(node: Any, binding: Mapping[str, str]) -> Any:
    if isinstance(node, dict):
        if "v" in node and len(node) == 1:
            name = node["v"]
            if name not in binding:
                raise KeyError(f"unbound variable {name}")
            return {"c": binding[name]}
        return {key: _substitute(value, binding) for key, value in node.items()}
    if isinstance(node, list):
        return [_substitute(item, binding) for item in node]
    return node


def ground_rules(rules: Sequence[Mapping[str, Any]], domain: Sequence[str]
                 ) -> List[Tuple[Literal, List[Literal]]]:
    """Ground the unit's rules over the domain.

    The shadow does its OWN grounding rather than reading production's: a
    shared grounding would hide a grounding bug, which is one of the failure
    modes arm B exists to detect.
    """
    ground: List[Tuple[Literal, List[Literal]]] = []
    for entry in rules:
        rule = entry.get("rule", entry)
        variables = [str(v) for v in (rule.get("vars") or [])]
        body = rule.get("body") or []
        head = rule.get("head")
        if not variables:
            ground.append((head, list(body)))
            continue
        # cartesian product over the domain, with a cap for safety
        combos: List[Dict[str, str]] = [{}]
        for name in variables:
            expanded: List[Dict[str, str]] = []
            for partial in combos:
                for constant in domain:
                    merged = dict(partial)
                    merged[name] = str(constant)
                    expanded.append(merged)
                    if len(expanded) > 200000:
                        raise RuntimeError("shadow_grounding_too_large")
            combos = expanded
        for binding in combos:
            ground.append((_substitute(head, binding),
                           [_substitute(literal, binding) for literal in body]))
    return ground



def _parse_unit(unit: Mapping[str, Any]) -> Tuple[List[Literal], List[Dict[str, Any]],
                                                     List[str], Literal]:
    """Parse the unit's own premises into the literal form the shadow uses.

    Used only when production produced no usable certificate (a resource-limit
    refusal). The shadow parses with the production parser and then does its
    OWN grounding and proof search, so what is shared is the parser, not the
    search.
    """
    from src.m1.slic.kernel import Parser
    problem = Parser().parse(list(unit.get("premises") or []), dict(unit.get("query") or {}))
    facts = [fact.as_json() for fact in problem.facts]
    rules = []
    for rule_object in problem.rules:
        rules.append({
            "rule": {
                "body": [literal.as_json() for literal in rule_object.body],
                "head": rule_object.head.as_json(),
                "vars": list(rule_object.variables),
            },
            "ground_instance_count": rule_object.ground_instance_count(len(problem.domain)),
        })
    return facts, rules, list(problem.domain), problem.query.as_json()

# ------------------------------------------------------- ARM B: backward search
class BackwardSearch:
    """A backward proof search over ground rules.

    `provable(target)` asks whether the target literal has a proof from the
    facts under the ground rules. It is deliberately independent of the forward
    closure: it never consults production's closure, so agreement between the
    two is evidence, not a tautology.
    """

    def __init__(self, facts: Iterable[Literal], ground: Sequence[Tuple[Literal, List[Literal]]],
                 max_depth: int = MAX_BACKWARD_DEPTH) -> None:
        self.facts: Set[str] = {literal_key(fact) for fact in facts}
        self.by_head: Dict[str, List[List[Literal]]] = {}
        for head, body in ground:
            self.by_head.setdefault(literal_key(head), []).append(list(body))
        self.max_depth = max_depth
        self._memo: Dict[str, bool] = {}
        self.depth_exceeded = False

    def provable(self, target: Mapping[str, Any], depth: int = 0) -> bool:
        key = literal_key(target)
        if key in self.facts:
            return True
        if key in self._memo:
            return self._memo[key]
        if depth >= self.max_depth:
            self.depth_exceeded = True
            return False
        self._memo[key] = False  # cycle guard
        result = False
        for body in self.by_head.get(key, []):
            if all(self.provable(literal, depth + 1) for literal in body):
                result = True
                break
        self._memo[key] = result
        return result

    def missing_premises(self, target: Mapping[str, Any], depth: int = 0
                         ) -> Optional[List[Literal]]:
        """For a target that is NOT provable, list the body literals that block it."""
        key = literal_key(target)
        if key in self.facts:
            return []
        if depth >= self.max_depth:
            self.depth_exceeded = True
            return None
        blockers: List[Literal] = []
        for body in self.by_head.get(key, []):
            for literal in body:
                if not self.provable(literal, depth + 1):
                    blockers.append(literal)
                    break
        return blockers


# --------------------------------------------------- the per-unit shadow record
def discover_routes(unit: Mapping[str, Any], certificate: Mapping[str, Any]
                    ) -> Dict[str, Any]:
    """DISCOVERY: which candidate routes exist for the query and its complement?

    A route is a ground rule whose head concludes the target literal. Its
    existence says nothing about derivability - that is the evaluation stage.
    """
    problem = certificate.get("problem", {})
    domain = (certificate.get("domain") or {}).get("constants") or []
    facts = certificate.get("facts") or problem.get("facts") or []
    rules = certificate.get("rules") or problem.get("rules") or []
    query = problem.get("query")
    source = "certificate"
    if not rules or not isinstance(query, Mapping):
        # Production produced no usable certificate - typically a resource-limit
        # refusal. The shadow then works from the UNIT's own premises, parsed
        # into the same literal form, so a failed production run is still
        # analysable. This is the case in which the shadow is most useful.
        facts, rules, domain, query = _parse_unit(unit)
        source = "unit_premises"
    if not isinstance(query, Mapping):
        return {"routes": {}, "n_ground_rules": 0, "domain_size": len(domain),
                "facts": facts, "ground_rules": [], "backward_depth_exceeded": False,
                "error": "no_query_literal", "input_source": source}
    ground = ground_rules(rules, domain)
    closure = {literal_key(literal)
               for literal in (certificate.get("closure", {}).get("literals") or [])}
    search = BackwardSearch(facts, ground)
    routes: Dict[str, Any] = {}
    for name, target in (("query", query), ("complement", complement_literal(query))):
        key = literal_key(target)
        candidates = [{"head": head, "body": body}
                      for head, body in ground if literal_key(head) == key]
        missing = search.missing_premises(target) if candidates else []
        routes[name] = {
            "target": target,
            "n_candidate_rules": len(candidates),
            "candidates": candidates[:20],
            "in_production_closure": key in closure,
            "backward_provable": search.provable(target),
            "blocking_premises": (missing or [])[:20],
            "n_blocking_premises": len(missing) if missing is not None else None,
        }
    return {
        "routes": routes,
        "n_ground_rules": len(ground),
        "domain_size": len(domain),
        "facts": facts,
        "ground_rules": [{"head": head, "body": body} for head, body in ground],
        "backward_depth_exceeded": search.depth_exceeded,
        "input_source": source,
    }


def evaluate_routes(discovery: Mapping[str, Any], production_closure: Set[str],
                    relaxed_closure: Optional[Set[str]],
                    relaxed_verified: Optional[bool]) -> Dict[str, Any]:
    """EVALUATION: can the candidate routes actually be satisfied?

    A route is EVALUABLE when its body literals are derivable. Only an
    independently VERIFIED additional derivation counts as a recovery; a
    discovered route never does.
    """
    facts = {literal_key(fact) for fact in discovery.get("facts", [])}
    evaluation: Dict[str, Any] = {}
    for name, route in discovery.get("routes", {}).items():
        target_key = literal_key(route["target"])
        body_status: List[Dict[str, Any]] = []
        evaluable = False
        for candidate in route.get("candidates", []):
            body_keys = [literal_key(literal) for literal in candidate.get("body", [])]
            missing = [literal for literal in candidate.get("body", [])
                       if literal_key(literal) not in facts
                       and literal_key(literal) not in production_closure]
            satisfied = not missing
            evaluable = evaluable or satisfied
            body_status.append({
                "head": candidate.get("head"),
                "n_body_literals": len(body_keys),
                "n_missing": len(missing),
                "missing": missing[:10],
                "satisfied_in_production_closure": satisfied,
                "satisfied_in_relaxed_closure": (
                    None if relaxed_closure is None
                    else all(key in facts or key in relaxed_closure for key in body_keys)),
            })
        additional = (None if relaxed_closure is None
                      else sorted(relaxed_closure - production_closure))
        evaluation[name] = {
            "n_candidate_rules": route.get("n_candidate_rules"),
            "in_production_closure": route.get("in_production_closure"),
            "backward_provable": route.get("backward_provable"),
            "evaluable": evaluable,
            "n_satisfied_routes": sum(1 for row in body_status if row["satisfied_in_production_closure"]),
            "body_status": body_status[:10],
            "additional_literals_in_relaxed_closure": additional[:20],
            "n_additional_literals": len(additional) if additional is not None else None,
            "target_in_relaxed_closure": (
                None if relaxed_closure is None else target_key in relaxed_closure),
            "relaxed_certificate_verified": relaxed_verified,
            "recovery_claimed": (
                bool(additional) and relaxed_verified is True
                and target_key in (relaxed_closure or set())),
        }
    return evaluation


def shadow_record(unit: Mapping[str, Any], certificate: Mapping[str, Any],
                  production_closure: Set[str], relaxed_closure: Optional[Set[str]] = None,
                  relaxed_verified: Optional[bool] = None) -> Dict[str, Any]:
    """The full shadow record for one unit: discovery, evaluation, and the verdict."""
    discovery = discover_routes(unit, certificate)
    evaluation = evaluate_routes(discovery, production_closure, relaxed_closure,
                                 relaxed_verified)
    additional = (None if relaxed_closure is None
                  else sorted(relaxed_closure - production_closure))
    backward_only = []
    for name, route in discovery.get("routes", {}).items():
        key = literal_key(route["target"])
        if route.get("backward_provable") and key not in production_closure:
            backward_only.append(name)
    return {
        "id": unit.get("id"),
        "group": unit.get("group"),
        "discovery": {"routes": {name: {k: v for k, v in route.items() if k != "candidates"}
                                 for name, route in discovery["routes"].items()},
                      "n_ground_rules": discovery["n_ground_rules"],
                      "domain_size": discovery["domain_size"],
                      "backward_depth_exceeded": discovery["backward_depth_exceeded"]},
        "evaluation": evaluation,
        "n_additional_literals": len(additional) if additional is not None else None,
        "additional_literals": (additional or [])[:20] if additional is not None else None,
        "backward_provable_but_absent_from_closure": backward_only,
        "recovery_claimed": any(row.get("recovery_claimed")
                                for row in evaluation.values()),
        "production_certificate_digest": certificate.get("semantic_certificate_digest"),
        "shadow_mutated_production": False,
        "labels_read": False,
    }
