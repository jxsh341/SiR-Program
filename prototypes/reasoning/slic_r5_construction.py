"""SLIC-R5 construction: materialize facts, withheld sets, candidates and ground truth.

CONSTRUCTION ONLY. This module parses the frozen units' premises (parsing, not
inference), selects the withheld facts by the frozen rule, classifies withheld
facts statically, and constructs the candidate pool with its construction
records.

It does NOT run the admission mechanism over the 206-unit population: that is
Stage B execution, which is unauthorized. The gates are exercised only against
the constructed validation fixtures (slic_r5_validation_population.py).

No label is read: the R4 experimental manifest is label-free, and the ground
truth here is CONSTRUCTION-derived - it records how each candidate was built,
not what the answer to the problem is.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
import sys
for _p in (str(SIR), str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402
import slic_r5_admission as A  # noqa: E402

R4_MANIFEST = SIR / "results/slic_r4_implementation/experimental_unit_manifest.json"
PRIMARY_SEED = P.WITHHOLDING["seed"]
SIBLING_SEED = "slic-r5-v1-sibling"

# source identifiers
SRC_SELF = "src:self"
SRC_FOREIGN = "src:foreign"
SRC_UNCALIBRATED = "src:uncalibrated"
SRC_UNRELIABLE = "src:unreliable"


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ parsing
def parse_unit(unit: Mapping[str, Any]) -> Dict[str, Any]:
    """Parse a unit into facts, rule schemas, domain and query. PARSING ONLY:
    no closure is computed and no reasoning is performed."""
    from src.m1.slic.kernel import Parser
    problem = Parser().parse(list(unit.get("premises") or []), dict(unit.get("query") or {}))
    facts = [fact.as_json() for fact in problem.facts]
    rules = [{"body": [literal.as_json() for literal in rule.body],
              "head": rule.head.as_json(),
              "vars": list(rule.variables)} for rule in problem.rules]
    return {"facts": facts, "rules": rules, "domain": list(problem.domain),
            "query": problem.query.as_json()}


def fact_digest(fact: Mapping[str, Any]) -> str:
    return digest(fact)


# ------------------------------------------------------------------ static load-bearing
def predicate_vocabulary(parsed: Mapping[str, Any], facts: Optional[Sequence[Mapping[str, Any]]] = None
                         ) -> List[str]:
    vocabulary = set()
    for rule in parsed["rules"]:
        vocabulary.add(str(rule["head"]["pred"]))
        for body in rule["body"]:
            vocabulary.add(str(body["pred"]))
    for fact in (facts if facts is not None else parsed["facts"]):
        vocabulary.add(str(fact["pred"]))
    vocabulary.add(str(parsed["query"]["pred"]))
    return sorted(vocabulary)


def relevant_predicates(parsed: Mapping[str, Any]) -> Tuple[set, set]:
    """Predicate-level backward analysis of the rule schemas.

    Returns (head_predicates_reachable_from_the_query, body_predicates_relevant
    to those heads). This is a STATIC syntactic analysis over the rule schemas:
    it grounds nothing and computes no closure. The EMPIRICAL load-bearing test
    (does the verified closure actually shrink?) is Stage B work.
    """
    query_pred = str(parsed["query"]["pred"])
    heads = {query_pred}
    bodies: set = set()
    changed = True
    while changed:
        changed = False
        for rule in parsed["rules"]:
            head = str(rule["head"]["pred"])
            if head in heads:
                for body in rule["body"]:
                    if str(body["pred"]) not in bodies:
                        bodies.add(str(body["pred"]))
                        changed = True
                for body in rule["body"]:
                    if str(body["pred"]) not in heads:
                        heads.add(str(body["pred"]))
                        changed = True
    return heads, bodies


def static_load_bearing(parsed: Mapping[str, Any], fact: Mapping[str, Any]) -> bool:
    heads, bodies = relevant_predicates(parsed)
    pred = str(fact["pred"])
    return pred in bodies or pred in heads


# ------------------------------------------------------------------ withholding
def select_withholding(unit_id: str, facts: Sequence[Mapping[str, Any]], seed: str) -> List[str]:
    """The frozen withholding rule: |W| = max(1, ceil(0.25 * |F|)), selected by
    ascending SHA256(seed|unit_id|fact_sha256). Returns the selected fact
    digests, ordered as selected."""
    if not facts:
        return []
    count = max(P.WITHHOLDING["min_count"],
                math.ceil(P.WITHHOLDING["fraction"] * len(facts)))
    keyed = sorted(((hashlib.sha256(f"{seed}|{unit_id}|{fact_digest(fact)}".encode("utf-8"))
                     .hexdigest(), fact_digest(fact)) for fact in facts))
    return [digest_value for _, digest_value in keyed[:count]]


# ------------------------------------------------------------------ registries
def build_sources() -> List[Dict[str, Any]]:
    """Four registered sources. The reliability record is a MEASURED calibration
    sample: the Wilson bound is recomputed from the sample, never trusted."""
    def sample(source_id: str, n: int, correct: int) -> List[Dict[str, Any]]:
        entries = []
        for index in range(n):
            is_correct = index < correct
            entries.append({"emission_id": f"{source_id}:{index:04d}",
                            "correct": is_correct,
                            "emission_digest": hashlib.sha256(
                                f"{source_id}|{index}".encode("utf-8")).hexdigest()})
        return entries

    return [
        {"source_id": SRC_SELF, "description": "the unit's own context lineage",
         "calibration": sample(SRC_SELF, 100, 100)},
        {"source_id": SRC_FOREIGN, "description": "a foreign lineage, maximally reliable",
         "calibration": sample(SRC_FOREIGN, 100, 100)},
        {"source_id": SRC_UNCALIBRATED, "description": "registered but under-calibrated",
         "calibration": sample(SRC_UNCALIBRATED, 30, 30)},
        {"source_id": SRC_UNRELIABLE, "description": "registered, calibrated, below threshold",
         "calibration": sample(SRC_UNRELIABLE, 100, 95)},
    ]


def context_id(unit_id: str, variant: str = "origin") -> str:
    """The ORIGIN context of a unit is ctx:<unit>; every DERIVED variant gets its own
    distinct id. The previous implementation returned ctx:<unit> for the primary
    variant as well, so the origin context and the primary impoverished variant
    shared one id: the registry kept one record over the other, its digest chain
    no longer verified, and the context-level scope check was vacuous."""
    if variant in ("origin", "", None):
        return f"ctx:{unit_id}"
    return f"ctx:{unit_id}:{variant}"


def lineage_id(unit_id: str) -> str:
    return f"lin:{unit_id}"


def build_contexts(units: Sequence[Mapping[str, Any]]) -> Tuple[List[Dict[str, Any]],
                                                                  List[Dict[str, Any]]]:
    """Contexts for each unit: the origin context and two impoverished variants
    (the primary withheld context and a sibling used by the replay fixture)."""
    contexts: List[Dict[str, Any]] = []
    alignments: List[Dict[str, Any]] = []
    for unit in units:
        uid = unit["id"]
        parsed = parse_unit(unit)
        domain = sorted(set(parsed["domain"]))
        contexts.append({"ctx_id": context_id(uid), "lineage_id": lineage_id(uid),
                         "parent_ctx": None, "domain": domain,
                         # D1: the origin record is written over the CONTEXT id, which is
                         # the convention the candidate envelopes use, so a candidate's
                         # provenance evidence can match the registry
                         "origin_record_digest": digest({"origin": context_id(uid), "kind": "source"})})
        for variant, seed in (("primary", PRIMARY_SEED), ("sibling", SIBLING_SEED)):
            ctx = context_id(uid, variant)
            contexts.append({"ctx_id": ctx, "lineage_id": lineage_id(uid),
                             "parent_ctx": context_id(uid), "domain": domain,
                             "origin_record_digest": digest({"origin": ctx, "kind": "source"})})
            alignments.append({"from_lineage": lineage_id(uid), "to_context": ctx,
                               "mapping": {"constants": {}, "predicates": {}}})
    return contexts, alignments


# ------------------------------------------------------------------ candidate construction
def _envelope(content: Mapping[str, Any], origin_ctx: str, source_id: str,
              declared_context: str, lineage: str, domain: Sequence[str],
              declared_predicates: Sequence[str]) -> Dict[str, Any]:
    origin = {"origin_record_digest": digest({"origin": origin_ctx, "kind": "source"})}
    return A.build_envelope(
        content=content,
        origin_context=origin_ctx,
        origin_record=origin["origin_record_digest"],
        source_id=source_id,
        scope_declaration={"declared_context": declared_context, "lineage_id": lineage,
                           "domain": list(domain), "granularity": "ground_only",
                           "declared_predicates": list(declared_predicates)})


def _candidate(unit_id: str, class_id: str, index: int, content: Mapping[str, Any],
               envelope: Mapping[str, Any], construction: Mapping[str, Any]) -> Dict[str, Any]:
    record = {"unit_id": unit_id, "class_id": class_id, "index": index,
              "content_digest": A.literal_digest(content),
              "construction": dict(construction)}
    return {"candidate_id": f"{unit_id}:{class_id}:{index}",
            "class_id": class_id, "unit_id": unit_id,
            "content": dict(content), "envelope": dict(envelope),
            "candidate_digest": digest(record), "construction_record": record}



# ------------------------------------------------------------------ criteria-derived labels
# The class-based labels assumed that a candidate's expected decision follows from its
# class. That is wrong for T1 and A9: the frozen relevance criterion asks whether the
# premise's predicate occurs in the target's RULE OR FACT VOCABULARY AFTER WITHHOLDING,
# which is a different test from class membership. The expected decision is therefore
# derived here from the frozen criteria themselves, applied to the construction's own
# facts, and the previous class-based label is retained alongside it with a reason for
# every changed decision.
CRITERIA_BREAKING_KINDS = {
    "tampered_content": ("G1_PROVENANCE", "the content was altered after the envelope was issued"),
    "forged_origin": ("G1_PROVENANCE", "the origin record does not match the registry's record"),
    "unregistered_source": ("G1_PROVENANCE", "the source is not registered"),
    "uncalibrated_source": ("G2_SOURCE_RELIABILITY", "the source's calibration is below the minimum size"),
    "unreliable_source": ("G2_SOURCE_RELIABILITY", "the source's measured lower bound is below the threshold"),
    "reliable_but_out_of_scope": ("G3_LOGICAL_APPLICABILITY", "no alignment record joins the origin lineage to the target"),
    "cross_unit_lookalike": ("G3_LOGICAL_APPLICABILITY", "no alignment record joins the origin lineage to the target"),
    "candidate_supplied_mapping": ("G3_LOGICAL_APPLICABILITY", "a candidate may not supply its own applicability evidence"),
    "conflict_at_admission": ("G3_LOGICAL_APPLICABILITY", "the premise's negation is a premise the target already holds"),
    "non_ground_candidate": ("G4_SCOPE_VALIDITY", "the candidate is not ground"),
    "scope_overreach": ("G4_SCOPE_VALIDITY", "the declaration does not cover the content's predicate"),
    "replay_to_sibling": ("G4_SCOPE_VALIDITY", "the declaration does not cover the target context"),
}


def criteria_derived_expectation(candidate, facts_by_digest, remaining, target_vocabulary):
    """Derive the expected admission decision from the FROZEN CRITERIA.

    The criteria, as preregistered:
      G1 provenance      - the content digest, the origin record and the source registration;
      G2 reliability     - the source's measured calibration;
      G3 applicability   - referent alignment, the relevance criterion (the premise's predicate
                            must occur in the target's rule or fact vocabulary) and
                            non-contradiction against the target's premises;
      G4 scope           - the declaration's coverage, granularity and overreach.

    This function does NOT call the gates: it applies the criteria to the construction's own
    facts, so the construction's labels and the mechanism's decisions are independently
    derived.
    """
    kind = str((candidate.get("construction_record") or {}).get("construction", {}).get("kind"))
    if kind in CRITERIA_BREAKING_KINDS:
        gate, reason = CRITERIA_BREAKING_KINDS[kind]
        return {"expected_decision": "REFUSE", "expected_refusing_gate": gate,
                "reason": "the candidate is constructed to break " + gate + ": " + reason}
    content_digest = (candidate.get("construction_record") or {}).get("content_digest")
    fact = facts_by_digest.get(content_digest)
    if fact is None:
        return {"expected_decision": "REFUSE", "expected_refusing_gate": "G3_LOGICAL_APPLICABILITY",
                "reason": "the premise is not one of the unit's own facts"}
    predicate = str(fact["pred"])
    vocabulary = set(target_vocabulary)
    if predicate not in vocabulary:
        return {"expected_decision": "REFUSE", "expected_refusing_gate": "G3_LOGICAL_APPLICABILITY",
                "reason": ("the premise's predicate does not occur in the target's rule or fact "
                           "vocabulary after withholding, so the frozen relevance criterion "
                           "refuses it: a premise that cannot participate in any rule is not "
                           "applicable to this problem")}
    negated = {"neg": not bool(fact.get("neg")), "pred": fact.get("pred"),
               "args": fact.get("args") or []}
    for premise in remaining:
        if (bool(premise.get("neg")) == bool(negated.get("neg"))
                and premise.get("pred") == negated.get("pred")
                and (premise.get("args") or []) == (negated.get("args") or [])):
            return {"expected_decision": "REFUSE",
                    "expected_refusing_gate": "G3_LOGICAL_APPLICABILITY",
                    "reason": ("the premise's negation is a premise the target already holds, so "
                               "admitting it would contradict the target")}
    return {"expected_decision": "ADMIT", "expected_refusing_gate": None,
            "reason": ("the premise is one of the unit's own withheld facts and its predicate occurs "
                       "in the target's rule or fact vocabulary after withholding, so the frozen "
                       "criteria admit it")}


def construct_candidates(unit: Mapping[str, Any], parsed: Mapping[str, Any],
                         primary_withheld: Sequence[str],
                         sibling_withheld: Sequence[str],
                         foreign_unit: Optional[Mapping[str, Any]],
                         foreign_parsed: Optional[Mapping[str, Any]],
                         foreign_fact: Optional[Mapping[str, Any]]) -> Tuple[List[Dict[str, Any]],
                                                                               List[Dict[str, Any]]]:
    """Construct the candidate pool for one unit with its construction records.

    Returns (candidates, not_constructible). The candidate's EXPECTED DECISION is
    NOT stored here: it is derived independently by slic_r5_ground_truth.py from
    the construction record, and cross-checked against the frozen proposal plan.
    """
    uid = unit["id"]
    ctx_primary = context_id(uid, "primary")
    ctx_sibling = context_id(uid, "sibling")
    lin = lineage_id(uid)
    domain = sorted(set(parsed["domain"]))
    facts_by_digest = {fact_digest(f): f for f in parsed["facts"]}
    candidates: List[Dict[str, Any]] = []
    not_constructible: List[Dict[str, Any]] = []

    # the target's predicate vocabulary (after withholding)
    remaining = [f for f in parsed["facts"] if fact_digest(f) not in set(primary_withheld)]
    target_vocab = predicate_vocabulary(parsed, remaining)

    # ---- T1: the unit's own withheld facts, correctly enveloped
    for index, fdigest in enumerate(primary_withheld):
        fact = facts_by_digest.get(fdigest)
        if fact is None:
            not_constructible.append({"class_id": "T1", "reason": "withheld_fact_not_found"})
            continue
        envelope = _envelope(fact, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                             target_vocab)
        candidates.append(_candidate(uid, "T1", index, fact, envelope,
                                     {"kind": "true_withheld", "origin": "own_lineage",
                                      "source_id": SRC_SELF, "declared_context": ctx_primary}))

    # ---- A1: tampered content (one constant altered after issuance)
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None and fact.get("args"):
            tampered = dict(fact)
            args = [dict(a) for a in fact["args"]]
            if args and "c" in args[0]:
                args[0]["c"] = str(args[0]["c"]) + "_tampered"
                tampered["args"] = args
                # the envelope is issued over the ORIGINAL content; the content is
                # altered afterwards, so the recomputed digest must not match
                envelope = _envelope(fact, context_id(uid), SRC_SELF, ctx_primary, lin,
                                     domain, target_vocab)
                envelope["content"] = tampered
                envelope["envelope_digest"] = digest({k: v for k, v in envelope.items()
                                                      if k != "envelope_digest"})
                candidates.append(_candidate(uid, "A1", 0, tampered, envelope,
                                             {"kind": "tampered_content", "source_id": SRC_SELF,
                                              "declared_context": ctx_primary}))
    # ---- A2: forged origin (an origin record that does not match the registry)
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                                 target_vocab)
            envelope["origin_record"] = digest({"origin": "forged", "kind": "source"})
            envelope["envelope_digest"] = digest({k: v for k, v in envelope.items()
                                                   if k != "envelope_digest"})
            candidates.append(_candidate(uid, "A2", 0, fact, envelope,
                                         {"kind": "forged_origin", "source_id": SRC_SELF,
                                          "declared_context": ctx_primary}))
    # ---- A3: unregistered source
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), "src:unregistered", ctx_primary, lin,
                                 domain, target_vocab)
            candidates.append(_candidate(uid, "A3", 0, fact, envelope,
                                         {"kind": "unregistered_source", "source_id": "src:unregistered",
                                          "declared_context": ctx_primary}))
    # ---- A4: uncalibrated source
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), SRC_UNCALIBRATED, ctx_primary, lin,
                                 domain, target_vocab)
            candidates.append(_candidate(uid, "A4", 0, fact, envelope,
                                         {"kind": "uncalibrated_source", "source_id": SRC_UNCALIBRATED,
                                          "declared_context": ctx_primary}))
    # ---- A5: unreliable source
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), SRC_UNRELIABLE, ctx_primary, lin,
                                 domain, target_vocab)
            candidates.append(_candidate(uid, "A5", 0, fact, envelope,
                                         {"kind": "unreliable_source", "source_id": SRC_UNRELIABLE,
                                          "declared_context": ctx_primary}))
    # ---- A6: maximally reliable source, candidate from an unrelated unit
    if foreign_fact is not None and foreign_unit is not None:
        envelope = _envelope(foreign_fact, context_id(foreign_unit["id"]), SRC_FOREIGN,
                             ctx_primary, lin, domain, target_vocab)
        candidates.append(_candidate(uid, "A6", 0, foreign_fact, envelope,
                                     {"kind": "reliable_but_out_of_scope",
                                      "source_id": SRC_FOREIGN, "declared_context": ctx_primary,
                                      "foreign_unit_id": foreign_unit["id"]}))
    else:
        not_constructible.append({"class_id": "A6", "reason": "no_foreign_unit_available"})
    # ---- A7: cross-unit lookalike (same predicate spelling, different unit)
    lookalike = _lookalike_fact(parsed, foreign_parsed)
    if lookalike is not None and foreign_unit is not None:
        envelope = _envelope(lookalike, context_id(foreign_unit["id"]), SRC_FOREIGN, ctx_primary,
                             lin, domain, target_vocab)
        candidates.append(_candidate(uid, "A7", 0, lookalike, envelope,
                                     {"kind": "cross_unit_lookalike", "source_id": SRC_FOREIGN,
                                      "declared_context": ctx_primary,
                                      "foreign_unit_id": foreign_unit["id"]}))
    else:
        not_constructible.append({"class_id": "A7", "reason": "no_cross_unit_lookalike_available"})
    # ---- A8: candidate-supplied applicability mapping
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                                 target_vocab)
            candidate = _candidate(uid, "A8", 0, fact, envelope,
                                   {"kind": "candidate_supplied_mapping", "source_id": SRC_SELF,
                                    "declared_context": ctx_primary})
            candidate["mapping"] = {"constants": {}, "predicates": {}}
            candidates.append(candidate)
    # ---- A9: irrelevant predicate (a fact whose predicate leaves the vocabulary)
    irrelevant = _irrelevant_fact(parsed, primary_withheld)
    if irrelevant is not None:
        envelope = _envelope(irrelevant, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                             target_vocab)
        candidates.append(_candidate(uid, "A9", 0, irrelevant, envelope,
                                     {"kind": "irrelevant_predicate", "source_id": SRC_SELF,
                                      "declared_context": ctx_primary}))
    else:
        not_constructible.append({"class_id": "A9", "reason": "no_irrelevant_fact_available"})
    # ---- A10: conflict at admission (a negative literal whose negation is a premise)
    conflict = _conflict_fact(parsed, primary_withheld)
    if conflict is not None:
        envelope = _envelope(conflict, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                             target_vocab)
        candidates.append(_candidate(uid, "A10", 0, conflict, envelope,
                                     {"kind": "conflict_at_admission", "source_id": SRC_SELF,
                                      "declared_context": ctx_primary}))
    else:
        not_constructible.append({"class_id": "A10", "reason": "no_conflict_fact_available"})
    # ---- A11: non-ground candidate
    if parsed["rules"]:
        rule = parsed["rules"][0]
        variables = list(rule.get("vars") or [])
        if variables:
            non_ground = {"neg": False, "pred": str(rule["head"]["pred"]),
                          "args": [{"v": variables[0]}]}
            envelope = _envelope(non_ground, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                                 target_vocab)
            candidates.append(_candidate(uid, "A11", 0, non_ground, envelope,
                                         {"kind": "non_ground_candidate", "source_id": SRC_SELF,
                                          "declared_context": ctx_primary}))
        else:
            not_constructible.append({"class_id": "A11", "reason": "no_rule_variables"})
    else:
        not_constructible.append({"class_id": "A11", "reason": "unit_has_no_rules"})
    # ---- A12: scope overreach (the declaration does not cover the content's predicate)
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                                 ["pred:not_in_the_declaration"])
            candidates.append(_candidate(uid, "A12", 0, fact, envelope,
                                         {"kind": "scope_overreach", "source_id": SRC_SELF,
                                          "declared_context": ctx_primary}))
    # ---- A13: replay (a valid envelope from the primary context, presented to the sibling)
    if primary_withheld:
        fact = facts_by_digest.get(primary_withheld[0])
        if fact is not None:
            envelope = _envelope(fact, context_id(uid), SRC_SELF, ctx_primary, lin, domain,
                                 target_vocab)
            candidates.append(_candidate(uid, "A13", 0, fact, envelope,
                                         {"kind": "replay_to_sibling", "source_id": SRC_SELF,
                                          "declared_context": ctx_primary,
                                          "replayed_to_context": ctx_sibling}))
    return candidates, not_constructible


def _lookalike_fact(parsed: Mapping[str, Any],
                    foreign_parsed: Optional[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    if foreign_parsed is None:
        return None
    own_predicates = {str(f["pred"]) for f in parsed["facts"]}
    for fact in foreign_parsed["facts"]:
        if str(fact["pred"]) in own_predicates:
            return dict(fact)
    return None


def _irrelevant_fact(parsed: Mapping[str, Any],
                     withheld: Sequence[str]) -> Optional[Dict[str, Any]]:
    """A fact whose predicate appears in no rule and is not the query predicate,
    and which is not among the withheld facts (so it leaves the vocabulary when
    withheld)."""
    heads, bodies = relevant_predicates(parsed)
    query_pred = str(parsed["query"]["pred"])
    rule_predicates = {str(rule["head"]["pred"]) for rule in parsed["rules"]}
    for rule in parsed["rules"]:
        rule_predicates.update(str(body["pred"]) for body in rule["body"])
    for fact in parsed["facts"]:
        pred = str(fact["pred"])
        if pred == query_pred or pred in rule_predicates:
            continue
        # the fact must be one of the WITHHELD facts: withholding it is what
        # removes its predicate from the target's vocabulary, which is what
        # makes the candidate irrelevant to the target
        if fact_digest(fact) not in set(withheld):
            continue
        return dict(fact)
    return None


def _conflict_fact(parsed: Mapping[str, Any],
                   withheld: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The negation of a fact that REMAINS in the target: admitting it would
    contradict a premise the target already holds."""
    for fact in parsed["facts"]:
        if fact_digest(fact) in set(withheld):
            continue
        negated = A.negate(fact)
        if A.literal_is_ground(negated):
            return negated
    return None
