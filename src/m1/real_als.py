"""The REAL ALS port — the coordinator's working-memory contract, backed by the
actual ALS substrate.

This wraps the real `GraphTemporalModel` (loaded through the existing
`src/integration/als_real.py` shim, which was built for the ALS↔Icarus
adapter and is already covered by tests) and exposes it through the M1
`WorkingMemoryPort`.

What the coordinator asks of ALS in M1:
  * hold a small, bounded state across the episode;
  * answer a read-only inspection query;
  * be captured and restored exactly (the continuity contract);
  * be probed without learning (so the coordinator can verify a change
    before believing it).

What the coordinator does NOT do with ALS state: treat it as authoritative for
progress. The registered ALS progress probe found phase decodable (8/8) but
causally used only 2/8 — phase is a correlate, not a cause — so the
coordinator's own `progress` field and the environment's ground truth win.
"""

from __future__ import annotations

import copy
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch

from ..core import GraphData

ALS_SRC = Path(
    os.environ.get(
        "ALS_SRC",
        r"C:\Users\user\Artificial Learning System\artificial_cns\src",
    )
)


class RealALSWorkingMemory:
    """`WorkingMemoryPort` backed by the real ALS."""

    name = "real-als-gnn-ssm"

    def __init__(self, node_feature_dim: int = 6, num_nodes: int = 1, seed: int = 42):
        self.node_feature_dim = int(node_feature_dim)
        self.num_nodes = int(num_nodes)
        self.seed = int(seed)
        self._shim = None
        self._state = None
        self._steps = 0

    # ------------------------------------------------------------- substrate

    def _load(self):
        if self._shim is not None:
            return self._shim
        from ..integration.als_real import load_real_als

        self._shim = load_real_als(
            node_feature_dim=self.node_feature_dim,
            seed=self.seed,
            repo=ALS_SRC,
        )
        return self._shim

    def _graph(self, features: List[float]) -> GraphData:
        vec = list(features)[: self.node_feature_dim]
        vec += [0.0] * (self.node_feature_dim - len(vec))
        node_features = torch.tensor([vec] * self.num_nodes, dtype=torch.float32)
        edge_index = torch.zeros((2, 0), dtype=torch.long)
        return GraphData(node_features=node_features, edge_index=edge_index)

    # -------------------------------------------------------------- contract

    def als_step(self, features: List[float]) -> Dict[str, Any]:
        shim = self._load()
        frame, new_state = shim.als_step(self._graph(features), self._state)
        self._state = new_state
        self._steps += 1
        return {"state": new_state, "steps": self._steps, "frame": frame}

    def inspect_state(self) -> Dict[str, Any]:
        """Read-only summary. Uses the delivered query API when available."""
        if self._state is None:
            return {"steps": self._steps, "state": None, "norm": 0.0}
        state = self._state
        if hasattr(state, "detach"):
            state = state.detach()
        try:
            norm = float(torch.as_tensor(state).norm().item())
        except Exception:
            norm = 0.0
        return {"steps": self._steps, "state": None, "norm": norm}

    def capture(self) -> Dict[str, Any]:
        """An opaque, serialisable handle for the current state."""
        if self._state is None:
            return {"state": None, "steps": self._steps}
        state = self._state
        if hasattr(state, "detach"):
            state = state.detach().cpu()
        return {"state": state, "steps": self._steps}

    def restore(self, handle: Dict[str, Any]) -> None:
        self._state = handle.get("state")
        self._steps = int(handle.get("steps", 0))

    def probe(self, features: List[float]) -> Dict[str, Any]:
        """What the state would look like after one step — without applying it.

        The real ALS has no probe API, so this is computed by running the step
        on a COPY of the state and discarding the result.
        """
        shim = self._load()
        saved = self._state
        try:
            # clone the state without its graph: a deepcopy of a tensor that
            # carries autograd history fails, and the probe must not leave a
            # graph behind either.
            if saved is None:
                probe_state = None
            elif hasattr(saved, "detach"):
                probe_state = saved.detach().clone()
            else:
                probe_state = copy.deepcopy(saved)
            self._state = probe_state
            frame, _ = shim.als_step(self._graph(features), probe_state)
            return {"norm": float(frame.node_features.abs().mean().item())}
        finally:
            self._state = saved
