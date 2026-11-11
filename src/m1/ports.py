"""The subsystem contracts the coordinator uses (CTR-COORD-ALS-1, CTR-COORD-ICA-1).

These are structural Protocols, exactly like `src/integration/protocols.py`: the
coordinator never imports ALS or Icarus, never inspects neural internals, and
never touches membrane potentials or weight matrices.

Two ports:

  `WorkingMemoryPort`     — ALS. A bounded, capturable, restorable state with
                             a query surface. The coordinator may ask what the
                             subsystem's state contains; it may not treat that
                             answer as authoritative for progress.

  `AssociativeMemoryPort` — Icarus. Acquire / present_cue / erase, plus a
                             learned-state snapshot handle.

Both ports carry a `learning_enabled` switch so the "learning-disabled"
control condition is a first-class, explicit condition rather than an
afterthought.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


@dataclass(frozen=True)
class RetrievalResult:
    """What an associative-memory lookup returned."""

    cue: str
    associations: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    source: str = "reference"

    def first_value(self) -> Optional[Any]:
        for a in self.associations:
            if "value" in a:
                return a["value"]
        return None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "cue": self.cue,
            "associations": list(self.associations),
            "confidence": self.confidence,
            "source": self.source,
        }


@runtime_checkable
class WorkingMemoryPort(Protocol):
    """ALS-facing contract (CTR-COORD-ALS-1)."""

    name: str

    def als_step(self, features: List[float]) -> Dict[str, Any]:
        """Advance one step with the coordinator's current feature vector."""

    def inspect_state(self) -> Dict[str, Any]:
        """Read-only summary of the subsystem's state (the query API)."""

    def capture(self) -> Dict[str, Any]:
        """Opaque, serialisable handle for the current state."""

    def restore(self, handle: Dict[str, Any]) -> None:
        """Restore a previously captured handle."""

    def probe(self, features: List[float]) -> Dict[str, Any]:
        """Evaluate without learning — used for before/after learning checks."""


@runtime_checkable
class AssociativeMemoryPort(Protocol):
    """Icarus-facing contract (CTR-COORD-ICA-1)."""

    name: str

    def acquire(self, cue: str, drive: Dict[str, Any], n_trials: int, seed_base: int) -> Dict[str, Any]:
        """Learn an association. Returns an id and provenance hashes."""

    def present_cue(self, cue: str) -> RetrievalResult:
        """Retrieve associations for a cue."""

    def erase(self, association_id: str, amount: float) -> Dict[str, Any]:
        """Selective, graded erasure."""

    def snapshot(self) -> Dict[str, Any]:
        """Opaque handle to the learned state (weights stay inside Icarus)."""

    def restore(self, handle: Dict[str, Any]) -> None:
        """Restore a learned-state snapshot."""

    def probe(self, cue: str) -> Dict[str, Any]:
        """Read-only response measurement for a cue (no learning)."""
