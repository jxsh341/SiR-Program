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

import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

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

    def __init__(self, model, dt: float = 1.0):
        self.model = model
        self.dt = float(dt)
        self._step_index = 0
        self.last_logits = None
        self.last_aux = None

    @staticmethod
    def _to_als_graph(graph: SIRGraphData):
        from artificial_system.data.schema import GraphData as ALSGraphData

        nf = graph.node_features
        batch_vec = graph.batch
        num_graphs = int(getattr(graph, "num_graphs", 1))

        if nf.dim() == 3:
            B, N, F = nf.shape
            nf = nf.reshape(B * N, F)
            if batch_vec is None:
                batch_vec = torch.arange(B, device=nf.device).repeat_interleave(N)
            num_graphs = max(num_graphs, B)
        elif nf.dim() != 2:
            raise ValueError(
                f"node_features must be 2-D or 3-D, got {tuple(nf.shape)}")

        return ALSGraphData(
            node_features=nf,
            edge_index=graph.edge_index,
            edge_features=graph.edge_features,
            node_mask=graph.node_mask,
            batch=batch_vec,
            num_graphs=num_graphs,
            metadata=graph.metadata or {},
        )

    def als_step(self, graph: SIRGraphData,
                 state: Optional[Any] = None) -> Tuple[ALSFrame, Any]:
        logits, new_state, aux = self.model.step(
            self._to_als_graph(graph), state, return_aux=True)
        node_embeddings = aux["node_embeddings"]          # [N, H]
        node_features = (node_embeddings.unsqueeze(0)     # [1, N, H]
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
    return RealALSShim(model, dt=dt)
