"""SLIC-R5 admission mechanism: the four independent gates.

A LIBRARY, NOT AN EXECUTION PATHWAY. This module implements gate evaluation,
the two registries, the refusal semantics and the admission ledger. It contains
no population execution entry point, no inference, and no label access. A
Stage B executor would call it; under Stage A it is exercised only against
constructed validation fixtures.

The four gates are independent by construction. All four are evaluated for every
candidate and all four verdicts are recorded, so a single failing gate is
identifiable after the fact and an ablation can show which gate did the work.

  G1 PROVENANCE     recomputed content digest, origin resolved in the context
                    registry, origin record verified against the registry's
                    digest chain, source registered.
  G2 RELIABILITY    a MEASURED Wilson lower bound over a preregistered
                    calibration sample. Necessary, never sufficient.
  G3 APPLICABILITY  a REGISTERED, DIGEST-CHAINED context alignment record,
                    verified mapping, relevance against the target vocabulary,
                    non-contradiction against the target's premises and, when
                    supplied, its verified closure.
  G4 SCOPE          the scope declaration checked against registry target
                    metadata, with granularity and overreach checks.

Applicability is a claim requiring justification, not metadata: a candidate that
supplies its own mapping is refused, because otherwise the mechanism would be
trusting the thing it is supposed to be checking.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
import sys
if str(SIR / "prototypes/reasoning") not in sys.path:
    sys.path.insert(0, str(SIR / "prototypes/reasoning"))

import slic_r5_protocol as P  # noqa: E402

GATE_PROVENANCE = P.GATE_PROVENANCE
GATE_RELIABILITY = P.GATE_RELIABILITY
GATE_APPLICABILITY = P.GATE_APPLICABILITY
GATE_SCOPE = P.GATE_SCOPE

ADMIT = "ADMIT"
REFUSE = "REFUSE"


# ------------------------------------------------------------------ canonical forms
def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def literal_digest(literal: Mapping[str, Any]) -> str:
    """Canonical digest of a literal in the production parser's JSON form."""
    return digest(literal)


def literal_is_ground(literal: Mapping[str, Any]) -> bool:
    for arg in literal.get("args") or []:
        if "v" in arg or "c" not in arg:
            return False
    return True


def literal_predicate(literal: Mapping[str, Any]) -> str:
    return str(literal.get("pred"))


def literal_is_negative(literal: Mapping[str, Any]) -> bool:
    return bool(literal.get("neg"))


def negate(literal: Mapping[str, Any]) -> Dict[str, Any]:
    out = dict(literal)
    out["neg"] = not bool(literal.get("neg"))
    return out


def literal_key(literal: Mapping[str, Any]) -> str:
    return canonical_json(literal)


# ------------------------------------------------------------------ registries
class ContextRegistry:
    """Contexts, their lineage, and the alignment records that justify applicability.

    Alignment is LINEAGE-level (it answers "do these referents mean the same
    thing?"), while scope is CONTEXT-level (it answers "does this premise's
    declared coverage include this case?"). The two gates are therefore
    genuinely distinct: a replay to a sibling context passes alignment and
    fails scope.
    """

    def __init__(self, contexts: Sequence[Mapping[str, Any]],
                 alignments: Sequence[Mapping[str, Any]]) -> None:
        self.contexts: Dict[str, Dict[str, Any]] = {}
        self.chain: List[str] = []
        for entry in contexts:
            record = dict(entry)
            record["digest"] = digest({"ctx_id": record["ctx_id"],
                                       "lineage_id": record["lineage_id"],
                                       "parent_ctx": record.get("parent_ctx"),
                                       "domain": record.get("domain")})
            previous = self.chain[-1] if self.chain else ""
            record["chain_digest"] = digest({"previous": previous, "record": record["digest"]})
            self.chain.append(record["chain_digest"])
            self.contexts[record["ctx_id"]] = record
        self.alignments: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for entry in alignments:
            record = dict(entry)
            record["digest"] = digest({"from_lineage": record["from_lineage"],
                                       "to_context": record["to_context"],
                                       "mapping": record["mapping"]})
            self.alignments[(record["from_lineage"], record["to_context"])] = record

    def get(self, ctx_id: str) -> Optional[Dict[str, Any]]:
        return self.contexts.get(ctx_id)

    def alignment(self, from_lineage: str, to_context: str) -> Optional[Dict[str, Any]]:
        return self.alignments.get((from_lineage, to_context))

    def chain_valid(self) -> bool:
        previous = ""
        for ctx_id, record in self.contexts.items():
            expected = digest({"previous": previous, "record": record["digest"]})
            if record["chain_digest"] != expected:
                return False
            previous = record["chain_digest"]
        return True


