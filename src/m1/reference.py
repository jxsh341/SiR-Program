"""Reference implementations of the two subsystem ports.

These exist so the coordinator loop, the journal, the planner, persistence and
the evaluation harness can be exercised deterministically in CI.

IMPORTANT — evidence discipline. Results produced with these classes are
**reference-substrate results**. They demonstrate that the *loop* is correct
(interface conformance, control flow, planning, resume equivalence). They
establish **nothing** about ALS or Icarus competence, and any report must
label them as such (the same distinction WP2 draws between "results produced
only from mocks or toy substrates" and real evidence).

The real ports are `real_icarus.py` (Icarus `fly/api.py` v1.1.0) and the
existing `src/integration/als_real.py` (real ALS behind the adapter shim).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from .ports import RetrievalResult


class ReferenceWorkingMemory:
    """A bounded, capturable working-memory state.

    Behaviourally it mimics the ALS contract that matters for M1: it holds a
    fixed-size vector, it can be captured and restored exactly, and it answers
    an inspection query. It does NOT model ALS learning.
    """

    name = "reference-working-memory"

    def __init__(self, dim: int = 16, learning_enabled: bool = False):
        self.dim = dim
        self.learning_enabled = learning_enabled
        self.state: List[float] = [0.0] * dim
        self._steps = 0

    def als_step(self, features: List[float]) -> Dict[str, Any]:
        vec = list(features)[: self.dim]
        vec += [0.0] * (self.dim - len(vec))
        self.state = [0.8 * a + 0.2 * b for a, b in zip(self.state, vec)]
        self._steps += 1
        return {"state": list(self.state), "steps": self._steps}

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "dim": self.dim,
            "steps": self._steps,
            "state": list(self.state),
            "norm": float(sum(v * v for v in self.state) ** 0.5),
        }

    def capture(self) -> Dict[str, Any]:
        return {"state": list(self.state), "steps": self._steps}

    def restore(self, handle: Dict[str, Any]) -> None:
        self.state = list(handle["state"])
        self._steps = int(handle["steps"])

    def probe(self, features: List[float]) -> Dict[str, Any]:
        """What the state would look like after one step — without applying it."""
        vec = list(features)[: self.dim]
        vec += [0.0] * (self.dim - len(vec))
        return {"state": [0.8 * a + 0.2 * b for a, b in zip(self.state, vec)]}


class ReferenceAssociativeMemory:
    """A cue -> value store with acquire / present_cue / erase.

    Mirrors the *contract* of Icarus's v1.1.0 API (association ids, footprint
    and weight hashes, graded erasure, snapshot/restore), not its mechanism.
    """

    name = "reference-associative-memory"

    def __init__(self, learning_enabled: bool = True):
        self.learning_enabled = learning_enabled
        self.associations: Dict[str, Dict[str, Any]] = {}
        self._counter = 0

    def acquire(self, cue: str, drive: Dict[str, Any], n_trials: int, seed_base: int) -> Dict[str, Any]:
        if not self.learning_enabled:
            raise RuntimeError("acquire called with learning disabled")
        self._counter += 1
        assoc_id = f"assoc_{self._counter:04d}"
        payload = json.dumps({"cue": cue, "drive": drive, "n": n_trials}, sort_keys=True)
        weight_hash = hashlib.sha256(payload.encode()).hexdigest()
        self.associations[assoc_id] = {
            "id": assoc_id,
            "cue": cue,
            "value": drive.get("value"),
            "drive": dict(drive),
            "n_trials": int(n_trials),
            "seed_base": int(seed_base),
            "weight_hash": weight_hash,
            "footprint_sha256": hashlib.sha256(payload.encode()).hexdigest()[:16],
            "strength": 1.0,
        }
        return {
            "id": assoc_id,
            "footprint_sha256": self.associations[assoc_id]["footprint_sha256"],
            "weight_hash": weight_hash,
        }

    def present_cue(self, cue: str) -> RetrievalResult:
        hits = [dict(a) for a in self.associations.values() if a["cue"] == cue]
        confidence = 1.0 if hits else 0.0
        return RetrievalResult(
            cue=cue,
            associations=hits,
            confidence=confidence,
            source=self.name,
        )

    def erase(self, association_id: str, amount: float) -> Dict[str, Any]:
        assoc = self.associations.get(association_id)
        if assoc is None:
            return {"ok": False, "message": "unknown association"}
        assoc["strength"] = max(0.0, assoc["strength"] - float(amount))
        if assoc["strength"] <= 0.0:
            del self.associations[association_id]
        return {"ok": True, "strength": assoc.get("strength", 0.0)}

    def snapshot(self) -> Dict[str, Any]:
        return {"associations": json.loads(json.dumps(self.associations)), "counter": self._counter}

    def restore(self, handle: Dict[str, Any]) -> None:
        self.associations = json.loads(json.dumps(handle["associations"]))
        self._counter = int(handle["counter"])

    def probe(self, cue: str) -> Dict[str, Any]:
        hits = [a for a in self.associations.values() if a["cue"] == cue]
        return {
            "cue": cue,
            "n_associations": len(hits),
            "values": [a.get("value") for a in hits],
        }
