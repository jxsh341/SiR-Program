"""The REAL Artificial Learning System, behind the adapter's protocol.

This is the promoted version of the shim that
`prototypes/real_substrate_readiness_probe.py` used to prove the ALS can
be driven. It lives here, in the integration module, because the
reconnaissance established it is a supported path rather than a probe.

What it does
------------
The ALS's `GraphTemporalModel.step(graph, state)` returns
`(logits, state, aux)`. The adapter's protocol wants
`als_step(graph, state) -> (ALSFrame, state)` with 3-D node features. The
mapping is: the ALS's per-node embeddings become the frame's node
features, unsqueezed to `[B, N, H]`.

**Node identity is preserved.** The ALS's `GraphEncoder` returns `[N, H]`
per-node embeddings and pools only afterwards, so nothing is lost at this
boundary. No pooling happens here.

Two REAL schema differences between the two `GraphData` classes, both
found by running the code rather than reading it:

1. `num_graphs` - the ALS's `GraphData` has it; the prototype's does not.
2. Node-feature rank - the ALS declares `node_features` as `[N, F]` (a
   single graph, with a `batch` vector for disjoint-union batching),
   while the adapter's contract probes with `[B, N, F]`. A batched input
   must be flattened with the batch vector rebuilt, or the ALS's own
   validation and its LayerNorm-batched message passing break.

The ALS's learning is untouched: this module only adapts the interface.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
from torch import Tensor

from ..core import GraphData as SIRGraphData
from .protocols import ALSFrame

ALS_SRC = Path(r"C:\Users\user\Artificial Learning System\artificial_cns\src")


class RealALSShim:
    """The real ALS `GraphTemporalModel` as an `ALSSubstrate`.

    `dt` is the ALS's own step interval. The ALS has no physical clock -
    time is implicit in the step index - so this is a CONTRACT clock: it
    is what the adapter's TimingContract compares against the Icarus's.
    Under Option A it is set so that one ALS step is one Icarus trial.
    """

    def __init__(self, model, dt: float = 1.0, node_feature_dim: Optional[int] = None):
        self.model = model
        self.dt = float(dt)
        self.node_feature_dim = node_feature_dim
        self._step_index = 0
        self._optimiser = None
        self.last_logits = None
        self.last_aux = None

    @staticmethod
    def _to_als_graph(graph: SIRGraphData):
        """SIR GraphData -> the ALS's own GraphData class.

        THREE real schema differences between the two GraphData classes,
        all found by running the code rather than reading it:

        1. `num_graphs`. The ALS's GraphData carries it; the Hybrid
           Prototype's GraphData does NOT (it has node_features,
           edge_index, edge_features, node_mask, batch, metadata).
           Default it.

        2. NODE-FEATURE RANK. The adapter's contract probes with
           `[B, N, F]` (batched). The ALS declares `node_features` as
           `[N, F_node]` - a SINGLE graph, with a `batch` vector for
           disjoint-union batching. A batched input must be flattened to
           `[B*N, F]`.

        3. THE EDGE INDEX MUST BE OFFSET. The ALS's message passing
           indexes `h[src]`, so a disjoint union needs every graph's
           edges shifted by its own node offset. Without the offset, a
           batched graph sends messages ACROSS samples - the messages
           leak between the batch elements, and the batched result
           differs from the per-sample result. This is the same
           class of bug the batching-equivalence test was written for.

        Returns `(als_graph, batch_shape)` so the caller can restore the
        frame's shape.
        """
        from artificial_system.data.schema import GraphData as ALSGraphData

        nf = graph.node_features
        edge_index = graph.edge_index
        batch_vec = graph.batch
        num_graphs = int(getattr(graph, "num_graphs", 1))
        batch_shape = None

        if nf.dim() == 3:
            B, N, F = nf.shape
            nf = nf.reshape(B * N, F)
            if batch_vec is None:
                batch_vec = torch.arange(B, device=nf.device).repeat_interleave(N)
            else:
                batch_vec = batch_vec.reshape(B, N).reshape(-1)
            num_graphs = max(num_graphs, B)
            if edge_index.numel() > 0:
                offsets = (torch.arange(B, device=edge_index.device) * N)
                src = edge_index[0].unsqueeze(1) + offsets.unsqueeze(0)
                dst = edge_index[1].unsqueeze(1) + offsets.unsqueeze(0)
                edge_index = torch.cat([src, dst], dim=0).reshape(2, -1)
            batch_shape = (B, N)
        elif nf.dim() != 2:
            raise ValueError(
                f"node_features must be 2-D or 3-D, got {tuple(nf.shape)}")

        als_graph = ALSGraphData(
            node_features=nf,
            edge_index=edge_index,
            edge_features=graph.edge_features,
            node_mask=graph.node_mask,
            batch=batch_vec,
            num_graphs=num_graphs,
            metadata=graph.metadata or {},
        )
        return als_graph, batch_shape

    def als_step(self, graph: SIRGraphData,
                 state: Optional[Any] = None) -> Tuple[ALSFrame, Any]:
        als_graph, batch_shape = self._to_als_graph(graph)
        logits, new_state, aux = self.model.step(
            als_graph, state, return_aux=True)
        node_embeddings = aux["node_embeddings"]          # [N_total, H]
        if batch_shape is not None:
            B, N = batch_shape
            node_embeddings = node_embeddings.reshape(B, N, -1)
        node_features = (node_embeddings.unsqueeze(0)     # [1, B, N, H]
                         if node_embeddings.dim() == 2 else node_embeddings)
        frame = ALSFrame(
            node_features=node_features,
            continuous_state=new_state,
            step_index=self._step_index,
        )
        self._step_index += 1
        self.last_logits = logits
        self.last_aux = aux
        return frame, new_state

    def parameters(self):
        return self.model.parameters()

    def named_parameters(self):
        return self.model.named_parameters()

    def modules(self):
        """The validator's `_infer_input_width` walks `substrate.modules()`
        looking for the first `nn.Linear`. Without this the validator
        cannot infer the ALS's input width and would SKIP the shape probe
        entirely - a false PASS."""
        return self.model.modules()

    # -- checkpoint and restore pass-through ---------------------------------
    #
    # SIR-ICE implementation change 3. The ALS already ships a VERIFIED
    # resumable execution state (`save_execution_state` / `resume_execution_state`,
    # which carry the model, the optimiser and the RNG states - the ALS's own
    # agent verified 4/4 bit-identical control==resume). This pass-through makes
    # that reachable from the Hybrid integration and adds the state identity the
    # experiment's receipts need. It re-implements NOTHING: the payload is the
    # ALS's own.

    def attach_optimiser(self, optimiser) -> None:
        """Bind the ALS's optimiser, so the checkpoint carries its state."""
        self._optimiser = optimiser

    @property
    def optimiser(self):
        return self._optimiser

    def parameter_hash(self) -> str:
        """SHA-256 over the parameter vector in a FIXED (sorted) name order.

        This is the ALS's state identity of record for the participation
        receipts: it changes iff a parameter changes.
        """
        digest = hashlib.sha256()
        for name, tensor in sorted(self.model.state_dict().items()):
            digest.update(name.encode("utf-8"))
            digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        return digest.hexdigest()

    def optimiser_step_count(self) -> int:
        """How many optimiser steps this ALS has taken (0 when none is bound)."""
        if self._optimiser is None:
            return 0
        state = self._optimiser.state_dict().get("state", {})
        counts = [int(v.get("step", 0)) for v in state.values()
                  if isinstance(v, dict) and "step" in v]
        return max(counts) if counts else 0

    def save_checkpoint(self, path) -> Dict[str, Any]:
        """Save a fully resumable ALS state through the ALS's OWN utilities.

        The payload carries the model, the optimiser and the RNG states, so a
        restore in a FRESH process reproduces the ALS's behaviour, not merely
        its weights.
        """
        from artificial_system.utils import checkpoints as als_checkpoints

        path = Path(path)
        extra: Dict[str, Any] = {"dt": self.dt}
        if self.node_feature_dim is not None:
            extra["node_feature_dim"] = int(self.node_feature_dim)
        als_checkpoints.save_execution_state(
            path, self.model, self._optimiser,
            global_step=self._step_index,
            config={"dt": self.dt},
            seed=0,
            extra=extra)
        return {"path": str(path), "parameter_hash": self.parameter_hash(),
                "global_step": self._step_index,
                "bytes": path.stat().st_size if path.exists() else 0}

    def load_checkpoint(self, path) -> Dict[str, Any]:
        """Restore a state saved by `save_checkpoint` into this live ALS."""
        from artificial_system.utils import checkpoints as als_checkpoints

        payload = als_checkpoints.resume_execution_state(
            Path(path), self.model, self._optimiser)
        self._step_index = int(payload.get("global_step", self._step_index))
        return {"path": str(path), "parameter_hash": self.parameter_hash(),
                "global_step": self._step_index, "restored": True}


def load_real_als(node_feature_dim: int,
                  hidden_dim: int = 64,
                  layers: int = 2,
                  state_dim: int = 64,
                  num_actions: int = 2,
                  pooling: str = 'mean',
                  dt: float = 1.0,
                  seed: int = 42,
                  repo: Path = ALS_SRC) -> RealALSShim:
    """Build the real ALS and wrap it.

    The model is assembled with the ALS's OWN `build_model` from its own
    config schema, so the wrapper inherits the ALS's architecture exactly
    as that repository defines it.
    """
    repo = Path(repo)
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from artificial_system.models.gnn_ssm import build_model

    torch.manual_seed(seed)
    cfg = {
        "gnn": {"hidden_dim": hidden_dim, "layers": layers},
        "ssm": {"state_dim": state_dim, "output_dim": state_dim},
        "readout": {"pooling": pooling},
    }
    model = build_model(cfg, node_feature_dim=node_feature_dim,
                        num_actions=num_actions)
    return RealALSShim(model, dt=dt, node_feature_dim=node_feature_dim)