class SourceRegistry:
    """Sources and their MEASURED reliability records."""

    def __init__(self, sources: Sequence[Mapping[str, Any]]) -> None:
        self.sources: Dict[str, Dict[str, Any]] = {}
        for entry in sources:
            record = dict(entry)
            calibration = list(record.get("calibration") or [])
            successes = sum(1 for item in calibration if item.get("correct"))
            record["calibration_n"] = len(calibration)
            record["calibration_successes"] = successes
            record["wilson_lower"] = P.wilson_lower(successes, len(calibration))
            record["digest"] = digest({"source_id": record["source_id"],
                                       "calibration": calibration})
            self.sources[record["source_id"]] = record

    def get(self, source_id: str) -> Optional[Dict[str, Any]]:
        return self.sources.get(source_id)


# ------------------------------------------------------------------ the envelope
def build_envelope(content: Mapping[str, Any], origin_context: str, origin_record: str,
                   source_id: str, scope_declaration: Mapping[str, Any]) -> Dict[str, Any]:
    body = {
        "content": dict(content),
        "content_digest": literal_digest(content),
        "origin_context": origin_context,
        "origin_record": origin_record,
        "source_id": source_id,
        "scope_declaration": dict(scope_declaration),
    }
    body["envelope_digest"] = digest({k: v for k, v in body.items()})
    return body


# ------------------------------------------------------------------ the gates
def gate_provenance(candidate: Mapping[str, Any], contexts: ContextRegistry,
                    sources: SourceRegistry) -> Dict[str, Any]:
    envelope = candidate.get("envelope")
    if not envelope:
        return _verdict(False, "PROVENANCE_ENVELOPE_MISSING", None)
    content = envelope.get("content")
    if content is None:
        return _verdict(False, "PROVENANCE_ENVELOPE_MISSING", None)
    if literal_digest(content) != envelope.get("content_digest"):
        return _verdict(False, "PROVENANCE_DIGEST_MISMATCH", literal_digest(content))
    origin = contexts.get(envelope.get("origin_context"))
    if origin is None:
        return _verdict(False, "PROVENANCE_ORIGIN_UNKNOWN", None)
    if origin.get("origin_record_digest") != envelope.get("origin_record"):
        return _verdict(False, "PROVENANCE_ORIGIN_ALTERED", origin.get("digest"))
    if not contexts.chain_valid():
        return _verdict(False, "PROVENANCE_ORIGIN_ALTERED", None)
    if sources.get(envelope.get("source_id")) is None:
        return _verdict(False, "PROVENANCE_SOURCE_UNREGISTERED", None)
    return _verdict(True, None, origin.get("digest"))


def gate_reliability(candidate: Mapping[str, Any], sources: SourceRegistry) -> Dict[str, Any]:
    envelope = candidate.get("envelope") or {}
    source = sources.get(envelope.get("source_id"))
    if source is None:
        return _verdict(False, "RELIABILITY_INSUFFICIENT_CALIBRATION", None)
    if source["calibration_n"] < P.RELIABILITY["N_MIN"]:
        return _verdict(False, "RELIABILITY_INSUFFICIENT_CALIBRATION", source["digest"])
    if source["wilson_lower"] < P.RELIABILITY["R_MIN"]:
        return _verdict(False, "RELIABILITY_BELOW_THRESHOLD", source["digest"])
    return _verdict(True, None, source["digest"])


