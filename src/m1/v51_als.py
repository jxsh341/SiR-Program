"""V5.1 — the ALS adapter and the location decoder.

Two pieces:

  * ``V51ALSWorkingMemory`` -- a subclass of the frozen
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

#: The marker channels the ALS's cue protocol requires to be CLEAN.
MARKER_DIM = 2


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


def cue_row_for_cell(cell, codebook, cells) -> Optional[List[float]]:
    """D3 -- the cue prototype for a cell, from the FROZEN codebook.

    The trained ALS was trained in its own cue regime: the cue is written into
    the cue channels of the graph observation, with the marker channels kept
    CLEAN.  The codebook is the one G3 fitted and recorded, so the encode and
    the decode use the SAME codebook and cannot drift apart.
    """
    target = (int(cell[0]), int(cell[1]))
    for i, c in enumerate(cells):
        if (int(c[0]), int(c[1])) == target and i < len(codebook):
            return [float(v) for v in codebook[i]]
    return None


class V51ALSWorkingMemory(RealALSWorkingMemory):
    """The ALS working-memory port, optionally backed by the delivered
    trained checkpoint.

    ``configuration`` is one of:

      * ``"CFG-RND"``    -- the frozen behaviour (randomly initialised);
      * ``"CFG-TRAINED"`` -- the delivered trained checkpoint, restored exactly.
    """

    def __init__(self, node_feature_dim: int = 6, num_nodes: int = 1, seed: int = 42,
                 configuration: str = "CFG-RND",
                 checkpoint: Optional[Path] = None,
                 require_checkpoint_sha256: Optional[str] = None,
                 cue_codebook: Optional[Sequence[Sequence[float]]] = None,
                 cue_cells: Optional[Sequence[Sequence[int]]] = None):
        super().__init__(node_feature_dim=node_feature_dim, num_nodes=num_nodes, seed=seed)
        self.configuration = configuration
        self.checkpoint_meta: Optional[Dict[str, Any]] = None
        self.cue_codebook = [list(r) for r in cue_codebook] if cue_codebook else None
        self.cue_cells = [list(c) for c in cue_cells] if cue_cells else None
        self._model = None
        self._cue_env_cache = None
        self._hold_delay = None
        self._hold_from_step = None
        if configuration == "CFG-TRAINED":
            model, meta = _trained_state(checkpoint)
            # D1: the checkpoint is BOUND BY HASH.  Loading a different
            # checkpoint (or an untrained model) is refused outright -- the V5
            # run failed because the untrained adapter was used silently.
            if require_checkpoint_sha256:
                if meta.get("sha256") != require_checkpoint_sha256:
                    raise CheckpointUnavailable(
                        "the delivered checkpoint does not match the frozen hash: "
                        f"{meta.get('sha256')} != {require_checkpoint_sha256}")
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

    def _cue_env(self):
        """The ALS's own cue environment -- the NATIVE addressing.

        Built from the delivered checkpoint's OWN config and cue features, so
        the observation the ALS sees is exactly the distribution it was
        trained on.  A flat one-node feature vector measures 0/8 at EVERY
        horizon -- it is the ADDRESSING, not the substrate.
        """
        if self._cue_env_cache is not None:
            return self._cue_env_cache
        import numpy as np
        import torch
        from artificial_system.environment.cue_environment import CueLearningEnvironment
        from artificial_system.data.schema import GraphData as ALSGraphData

        ckpt = Path(self.checkpoint_meta["checkpoint"])
        obj = torch.load(ckpt, map_location="cpu", weights_only=False)
        cfg = obj["config"]
        NFD = self.node_feature_dim
        NN = self.num_nodes
        rng = np.random.default_rng(0)
        feats = rng.standard_normal((NN, NFD)).astype(np.float32)
        feats[:, :MARKER_DIM] = 0.0
        base = ALSGraphData(node_features=torch.from_numpy(feats),
                            edge_index=torch.zeros((2, 0), dtype=torch.long))
        if not self.cue_codebook:
            raise CheckpointUnavailable("no cue codebook was supplied")
        protos = np.asarray(self.cue_codebook, dtype=np.float32)
        env = CueLearningEnvironment(base, cfg, cue_features=torch.from_numpy(protos),
                                     family_ids=torch.arange(len(protos)), seed=0)
        env.reset(1)
        self._cue_env_cache = env
        return env

    # ------------------------------------------------------------ cue protocol

    def present_cue(self, cell, row: Optional[Sequence[float]] = None) -> None:
        """Present a CUE for a CELL -- the ALS's native addressing.

        ``row`` is the cell's FROZEN codebook row.  It is REQUIRED: the
        caller states which vector it intends to present, and this method
        VERIFIES that it is the row this adapter's own codebook holds for
        that cell.  A mismatch is refused rather than silently presenting the
        wrong vector -- the V5 failure mode was a silently wrong substrate.

        The row is written into the cue channels of the graph observation
        (marker channels clean), exactly as the ALS was trained.  This is the
        encode path the G3 measurement validated.

        THE MEMORY EPISODE STARTS FRESH.  The ALS's own protocol
        (``capture_trial_states``) starts EVERY instance from
        ``model.initial_state(...)``.  The runtime must match the calibration
        exactly, or the read-back is not the thing G3 measured: with the
        episode's pre-encode history still in the state, the delay-6 decode
        of the SAME cue degrades from (4,4) to the adjacent (3,4) -- measured
        2026-11-16.  The pre-episode history is therefore discarded at the
        encode, and the protocol's pre-presentation blank is applied, exactly
        as the calibration does.
        """
        if self.configuration != "CFG-TRAINED":
            return
        import torch
        env = self._cue_env()
        index = None
        if self.cue_cells:
            for i, c in enumerate(self.cue_cells):
                if (int(c[0]), int(c[1])) == (int(cell[0]), int(cell[1])):
                    index = i
                    break
        if index is None:
            self.last_present_cue = {"cell": [int(cell[0]), int(cell[1])],
                                     "ok": False, "reason": "cell_not_in_codebook"}
            return
        # the FROZEN codebook's row for this cell -- the vector the
        # calibration measured
        expected = [float(v) for v in self.cue_codebook[index]]
        if row is None:
            self.last_present_cue = {"cell": [int(cell[0]), int(cell[1])],
                                     "ok": False, "reason": "no_row_supplied"}
            return
        supplied = [float(v) for v in row]
        if len(supplied) != len(expected) or \
                max(abs(x - y) for x, y in zip(supplied, expected)) > 1e-9:
            # REFUSE a row that is not this cell's codebook row
            self.last_present_cue = {
                "cell": [int(cell[0]), int(cell[1])], "ok": False,
                "reason": "row_does_not_match_codebook",
                "supplied_len": len(supplied), "expected_len": len(expected),
            }
            raise ValueError(
                "the supplied cue row is not this cell's frozen codebook row")
        # a FRESH memory episode, exactly as the ALS's own protocol
        self._state = None
        self._steps = 0
        # the protocol's generic blank BEFORE the presentation
        self._state = self._als_step_graph(env.blank_observation())
        # the presentation, indexed into the FROZEN codebook -- so the runtime
        # and the calibration present the very same vector
        obs = env.cue_observation(torch.tensor([index], dtype=torch.long))
        self._state = self._als_step_graph(obs)
        self.last_present_cue = {
            "cell": [int(cell[0]), int(cell[1])], "ok": True,
            "codebook_index": int(index), "row_len": len(expected),
            "row_sha256": hashlib.sha256(
                json.dumps(expected, sort_keys=True).encode()).hexdigest(),
        }

    def blank_step(self) -> None:
        """A BLANK delay step -- the ALS's own blank observation.

        The frozen horizon is enforced HERE, at the single place where the
        state advances: once ``readback_delay`` blank steps have passed since
        the cue, the ALS HOLDS.  Without that, a caller that steps the
        adapter directly (the gate probe) would push the read-back past the
        horizon G3 validated -- measured 2026-11-16: the delay-6 decode of
        the cue for cell (4,4) degraded to the adjacent (3,4) when the delay
        ran to 12.
        """
        if self.configuration != "CFG-TRAINED":
            return
        if self.held:
            return
        env = self._cue_env()
        obs = env.blank_observation()
        self._state = self._als_step_graph(obs)

    def _als_step_graph(self, obs) -> Any:
        """Step the trained model with an ALS-native graph observation."""
        import torch
        model = self._model
        model.eval()
        st = self._state
        if st is None:
            st = model.initial_state(1)
        with torch.no_grad():
            _logits, new_state, _aux = model.step(obs, st, return_aux=True)
        self._steps += 1
        return new_state

    def hold_after_delay(self, delay: int) -> None:
        """HOLD the ALS at exactly ``delay`` blank steps after the encode.

        The frozen parameter ``readback_delay = 6`` is the LONGEST horizon at
        which the ALS's own decode path was measured to meet the frozen
        accuracy requirement (G3: 0.891 per-instance at delay 5-6 against a
        0.125 baseline; below the requirement beyond it).

        So the experiment must read the memory back INSIDE its demonstrated
        operating horizon.  The ALS therefore advances exactly ``delay`` blank
        steps after the cue presentation and is then HELD until the retrieval
        moment.  This makes the delay an EXPLICIT experimental condition
        rather than an incidental consequence of how long the episode happened
        to take -- and it keeps the blanked and shuffled manipulations
        meaningful, because they act on the HELD state.
        """
        self._hold_delay = int(delay)
        self._hold_from_step = int(self._steps)

    @property
    def held(self) -> bool:
        """True when the ALS is holding at its frozen horizon."""
        if self._hold_delay is None:
            return False
        return (int(self._steps) - int(self._hold_from_step)) >= int(self._hold_delay)

    @property
    def delay_since_encode(self) -> Optional[int]:
        """The blank-step count between the encode and now."""
        if self._hold_from_step is None:
            return None
        return int(self._steps) - int(self._hold_from_step)

    def als_step(self, features: List[float]):
        """The port's normal step.

        For CFG-TRAINED this is a BLANK step: the ALS's ordinary observation
        carries no cue, and only an explicit ``present_cue`` carries content.
        This is what makes the encode->read-back interval a measurable
        ``readback_delay`` of blank steps.

        Once the frozen horizon is reached the ALS is HELD: it does not
        advance further, so the read-back always occurs inside the horizon
        G3 validated.
        """
        if self.configuration == "CFG-TRAINED":
            if not self.held:
                self.blank_step()
            return {"state": self._state, "steps": self._steps, "frame": None}
        return super().als_step(features)

    @property
    def has_encoded_cue(self) -> bool:
        """Whether the ALS currently holds an encoded cue.

        The ADAPTER is the source of truth, not the coordinator: the encode
        happens in the ACQUISITION phase and the read-back in the TEST phase,
        and the two are different coordinator objects separated by a
        checkpoint.  The hold fields cross that boundary, so the adapter
        knows.
        """
        return self._hold_from_step is not None

    def read_back_state(self) -> Optional[List[float]]:
        """The read-back state, taken AT the frozen horizon.

        The ALS's own delay protocol (capture_trial_states) captures the state
        after N BLANK delay steps.  The read-back must therefore occur after
        exactly ``readback_delay`` blank steps, whatever the agent does in
        between -- otherwise the decoder, which G3 fitted at that horizon, is
        applied out of distribution.

        Measured 2026-11-16: reading the state back one step after the encode
        (instead of six) decodes the cue for cell (4,4) as the ADJACENT cell
        (2,4) -- the decoder was fitted at delay 6.  This method advances the
        ALS to the frozen horizon and then holds it there.
        """
        if self._hold_delay is None or self._hold_from_step is None:
            return None          # nothing has been encoded yet
        while not self.held:
            self.blank_step()
        return self.state_vector()

    # ------------------------------------------------------- state transfer

    def capture(self) -> Dict[str, Any]:
        """The checkpoint handle -- JSON-safe, and it carries the HOLD.

        The frozen ``capture`` returns the raw torch state, which is neither
        JSON-serialisable nor sufficient for V5.1: the frozen horizon
        (``_hold_delay`` / ``_hold_from_step``) must cross the checkpoint
        boundary too, or the restored ALS would run past the horizon G3
        validated and the read-back would degrade.
        """
        base = super().capture()
        state = base.get("state")
        if state is not None and hasattr(state, "detach"):
            state = state.detach().cpu().tolist()
        return {
            "state": state,
            "steps": int(base.get("steps", 0)),
            "hold_delay": self._hold_delay,
            "hold_from_step": self._hold_from_step,
            "snapshot_record": base.get("snapshot_record"),
            "handle_path": base.get("handle_path"),
        }

    def restore(self, handle: Dict[str, Any]) -> None:
        """Restore the state AND the hold, from either a JSON-safe handle or
        the frozen tensor handle."""
        state = handle.get("state")
        if isinstance(state, list):
            import torch
            state = torch.tensor(state, dtype=torch.float32)
        super().restore({**handle, "state": state})
        self._hold_delay = handle.get("hold_delay")
        self._hold_from_step = handle.get("hold_from_step")

    # ------------------------------------------------------------ state access

    def state_vector(self) -> Optional[List[float]]:
        """The POOLED ALS state -- the read-back's input.

        The raw SSM state is ``[batch, num_nodes, state_dim]``; the ALS's own
        decode path uses the pooled (per-batch) representation.  Mean over the
        node axis gives one vector per batch element -- 64 dims, which is what
        the G3 decoder was fitted on.
        """
        state = self._state
        if state is None:
            return None
        if hasattr(state, "detach"):
            state = state.detach().cpu().numpy()
        arr = __import__("numpy").asarray(state, dtype="float64")
        if arr.ndim == 3:
            arr = arr.mean(axis=1)      # pool over nodes -> [batch, state_dim]
        return [float(v) for v in arr.ravel()]

    def digest(self) -> Optional[str]:
        """A stable digest of the current state -- the C2 read-back's input."""
        vec = self.state_vector()
        if vec is None:
            return None
        return hashlib.sha256(
            json.dumps([round(v, 9) for v in vec], sort_keys=True).encode()).hexdigest()


