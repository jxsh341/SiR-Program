"""SLIC-R1 capability evaluation: shared protocol module.

ONE module holds the protocol logic so the generator, the executor, the
scorer and the validator cannot drift into two protocols.

Design rules enforced here:

* The population is defined by an INDEPENDENT, specification-driven fragment
  screen (mirrors the accepted S0 fragment), not by the kernel under test.
* Labels are NEVER touched by the unit builder, the runner or the freezer.
  Label access lives in a separate module that the production inference phase
  does not import; this module contains no label-bearing path at all.
* Every unit outcome is CLASSIFIED by cause, so a capability measurement can
  be separated from an integration failure.
* Nothing is timestamped: every artefact is byte-reproducible.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

PROTOCOL_VERSION = "slic-r1-v1"
SCHEMA_PROTOCOL = "slic-r1-preregistration-v1"
SCHEMA_MANIFEST = "slic-r1-unit-manifest-v1"
SCHEMA_ANSWERS = "slic-r1-answers-v1"

SIR = Path("C:/Users/user/SIR program")
RECON = Path("C:/Users/user/recon")

# ------------------------------------------------------------------ sources
PW_ENCODED = RECON / "encoded/proofwriter_encoded.jsonl"
FO_ENCODED = RECON / "encoded/folio_encoded.jsonl"
# NOTE: this module must never open a label-bearing file. The dataset metadata
# (which also carries labels) is read ONLY by `slic_r1_prepare`, during protocol
# generation. The label files themselves are read ONLY by `slic_r1_labels`.

# ------------------------------------------------------------- fragment spec
# The accepted S0 fragment: finite, function-free, open-world, explicit
# negation. FOLIO's or/xor/exists/iff are OUTSIDE SLIC-1 by S0 section 1 and
# MUST NOT be approximated into it.
ALLOWED_NODES = {"atom", "const", "var", "forall", "implies", "and", "not"}
KNOWN_OUTSIDE_NODES = {"or", "xor", "iff", "exists", "eq", "neq", "implies2",
                        "func", "plus", "times", "distinct"}
LITERAL_NODES = {"atom"}
JUDGMENTS = ("True", "False", "Uncertain", "Conflict")

STRATA = ("PW-D0", "PW-D1", "PW-D2", "PW-D3", "PW-D4", "PW-D5", "FOLIO")
DEVELOPMENT_FAMILIES = ("AttNeg", "RelNeg")
HELD_OUT_FAMILIES = ("AttNoneg", "RelNoneg")


# ------------------------------------------------------------------ digests
def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    out = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


# --------------------------------------------------------------- the screen
def _atom_ok(node: Any) -> Tuple[bool, Optional[str]]:
    """An atom needs a predicate and 1-2 const/var arguments (SLIC-1 arity)."""
    if not isinstance(node, Mapping):
        return False, "not_a_mapping"
    pred = node.get("pred")
    args = node.get("args")
    if not isinstance(pred, str) or not pred:
        return False, "invalid_predicate"
    if not isinstance(args, list) or not args:
        return False, "predicate_without_arguments"
    if len(args) > 2:
        return False, f"predicate_arity:{len(args)}"
    for argument in args:
        if not isinstance(argument, Mapping) or argument.get("node") not in {"const", "var"}:
            return False, "function_term"
    return True, None


def _literal_ok(node: Any) -> Tuple[bool, Optional[str]]:
    """A literal is an atom, or an explicit negation of an atom (key `f`)."""
    if not isinstance(node, Mapping):
        return False, "not_a_mapping"
    kind = node.get("node")
    if kind == "atom":
        return _atom_ok(node)
    if kind == "not":
        child = node.get("f")
        if not isinstance(child, Mapping):
            return False, "negation_without_child"
        if child.get("node") == "not":
            return False, "double_negation"
        if child.get("node") != "atom":
            return False, f"negated_non_atom:{child.get('node')}"
        return _atom_ok(child)
    return False, f"not_a_literal:{kind}"


def _conjunct_ok(node: Any) -> Tuple[bool, Optional[str]]:
    """A rule body is a conjunction of literals (nested `and` allowed)."""
    if not isinstance(node, Mapping):
        return False, "not_a_mapping"
    kind = node.get("node")
    if kind == "and":
        ok_left, why_left = _conjunct_ok(node.get("left"))
        ok_right, why_right = _conjunct_ok(node.get("right"))
        if ok_left and ok_right:
            return True, None
        return False, why_left or why_right
    return _literal_ok(node)


def _premise_ok(node: Any) -> Tuple[bool, Optional[str]]:
    """A premise is a fact, or a prenex implication (forall* -> implies)."""
    if not isinstance(node, Mapping):
        return False, "not_a_mapping"
    current = node
    while isinstance(current, Mapping) and current.get("node") == "forall":
        binder = current.get("var")
        if not isinstance(binder, str) or not binder:
            return False, "invalid_binder"
        body = current.get("body")
        if not isinstance(body, Mapping):
            return False, "forall_without_body"
        current = body
    kind = current.get("node")
    if kind in {"atom", "not"}:
        return _literal_ok(current)
    if kind == "implies":
        ok_body, why_body = _conjunct_ok(current.get("left"))
        if not ok_body:
            return False, f"body:{why_body}"
        ok_head, why_head = _literal_ok(current.get("right"))
        if not ok_head:
            return False, f"head:{why_head}"
        return True, None
    if kind == "and":
        return False, "non_rule_conjunction"
    if kind in KNOWN_OUTSIDE_NODES:
        return False, f"construct_not_in_fragment:{kind}"
    return False, f"construct_not_in_fragment:{kind}"


def screen_unit(premises: Sequence[Mapping[str, Any]], query: Mapping[str, Any]) -> List[str]:
    """Return the exclusion reasons for a unit; empty list means IN FRAGMENT.

    This is an independent, specification-driven screen. It does not call the
    kernel, and it never sees a label.
    """
    reasons: List[str] = []
    for index, premise in enumerate(premises):
        ok, why = _premise_ok(premise)
        if not ok:
            reasons.append(f"premise[{index}]:{why}")
    ok, why = _literal_ok(query)
    if not ok:
        reasons.append(f"conclusion:{why}")
    return reasons


# ------------------------------------------------------------ unit building
def build_units_from_manifest(manifest_units: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Rebuild the population from the ENCODED SOURCES plus the frozen manifest.

    Reads only the label-free encoded files. The manifest supplies the stratum,
    family, depth and the expected problem digest for every authorized unit;
    a mismatch is fatal, so a changed source cannot slip into a run.
    """
    manifest_by_id = {m["id"]: m for m in manifest_units}
    units: List[Dict[str, Any]] = []
    for encoded in read_jsonl(PW_ENCODED):
        entry = manifest_by_id.get(encoded["id"])
        if entry is None:
            continue
        premises = [p["formula"] for p in encoded["premises"]]
        query = encoded["conclusion"]["formula"]
        actual = digest({"premises": premises, "query": query})
        if actual != entry["problem_sha256"]:
            raise PopulationRefused("problem_digest_mismatch",
                                    f"{encoded['id']} source={actual} "
                                    f"manifest={entry['problem_sha256']}")
        units.append({"id": encoded["id"], "stratum": entry["stratum"],
                      "suite": entry["suite"], "family": entry["family"],
                      "depth": entry["depth"], "premises": premises, "query": query,
                      "in_fragment": entry["in_fragment"],
                      "screen_reasons": entry["screen_reasons"],
                      "encoded_sha256": encoded["sha256"]})
    for encoded in read_jsonl(FO_ENCODED):
        entry = manifest_by_id.get(encoded["id"])
        if entry is None:
            continue
        premises = [p["formula"] for p in encoded["premises"]]
        query = encoded["conclusion"]["formula"]
        actual = digest({"premises": premises, "query": query})
        if actual != entry["problem_sha256"]:
            raise PopulationRefused("problem_digest_mismatch",
                                    f"{encoded['id']} source={actual} "
                                    f"manifest={entry['problem_sha256']}")
        units.append({"id": encoded["id"], "stratum": entry["stratum"],
                      "suite": entry["suite"], "family": entry["family"],
                      "depth": entry["depth"], "premises": premises, "query": query,
                      "in_fragment": entry["in_fragment"],
                      "screen_reasons": entry["screen_reasons"],
                      "encoded_sha256": encoded["sha256"]})
    return units