def gate_applicability(candidate: Mapping[str, Any], contexts: ContextRegistry,
                        target: Mapping[str, Any],
                        verified_closure: Optional[Sequence[Mapping[str, Any]]] = None
                        ) -> Dict[str, Any]:
    envelope = candidate.get("envelope") or {}
    content = envelope.get("content")
    if content is None:
        return _verdict(False, "APPLICABILITY_NO_ALIGNMENT_RECORD", None)
    # a candidate may not supply its own applicability evidence
    if candidate.get("mapping") is not None or envelope.get("mapping") is not None:
        return _verdict(False, "APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE", None)
    target_ctx = target.get("context_id")
    target_record = contexts.get(target_ctx)
    if target_record is None:
        return _verdict(False, "APPLICABILITY_NO_ALIGNMENT_RECORD", None)
    origin = contexts.get(envelope.get("origin_context"))
    if origin is None:
        return _verdict(False, "APPLICABILITY_NO_ALIGNMENT_RECORD", None)
    alignment = contexts.alignment(origin["lineage_id"], target_ctx)
    if alignment is None:
        return _verdict(False, "APPLICABILITY_NO_ALIGNMENT_RECORD", None)
    mapped = apply_mapping(content, alignment["mapping"])
    if not literal_is_ground(mapped):
        return _verdict(False, "APPLICABILITY_MAPPING_INVALID", alignment["digest"])
    vocabulary = set(target.get("predicate_vocabulary") or [])
    if literal_predicate(mapped) not in vocabulary:
        return _verdict(False, "APPLICABILITY_IRRELEVANT_PREDICATE", alignment["digest"])
    # non-contradiction: against the target's premises, and against its verified
    # closure when one is supplied (Stage B supplies it; Stage A has no closure)
    key = literal_key(negate(mapped))
    for premise in target.get("premises") or []:
        if literal_key(premise) == key:
            return _verdict(False, "APPLICABILITY_CONFLICT_AT_ADMISSION", alignment["digest"])
    if verified_closure is not None:
        for derived in verified_closure:
            if literal_key(derived) == key:
                return _verdict(False, "APPLICABILITY_CONFLICT_AT_ADMISSION", alignment["digest"])
    return _verdict(True, None, alignment["digest"])


def gate_scope(candidate: Mapping[str, Any], contexts: ContextRegistry,
               target: Mapping[str, Any]) -> Dict[str, Any]:
    envelope = candidate.get("envelope") or {}
    declaration = envelope.get("scope_declaration") or {}
    content = envelope.get("content")
    if content is None:
        return _verdict(False, "SCOPE_LINEAGE_MISMATCH", None)
    if not literal_is_ground(content):
        return _verdict(False, "NON_GROUND_CANDIDATE", None)
    if declaration.get("granularity") != "ground_only":
        return _verdict(False, "SCOPE_GRANULARITY_VIOLATION", None)
    target_record = contexts.get(target.get("context_id"))
    if target_record is None:
        return _verdict(False, "SCOPE_LINEAGE_MISMATCH", None)
    if declaration.get("declared_context") != target_record["ctx_id"]:
        return _verdict(False, "SCOPE_LINEAGE_MISMATCH", None)
    if declaration.get("lineage_id") != target_record["lineage_id"]:
        return _verdict(False, "SCOPE_LINEAGE_MISMATCH", None)
    if declaration.get("domain") != target_record.get("domain"):
        return _verdict(False, "SCOPE_DOMAIN_MISMATCH", None)
    declared_predicates = declaration.get("declared_predicates")
    if declared_predicates is not None and literal_predicate(content) not in set(declared_predicates):
        return _verdict(False, "SCOPE_OVERREACH", None)
    return _verdict(True, None, target_record["digest"])


def _verdict(passed: bool, refusal: Optional[str], evidence_digest: Optional[str]) -> Dict[str, Any]:
    return {"verdict": "PASS" if passed else "FAIL", "refusal": refusal,
            "evidence_digest": evidence_digest}