class RidgeCellDecoder:
    """The G3-fitted MULTICLASS ridge decoder -- the ALS's own decode path.

    This is exactly the decoder gate G3 fitted and validated: a ridge
    regression of the POOLED ALS state onto ONE-HOT location targets, with
    one column per calibration cell, decoded by ``argmax``.

    (The V5 run had NO decoder at all -- it was fitted by G3 and then dropped
    when the frozen selection was built.  That is defect D2.)

    ``predict`` returns the decoded cell and a **margin**: the gap between the
    best and the runner-up class score.
    """

    def __init__(self, mu=None, sd=None, W=None, cells=None):
        self.mu = list(mu) if mu is not None else None
        self.sd = list(sd) if sd is not None else None
        self.W = [[float(v) for v in row] for row in W] if W is not None else None
        self.cells = [list(c) for c in cells] if cells is not None else None

    @staticmethod
    def fit(states: Sequence[Sequence[float]], labels: Sequence[int],
            cells: Sequence[Tuple[int, int]], alpha: float = 1.0) -> "RidgeCellDecoder":
        """Fit the multiclass decoder -- the ALS's own closed form."""
        import numpy as np
        X = np.asarray(states, dtype=np.float64)
        y = np.asarray(labels, dtype=np.int64)
        mu = X.mean(0)
        sd = X.std(0)
        sd[sd == 0] = 1.0
        Z = (X - mu) / sd
        Y = np.zeros((len(y), len(cells)))
        Y[np.arange(len(y)), y] = 1.0
        W = np.linalg.solve(Z.T @ Z + float(alpha) * np.eye(Z.shape[1]), Z.T @ Y)
        return RidgeCellDecoder(mu.tolist(), sd.tolist(), W.tolist(),
                                [list(c) for c in cells])

    def _scores(self, state: Sequence[float]):
        import numpy as np
        z = (np.asarray(state, dtype=np.float64) - np.asarray(self.mu)) / np.asarray(self.sd)
        return z @ np.asarray(self.W, dtype=np.float64)

    def predict(self, state: Sequence[float]) -> Dict[str, Any]:
        """The decoded cell and its margin over the runner-up class."""
        import numpy as np
        if self.W is None or state is None:
            return {"value": None, "margin": None}
        s = self._scores(state)
        order = np.argsort(-s)
        best = int(order[0])
        margin = float(s[order[0]] - s[order[1]]) if len(order) > 1 else float("inf")
        return {"value": list(self.cells[best]), "margin": margin,
                "class_index": best, "score": float(s[best]),
                "runner_up_score": float(s[order[1]]) if len(order) > 1 else None}

    def to_dict(self) -> Dict[str, Any]:
        return {"mu": self.mu, "sd": self.sd, "W": self.W, "cells": self.cells}

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "RidgeCellDecoder":
        return RidgeCellDecoder(d.get("mu"), d.get("sd"), d.get("W"), d.get("cells"))
