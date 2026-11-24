"""Independent SLIC certificate checker.

This file deliberately shares NO code with kernel.py. It parses the original R1
input, grounds it and recomputes the closure through a separate implementation.
It is a POST-HOC verifier: never use it to generate or select a SiR answer.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SCHEMA = "slic-certificate-v1"
FORBIDDEN_SEMANTIC_KEYS = {"label", "labels", "answer", "QDep", "depth"}


def cjson(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def cdigest(value: Any) -> str:
    return hashlib.sha256(cjson(value).encode("utf-8")).hexdigest()


class Reject(Exception):
    pass


@dataclass(frozen=True)
class T:
    kind: str
    name: str

    def json(self) -> Dict[str, str]:
        return {"c" if self.kind == "const" else "v": self.name}


@dataclass(frozen=True)
class L:
    neg: bool
    pred: str
    args: Tuple[T, ...]

    def json(self) -> Dict[str, Any]:
        return {"neg": self.neg, "pred": self.pred, "args": [a.json() for a in self.args]}

    def variables(self) -> set[str]:
        return {a.name for a in self.args if a.kind == "var"}

    def complement(self) -> "L":
        return L(not self.neg, self.pred, self.args)

    def fact_id(self) -> str:
        return "fact_" + cdigest(self.json())


@dataclass(frozen=True)
class R:
    variables: Tuple[str, ...]
    body: Tuple[L, ...]
    head: L

    def json(self) -> Dict[str, Any]:
        return {"vars": list(self.variables),
                "body": sorted((b.json() for b in self.body), key=cjson),
                "head": self.head.json()}

    def rid(self) -> str:
        return "rule_" + cdigest(self.json())


class IndependentParser:
    def __init__(self):
        self.constants: set[str] = set()
        self.arities: Dict[str, int] = {}

    def lit(self, raw: Mapping[str, Any], bound: set[str], ground: bool) -> L:
        if not isinstance(raw, Mapping):
            raise Reject("malformed/invalid_literal")
        neg = raw.get("node") == "not"
        if neg:
            raw = raw.get("f", {})
            if raw.get("node") == "not":
                raise Reject("unsupported/negation_depth")
        if raw.get("node") != "atom":
            raise Reject("unsupported/non_literal")
        pred, raw_args = raw.get("pred"), raw.get("args")
        if not isinstance(pred, str) or not pred or not isinstance(raw_args, list):
            raise Reject("malformed/invalid_atom")
        if len(raw_args) not in {1, 2}:
            raise Reject("unsupported/predicate_arity")
        if pred in self.arities and self.arities[pred] != len(raw_args):
            raise Reject("malformed/predicate_arity_mismatch")
        self.arities[pred] = len(raw_args)
        args: List[T] = []
        for a in raw_args:
            if not isinstance(a, Mapping) or a.get("node") not in {"const", "var"}:
                raise Reject("unsupported/function_term")
            kind, name = a["node"], a.get("name")
            if not isinstance(name, str) or not name:
                raise Reject("malformed/invalid_term")
            if kind == "var" and (ground or name not in bound):
                raise Reject("malformed/free_variable")
            if kind == "const":
                self.constants.add(name)
            args.append(T(kind, name))
        return L(neg, pred, tuple(args))

    def body(self, raw: Mapping[str, Any], bound: set[str], ground: bool) -> List[L]:
        if raw.get("node") == "and":
            return self.body(raw.get("left", {}), bound, ground) + self.body(raw.get("right", {}), bound, ground)
        return [self.lit(raw, bound, ground)]

    def rule(self, raw: Mapping[str, Any]) -> R:
        binders: List[str] = []
        current = raw
        while current.get("node") == "forall":
            name = current.get("var")
            if not isinstance(name, str) or not name or name in binders:
                raise Reject("malformed/invalid_or_shadowed_binder")
            binders.append(name)
            current = current.get("body", {})
        if current.get("node") != "implies":
            raise Reject("unsupported/non_rule_formula")
        body = self.body(current.get("left", {}), set(binders), not binders)
        head = self.lit(current.get("right", {}), set(binders), not binders)
        body_vars = set().union(*(b.variables() for b in body)) if body else set()
        if not head.variables() <= body_vars:
            raise Reject("malformed/unsafe_rule")
        used = body_vars | head.variables()
        if any(b not in used for b in binders):
            raise Reject("malformed/vacuous_binder")
        return R(tuple(sorted(used)), tuple(sorted(set(body), key=lambda x: cjson(x.json()))), head)

    def problem(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(premises, (list, tuple)):
            raise Reject("malformed/premises_not_a_list")
        q = self.lit(query, set(), True)
        facts: set[L] = set()
        rules: set[R] = set()
        for raw in premises:
            if not isinstance(raw, Mapping):
                raise Reject("malformed/invalid_formula")
            if raw.get("node") in {"atom", "not"}:
                facts.add(self.lit(raw, set(), True))
            else:
                rules.add(self.rule(raw))
        if not self.constants:
            raise Reject("unsupported/empty_domain")
        # Collect any query-only arity after the premises as well.
        q = self.lit(query, set(), True)
        fact_tuple = tuple(sorted(facts, key=lambda x: cjson(x.json())))
        rule_tuple = tuple(sorted(rules, key=lambda x: cjson(x.json())))
        domain = tuple(sorted(self.constants))
        problem = {"facts": [f.json() for f in fact_tuple], "rules": [r.json() for r in rule_tuple],
                   "query": q.json()}
        return {"facts": fact_tuple, "rules": rule_tuple, "query": q, "domain": domain,
                "problem": problem, "problem_digest": cdigest(problem),
                "arities": dict(self.arities)}


def from_json(value: Mapping[str, Any]) -> L:
    return L(bool(value["neg"]), value["pred"],
             tuple(T("const" if "c" in a else "var", a.get("c", a.get("v"))) for a in value["args"]))


def substitute(lit: L, subst: Mapping[str, str]) -> L:
    return L(lit.neg, lit.pred,
             tuple(T("const", subst[a.name]) if a.kind == "var" else a for a in lit.args))


class IndependentCertificateChecker:
    """Post-hoc checker with its own semantics and closure implementation."""

    def verify(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any],
               certificate: Mapping[str, Any], limits: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        examined = 0
        iterations = 0
        try:
            self._basic(certificate)
            problem = IndependentParser().problem(premises, query)
            if certificate["problem"] != {**problem["problem"],
                                         "problem_digest": problem["problem_digest"]}:
                raise Reject("problem_mismatch")
            domain = problem["domain"]
            if certificate["domain"] != {"constants": list(domain), "domain_digest": cdigest(list(domain))}:
                raise Reject("domain_mismatch")
            ground, per_rule = self._ground(problem, limits)
            ground_digest = cdigest(ground)
            if certificate["complete_grounding_digest"] != ground_digest:
                raise Reject("grounding_digest_mismatch")
            self._facts_and_rules(certificate, problem, per_rule)
            available, derived = self._proofs(certificate, problem, ground)
            q = problem["query"]
            comp = q.complement()
            expected_decisions = {
                "query": self._evidence_for(q, problem, available),
                "complement": self._evidence_for(comp, problem, available),
            }
            if certificate["decision_proofs"] != expected_decisions:
                raise Reject("decision_proof_identity_mismatch")
            judgment = certificate["judgment"]
            if judgment == "Conflict":
                # Both sides must be present as VALIDLY JUSTIFIED facts or
                # derivations. They may be input facts; they need not be derived.
                if expected_decisions["query"] is None or expected_decisions["complement"] is None:
                    raise Reject("conflict_requires_both_sides")
                # Conflict needs no saturation certificate under S0.
                return self._verified(certificate, examined, iterations, "conflict_proofs_valid")
            examined, iterations, closure, ranks = self._closure(problem, ground, limits)
            self._closure_and_saturation(certificate, closure)
            for head, step in derived.items():
                if head not in ranks or step["rank"] != ranks[head]:
                    raise Reject("non_minimal_or_missing_derivation_rank")
            q_in, c_in = q in closure, comp in closure
            expected = "Conflict" if q_in and c_in else "True" if q_in else "False" if c_in else "Uncertain"
            if judgment != expected:
                raise Reject(f"judgment_mismatch_expected_{expected}")
            self._metrics(certificate, problem, ground, closure, iterations)
            return self._verified(certificate, examined, iterations, "closure_and_proofs_valid")
        except Reject as exc:
            status = "resource_limit" if str(exc).startswith("resource_limit/") else "rejected"
            return {"verification_status": status, "reason": str(exc),
                    "certificate_digest": cdigest(certificate),
                    "checker_ground_rules_examined": examined,
                    "checker_closure_iterations": iterations}
        except Exception as exc:
            return {"verification_status": "rejected", "reason": f"malformed_certificate/{type(exc).__name__}:{exc}",
                    "certificate_digest": cdigest(certificate),
                    "checker_ground_rules_examined": examined,
                    "checker_closure_iterations": iterations}

    def _basic(self, cert: Mapping[str, Any]) -> None:
        if not isinstance(cert, Mapping) or cert.get("schema") != SCHEMA:
            raise Reject("schema_mismatch")
        if cert.get("reasoner_version") != "slic-s0-v1" or cert.get("algorithm_version") != "naive-fixed-point-v1":
            raise Reject("reasoner_or_algorithm_version_mismatch")
        if cert.get("execution_status") != "complete" or cert.get("verification_status") != "unverified":
            raise Reject("execution_or_verification_state_mismatch")
        if cert.get("judgment") not in {"True", "False", "Uncertain", "Conflict"}:
            raise Reject("invalid_judgment")
        def scan(value: Any, path: str = "problem"):
            if isinstance(value, Mapping):
                for key, child in value.items():
                    if key in FORBIDDEN_SEMANTIC_KEYS:
                        raise Reject(f"forbidden_semantic_key/{path}.{key}")
                    scan(child, f"{path}.{key}")
            elif isinstance(value, list):
                for i, child in enumerate(value):
                    scan(child, f"{path}[{i}]")
        scan(cert.get("problem"))

    def _ground(self, problem: Mapping[str, Any], limits: Optional[Mapping[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        maximum = (limits or {}).get("max_ground_instances")
        ground: List[Dict[str, Any]] = []
        per_rule: Dict[str, int] = {}
        for rule in problem["rules"]:
            for values in itertools.product(problem["domain"], repeat=len(rule.variables)):
                subst = dict(zip(rule.variables, values))
                record = {"rule_id": rule.rid(), "substitution": {k: subst[k] for k in sorted(subst)},
                          "body": [substitute(b, subst).json() for b in rule.body],
                          "head": substitute(rule.head, subst).json()}
                ground.append(record)
                per_rule[rule.rid()] = per_rule.get(rule.rid(), 0) + 1
                if maximum is not None and len(ground) > maximum:
                    raise Reject("resource_limit/max_ground_instances")
        ground.sort(key=cjson)
        return ground, per_rule

    def _facts_and_rules(self, cert: Mapping[str, Any], problem: Mapping[str, Any], per_rule: Dict[str, int]) -> None:
        expected_facts = [{"fact_id": f.fact_id(), "literal": f.json(), "rank": 0} for f in problem["facts"]]
        if cert["facts"] != expected_facts:
            raise Reject("input_facts_mismatch")
        expected_rules = [{"rule_id": r.rid(), "rule": r.json(),
                           "ground_instance_count": per_rule.get(r.rid(), 0)} for r in problem["rules"]]
        if cert["rules"] != expected_rules:
            raise Reject("rules_mismatch")

    def _proofs(self, cert: Mapping[str, Any], problem: Mapping[str, Any],
                ground: List[Dict[str, Any]]) -> Tuple[Dict[str, Tuple[L, int]], Dict[L, Dict[str, Any]]]:
        available: Dict[str, Tuple[L, int]] = {f.fact_id(): (f, 0) for f in problem["facts"]}
        derived: Dict[L, Dict[str, Any]] = {}
        seen_ids: set[str] = set()
        previous_sort: Tuple[int, str] = (-1, "")
        ground_by_key = {(g["rule_id"], cjson(g["substitution"])): g for g in ground}
        for step in cert["proof_steps"]:
            body_core = {k: step[k] for k in ("rule_id", "substitution", "body", "head", "rank")}
            expected_id = "step_" + cdigest(body_core)
            if step.get("step_id") != expected_id or expected_id in seen_ids:
                raise Reject("proof_step_id_or_duplicate")
            seen_ids.add(expected_id)
            sort_key = (step["rank"], step["step_id"])
            if sort_key < previous_sort:
                raise Reject("proof_steps_not_canonically_ordered")
            previous_sort = sort_key
            key = (step["rule_id"], cjson(step["substitution"]))
            if key not in ground_by_key:
                raise Reject("unknown_ground_rule_instance")
            grounded = ground_by_key[key]
            if step["head"] != grounded["head"]:
                raise Reject("proof_head_substitution_mismatch")
            if [b["literal"] for b in step["body"]] != grounded["body"]:
                raise Reject("proof_body_substitution_mismatch")
            ranks: List[int] = []
            for body in step["body"]:
                evidence = body.get("evidence")
                if evidence not in available:
                    raise Reject("unknown_forward_or_cyclic_evidence")
                lit, rank = available[evidence]
                if body["literal"] != lit.json() or body.get("rank") != rank:
                    raise Reject("evidence_literal_or_rank_mismatch")
                ranks.append(rank)
            expected_rank = 1 + max(ranks)
            if step["rank"] != expected_rank or any(r >= expected_rank for r in ranks):
                raise Reject("invalid_derivation_rank")
            head = from_json(step["head"])
            if head in problem["facts"] or head in derived:
                raise Reject("duplicate_or_unnecessary_proof_for_literal")
            derived[head] = step
            available[step["step_id"]] = (head, step["rank"])
        return available, derived

    def _closure(self, problem: Mapping[str, Any], ground: List[Dict[str, Any]],
                 limits: Optional[Mapping[str, Any]]) -> Tuple[int, int, set[L], Dict[L, int]]:
        closure = set(problem["facts"])
        ranks = {f: 0 for f in problem["facts"]}
        examined = iterations = 0
        max_examined = (limits or {}).get("max_checker_ground_rules_examined")
        max_iterations = (limits or {}).get("max_closure_iterations")
        while True:
            iterations += 1
            if max_iterations is not None and iterations > max_iterations:
                raise Reject("resource_limit/max_closure_iterations")
            new: Dict[L, int] = {}
            for grounded in ground:
                examined += 1
                if max_examined is not None and examined > max_examined:
                    raise Reject("resource_limit/max_checker_ground_rules_examined")
                body = tuple(from_json(x) for x in grounded["body"])
                if not all(x in closure for x in body):
                    continue
                head = from_json(grounded["head"])
                if head in closure or head in new:
                    continue
                new[head] = 1 + max(ranks[x] for x in body)
            if not new:
                break
            for head, rank in new.items():
                closure.add(head)
                ranks[head] = rank
        return examined, iterations, closure, ranks

    def _closure_and_saturation(self, cert: Mapping[str, Any], closure: set[L]) -> None:
        expected = sorted((x.json() for x in closure), key=cjson)
        if cert["closure"] != {"literals": expected, "closure_digest": cdigest(expected)}:
            raise Reject("closure_not_least_fixed_point")
        if cert["saturation"] != {"checked": True,
                                  "complete_grounding_digest": cert["complete_grounding_digest"],
                                  "closure_digest": cdigest(expected)}:
            raise Reject("saturation_evidence_mismatch")

    def _evidence_for(self, lit: L, problem: Mapping[str, Any],
                      available: Mapping[str, Tuple[L, int]]) -> Optional[str]:
        for evidence, (candidate, _) in available.items():
            if candidate == lit:
                return evidence
        return None

    def _metrics(self, cert: Mapping[str, Any], problem: Mapping[str, Any], ground: List[Dict[str, Any]],
                 closure: set[L], iterations: int) -> None:
        m = cert["metrics"]
        expected: Dict[str, Any] = {
            "domain_size": len(problem["domain"]),
            "ground_rule_instances": len(ground),
            "derived_literals": len(closure) - len(problem["facts"]),
            "closure_size": len(closure), "closure_iterations": iterations,
            "proof_steps": len(cert["proof_steps"]),
            "certificate_bytes": len(cjson(cert).encode("utf-8")),
            "checker_ground_rules_examined": 0,
        }
        expected["predicate_arities"] = {f"{p}/{a}": len(problem["domain"]) ** a
                                          for p, a in problem["arities"].items()}
        by_vars: Dict[str, int] = {}
        for rule in problem["rules"]:
            key = str(len(rule.variables))
            by_vars[key] = by_vars.get(key, 0) + 1
        expected["variables_per_rule"] = by_vars
        for key, value in expected.items():
            if m.get(key) != value:
                raise Reject(f"metric_mismatch/{key}:expected_{value!r}:got_{m.get(key)!r}")
        if m.get("body_matches", -1) > m.get("body_binding_candidates", -2):
            raise Reject("metric_order/body_matches")
        if m.get("duplicate_derivations", -1) > m.get("body_binding_candidates", -2):
            raise Reject("metric_order/duplicate_derivations")
        if m.get("elapsed_cpu_seconds", -1) < 0 or m.get("peak_memory_bytes", -1) < 0:
            raise Reject("metric_order/environment_metrics")

    def _verified(self, cert: Mapping[str, Any], examined: int, iterations: int, reason: str) -> Dict[str, Any]:
        return {"verification_status": "verified", "reason": reason,
                "certificate_digest": cdigest(cert),
                "checker_ground_rules_examined": examined,
                "checker_closure_iterations": iterations}
