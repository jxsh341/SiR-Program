"""`cognitive_state.v1` — the shared cognitive-state model.

From `docs/SIR_M1_STATE_MODEL.md`:

  * Working memory, persistent memory and the execution journal are three
    distinct concepts. This dataclass is the coordinator's view of the first
    two; the journal lives in `journal.py`.
  * The journal is authoritative. Fields in this dataclass that mirror the
    journal are DERIVED and can be rebuilt from it.
  * No last-writer-wins. Conflicting updates are recorded as conflicts and
    handed to self-regulation.
  * ALS's internal state, Icarus's synaptic weights and this state are not
    interchangeable: ALS state and Icarus weights are referenced by opaque
    handle / snapshot id and are never embedded here.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_VERSION = "cognitive_state.v1"


@dataclass
class PlanStep:
    step_id: str
    action: Dict[str, Any]
    preconditions: List[str] = field(default_factory=list)
    effects: List[str] = field(default_factory=list)
    status: str = "pending"  # pending | done | failed


@dataclass
class Plan:
    plan_id: str
    steps: List[PlanStep] = field(default_factory=list)
    revision: int = 0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "revision": self.revision,
            "steps": [asdict(s) for s in self.steps],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Plan":
        return cls(
            plan_id=d["plan_id"],
            revision=int(d.get("revision", 0)),
            steps=[PlanStep(**s) for s in d.get("steps", [])],
        )

    def pending(self) -> List[PlanStep]:
        return [s for s in self.steps if s.status == "pending"]

    def next_step(self) -> Optional[PlanStep]:
        pending = self.pending()
        return pending[0] if pending else None


@dataclass
class CognitiveState:
    schema_version: str = SCHEMA_VERSION
    episode_id: str = ""
    step: int = 0
    current_observation: Dict[str, Any] = field(default_factory=dict)
    beliefs: List[Dict[str, Any]] = field(default_factory=list)
    active_objective: Dict[str, Any] = field(default_factory=dict)
    completion_criteria: List[str] = field(default_factory=list)
    working_memory: Dict[str, Any] = field(default_factory=dict)
    retrieved_memories: List[Dict[str, Any]] = field(default_factory=list)
    learned_associations_ref: List[str] = field(default_factory=list)
    current_plan: Optional[Plan] = None
    execution_results: List[Dict[str, Any]] = field(default_factory=list)
    unresolved_problems: List[Dict[str, Any]] = field(default_factory=list)
    uncertainty: List[Dict[str, Any]] = field(default_factory=list)
    progress: Dict[str, Any] = field(default_factory=lambda: {"completed_steps": 0, "objective_met": False})
    recovery: Dict[str, Any] = field(default_factory=dict)
    conflicts: List[Dict[str, Any]] = field(default_factory=list)
    replans: int = 0
    failures: int = 0
    # Subsystem inspection/retrieval metadata. These are KEPT SEPARATE from
    # `working_memory` (ALS internal computational state) and
    # `retrieved_memories` (Icarus synaptic associations): the two memory
    # mechanisms are never merged into one store.
    als_inspection: Dict[str, Any] = field(default_factory=dict)
    icarus_retrieval: Dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------- operations

    def record_conflict(self, field_name: str, values: List[Any], reason: str) -> None:
        """No last-writer-wins: record the conflict and let self-regulation act."""
        self.conflicts.append(
            {"field": field_name, "values": values, "reason": reason, "step": self.step}
        )

    def note_uncertainty(self, what: str, level: float, assumption_made: bool = False) -> None:
        self.uncertainty.append(
            {"what": what, "level": float(level), "assumption_made": bool(assumption_made)}
        )

    # ----------------------------------------------------------- persistence

    def as_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["current_plan"] = self.current_plan.as_dict() if self.current_plan else None
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CognitiveState":
        d = dict(d)
        plan = d.pop("current_plan", None)
        state = cls(**d)
        if plan:
            state.current_plan = Plan.from_dict(plan)
        return state

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, text: str) -> "CognitiveState":
        return cls.from_dict(json.loads(text))
