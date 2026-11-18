"""Cheap deterministic doubles for the M1 loop.

These exist so the LOOP can be exercised in seconds and so the capability
verifiers can be tested without the minute-scale real substrates.

THEY ARE NOT SUBSTRATES. Every capability result produced against them is
labelled `synthetic` and carries no scientific claim. The real-substrate
path is in `real_als.py` / `real_icarus.py`.

The doubles implement the same `WorkingMemoryPort` / `AssociativeMemoryPort`
protocols as the real adapters, including the parts the capability verifiers
rely on:
  * `probe` returns a state-dependent response that CHANGES after an encode
    (so memory-across-tasks can fail if the implementation is wrong);
  * `capture` / `restore` round-trip the state;
  * `acquire` / `present_cue` / `probe` behave like an associative memory
    whose readout crosses a threshold only after an acquisition.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Sequence

# The frozen retrieval threshold (MN9_L), kept identical to the real one so
# the capability thresholds are not silently different between substrates.
RETRIEVAL_THRESHOLD_HZ = 41.5


class SyntheticALS:
    """A deterministic working-memory double."""

    name = "synthetic"

    def __init__(self, node_feature_dim: int = 16, num_nodes: int = 1, seed: int = 42):
        self.node_feature_dim = node_feature_dim
        self.num_nodes = num_nodes
        self.seed = seed
        self.steps = 0
        self.encoded: List[List[float]] = []
        self._restored_from: Optional[Dict[str, Any]] = None

    # -- port -----------------------------------------------------------
    def als_step(self, features: List[float]) -> Dict[str, Any]:
        self.steps += 1
        row = [float(f) for f in features[: self.node_feature_dim]]
        self.encoded.append(row)
        return {"steps": self.steps, "encoded": len(self.encoded)}

    def inspect_state(self) -> Dict[str, Any]:
        return {
            "source": "synthetic",
            "authoritative_for_progress": False,
            "steps": self.steps,
            "encoded_cues": len(self.encoded),
        }

    def capture(self) -> Dict[str, Any]:
        return {
            "steps": self.steps,
            "encoded": copy.deepcopy(self.encoded),
            "kind": "synthetic-als",
        }

    def restore(self, handle: Dict[str, Any]) -> None:
        self.steps = int(handle.get("steps", 0))
        self.encoded = copy.deepcopy(handle.get("encoded", []))
        self._restored_from = handle

    def probe(self, features: List[float]) -> Dict[str, Any]:
        """A state-dependent response.

        The norm of the accumulated encodings changes once a cue has been
        encoded, so a decode can distinguish "the memory is there" from "the
        memory was never written".
        """
        total = 0.0
        for row in self.encoded:
            for i, f in enumerate(row):
                total += float(f) * (i + 1)
        return {
            "norm": round(total, 9),
            "steps": self.steps,
            "encoded_cues": len(self.encoded),
        }


class SyntheticIcarus:
    """A deterministic associative-memory double."""

    name = "synthetic"

    def __init__(self, threshold_hz: float = RETRIEVAL_THRESHOLD_HZ):
        self.threshold_hz = threshold_hz
        self.associations: Dict[str, Dict[str, Any]] = {}
        self._counter = 0
        self._restored_from: Optional[Dict[str, Any]] = None

    # -- port -----------------------------------------------------------
    def acquire(self, cue: str, drive: Dict[str, Any], n_trials: int,
                seed_base: int) -> Dict[str, Any]:
        self._counter += 1
        assoc_id = f"assoc_synth_{self._counter:04d}"
        self.associations[cue] = {
            "id": assoc_id,
            "cue": cue,
            "value": f"location::{cue}",
            "n_trials": int(n_trials),
            "seed_base": int(seed_base),
        }
        return {
            "id": assoc_id,
            "cue": cue,
            "footprint_sha256": f"fp_{assoc_id}",
            "n_edges": 24,
        }

    def present_cue(self, cue: str) -> Any:
        from .ports import RetrievalResult

        a = self.associations.get(cue)
        if a is None:
            return RetrievalResult(cue=cue, associations=[], confidence=0.0,
                                   source="synthetic")
        return RetrievalResult(
            cue=cue,
            associations=[{"id": a["id"], "value": a["value"]}],
            confidence=1.0,
            source="synthetic",
        )

    def erase(self, association_id: str, amount: float) -> Dict[str, Any]:
        for cue, a in list(self.associations.items()):
            if a["id"] == association_id:
                del self.associations[cue]
                return {"erased": association_id, "amount": amount}
        return {"erased": None, "amount": amount}

    def snapshot(self) -> Dict[str, Any]:
        return {"associations": copy.deepcopy(self.associations),
                "kind": "synthetic-icarus"}

    def restore(self, handle: Dict[str, Any]) -> None:
        self.associations = copy.deepcopy(handle.get("associations", {}))
        self._restored_from = handle

    def probe(self, cue: str) -> Dict[str, Any]:
        """The readout crosses the threshold ONLY after an acquisition."""
        known = cue in self.associations
        hz = 85.0 if known else 0.0
        return {
            "readout_hz": hz,
            "threshold_hz": self.threshold_hz,
            "registered": known,
        }
