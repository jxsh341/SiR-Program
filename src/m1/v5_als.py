"""V5 — the ALS adapter and the location decoder.

Two pieces:

  * ``V5ALSWorkingMemory`` -- a subclass of the frozen
    ``RealALSWorkingMemory`` that can optionally load the ALS's **delivered
    trained base checkpoint**.  This is the Hybrid side loading an artefact
    the ALS repo itself ships and points at via
    ``DEFAULT_INSPECTION_CHECKPOINT``; the ALS repository is NOT modified.

    Why this exists (verified 2026-11-15): the frozen
    ``load_real_als`` calls ``torch.manual_seed`` and ``build_model`` and
    **never loads a checkpoint** -- ``torch.load`` appears 0 times in
    ``src/integration/als_real.py``.  The ALS in the Hybrid loop is therefore
    RANDOMLY INITIALISED.  Measured consequence: the state washes out
    exponentially across blind steps (mean pairwise distance 1.07 -> 0.049
    over 12 steps) and no read-out recovered the encoded cell at any horizon
    (0/8 leave-one-out).  An untrained SSM has no persistent memory.

  * ``RidgeCellDecoder`` -- the C4 read-back: a ridge regression from the
    flattened ALS state vector to the encoded cell.  Fitted on CALIBRATION
    seeds only, serialisable to JSON so the frozen read-back can be pinned
    with the package.

The frozen ``src/m1/real_als.py`` and ``src/integration/als_real.py`` are NOT
modified.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .real_als import ALS_REPO, ALS_SRC, DEFAULT_INSPECTION_CHECKPOINT, RealALSWorkingMemory

#: The ALS's delivered trained base checkpoint (read-only use).
DEFAULT_TRAINED_CHECKPOINT = DEFAULT_INSPECTION_CHECKPOINT


class CheckpointUnavailable(RuntimeError):
    """Raised when the delivered checkpoint cannot be restored faithfully."""


def _trained_state(checkpoint: Optional[Path]):
    """Load the delivered checkpoint and build a model that restores it EXACTLY.

    Returns ``(model, meta)``.  Raises ``CheckpointUnavailable`` when the
    delivered weights cannot be restored without loss -- a partially restored
    model would be scientifically dishonest, so the configuration is then
    simply unavailable and is reported as such.
    """
    import torch

    ckpt = Path(checkpoint or DEFAULT_TRAINED_CHECKPOINT)
    if not ckpt.exists():
        raise CheckpointUnavailable(f"delivered checkpoint not found: {ckpt}")
    obj = torch.load(ckpt, map_location="cpu", weights_only=False)
    cfg = obj["config"]
    graph_cfg = cfg["graph"]
    node_feature_dim = int(graph_cfg["node_feature_dim"])
    edge_feature_dim = int(graph_cfg.get("edge_feature_dim", 0) or 0)
    num_nodes = int(graph_cfg["num_nodes"])

    if str(ALS_SRC) not in os.sys.path:
        os.sys.path.insert(0, str(ALS_SRC))
    from artificial_system.models.gnn_ssm import build_model

    torch.manual_seed(int(cfg.get("seed", 0)))
    model = build_model(cfg, node_feature_dim=node_feature_dim,
                        edge_feature_dim=edge_feature_dim,
                        num_actions=int(cfg.get("task", {}).get("num_actions", 2)),
                        num_nodes=num_nodes)
    missing, unexpected = model.load_state_dict(obj["model_state"], strict=False)
    if missing or unexpected:
        raise CheckpointUnavailable(
            "the delivered checkpoint cannot be restored exactly: "
            f"missing={list(missing)[:4]} unexpected={list(unexpected)[:4]}")
    meta = {
        "checkpoint": str(ckpt),
        "sha256": hashlib.sha256(ckpt.read_bytes()).hexdigest(),
        "node_feature_dim": node_feature_dim,
        "edge_feature_dim": edge_feature_dim,
        "num_nodes": num_nodes,
        "seed": int(cfg.get("seed", 0)),
    }
    return model, meta


class V5ALSWorkingMemory(RealALSWorkingMemory):
    """The ALS working-memory port, optionally backed by the delivered
    trained checkpoint.

    ``configuration`` is one of:

      * ``"CFG-RND"``    -- the frozen behaviour (randomly initialised);
      * ``"CFG-TRAINED"`` -- the delivered trained checkpoint, restored exactly.
    """

    def __init__(self, node_feature_dim: int = 6, num_nodes: int = 1, seed: int = 42,
                 configuration: str = "CFG-RND",
                 checkpoint: Optional[Path] = None):
        super().__init__(node_feature_dim=node_feature_dim, num_nodes=num_nodes, seed=seed)
        self.configuration = configuration
        self.checkpoint_meta: Optional[Dict[str, Any]] = None
        self._model = None
        if configuration == "CFG-TRAINED":
            model, meta = _trained_state(checkpoint)
            self._model = model
            self.checkpoint_meta = meta
            # The delivered checkpoint fixes the model's input width; the port
            # must agree with it or the features would be silently truncated.
            self.node_feature_dim = meta["node_feature_dim"]
            self.num_nodes = meta["num_nodes"]

    # --------------------------------------------------------------- substrate

    def _load(self):
        if self.configuration == "CFG-TRAINED":
            if self._shim is None:
                from ..integration.als_real import RealALSShim
                self._shim = RealALSShim(self._model, dt=1.0)
            return self._shim
        return super()._load()

    def _graph(self, features):
        if self.configuration != "CFG-TRAINED":
            return super()._graph(features)
        import torch
        from ..core import GraphData
        vec = list(features)[: self.node_feature_dim]
        vec += [0.0] * (self.node_feature_dim - len(vec))
        node_features = torch.tensor([vec] * self.num_nodes, dtype=torch.float32)
        edge_index = torch.zeros((2, 0), dtype=torch.long)
        return GraphData(node_features=node_features, edge_index=edge_index)

    # ------------------------------------------------------------ state access

    def state_vector(self) -> Optional[List[float]]:
        """The flattened ALS state -- the C4 read-back's input.

        Read-only: it reads the state the ALS already holds and returns it as
        plain floats.  It does not modify the substrate.
        """
        state = self._state
        if state is None:
            return None
        if hasattr(state, "detach"):
            state = state.detach().cpu().numpy()
        return [float(v) for v in __import__("numpy").asarray(state, dtype="float64").ravel()]

    def digest(self) -> Optional[str]:
        """A stable digest of the current state -- the C2 read-back's input."""
        vec = self.state_vector()
        if vec is None:
            return None
        return hashlib.sha256(
            json.dumps([round(v, 9) for v in vec], sort_keys=True).encode()).hexdigest()


