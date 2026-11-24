"""Coordinator-owned SLIC S1 proof kernel (slic-s0-v1).

Standard-library only. This module performs inference but NEVER verifies its own
answer and never reads benchmark labels. The independent checker is post-hoc.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import time
import tracemalloc
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

REASONER_VERSION = "slic-s0-v1"
ALGORITHM_VERSION = "naive-fixed-point-v1"
LIMIT_KEYS = {
    "max_ground_instances", "max_body_binding_candidates", "max_derivations",
    "max_closure_iterations", "max_certificate_bytes", "max_cpu_seconds",
    "max_peak_memory_bytes",
}


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


class SlicInputError(Exception):
    def __init__(self, status: str, reason: str, message: str):
        super().__init__(f"{status}/{reason}: {message}")
        self.status, self.reason = status, reason


class SlicResourceLimit(Exception):
    def __init__(self, counter: str, limit: Any):
        super().__init__(f"resource_limit/{counter}: {limit}")
        self.counter, self.limit = counter, limit


@dataclass(frozen=True)
class Term:
    kind: str
    name: str

    def as_json(self) -> Dict[str, str]:
        return {"c" if self.kind == "const" else "v": self.name}


@dataclass(frozen=True)
class Literal:
    negated: bool
    pred: str
    args: Tuple[Term, ...]

    def as_json(self) -> Dict[str, Any]:
        return {"neg": self.negated, "pred": self.pred,
                "args": [a.as_json() for a in self.args]}

    def variables(self) -> set[str]:
        return {a.name for a in self.args if a.kind == "var"}

    def constants(self) -> set[str]:
        return {a.name for a in self.args if a.kind == "const"}

    def complement(self) -> "Literal":
        return Literal(not self.negated, self.pred, self.args)

    def fact_id(self) -> str:
        return "fact_" + digest(self.as_json())


@dataclass(frozen=True)
class Rule:
    variables: Tuple[str, ...]
    body: Tuple[Literal, ...]
    head: Literal

    def as_json(self) -> Dict[str, Any]:
        body = sorted((x.as_json() for x in self.body), key=canonical)
        return {"vars": list(self.variables), "body": body, "head": self.head.as_json()}

    def rule_id(self) -> str:
        return "rule_" + digest(self.as_json())

    def ground_instance_count(self, domain_size: int) -> int:
        return domain_size ** len(self.variables)


@dataclass(frozen=True)
class Problem:
    facts: Tuple[Literal, ...]
    rules: Tuple[Rule, ...]
    query: Literal
    domain: Tuple[str, ...]
    predicate_arities: Tuple[Tuple[str, int], ...]

    def problem_json(self) -> Dict[str, Any]:
        return {
            "facts": sorted((f.as_json() for f in self.facts), key=canonical),
            "rules": sorted((r.as_json() for r in self.rules), key=canonical),
            "query": self.query.as_json(),
        }

    def problem_digest(self) -> str:
        return digest(self.problem_json())


class Parser:
    """Translate the accepted R1 fragment into SLIC semantic records."""
    def __init__(self):
        self.arities: Dict[str, int] = {}
        self.constants: set[str] = set()

    def parse(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any]) -> Problem:
        if not isinstance(premises, (list, tuple)):
            raise SlicInputError("malformed", "premises_not_a_list", "premises must be a list")
        ground_query = self.literal(query, set(), ground=True)
        facts: set[Literal] = set()
        rules: set[Rule] = set()
        for raw in premises:
            if not isinstance(raw, Mapping) or "node" not in raw:
                raise SlicInputError("malformed", "invalid_formula", "every premise needs a node tag")
            node = raw["node"]
            if node in {"atom", "not"}:
                facts.add(self.literal(raw, set(), ground=True))
            else:
                rules.add(self.rule(raw))
        if not self.constants:
            raise SlicInputError("unsupported", "empty_domain", "no constants occur in premises or query")
        domain = tuple(sorted(self.constants))
        # Validate query again after all arities have been collected.
        self.literal(query, set(), ground=True)
        return Problem(tuple(sorted(facts, key=lambda x: canonical(x.as_json()))),
                       tuple(sorted(rules, key=lambda x: canonical(x.as_json()))),
                       ground_query, domain, tuple(sorted(self.arities.items())))

    def rule(self, raw: Mapping[str, Any]) -> Rule:
        binders: List[str] = []
        current = raw
        while current.get("node") == "forall":
            name = current.get("var")
            if not isinstance(name, str) or not name:
                raise SlicInputError("malformed", "invalid_binder", "binder must be a nonempty string")
            if name in binders:
                raise SlicInputError("malformed", "shadowed_binder", name)
            binders.append(name)
            current = current.get("body", {})
        if current.get("node") != "implies":
            raise SlicInputError("unsupported", "non_rule_formula",
                                 "a non-fact premise must be a prenex implication")
        body = self.conjunction(current.get("left", {}), set(binders), ground=not binders)
        head = self.literal(current.get("right", {}), set(binders), ground=not binders)
        if not head.variables() <= set().union(*(b.variables() for b in body)):
            raise SlicInputError("malformed", "unsafe_rule", "every head variable must occur in the body")
        used = set().union(*(b.variables() for b in body)) | head.variables()
        for binder in binders:
            if binder not in used:
                raise SlicInputError("malformed", "vacuous_binder", binder)
        variables = tuple(sorted(used))
        # Flatten, sort and deduplicate the body for its canonical semantic identity.
        canonical_body = tuple(sorted(set(body), key=lambda x: canonical(x.as_json())))
        return Rule(variables, canonical_body, head)

    def conjunction(self, raw: Mapping[str, Any], bound: set[str], ground: bool) -> List[Literal]:
        if raw.get("node") == "and":
            return (self.conjunction(raw.get("left", {}), bound, ground)
                    + self.conjunction(raw.get("right", {}), bound, ground))
        return [self.literal(raw, bound, ground)]

    def literal(self, raw: Mapping[str, Any], bound: set[str], ground: bool) -> Literal:
        if not isinstance(raw, Mapping):
            raise SlicInputError("malformed", "invalid_literal", "literal must be an object")
        negated = False
        if raw.get("node") == "not":
            negated = True
            raw = raw.get("f", {})
            if raw.get("node") == "not":
                raise SlicInputError("unsupported", "negation_depth", "double negation is outside SLIC-1")
        if raw.get("node") != "atom":
            raise SlicInputError("unsupported", "non_literal", "expected an atom or directly negated atom")
        pred = raw.get("pred")
        args_raw = raw.get("args")
        if not isinstance(pred, str) or not pred or not isinstance(args_raw, list) or not args_raw:
            raise SlicInputError("malformed", "invalid_atom", "predicate and nonempty args are required")
        if len(args_raw) not in {1, 2}:
            raise SlicInputError("unsupported", "predicate_arity", f"{pred}/{len(args_raw)}")
        old = self.arities.setdefault(pred, len(args_raw))
        if old != len(args_raw):
            raise SlicInputError("malformed", "predicate_arity_mismatch", pred)
        args: List[Term] = []
        for value in args_raw:
            if not isinstance(value, Mapping) or value.get("node") not in {"const", "var"}:
                raise SlicInputError("unsupported", "function_term", "only const and var terms are accepted")
            kind = value["node"]
            name = value.get("name")
            if not isinstance(name, str) or not name:
                raise SlicInputError("malformed", "invalid_term", "term names must be nonempty strings")
            if kind == "var" and ground:
                raise SlicInputError("malformed", "free_variable", name)
            if kind == "var" and name not in bound:
                raise SlicInputError("malformed", "free_variable", name)
            if kind == "const":
                self.constants.add(name)
            args.append(Term(kind, name))
        return Literal(negated, pred, tuple(args))


def ground_literal(literal: Literal, substitution: Mapping[str, str]) -> Literal:
    args = tuple(Term("const", substitution[a.name]) if a.kind == "var" else a for a in literal.args)
    return Literal(literal.negated, literal.pred, args)


def ground_rule(rule: Rule, substitution: Mapping[str, str]) -> Dict[str, Any]:
    return {
        "rule_id": rule.rule_id(),
        "substitution": {k: substitution[k] for k in sorted(substitution)},
        "body": [ground_literal(x, substitution).as_json() for x in rule.body],
        "head": ground_literal(rule.head, substitution).as_json(),
    }


def literal_from_json(value: Mapping[str, Any]) -> Literal:
    args = tuple(Term("const" if "c" in a else "var", a.get("c", a.get("v"))) for a in value["args"])
    return Literal(bool(value["neg"]), value["pred"], args)


def semantic_certificate_view(certificate: Mapping[str, Any]) -> Dict[str, Any]:
    """Normalize only environment-dependent telemetry for deterministic comparison."""
    view = json.loads(canonical(certificate))
    metrics = view.get("metrics", {})
    metrics["elapsed_cpu_seconds"] = None
    metrics["peak_memory_bytes"] = None
    # The original byte count can vary with the width of those two telemetry
    # values. Recompute the normalized document's exact self-size as well.
    size = 0
    for _ in range(8):
        metrics["certificate_bytes"] = size
        actual = len(canonical(view).encode("utf-8"))
        if actual == size:
            break
        size = actual
    metrics["certificate_bytes"] = size
    return view


def semantic_certificate_digest(certificate: Mapping[str, Any]) -> str:
    return digest(semantic_certificate_view(certificate))


class NativeProofKernel:
    """Naive synchronous least-fixed-point engine with exact logical work counters."""

    def inspect(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any]) -> Dict[str, Any]:
        """Structural coverage only: parse, never derive or read a label."""
        try:
            problem = Parser().parse(premises, query)
            by_vars: Dict[str, int] = {}
            ground = 0
            for rule in problem.rules:
                key = str(len(rule.variables))
                by_vars[key] = by_vars.get(key, 0) + 1
                ground += rule.ground_instance_count(len(problem.domain))
            return {"execution_status": "complete", "domain_size": len(problem.domain),
                    "facts": len(problem.facts), "rules": len(problem.rules),
                    "variables_per_rule": by_vars, "ground_rule_instances": ground,
                    "problem_digest": problem.problem_digest()}
        except SlicInputError as exc:
            return {"execution_status": exc.status, "reason": exc.reason, "detail": str(exc)}

    def evaluate(self, premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any],
                 limits: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        started = time.process_time()
        tracemalloc.start()
        metrics: Dict[str, Any] = self._empty_metrics()
        try:
            limits = self._limits(limits)
            problem = Parser().parse(premises, query)
            ground, by_vars = self._ground(problem, limits)
            ground_digest = digest(ground)
            self._check_cpu(started, limits)
            result = self._closure(problem, ground, limits, metrics, started)
            certificate = self._certificate(problem, ground, ground_digest, result, metrics, by_vars)
            # Freeze telemetry BEFORE the size counter, so certificate_bytes is
            # the exact size of the final complete JSON document.
            _, peak = tracemalloc.get_traced_memory()
            certificate["metrics"]["peak_memory_bytes"] = int(peak)
            certificate["metrics"]["elapsed_cpu_seconds"] = time.process_time() - started
            # Make certificate_bytes exact despite its own decimal width changing.
            size = 0
            for _ in range(8):
                certificate["metrics"]["certificate_bytes"] = size
                actual = len(canonical(certificate).encode("utf-8"))
                if actual == size:
                    break
                size = actual
            certificate["metrics"]["certificate_bytes"] = size
            self._check_limit("max_certificate_bytes", size, limits)
            self._check_limit("max_peak_memory_bytes", int(peak), limits)
            self._check_cpu(started, limits)
            return certificate
        except SlicInputError as exc:
            return self._execution_result(exc.status, exc.reason, metrics, started, str(exc))
        except SlicResourceLimit as exc:
            return self._execution_result("resource_limit", exc.counter, metrics, started,
                                          f"limit={exc.limit}")
        finally:
            tracemalloc.stop()

    def _limits(self, limits: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
        unknown = set(limits or {}) - LIMIT_KEYS
        if unknown:
            raise SlicInputError("malformed", "invalid_limit", f"unknown limits {sorted(unknown)}")
        out = {k: None for k in LIMIT_KEYS}
        out.update(limits or {})
        for key, value in out.items():
            if value is not None and (not isinstance(value, (int, float)) or value < 0):
                raise SlicInputError("malformed", "invalid_limit", f"{key}={value!r}")
        return out

    def _empty_metrics(self) -> Dict[str, Any]:
        return {"domain_size": 0, "predicate_arities": {}, "variables_per_rule": {},
                "ground_rule_instances": 0, "body_binding_candidates": 0, "body_matches": 0,
                "derived_literals": 0, "duplicate_derivations": 0, "closure_iterations": 0,
                "closure_size": 0, "proof_steps": 0, "certificate_bytes": 0,
                "checker_ground_rules_examined": 0, "elapsed_cpu_seconds": 0.0,
                "peak_memory_bytes": 0}

    def _execution_result(self, status: str, reason: str, metrics: Dict[str, Any],
                          started: float, detail: str) -> Dict[str, Any]:
        _, peak = tracemalloc.get_traced_memory()
        metrics["peak_memory_bytes"] = int(peak)
        metrics["elapsed_cpu_seconds"] = time.process_time() - started
        return {"schema": "slic-certificate-v1", "reasoner_version": REASONER_VERSION,
                "algorithm_version": ALGORITHM_VERSION, "judgment": None,
                "execution_status": status, "verification_status": "unverified",
                "reason": reason, "detail": detail, "metrics": metrics}

    def _check_limit(self, name: str, value: Any, limits: Mapping[str, Any]) -> None:
        if limits.get(name) is not None and value > limits[name]:
            raise SlicResourceLimit(name, limits[name])

    def _check_cpu(self, started: float, limits: Mapping[str, Any]) -> None:
        if limits.get("max_cpu_seconds") is not None:
            elapsed = time.process_time() - started
            if elapsed >= limits["max_cpu_seconds"]:
                raise SlicResourceLimit("max_cpu_seconds", limits["max_cpu_seconds"])

    def _ground(self, problem: Problem, limits: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        grounded: List[Dict[str, Any]] = []
        by_vars: Dict[str, int] = {}
        for rule in problem.rules:
            key = len(rule.variables)
            by_vars[str(key)] = by_vars.get(str(key), 0) + 1
            for values in itertools.product(problem.domain, repeat=len(rule.variables)):
                substitution = dict(zip(rule.variables, values))
                grounded.append(ground_rule(rule, substitution))
                if (limits.get("max_ground_instances") is not None
                        and len(grounded) > limits["max_ground_instances"]):
                    raise SlicResourceLimit("max_ground_instances", limits["max_ground_instances"])
        grounded.sort(key=lambda g: canonical(g))
        return grounded, by_vars

    def _closure(self, problem: Problem, ground: List[Dict[str, Any]], limits: Mapping[str, Any],
                 metrics: Dict[str, Any], started: float) -> Dict[str, Any]:
        closure = set(problem.facts)
        ranks = {fact: 0 for fact in problem.facts}
        evidence: Dict[Literal, str] = {fact: fact.fact_id() for fact in problem.facts}
        steps: Dict[Literal, Dict[str, Any]] = {}
        metrics.update({"domain_size": len(problem.domain),
                        "predicate_arities": {f"{p}/{a}": len(problem.domain) ** a
                                              for p, a in problem.predicate_arities},
                        "ground_rule_instances": len(ground)})
        while True:
            metrics["closure_iterations"] += 1
            self._check_limit("max_closure_iterations", metrics["closure_iterations"], limits)
            self._check_cpu(started, limits)
            new: Dict[Literal, Dict[str, Any]] = {}
            new_ranks: Dict[Literal, int] = {}
            for grounded in ground:
                metrics["body_binding_candidates"] += 1
                self._check_limit("max_body_binding_candidates", metrics["body_binding_candidates"], limits)
                body = tuple(literal_from_json(x) for x in grounded["body"])
                if not all(x in closure for x in body):
                    continue
                head = literal_from_json(grounded["head"])
                if head in closure or head in new:
                    # The body matched but produced no NEW literal. Count this
                    # as a duplicate derivation, not as a successful derivation.
                    metrics["duplicate_derivations"] += 1
                    continue
                metrics["body_matches"] += 1
                self._check_limit("max_derivations", metrics["body_matches"], limits)
                rank = 1 + max(ranks[x] for x in body)
                body_records = [{"literal": x.as_json(), "evidence": evidence[x], "rank": ranks[x]}
                                for x in body]
                step_body = {"rule_id": grounded["rule_id"],
                             "substitution": grounded["substitution"],
                             "body": body_records, "head": head.as_json(), "rank": rank}
                step = dict(step_body)
                step["step_id"] = "step_" + digest(step_body)
                previous = new.get(head)
                if previous is None or canonical(step) < canonical(previous):
                    new[head] = step
                    new_ranks[head] = rank
            if not new:
                break
            for head in sorted(new, key=lambda x: canonical(x.as_json())):
                closure.add(head)
                ranks[head] = new_ranks[head]
                evidence[head] = new[head]["step_id"]
                steps[head] = new[head]
        metrics["derived_literals"] = len(steps)
        metrics["proof_steps"] = len(steps)
        metrics["closure_size"] = len(closure)
        return {"closure": closure, "ranks": ranks, "evidence": evidence, "steps": steps}

    def _certificate(self, problem: Problem, ground: List[Dict[str, Any]], ground_digest: str,
                     result: Dict[str, Any], metrics: Dict[str, Any],
                     by_vars: Dict[str, int]) -> Dict[str, Any]:
        closure, steps = result["closure"], result["steps"]
        query = problem.query
        complement = query.complement()
        q_in, c_in = query in closure, complement in closure
        judgment = "Conflict" if q_in and c_in else "True" if q_in else "False" if c_in else "Uncertain"
        metrics["variables_per_rule"] = by_vars
        closure_json = sorted((x.as_json() for x in closure), key=canonical)
        closure_digest = digest(closure_json)
        ordered_steps = sorted(steps.values(), key=lambda s: (s["rank"], s["step_id"]))
        per_rule_counts: Dict[str, int] = {}
        for g in ground:
            per_rule_counts[g["rule_id"]] = per_rule_counts.get(g["rule_id"], 0) + 1
        return {
            "schema": "slic-certificate-v1",
            "reasoner_version": REASONER_VERSION,
            "algorithm_version": ALGORITHM_VERSION,
            "problem": {**problem.problem_json(), "problem_digest": problem.problem_digest()},
            "domain": {"constants": list(problem.domain), "domain_digest": digest(list(problem.domain))},
            "judgment": judgment,
            "execution_status": "complete",
            "verification_status": "unverified",
            "facts": [{"fact_id": f.fact_id(), "literal": f.as_json(), "rank": 0}
                      for f in problem.facts],
            "rules": [{"rule_id": r.rule_id(), "rule": r.as_json(),
                       "ground_instance_count": per_rule_counts.get(r.rule_id(), 0)}
                      for r in problem.rules],
            "complete_grounding_digest": ground_digest,
            "proof_steps": ordered_steps,
            "decision_proofs": {"query": result["evidence"].get(query),
                                "complement": result["evidence"].get(complement)},
            "closure": {"literals": closure_json, "closure_digest": closure_digest},
            "saturation": {"checked": True, "complete_grounding_digest": ground_digest,
                           "closure_digest": closure_digest},
            "metrics": metrics,
        }
