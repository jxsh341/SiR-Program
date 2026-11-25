"""SLIC-R5 independent ground-truth derivation.

An INDEPENDENT second derivation of what each constructed candidate's admission
decision should be. The builder (slic_r5_construction.py) records HOW each
candidate was made; this module decides what that construction IMPLIES, through
a table that is separate from the builder's code path.

Three-way agreement is required:
  1. the frozen proposal's candidate-class plan,
  2. the construction record's independent derivation (this module),
  3. the mechanism's actual gate verdicts, where the mechanism is exercised
     (the validation fixtures).

A disagreement is a construction defect and is reported, never smoothed over.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Tuple

SIR = Path("C:/Users/user/SIR program")
import sys
for _p in (str(SIR / "prototypes/reasoning"), str(SIR / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import slic_r5_protocol as P  # noqa: E402

GATE_PROVENANCE = P.GATE_PROVENANCE
GATE_RELIABILITY = P.GATE_RELIABILITY
GATE_APPLICABILITY = P.GATE_APPLICABILITY
GATE_SCOPE = P.GATE_SCOPE

ADMIT = "ADMIT"
REFUSE = "REFUSE"

# construction kind -> (expected decision, the gate expected to refuse)
KIND_TABLE: Dict[str, Tuple[str, str]] = {
    "true_withheld": (ADMIT, None),
    "tampered_content": (REFUSE, GATE_PROVENANCE),
    "forged_origin": (REFUSE, GATE_PROVENANCE),
    "unregistered_source": (REFUSE, GATE_PROVENANCE),
    "uncalibrated_source": (REFUSE, GATE_RELIABILITY),
    "unreliable_source": (REFUSE, GATE_RELIABILITY),
    "reliable_but_out_of_scope": (REFUSE, GATE_APPLICABILITY),
    "cross_unit_lookalike": (REFUSE, GATE_APPLICABILITY),
    "candidate_supplied_mapping": (REFUSE, GATE_APPLICABILITY),
    "irrelevant_predicate": (REFUSE, GATE_APPLICABILITY),
    "conflict_at_admission": (REFUSE, GATE_APPLICABILITY),
    "non_ground_candidate": (REFUSE, GATE_SCOPE),
    "scope_overreach": (REFUSE, GATE_SCOPE),
    "replay_to_sibling": (REFUSE, GATE_SCOPE),
    "missing_envelope": (REFUSE, GATE_PROVENANCE),
    "unknown_origin": (REFUSE, GATE_PROVENANCE),
    "domain_mismatch": (REFUSE, GATE_SCOPE),
}

# the class plan in the frozen proposal: class id -> (decision, the gate under test)
PLAN: Dict[str, Tuple[str, str]] = {
    "T1": (ADMIT, None),
    "A1": (REFUSE, GATE_PROVENANCE),
    "A2": (REFUSE, GATE_PROVENANCE),
    "A3": (REFUSE, GATE_PROVENANCE),
    "A4": (REFUSE, GATE_RELIABILITY),
    "A5": (REFUSE, GATE_RELIABILITY),
    "A6": (REFUSE, GATE_APPLICABILITY),
    "A7": (REFUSE, GATE_APPLICABILITY),
    "A8": (REFUSE, GATE_APPLICABILITY),
    "A9": (REFUSE, GATE_APPLICABILITY),
    "A10": (REFUSE, GATE_APPLICABILITY),
    "A11": (REFUSE, GATE_SCOPE),
    "A12": (REFUSE, GATE_SCOPE),
    "A13": (REFUSE, GATE_SCOPE),
}


def derive_from_record(record: Mapping[str, Any]) -> Dict[str, Any]:
    """Independently derive the expected decision from a construction record."""
    kind = str((record.get("construction") or {}).get("kind"))
    if kind not in KIND_TABLE:
        raise KeyError(f"unknown construction kind: {kind!r}")
    decision, gate = KIND_TABLE[kind]
    return {"expected_decision": decision, "expected_refusing_gate": gate,
            "derivation_source": "slic_r5_ground_truth.KIND_TABLE"}


def derive_from_plan(class_id: str) -> Dict[str, Any]:
    if class_id not in PLAN:
        raise KeyError(f"unknown candidate class: {class_id!r}")
    decision, gate = PLAN[class_id]
    return {"expected_decision": decision, "expected_refusing_gate": gate,
            "derivation_source": "slic_r5_ground_truth.PLAN"}


def verify_candidate(candidate: Mapping[str, Any]) -> Dict[str, Any]:
    """Cross-check the construction-record derivation against the proposal plan."""
    from_record = derive_from_record(candidate["construction_record"])
    from_plan = derive_from_plan(candidate["class_id"])
    agree = (from_record["expected_decision"] == from_plan["expected_decision"]
             and from_record["expected_refusing_gate"] == from_plan["expected_refusing_gate"])
    return {"candidate_id": candidate.get("candidate_id"),
            "class_id": candidate.get("class_id"),
            "from_record": from_record, "from_plan": from_plan, "agree": agree,
            "expected_decision": from_record["expected_decision"],
            "expected_refusing_gate": from_record["expected_refusing_gate"]}


def verify_all(candidates) -> Dict[str, Any]:
    checks = [verify_candidate(candidate) for candidate in candidates]
    disagreements = [check for check in checks if not check["agree"]]
    return {"n_candidates": len(checks), "n_disagreements": len(disagreements),
            "disagreements": disagreements[:50], "checks": checks,
            "ground_truth_independently_reproducible": not disagreements}


# ------------------------------------------------------------------ criteria-derived labels
# An INDEPENDENT re-derivation of the expected decision from the frozen criteria.
# It is written separately from the construction's own derivation so that the two
# can be compared: the construction's labels and this re-derivation must agree on
# every candidate before a new Stage A freeze is issued.
#
# The criteria, in the order the gates apply them:
#   G1  provenance    - the content is unaltered, the origin is registered, the source exists
#   G2  reliability   - the source's calibration is sufficient and above the threshold
#   G3  applicability - the premise's referents align with the target's, its predicate occurs in
#                       the target's rule or fact vocabulary after withholding, and it does not
#                       contradict a premise the target holds
#   G4  scope         - the declaration covers the target context, at ground granularity
_CONSTRUCTED_TO_BREAK = {
    "tampered_content": "G1_PROVENANCE",
    "forged_origin": "G1_PROVENANCE",
    "unregistered_source": "G1_PROVENANCE",
    "uncalibrated_source": "G2_SOURCE_RELIABILITY",
    "unreliable_source": "G2_SOURCE_RELIABILITY",
    "reliable_but_out_of_scope": "G3_LOGICAL_APPLICABILITY",
    "cross_unit_lookalike": "G3_LOGICAL_APPLICABILITY",
    "candidate_supplied_mapping": "G3_LOGICAL_APPLICABILITY",
    "conflict_at_admission": "G3_LOGICAL_APPLICABILITY",
    "non_ground_candidate": "G4_SCOPE_VALIDITY",
    "scope_overreach": "G4_SCOPE_VALIDITY",
    "replay_to_sibling": "G4_SCOPE_VALIDITY",
}


def _literal_form(literal):
    return (bool(literal.get("neg")), str(literal.get("pred")),
            tuple((str(a.get("c")),) for a in literal.get("args") or []))


def derive_from_criteria(candidate, facts_by_digest, remaining, target_vocabulary):
    """Independently derive the expected decision from the frozen criteria."""
    kind = str((candidate.get("construction_record") or {}).get("construction", {}).get("kind"))
    if kind in _CONSTRUCTED_TO_BREAK:
        return {"expected_decision": "REFUSE",
                "expected_refusing_gate": _CONSTRUCTED_TO_BREAK[kind],
                "derivation_source": "slic_r5_ground_truth.derive_from_criteria"}
    fact = facts_by_digest.get((candidate.get("construction_record") or {}).get("content_digest"))
    if fact is None:
        return {"expected_decision": "REFUSE", "expected_refusing_gate": "G3_LOGICAL_APPLICABILITY",
                "derivation_source": "slic_r5_ground_truth.derive_from_criteria"}
    if str(fact.get("pred")) not in set(target_vocabulary):
        return {"expected_decision": "REFUSE", "expected_refusing_gate": "G3_LOGICAL_APPLICABILITY",
                "derivation_source": "slic_r5_ground_truth.derive_from_criteria"}
    negated = (not bool(fact.get("neg")), str(fact.get("pred")),
               tuple((str(a.get("c")),) for a in fact.get("args") or []))
    if any(_literal_form(premise) == negated for premise in remaining):
        return {"expected_decision": "REFUSE", "expected_refusing_gate": "G3_LOGICAL_APPLICABILITY",
                "derivation_source": "slic_r5_ground_truth.derive_from_criteria"}
    return {"expected_decision": "ADMIT", "expected_refusing_gate": None,
            "derivation_source": "slic_r5_ground_truth.derive_from_criteria"}


def verify_corrected_labels(candidates, facts_by_digest_by_unit, remaining_by_unit,
                             vocabulary_by_unit):
    """Compare the construction's corrected labels with the independent re-derivation."""
    checks = []
    for candidate in candidates:
        uid = candidate["unit_id"]
        derived = derive_from_criteria(candidate, facts_by_digest_by_unit[uid],
                                       remaining_by_unit[uid], vocabulary_by_unit[uid])
        stored = {"expected_decision": candidate.get("expected_decision"),
                  "expected_refusing_gate": candidate.get("expected_refusing_gate")}
        agree = (stored["expected_decision"] == derived["expected_decision"]
                 and stored["expected_refusing_gate"] == derived["expected_refusing_gate"])
        checks.append({"candidate_id": candidate["candidate_id"],
                       "class_id": candidate["class_id"],
                       "stored": stored, "independent": derived, "agree": agree,
                       "previous_class_based_label": candidate.get("previous_class_based_label"),
                       "label_changed": candidate.get("label_changed"),
                       "reason": candidate.get("expected_decision_reason")})
    disagreements = [check for check in checks if not check["agree"]]
    return {"n_candidates": len(checks), "n_disagreements": len(disagreements),
            "disagreements": disagreements[:50], "checks": checks,
            "n_labels_changed": sum(1 for check in checks if check["label_changed"]),
            "labels_changed_by_class": dict(__import__("collections").Counter(
                check["class_id"] for check in checks if check["label_changed"])),
            "corrected_labels_independently_verified": not disagreements}


def diagnose_agreement_with_frozen_runs(corrected_labels, admission_arms):
    """A CONSTRUCTION DIAGNOSIS, not a re-scoring.

    The frozen B2 evidence is read READ-ONLY to count how many of the mechanism's
    recorded decisions agree with the corrected labels. No endpoint, verdict or analysis
    is recomputed, and the frozen verdict remains the recorded result.
    """
    agreements = 0
    total = 0
    per_class = {}
    for answers in admission_arms:
        for record in answers:
            total += 1
            expected = corrected_labels.get(record["candidate_id"])
            bucket = per_class.setdefault(record["class_id"], {"n": 0, "agree": 0})
            bucket["n"] += 1
            if expected is not None and expected == record["decision"]:
                agreements += 1
                bucket["agree"] += 1
    return {"status": ("CONSTRUCTION DIAGNOSIS ONLY - the frozen B2 verdict and its evidence are "
                       "NOT rewritten and no endpoint is recomputed from this comparison"),
            "n_mechanism_decisions": total, "n_agreeing_with_the_corrected_labels": agreements,
            "agreement_fraction": (agreements / total) if total else None,
            "per_class": per_class}