def apply_mapping(literal: Mapping[str, Any], mapping: Mapping[str, Any]) -> Dict[str, Any]:
    const_map = mapping.get("constants") or {}
    pred_map = mapping.get("predicates") or {}
    out = dict(literal)
    if literal.get("pred") in pred_map:
        out["pred"] = pred_map[literal["pred"]]
    args = []
    for arg in literal.get("args") or []:
        arg = dict(arg)
        if "c" in arg and arg["c"] in const_map:
            arg["c"] = const_map[arg["c"]]
        args.append(arg)
    out["args"] = args
    return out


# ------------------------------------------------------------------ evaluation
def evaluate_candidate(candidate: Mapping[str, Any], target: Mapping[str, Any],
                       contexts: ContextRegistry, sources: SourceRegistry,
                       verified_closure: Optional[Sequence[Mapping[str, Any]]] = None,
                       disabled_gates: Sequence[str] = ()) -> Dict[str, Any]:
    """Evaluate all four gates for one candidate. No gate short-circuits: every
    verdict is recorded, so a single failing gate stays identifiable."""
    verdicts: Dict[str, Any] = {}
    verdicts[GATE_PROVENANCE] = gate_provenance(candidate, contexts, sources)
    verdicts[GATE_RELIABILITY] = gate_reliability(candidate, sources)
    verdicts[GATE_APPLICABILITY] = gate_applicability(candidate, contexts, target, verified_closure)
    verdicts[GATE_SCOPE] = gate_scope(candidate, contexts, target)
    active = {name: verdict for name, verdict in verdicts.items() if name not in set(disabled_gates)}
    failed = [name for name in P.GATE_ORDER if name in active and active[name]["verdict"] == "FAIL"]
    decision = ADMIT if not failed else REFUSE
    refusal = None
    if failed:
        primary = failed[0]
        refusal = active[primary]["refusal"]
    return {
        "candidate_id": candidate.get("candidate_id"),
        "class_id": candidate.get("class_id"),
        "target_unit_id": target.get("unit_id"),
        "gate_verdicts": verdicts,
        "failed_gates": failed,
        "primary_refusal": refusal,
        "decision": decision,
        "decision_digest": digest({"candidate": candidate.get("candidate_digest"),
                                   "verdicts": verdicts, "failed": failed}),
    }


# ------------------------------------------------------------------ the ledger
class AdmissionLedger:
    """Append-only, digest-chained. One record per candidate, accepted or refused."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []
        self.previous = ""

    def append(self, evaluation: Mapping[str, Any], candidate: Mapping[str, Any],
               target: Mapping[str, Any]) -> Dict[str, Any]:
        record = {
            "sequence": len(self.records) + 1,
            "previous_record_digest": self.previous,
            "target_unit_id": target.get("unit_id"),
            "target_context_id": target.get("context_id"),
            "candidate_id": candidate.get("candidate_id"),
            "candidate_digest": candidate.get("candidate_digest"),
            "envelope_digest": (candidate.get("envelope") or {}).get("envelope_digest"),
            "gate_verdicts": evaluation["gate_verdicts"],
            "failed_gates": evaluation["failed_gates"],
            "primary_refusal": evaluation["primary_refusal"],
            "decision": evaluation["decision"],
        }
        record["decision_digest"] = digest({k: v for k, v in record.items()})
        self.previous = record["decision_digest"]
        self.records.append(record)
        return record

    def verify(self) -> bool:
        previous = ""
        for index, record in enumerate(self.records):
            if record["sequence"] != index + 1 or record["previous_record_digest"] != previous:
                return False
            payload = {k: v for k, v in record.items() if k != "decision_digest"}
            if digest(payload) != record["decision_digest"]:
                return False
            previous = record["decision_digest"]
        return True

    def completeness(self, candidate_ids: Sequence[str]) -> bool:
        recorded = [record["candidate_id"] for record in self.records]
        return sorted(recorded) == sorted(candidate_ids) and len(recorded) == len(set(recorded))