def unit_manifest_view(unit: Mapping[str, Any]) -> Dict[str, Any]:
    """The label-free projection that goes into the frozen manifest."""
    return {
        "id": unit["id"], "stratum": unit["stratum"], "suite": unit["suite"],
        "family": unit["family"], "depth": unit["depth"],
        "in_fragment": unit["in_fragment"], "screen_reasons": unit["screen_reasons"],
        "problem_sha256": digest({"premises": unit["premises"], "query": unit["query"]}),
        "n_premises": len(unit["premises"]),
    }


# ----------------------------------------------------------------- runners
def run_unit(unit: Mapping[str, Any], limits: Mapping[str, Any]) -> Dict[str, Any]:
    """Run one unit through the S4 integration and classify the outcome BY CAUSE.

    The classification separates a capability measurement from an integration
    failure, which is the reviewer's explicit requirement.
    """
    import sys
    if str(SIR) not in sys.path:
        sys.path.insert(0, str(SIR))
    from src.m1.coordinator import Coordinator
    from src.m1.environment import GridFetchEnv
    from src.m1.slic.integration import SLICIntegration
    from src.m1.slic.kernel import SlicInputError, SlicResourceLimit
    from src.m1.slic.port import LogicalProblem

    coordinator = Coordinator(env=GridFetchEnv(seed=0), working_memory=None,
                              associative_memory=None)
    integration = SLICIntegration(coordinator)
    problem = LogicalProblem(problem_id=unit["id"], premises=tuple(unit["premises"]),
                              query=dict(unit["query"]), limits=dict(limits))
    record: Dict[str, Any] = {
        "id": unit["id"], "stratum": unit["stratum"], "suite": unit["suite"],
        "family": unit["family"], "depth": unit["depth"],
        "answer": None, "judgment": None, "candidate_judgment": None,
        "classification": "INTEGRATION_ERROR", "reason_code": None, "reason": None,
        "verification_status": None, "execution_status": None, "certificate_digest": None,
        "semantic_certificate_digest": None, "promotion_digest": None,
        "n_derivations": None, "ground_instances": None, "elapsed_cpu_seconds": None,
        "certificate_bytes": None, "journal_kinds": None, "trusted_state_entries": None,
    }
    try:
        outcome = integration.reason_logical(problem)
    except SlicResourceLimit as exc:
        record.update(classification="RESOURCE_LIMIT", reason_code=f"resource_limit:{exc.counter}",
                      reason=str(exc))
        record["journal_kinds"] = [e.kind for e in coordinator.journal.entries]
        return record
    except SlicInputError as exc:
        record.update(classification="STRUCTURAL_REFUSAL", reason_code=f"{exc.status}:{exc.reason}",
                      reason=str(exc))
        record["journal_kinds"] = [e.kind for e in coordinator.journal.entries]
        return record
    except Exception as exc:  # pragma: no cover - defensive
        record.update(classification="INTEGRATION_ERROR", reason_code=type(exc).__name__,
                      reason=str(exc))
        record["journal_kinds"] = [e.kind for e in coordinator.journal.entries]
        return record

    decision = outcome.decision
    execution_status = (outcome.candidate.execution_status if outcome.candidate else "execution_failure")
    record["execution_status"] = execution_status
    record["journal_kinds"] = [e.kind for e in coordinator.journal.entries]
    record["trusted_state_entries"] = len(integration.logical_state.entries)
    record["reason_code"] = decision.reason_code
    record["candidate_judgment"] = decision.candidate_judgment
    record["verification_status"] = (outcome.verification.verification_status
                                     if outcome.verification else None)
    record["certificate_digest"] = decision.certificate_digest
    record["semantic_certificate_digest"] = decision.semantic_certificate_digest
    record["promotion_digest"] = decision.promotion_digest
    if outcome.promoted:
        record.update(classification="PROMOTED", answer=outcome.judgment, judgment=outcome.judgment)
        certificate = outcome.candidate.certificate if outcome.candidate else {}
        metrics = certificate.get("metrics", {}) if isinstance(certificate, Mapping) else {}
        record["n_derivations"] = metrics.get("n_derivations")
        record["ground_instances"] = metrics.get("n_ground_instances")
        record["elapsed_cpu_seconds"] = metrics.get("elapsed_cpu_seconds")
        record["certificate_bytes"] = metrics.get("certificate_bytes")
    else:
        if execution_status in {"unsupported", "malformed"}:
            record.update(classification="STRUCTURAL_REFUSAL")
        elif execution_status == "resource_limit":
            record.update(classification="RESOURCE_LIMIT")
        elif execution_status == "complete":
            record.update(classification="INTEGRATION_REFUSAL")
        else:
            record.update(classification="INTEGRATION_ERROR")
    return record