class RidgeCellDecoder:
    """C4 -- ridge regression from the ALS state vector to the encoded cell.

    Fitted on calibration seeds only.  ``predict`` returns the cell and a
    **margin**: the distance to the runner-up cell in the decoded space.
    """

    def __init__(self, mu=None, sd=None, W=None, cells=None):
        self.mu = list(mu) if mu is not None else None
        self.sd = list(sd) if sd is not None else None
        self.W = [[float(v) for v in row] for row in W] if W is not None else None
        self.cells = [list(c) for c in cells] if cells is not None else None

    @staticmethod
    def fit(states: Sequence[Sequence[float]], cells: Sequence[Tuple[int, int]],
            alpha: float = 1.0) -> "RidgeCellDecoder":
        import numpy as np
        X = np.asarray(states, dtype=np.float64)
        Y = np.asarray([[float(c[0]), float(c[1])] for c in cells], dtype=np.float64)
        mu = X.mean(axis=0)
        sd = X.std(axis=0)
        sd[sd == 0] = 1.0
        Z = (X - mu) / sd
        A = Z.T @ Z + float(alpha) * np.eye(Z.shape[1])
        W = np.linalg.solve(A, Z.T @ Y)
        return RidgeCellDecoder(mu.tolist(), sd.tolist(), W.tolist(),
                                [list(c) for c in cells])

    def _predict_raw(self, state: Sequence[float]):
        import numpy as np
        z = (np.asarray(state, dtype=np.float64) - np.asarray(self.mu)) / np.asarray(self.sd)
        return z @ np.asarray(self.W, dtype=np.float64)

    def predict(self, state: Sequence[float]) -> Dict[str, Any]:
        """The decoded cell and its margin over the runner-up cell."""
        import numpy as np
        if self.W is None or state is None:
            return {"value": None, "margin": None}
        p = self._predict_raw(state)
        # distance to every calibration cell in the decoded space
        pts = np.asarray(self.cells, dtype=np.float64)
        d = np.linalg.norm(pts - p[None, :], axis=1)
        order = np.argsort(d)
        best = int(order[0])
        margin = float(d[order[1]] - d[order[0]]) if len(order) > 1 else float("inf")
        return {"value": [int(round(p[0])), int(round(p[1]))], "margin": margin,
                "nearest_cell": list(self.cells[best]),
                "nearest_distance": float(d[best])}

    def to_dict(self) -> Dict[str, Any]:
        return {"mu": self.mu, "sd": self.sd, "W": self.W, "cells": self.cells}

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "RidgeCellDecoder":
        return RidgeCellDecoder(d.get("mu"), d.get("sd"), d.get("W"), d.get("cells"))
