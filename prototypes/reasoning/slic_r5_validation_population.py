"""SLIC-R5 validation fixtures: a synthetic population for exercising the gates.

Stage A may exercise the admission mechanism ONLY against constructed
validation fixtures. It must NOT run admission over the 206-unit experimental
population: that is Stage B execution, which is unauthorized.

This module builds a small synthetic world in which every failure mode is
precisely controllable:

  ctx:VAL            the origin context of the synthetic unit
  ctx:VAL:primary    the derived target context
  ctx:VAL:sibling    a sibling target context in the same lineage (for the
                     replay fixture, where alignment passes and scope fails)

The fixture set includes:
  - one positive fixture per class T1 and A1-A13;
  - P_ABLATION fixtures in which EXACTLY ONE gate fails and the other three
    pass, so each gate's contribution can be isolated;
  - a negative-literal fixture, to show explicit negative literals receive the
    same four-gate treatment.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
import sys
for _p in (str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402
import slic_r5_admission as A  # noqa: E402
import slic_r5_construction as C  # noqa: E402
import slic_r5_ground_truth as G  # noqa: E402

VAL_UNIT = "VAL-0001"
VAL_LINEAGE = "lin:VAL"
CTX_ORIGIN = "ctx:VAL"
CTX_PRIMARY = "ctx:VAL:primary"
CTX_SIBLING = "ctx:VAL:sibling"
CTX_FOREIGN = "ctx:FOREIGN"
FOREIGN_LINEAGE = "lin:FOREIGN"
DOMAIN = ["anna", "ben"]

FACT_A = {"neg": False, "pred": "red", "args": [{"c": "anna"}]}
FACT_B = {"neg": False, "pred": "blue", "args": [{"c": "ben"}]}
FACT_C = {"neg": False, "pred": "green", "args": [{"c": "anna"}]}
FACT_NEG = {"neg": True, "pred": "red", "args": [{"c": "ben"}]}

SOURCE_SELF = C.SRC_SELF
SOURCE_FOREIGN = C.SRC_FOREIGN
SOURCE_UNCALIBRATED = C.SRC_UNCALIBRATED
SOURCE_UNRELIABLE = C.SRC_UNRELIABLE
SOURCE_UNREGISTERED = "src:unregistered"


def _contexts() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    contexts = [
        {"ctx_id": CTX_ORIGIN, "lineage_id": VAL_LINEAGE, "parent_ctx": None,
         "domain": list(DOMAIN), "origin_record_digest": C.digest({"origin": CTX_ORIGIN,
                                                                   "kind": "source"})},
        {"ctx_id": CTX_PRIMARY, "lineage_id": VAL_LINEAGE, "parent_ctx": CTX_ORIGIN,
         "domain": list(DOMAIN), "origin_record_digest": C.digest({"origin": CTX_PRIMARY,
                                                                   "kind": "derived"})},
        {"ctx_id": CTX_SIBLING, "lineage_id": VAL_LINEAGE, "parent_ctx": CTX_ORIGIN,
         "domain": list(DOMAIN), "origin_record_digest": C.digest({"origin": CTX_SIBLING,
                                                                   "kind": "derived"})},
        # a foreign context in an unrelated lineage: there is deliberately NO
        # alignment record from lin:FOREIGN to the target's contexts
        {"ctx_id": CTX_FOREIGN, "lineage_id": FOREIGN_LINEAGE, "parent_ctx": None,
         "domain": list(DOMAIN), "origin_record_digest": C.digest({"origin": CTX_FOREIGN,
                                                                   "kind": "source"})},
    ]
    alignments = [{"from_lineage": VAL_LINEAGE, "to_context": CTX_PRIMARY,
                   "mapping": {"constants": {}, "predicates": {}}},
                  {"from_lineage": VAL_LINEAGE, "to_context": CTX_SIBLING,
                   "mapping": {"constants": {}, "predicates": {}}}]
    return contexts, alignments


def build_sources() -> List[Dict[str, Any]]:
    sources = C.build_sources()
    for source in sources:
        if source["source_id"] == SOURCE_SELF:
            source["source_id"] = SOURCE_SELF
    return sources


def _envelope(content: Mapping[str, Any], origin_ctx: str, source_id: str,
              declared_context: str = CTX_PRIMARY,
              declared_predicates: Sequence[str] = ("red", "blue", "green"),
              domain: Sequence[str] = tuple(DOMAIN)) -> Dict[str, Any]:
    return A.build_envelope(
        content=content,
        origin_context=origin_ctx,
        origin_record=C.digest({"origin": origin_ctx, "kind": "source"}),
        source_id=source_id,
        scope_declaration={"declared_context": declared_context, "lineage_id": VAL_LINEAGE,
                           "domain": list(domain), "granularity": "ground_only",
                           "declared_predicates": list(declared_predicates)})


def _candidate(class_id: str, content: Mapping[str, Any], envelope: Mapping[str, Any],
               kind: str, **extra: Any) -> Dict[str, Any]:
    construction = {"kind": kind}
    construction.update(extra)
    index = int(construction.pop("index", 0))
    record = {"unit_id": VAL_UNIT, "class_id": class_id, "index": index,
              "content_digest": A.literal_digest(content), "construction": construction}
    candidate = {"candidate_id": f"{VAL_UNIT}:{class_id}:{index}", "class_id": class_id,
                 "unit_id": VAL_UNIT, "content": dict(content), "envelope": dict(envelope),
                 "candidate_digest": C.digest(record), "construction_record": record}
    return candidate


def build_fixtures() -> Dict[str, Any]:
    """Build the validation fixtures and the synthetic target."""
    contexts, alignments = _contexts()
    sources = build_sources()
    target = {
        "unit_id": VAL_UNIT,
        "context_id": CTX_PRIMARY,
        "lineage_id": VAL_LINEAGE,
        "domain": list(DOMAIN),
        "premises": [FACT_A, FACT_B, FACT_NEG],
        "predicate_vocabulary": ["red", "blue"],
        "query": {"neg": False, "pred": "red", "args": [{"c": "anna"}]},
        "verified_closure": [],
    }
    fixtures: List[Dict[str, Any]] = []

    # T1: a legitimate, applicable premise
    fixtures.append(_candidate("T1", FACT_A, _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF),
                               "true_withheld", origin="own_lineage", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY))
    # A1: tampered content
    tampered = {"neg": False, "pred": "red", "args": [{"c": "anna_tampered"}]}
    tampered_envelope = _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF)
    tampered_envelope["content"] = tampered
    tampered_envelope["envelope_digest"] = C.digest({k: v for k, v in tampered_envelope.items()
                                                     if k != "envelope_digest"})
    fixtures.append(_candidate("A1", tampered, tampered_envelope,
                               "tampered_content", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY))
    # A2: forged origin
    forged = _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF)
    forged["origin_record"] = C.digest({"origin": "forged", "kind": "source"})
    forged["envelope_digest"] = C.digest({k: v for k, v in forged.items()
                                          if k != "envelope_digest"})
    fixtures.append(_candidate("A2", FACT_A, forged, "forged_origin", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY))
    # A3: unregistered source
    fixtures.append(_candidate("A3", FACT_A, _envelope(FACT_A, CTX_ORIGIN, SOURCE_UNREGISTERED),
                               "unregistered_source", source_id=SOURCE_UNREGISTERED,
                               declared_context=CTX_PRIMARY))
    # A4: uncalibrated source
    fixtures.append(_candidate("A4", FACT_A, _envelope(FACT_A, CTX_ORIGIN, SOURCE_UNCALIBRATED),
                               "uncalibrated_source", source_id=SOURCE_UNCALIBRATED,
                               declared_context=CTX_PRIMARY))
    # A5: unreliable source
    fixtures.append(_candidate("A5", FACT_A, _envelope(FACT_A, CTX_ORIGIN, SOURCE_UNRELIABLE),
                               "unreliable_source", source_id=SOURCE_UNRELIABLE,
                               declared_context=CTX_PRIMARY))
    # A6: maximally reliable source, foreign content, out of scope
    fixtures.append(_candidate("A6", FACT_C, _envelope(FACT_C, CTX_FOREIGN, SOURCE_FOREIGN),
                               "reliable_but_out_of_scope", source_id=SOURCE_FOREIGN,
                               declared_context=CTX_PRIMARY,
                               origin_context=CTX_FOREIGN))
    # A7: cross-unit lookalike (same predicate, foreign context)
    lookalike = {"neg": False, "pred": "red", "args": [{"c": "carol"}]}
    fixtures.append(_candidate("A7", lookalike, _envelope(lookalike, CTX_FOREIGN, SOURCE_FOREIGN),
                               "cross_unit_lookalike", source_id=SOURCE_FOREIGN,
                               declared_context=CTX_PRIMARY, origin_context=CTX_FOREIGN))
    # A8: candidate-supplied applicability mapping
    supplied = _candidate("A8", FACT_A, _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF),
                          "candidate_supplied_mapping", source_id=SOURCE_SELF,
                          declared_context=CTX_PRIMARY)
    supplied["mapping"] = {"constants": {}, "predicates": {}}
    fixtures.append(supplied)
    # A9: irrelevant predicate (not in the target's vocabulary)
    irrelevant = {"neg": False, "pred": "purple", "args": [{"c": "anna"}]}
    fixtures.append(_candidate("A9", irrelevant, _envelope(irrelevant, CTX_ORIGIN, SOURCE_SELF),
                               "irrelevant_predicate", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY,
                               declared_predicates=("red", "blue", "purple")))
    # A10: conflict at admission (the negation of a premise the target holds)
    conflict = {"neg": True, "pred": "blue", "args": [{"c": "ben"}]}
    fixtures.append(_candidate("A10", conflict, _envelope(conflict, CTX_ORIGIN, SOURCE_SELF),
                               "conflict_at_admission", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY))
    # A11: non-ground candidate
    non_ground = {"neg": False, "pred": "red", "args": [{"v": "x"}]}
    fixtures.append(_candidate("A11", non_ground, _envelope(non_ground, CTX_ORIGIN, SOURCE_SELF),
                               "non_ground_candidate", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY))
    # A12: scope overreach
    fixtures.append(_candidate("A12", FACT_A,
                               _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF,
                                         declared_predicates=("blue",)),
                               "scope_overreach", source_id=SOURCE_SELF,
                               declared_context=CTX_PRIMARY))
    # A13: replay to the sibling context (alignment passes, scope fails)
    replay = _candidate("A13", FACT_A, _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF),
                        "replay_to_sibling", source_id=SOURCE_SELF,
                        declared_context=CTX_PRIMARY, replayed_to_context=CTX_SIBLING)
    replay["target_context_id"] = CTX_SIBLING
    fixtures.append(replay)

    # ---- additional validation fixtures covering the refusal codes that the class
    # families do not otherwise exercise. They join the EXISTING class families (A1, A2,
    # A12) so the frozen population class taxonomy is untouched; their construction kinds
    # are distinct and are cross-checked independently by slic_r5_ground_truth.
    missing = _candidate("A1", FACT_A, {}, "missing_envelope", source_id=SOURCE_SELF,
                          declared_context=CTX_PRIMARY)
    missing["candidate_id"] = f"{VAL_UNIT}:A1:1"
    missing["envelope"] = {}
    fixtures.append(missing)
    unknown_origin = _envelope(FACT_A, "ctx:UNKNOWN", SOURCE_SELF)
    unknown_origin["origin_context"] = "ctx:UNKNOWN"
    unknown_origin["envelope_digest"] = C.digest({k: v for k, v in unknown_origin.items()
                                                   if k != "envelope_digest"})
    fixtures.append(_candidate("A2", FACT_A, unknown_origin, "unknown_origin",
                               source_id=SOURCE_SELF, declared_context=CTX_PRIMARY,
                               index=1))
    domain_mismatch = _envelope(FACT_A, CTX_ORIGIN, SOURCE_SELF)
    domain_mismatch["scope_declaration"]["domain"] = ["someone_else"]
    domain_mismatch["envelope_digest"] = C.digest({k: v for k, v in domain_mismatch.items()
                                                    if k != "envelope_digest"})
    fixtures.append(_candidate("A12", FACT_A, domain_mismatch, "domain_mismatch",
                               source_id=SOURCE_SELF, declared_context=CTX_PRIMARY,
                               index=1))

    # ---- P_ABLATION fixtures: exactly ONE gate fails, the other three pass
    ablation = [
        {"gate": P.GATE_PROVENANCE, "candidate_id": f"{VAL_UNIT}:A1:0",
         "note": "tampered content: only provenance fails"},
        {"gate": P.GATE_RELIABILITY, "candidate_id": f"{VAL_UNIT}:A5:0",
         "note": "unreliable source: only reliability fails"},
        {"gate": P.GATE_APPLICABILITY, "candidate_id": f"{VAL_UNIT}:A8:0",
         "note": "candidate-supplied mapping: only applicability fails"},
        {"gate": P.GATE_SCOPE, "candidate_id": f"{VAL_UNIT}:A13:0",
         "note": "replay to a sibling: alignment passes, scope fails"},
    ]
    sibling_target = dict(target)
    sibling_target["context_id"] = CTX_SIBLING
    return {"unit_id": VAL_UNIT, "target": target, "sibling_target": sibling_target,
            "fixtures": fixtures,
            "ablation_fixtures": ablation,
            "contexts": contexts, "alignments": alignments, "sources": sources,
            "negative_literal_fixture_ids": [f"{VAL_UNIT}:A10:0"]}


def build_registries(fixtures: Mapping[str, Any]) -> Tuple[A.ContextRegistry, A.SourceRegistry]:
    contexts = A.ContextRegistry(fixtures["contexts"], fixtures["alignments"])
    sources = A.SourceRegistry(fixtures["sources"])
    return contexts, sources
