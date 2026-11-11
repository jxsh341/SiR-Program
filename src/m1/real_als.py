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

ALS_REPO = Path(
    os.environ.get(
        "ALS_REPO",
        r"C:\Users\user\Artificial Learning System\artificial_cns",
    )
)

# The delivered inspection API (artificial_system.inspection.SystemHandle)
# supports EXACTLY these read-only queries. Anything else is reported as
# unsupported - never simulated.
SUPPORTED_INSPECTION_QUERIES = ("load", "summary", "probe", "inspect_state")

# The delivered base checkpoint used for the inspection integration. Its
# dims come from its own config (config.graph.*); model_dims is absent in
# this legacy checkpoint, so SystemHandle.load requires them explicitly.
DEFAULT_INSPECTION_CHECKPOINT = (
    ALS_REPO / "results" / "base" / "seed_000" / "checkpoint.pt"
)
DEFAULT_INSPECTION_DIMS = dict(
    node_feature_dim=16, edge_feature_dim=4, num_actions=2, num_nodes=100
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
        self._handle = None
        self._handle_path: Optional[str] = None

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
        """Read-only summary, mapped into the coordinator's inspection pathway.

        Two layers, kept distinct:
          * `live_state` — the stepping session's own state (norm, steps);
          * `checkpoint_handle` — the delivered `inspection.SystemHandle`
            report, when one is attached (see `attach_inspection_handle`).

        The ALS state is never authoritative for progress (see the module
        docstring), so the report is labelled accordingly.
        """
        live = {"steps": self._steps, "state": None, "norm": 0.0}
        if self._state is not None:
            state = self._state
            if hasattr(state, "detach"):
                state = state.detach()
            try:
                live["norm"] = float(torch.as_tensor(state).norm().item())
            except Exception:
                live["norm"] = 0.0
        report: Dict[str, Any] = {
            "source": self.name,
            "live_state": live,
            "authoritative_for_progress": False,
            "supported_inspection_queries": list(SUPPORTED_INSPECTION_QUERIES),
        }
        if self._handle is not None:
            report["checkpoint_handle"] = {
                "path": self._handle_path,
                "summary": self.inspection_summary(),
            }
        else:
            report["checkpoint_handle"] = None
        return report

    # ------------------------------------------- delivered inspection handle

    def attach_inspection_handle(
        self,
        checkpoint_path=DEFAULT_INSPECTION_CHECKPOINT,
        **dims,
    ) -> Any:
        """Attach the delivered `inspection.SystemHandle` for a real ALS checkpoint.

        The handle is a CHECKPOINT query API, not a live-session one: it
        rebuilds the model from the checkpoint and exposes `summary`,
        `probe(dataset)` and `inspect_state(dataset)`. It does not see the
        stepping session's live state. That distinction is recorded in
        `docs/M1_ALS_INSPECTION_INTEGRATION.md`, and a live-session
        inspection handle is listed as a requirement for the ALS agent.
        """
        if str(ALS_SRC) not in sys.path:
            sys.path.insert(0, str(ALS_SRC))
        from artificial_system.inspection import SystemHandle

        merged = dict(DEFAULT_INSPECTION_DIMS)
        merged.update(dims)
        self._handle = SystemHandle.load(str(checkpoint_path), **merged)
        self._handle_path = str(checkpoint_path)
        return self._handle

    def inspection_summary(self) -> Dict[str, Any]:
        """`SystemHandle.summary()` — the execution summary stored with the checkpoint."""
        if self._handle is None:
            return {"supported": False, "reason": "no inspection handle attached"}
        return dict(self._handle.summary())

    def inspection_probe(self, dataset) -> Dict[str, Any]:
        """`SystemHandle.probe(dataset)` — the registered task-accuracy probe."""
        if self._handle is None:
            return {"supported": False, "reason": "no inspection handle attached"}
        return self._handle.probe(dataset)

    def inspection_state(self, dataset, delay: int = 3) -> Dict[str, Any]:
        """`SystemHandle.inspect_state(dataset)` — trial-point state capture +
        held-out decode + state norms + accuracy."""
        if self._handle is None:
            return {"supported": False, "reason": "no inspection handle attached"}
        out = self._handle.inspect_state(dataset, delay=delay)
        # keep the report serialisable: tensors -> shapes/norms only
        return {
            "state_norms": out.get("state_norms"),
            "decode": out.get("decode"),
            "accuracy": out.get("accuracy"),
            "delay": out.get("delay"),
            "n_state_points": {
                k: list(v.shape) for k, v in out.get("states", {}).items()
                if hasattr(v, "shape")
            },
        }

    def unsupported_query(self, name: str) -> Dict[str, Any]:
        """Anything outside SUPPORTED_INSPECTION_QUERIES is documented, not faked."""
        return {
            "supported": False,
            "query": name,
            "supported_queries": list(SUPPORTED_INSPECTION_QUERIES),
            "note": (
                "the delivered ALS inspection API exposes only load/summary/probe/"
                "inspect_state; this query is not simulated"
            ),
        }

    @staticmethod
    def build_history_dataset(
        feature_history: List[List[float]],
        labels: List[int],
        node_feature_dim: int = DEFAULT_INSPECTION_DIMS["node_feature_dim"],
        num_nodes: int = DEFAULT_INSPECTION_DIMS["num_nodes"],
    ):
        """Build the dataset shape the delivered inspection API expects.

        Each episode observation becomes one graph instance (num_nodes nodes,
        the observation's feature vector broadcast over the marker-clean
        channels), labelled with a binary progress label. This is the input
        shape `ConnectivityDataset`/`observe_instances` consume.
        """
        if str(ALS_SRC) not in sys.path:
            sys.path.insert(0, str(ALS_SRC))
        from artificial_system.data.schema import GraphData as ALSGraphData
        from artificial_system.data.graph_tasks import ConnectivityDataset

        graphs = []
        for feats in feature_history:
            vec = list(feats)[:node_feature_dim]
            vec += [0.0] * (node_feature_dim - len(vec))
            node_features = torch.tensor([vec] * num_nodes, dtype=torch.float32)
            node_features[:, :2] = 0.0  # marker channels clean, as the ALS expects
            graphs.append(
                ALSGraphData(
                    node_features=node_features,
                    edge_index=torch.zeros((2, 0), dtype=torch.long),
                )
            )
        return ConnectivityDataset(
            graphs=graphs, labels=torch.tensor(labels, dtype=torch.long)
        )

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
