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
