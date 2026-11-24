"""S4 logical cognitive state: a DERIVED view rebuilt from the journal.

The execution journal stays authoritative. This sidecar holds only results that
have a matching `logical_result_promoted` journal entry, so a forged in-memory
entry cannot become trusted state.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional

PROMOTED_KIND = "logical_result_promoted"


@dataclass(frozen=True)
class LogicalStateEntry:
    problem_id: str
    judgment: str
    submitted_problem_digest: str
    semantic_problem_digest: str
    certificate_digest: str
    semantic_certificate_digest: str
    verification_digest: str
    promotion_digest: str
    state_version: int

    def as_dict(self) -> Dict[str, Any]:
        return {"problem_id": self.problem_id, "judgment": self.judgment,
                "submitted_problem_digest": self.submitted_problem_digest,
                "semantic_problem_digest": self.semantic_problem_digest,
                "certificate_digest": self.certificate_digest,
                "semantic_certificate_digest": self.semantic_certificate_digest,
                "verification_digest": self.verification_digest,
                "promotion_digest": self.promotion_digest,
                "state_version": self.state_version}


@dataclass(frozen=True)
class LogicalCognitiveState:
    entries: List[LogicalStateEntry] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.entries is None:
            object.__setattr__(self, "entries", [])

    @classmethod
    def from_journal(cls, journal: Any) -> "LogicalCognitiveState":
        """Rebuild trusted logical state from the authoritative journal."""
        entries: List[LogicalStateEntry] = []
        for entry in getattr(journal, "entries", []):
            if getattr(entry, "kind", None) != PROMOTED_KIND:
                continue
            payload = getattr(entry, "payload", {}) or {}
            required = ("problem_id", "judgment", "submitted_problem_digest",
                        "semantic_problem_digest", "certificate_digest",
                        "semantic_certificate_digest", "verification_digest",
                        "promotion_digest", "state_version")
            if any(key not in payload for key in required):
                # A promotion record missing a binding field is not trusted state.
                continue
            entries.append(LogicalStateEntry(
                problem_id=str(payload["problem_id"]), judgment=str(payload["judgment"]),
                submitted_problem_digest=str(payload["submitted_problem_digest"]),
                semantic_problem_digest=str(payload["semantic_problem_digest"]),
                certificate_digest=str(payload["certificate_digest"]),
                semantic_certificate_digest=str(payload["semantic_certificate_digest"]),
                verification_digest=str(payload["verification_digest"]),
                promotion_digest=str(payload["promotion_digest"]),
                state_version=int(payload["state_version"])))
        entries.sort(key=lambda e: (e.state_version, e.problem_id))
        return cls(entries)

    def by_problem(self, problem_id: str) -> Optional[LogicalStateEntry]:
        for entry in self.entries:
            if entry.problem_id == problem_id:
                return entry
        return None

    def judgments(self) -> List[str]:
        return [entry.judgment for entry in self.entries]

    def as_dict(self) -> Dict[str, Any]:
        return {"schema": "slic-logical-state-v1",
                "n_entries": len(self.entries),
                "entries": [entry.as_dict() for entry in self.entries]}