def run_null_uncertain(unit: Mapping[str, Any]) -> Dict[str, Any]:
    """The uninformed null arm: always Uncertain, through the same answer shape."""
    return {
        "id": unit["id"], "stratum": unit["stratum"], "suite": unit["suite"],
        "family": unit["family"], "depth": unit["depth"],
        "answer": "Uncertain", "judgment": "Uncertain", "candidate_judgment": None,
        "classification": "NULL_ARM", "reason_code": None, "reason": None,
        "verification_status": None, "execution_status": None, "certificate_digest": None,
        "semantic_certificate_digest": None, "promotion_digest": None,
        "n_derivations": None, "ground_instances": None, "elapsed_cpu_seconds": None,
        "certificate_bytes": None, "journal_kinds": None, "trusted_state_entries": None,
    }


# ----------------------------------------------------------------- freezing
def freeze_answers(records: Sequence[Mapping[str, Any]], path: Path) -> str:
    """Write the frozen answer file and return its sha256.

    No label is read before this point in the production path.
    """
    payload = {
        "schema": SCHEMA_ANSWERS,
        "protocol_version": PROTOCOL_VERSION,
        "arm": records[0].get("arm", "slic") if records else "slic",
        "answers": sorted([dict(r) for r in records], key=lambda r: r["id"]),
    }
    payload["answers_sha256"] = digest(payload["answers"])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return file_sha256(path)


