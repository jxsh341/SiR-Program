"""SLIC-R2 harness: diagnostic runner, constructed suite, repeatability, freeze.

Additive. It imports the S1 kernel, the S2 checker and the R1 harness; it
modifies none of them.

INC-2 is fixed here: the R1 runner copied two cost counters under metric names
the certificate does not use (`n_derivations`, `n_ground_instances`). This
runner records the certificate's ACTUAL metric names -- `derived_literals`,
`proof_steps`, `ground_rule_instances`, `body_matches`,
`body_binding_candidates`, `closure_iterations`, `closure_size` -- so the
cost-vs-complexity axis is measurable again.

Nothing in this module reads a benchmark label. The diagnostic POPULATION is
selected by the protocol generator (which may read the R1 frozen answers and
labels, because selecting the failing set IS the definition of the study); the
diagnostic RUN itself is label-free.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))
if str(SIR / "prototypes/reasoning") not in sys.path:
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r1_harness as R1
import slic_r2_diagnostics as D

R1_PROTOCOL_DIR = SIR / "results/slic_r1_protocol"
R1_RUN_DIR = SIR / "results/slic_r1_run"

SCHEMA_DIAGNOSTICS = "slic-r2-diagnostics-v1"
SCHEMA_PROTOCOL = "slic-r2-preregistration-v1"
SCHEMA_MANIFEST = "slic-r2-unit-manifest-v1"

# The certificate metric names, verbatim from the kernel.
METRIC_NAMES = ("domain_size", "ground_rule_instances", "body_binding_candidates",
                "body_matches", "derived_literals", "duplicate_derivations",
                "closure_iterations", "closure_size", "proof_steps",
                "certificate_bytes", "elapsed_cpu_seconds", "peak_memory_bytes")


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# --------------------------------------------------------------- the runner
def run_diagnostic(unit: Mapping[str, Any], limits: Mapping[str, Any]) -> Dict[str, Any]:
    """Run one unit through the production path and analyse the outcome.

    The kernel's certificate is captured whole, so the analysis is post-hoc on
    exactly the artefact that was independently verified.
    """
    from src.m1.coordinator import Coordinator
    from src.m1.environment import GridFetchEnv
    from src.m1.slic.integration import SLICIntegration
    from src.m1.slic.port import LogicalProblem

    coordinator = Coordinator(env=GridFetchEnv(seed=0), working_memory=None,
                              associative_memory=None)
    integration = SLICIntegration(coordinator)
    problem = LogicalProblem(problem_id=unit["id"], premises=tuple(unit["premises"]),
                              query=dict(unit["query"]), limits=dict(limits))
    record: Dict[str, Any] = {
        "id": unit["id"], "stratum": unit.get("stratum"), "family": unit.get("family"),
        "depth": unit.get("depth"), "role": unit.get("role"),
        "answer": None, "judgment": None, "classification": "INTEGRATION_ERROR",
        "reason_code": None, "execution_status": None, "verification_status": None,
        "certificate_digest": None, "semantic_certificate_digest": None,
        "promotion_digest": None, "cause": None, "analysis": None,
        "soundness": None, "metrics": {}, "journal_kinds": None,
        "trusted_state_entries": None, "expected_judgment": unit.get("expected_judgment"),
    }
    try:
        outcome = integration.reason_logical(problem)
    except Exception as exc:  # pragma: no cover - defensive
        record.update(classification="INTEGRATION_ERROR", reason_code=type(exc).__name__,
                      reason=str(exc))
        return record

    decision = outcome.decision
    certificate = dict(outcome.candidate.certificate) if outcome.candidate else {}
    analysis = D.analyze_failure(certificate) if certificate else None
    record.update({
        "journal_kinds": [e.kind for e in coordinator.journal.entries],
        "trusted_state_entries": len(integration.logical_state.entries),
        "reason_code": decision.reason_code,
        "execution_status": outcome.candidate.execution_status if outcome.candidate else None,
        "verification_status": (outcome.verification.verification_status
                                 if outcome.verification else None),
        "certificate_digest": decision.certificate_digest,
        "semantic_certificate_digest": decision.semantic_certificate_digest,
        "promotion_digest": decision.promotion_digest,
        "cause": analysis.get("cause") if analysis else None,
        "analysis": analysis,
        "saturation_checked": certificate.get("saturation", {}).get("checked"),
        "limit_counter": certificate.get("reason") if record["execution_status"] != "complete" else None,
        "soundness": D.soundness_checks(certificate, analysis) if analysis else None,
        "metrics": {key: certificate.get("metrics", {}).get(key) for key in METRIC_NAMES},
    })
    if outcome.promoted:
        record.update(classification="PROMOTED", answer=outcome.judgment,
                      judgment=outcome.judgment)
    else:
        status = record["execution_status"]
        record["classification"] = ("STRUCTURAL_REFUSAL" if status in {"unsupported", "malformed"}
                                    else "RESOURCE_LIMIT" if status == "resource_limit"
                                    else "INTEGRATION_REFUSAL" if status == "complete"
                                    else "INTEGRATION_ERROR")
    return record


# --------------------------------------------------- the constructed suite
def _atom(pred: str, *args: str) -> Dict[str, Any]:
    return {"node": "atom", "pred": pred,
            "args": [{"node": "const", "name": a} for a in args]}


def _var_atom(pred: str, *args: str) -> Dict[str, Any]:
    return {"node": "atom", "pred": pred,
            "args": [{"node": "var", "name": a} for a in args]}


def _neg(node: Dict[str, Any]) -> Dict[str, Any]:
    return {"node": "not", "f": node}


def _conj(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    return {"node": "and", "left": left, "right": right}


def _rule(variables: Sequence[str], body: Dict[str, Any], head: Dict[str, Any]) -> Dict[str, Any]:
    out = {"node": "implies", "left": body, "right": head}
    for name in reversed(list(variables)):
        out = {"node": "forall", "var": name, "body": out}
    return out


def _transitive(pred: str) -> Dict[str, Any]:
    return _rule(["x", "y", "z"], _conj(_var_atom(pred, "x", "y"), _var_atom(pred, "y", "z")),
                 _var_atom(pred, "x", "z"))


def constructed_suite() -> List[Dict[str, Any]]:
    """Constructed recursion cases whose answers are known BY CONSTRUCTION.

    These are not dataset units and carry no dataset label. They are a
    constructed suite, not a benchmark: they probe recursion semantics
    (termination, closure, complement, open-world absence, local conflict)
    where no benchmark recursion family exists.
    """
    cases: List[Dict[str, Any]] = []
    # 1. transitive closure over a chain of length 2..6 -> True
    for length in range(2, 7):
        names = [f"n{i}" for i in range(length + 1)]
        facts = [_atom("edge", names[i], names[i + 1]) for i in range(length)]
        cases.append({
            "id": f"suite/transitive_chain_{length}",
            "family": "transitive_chain", "description": f"transitive chain of {length} edges",
            "premises": facts + [_transitive("edge")],
            "query": _atom("edge", names[0], names[-1]), "expected_judgment": "True"})
    # 2. transitive closure over a cycle -> True, must terminate
    cases.append({
        "id": "suite/transitive_cycle", "family": "transitive_cycle",
        "description": "transitive closure over a 3-cycle",
        "premises": [_atom("edge", "a", "b"), _atom("edge", "b", "c"), _atom("edge", "c", "a"),
                     _transitive("edge")],
        "query": _atom("edge", "a", "c"), "expected_judgment": "True"})
    # 3. mutual recursion with a base case -> True
    cases.append({
        "id": "suite/mutual_with_base", "family": "mutual_recursion",
        "description": "mutual recursion with a base case",
        "premises": [_atom("p", "a"),
                     _rule(["x"], _var_atom("p", "x"), _var_atom("q", "x")),
                     _rule(["x"], _var_atom("q", "x"), _var_atom("p", "x"))],
        "query": _atom("q", "a"), "expected_judgment": "True"})
    # 4. mutual recursion without a base case -> Uncertain
    cases.append({
        "id": "suite/mutual_without_base", "family": "mutual_recursion",
        "description": "mutual recursion with no base case",
        "premises": [_rule(["x"], _var_atom("p", "x"), _var_atom("q", "x")),
                     _rule(["x"], _var_atom("q", "x"), _var_atom("p", "x"))],
        "query": _atom("p", "a"), "expected_judgment": "Uncertain"})
    # 5. complement derivation -> False
    cases.append({
        "id": "suite/complement_false", "family": "complement",
        "description": "a derivable complement yields False",
        "premises": [_atom("p", "a"), _rule(["x"], _var_atom("p", "x"), _neg(_var_atom("q", "x")))],
        "query": _atom("q", "a"), "expected_judgment": "False"})
    # 6. explicit negation both ways -> Conflict
    cases.append({
        "id": "suite/conflict", "family": "conflict",
        "description": "a literal and its complement both stated",
        "premises": [_atom("p", "a"), _neg(_atom("p", "a"))],
        "query": _atom("p", "a"), "expected_judgment": "Conflict"})
    # 7. open-world absence -> Uncertain (never False)
    cases.append({
        "id": "suite/open_world_absence", "family": "open_world",
        "description": "absence of evidence must not become falsity",
        "premises": [_atom("q", "a"), _rule(["x"], _var_atom("p", "x"), _neg(_var_atom("q", "x")))],
        "query": _atom("p", "a"), "expected_judgment": "Uncertain"})
    # 8. self-loop -> Uncertain, terminates
    cases.append({
        "id": "suite/self_loop", "family": "self_loop",
        "description": "self-referential rule must terminate without deriving anything",
        "premises": [_rule(["x"], _var_atom("p", "x"), _var_atom("p", "x"))],
        "query": _atom("p", "a"), "expected_judgment": "Uncertain"})
    # 9. conjunctive body with one missing conjunct -> Uncertain
    cases.append({
        "id": "suite/conjunct_missing", "family": "conjunction",
        "description": "a conjunctive body with an underivable conjunct",
        "premises": [_atom("r", "a"), _atom("s", "b"),
                     _rule(["x"], _conj(_var_atom("r", "x"), _var_atom("s", "x")),
                           _var_atom("t", "x"))],
        "query": _atom("t", "a"), "expected_judgment": "Uncertain"})
    # 10. conjunctive body fully satisfied -> True
    cases.append({
        "id": "suite/conjunct_satisfied", "family": "conjunction",
        "description": "a conjunctive body with every conjunct satisfied",
        "premises": [_atom("r", "a"), _atom("s", "a"),
                     _rule(["x"], _conj(_var_atom("r", "x"), _var_atom("s", "x")),
                           _var_atom("t", "x"))],
        "query": _atom("t", "a"), "expected_judgment": "True"})
    # 11. two-step recursion (needs a derived intermediate) -> True
    cases.append({
        "id": "suite/two_step", "family": "depth_chain",
        "description": "a conclusion two rule applications deep",
        "premises": [_atom("base", "a"),
                     _rule(["x"], _var_atom("base", "x"), _var_atom("mid", "x")),
                     _rule(["x"], _var_atom("mid", "x"), _var_atom("top", "x"))],
        "query": _atom("top", "a"), "expected_judgment": "True"})
    # 12. three-step recursion with a missing link -> Uncertain
    cases.append({
        "id": "suite/three_step_broken", "family": "depth_chain",
        "description": "a three-step chain with an unsatisfied middle link",
        "premises": [_atom("base", "a"),
                     _rule(["x"], _var_atom("base", "x"), _var_atom("mid", "x")),
                     _rule(["x"], _var_atom("top", "x"), _var_atom("finish", "x"))],
        "query": _atom("finish", "a"), "expected_judgment": "Uncertain"})
    return cases


# ---------------------------------------------------------------- freezing
def freeze_records(records: Sequence[Mapping[str, Any]], path: Path, arm: str) -> str:
    payload = {
        "schema": SCHEMA_DIAGNOSTICS,
        "protocol_version": "slic-r2-v1",
        "arm": arm,
        "answers": sorted([dict(r) for r in records], key=lambda r: r["id"]),
    }
    payload["answers_sha256"] = digest(payload["answers"])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return file_sha256(path)


# ------------------------------------------------------- the R2 authorization
R2_AUTHORIZATION_FIELDS = ("prereg_sha256", "manifest_sha256", "suite_sha256",
                            "executor_sha256", "harness_sha256", "diagnostics_sha256",
                            "unit_id_set_sha256", "population_sha256")


def verify_r2_authorization(record: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """Refuse unless EVERY R2-bound digest and count matches.

    This is deliberately its own verifier, not the R1 one: the R1 verifier
    checks an R1 field list, and reusing it here would silently skip the R2
    fields (suite, diagnostics module, population digest) and crash instead of
    refusing.
    """
    if not isinstance(record, Mapping):
        raise R1.AuthorizationRefused("record_present", "authorization record is not an object")
    if record.get("protocol_version") != expected["protocol_version"]:
        raise R1.AuthorizationRefused("protocol_version",
                                       f"record={record.get('protocol_version')} "
                                       f"expected={expected['protocol_version']}")
    if record.get("experiment_execution_authorized") is not True:
        raise R1.AuthorizationRefused("execution_authorized",
                                       f"experiment_execution_authorized="
                                       f"{record.get('experiment_execution_authorized')!r}")
    for field in R2_AUTHORIZATION_FIELDS:
        if record.get(field) != expected[field]:
            raise R1.AuthorizationRefused(field, f"record={record.get(field)!r} "
                                                  f"expected={expected[field]!r}")
    if record.get("n_units") != expected["n_units"]:
        raise R1.AuthorizationRefused("n_units", f"record={record.get('n_units')} "
                                                  f"expected={expected['n_units']}")
    if record.get("scope") != expected["scope"]:
        raise R1.AuthorizationRefused("scope", f"record={record.get('scope')!r} "
                                                f"expected={expected['scope']!r}")