def verify_freeze(path: Path, expected_sha256: str) -> bool:
    return file_sha256(Path(path)) == expected_sha256


# ------------------------------------------------------------ refusal gates
class AuthorizationRefused(Exception):
    """Raised when an authorization record does not match the frozen package."""

    def __init__(self, check: str, detail: str):
        super().__init__(f"{check}: {detail}")
        self.check = check
        self.detail = detail


class PopulationRefused(Exception):
    """Raised when the rebuilt population is not exactly the authorized set."""

    def __init__(self, check: str, detail: str):
        super().__init__(f"{check}: {detail}")
        self.check = check
        self.detail = detail


def verify_authorization(record: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """Refuse unless EVERY bound digest and count matches.

    `expected` carries the digests of the frozen package plus the identity of
    the executor, so an authorization can never be replayed against a changed
    artefact.
    """
    if not isinstance(record, Mapping):
        raise AuthorizationRefused("record_present", "authorization record is not an object")
    if record.get("protocol_version") != expected["protocol_version"]:
        raise AuthorizationRefused("protocol_version",
                                   f"record={record.get('protocol_version')} "
                                   f"expected={expected['protocol_version']}")
    if record.get("experiment_execution_authorized") is not True:
        raise AuthorizationRefused("execution_authorized",
                                   f"experiment_execution_authorized="
                                   f"{record.get('experiment_execution_authorized')!r}")
    for field in ("prereg_sha256", "manifest_sha256", "probe_sha256", "executor_sha256",
                  "harness_sha256", "unit_id_set_sha256"):
        if record.get(field) != expected[field]:
            raise AuthorizationRefused(field, f"record={record.get(field)!r} "
                                              f"expected={expected[field]!r}")
    if record.get("n_units") != expected["n_units"]:
        raise AuthorizationRefused("n_units", f"record={record.get('n_units')} "
                                              f"expected={expected['n_units']}")
    if record.get("population_sha256") != expected["population_sha256"]:
        raise AuthorizationRefused("population_sha256",
                                   f"record={record.get('population_sha256')!r} "
                                   f"expected={expected['population_sha256']!r}")
    if record.get("scope") != expected["scope"]:
        raise AuthorizationRefused("scope", f"record={record.get('scope')!r} "
                                            f"expected={expected['scope']!r}")


def assert_unit_set_matches(units: Sequence[Mapping[str, Any]],
                             manifest_units: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Refuse unless the rebuilt population is EXACTLY the authorized set."""
    rebuilt = {u["id"]: digest({"premises": u["premises"], "query": u["query"]})
               for u in units if u["in_fragment"]}
    authorized = {m["id"]: m["problem_sha256"] for m in manifest_units}
    missing = sorted(set(authorized) - set(rebuilt))
    extra = sorted(set(rebuilt) - set(authorized))
    mismatched = sorted(i for i in set(authorized) & set(rebuilt)
                         if authorized[i] != rebuilt[i])
    if missing or extra or mismatched:
        raise PopulationRefused(
            "unit_set_mismatch",
            f"missing={missing[:5]} extra={extra[:5]} mismatched={mismatched[:5]}")
    return {"n_units": len(rebuilt), "unit_id_set_sha256": digest(sorted(rebuilt))}
