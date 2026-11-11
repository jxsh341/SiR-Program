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
import hashlib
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

# The delivered live-inspection contract (ALS-M1-LIVE-INSPECT/1.0,
# artificial_cns commit 55d7086, docs commit f901870). Read from the source,
# not assumed:
#   inspection.CONTRACT_VERSION          = "ALS-M1-LIVE-INSPECT/1.0"
#   inspection.SUPPORTED_LIVE_QUERIES    = (summary, probe, inspect_state,
#                                           state_digest, availability)
#   LiveSessionHandle.capture(model, optimizer=None, trainers=None,
#                             envs=None, session_id=None)
#   handle.query(name, **kwargs) -> {"supported": True/False, mode,
#                                    contract_version, ...}
LIVE_CONTRACT_VERSION = "ALS-M1-LIVE-INSPECT/1.0"
SUPPORTED_LIVE_QUERIES = (
    "summary", "probe", "inspect_state", "state_digest", "availability",
)


class _PortStepView:
    """Adapter that exposes the Hybrid port's own step counter to
    `LiveSessionHandle.capture(trainers=...)`, which reads
    `trainer.execution_state()["global_step"]`. This is the port's counter,
    labelled as such — it is NOT an ALS Trainer."""

    def __init__(self, get_steps):
        self._get_steps = get_steps

    def execution_state(self) -> Dict[str, int]:
        return {"global_step": int(self._get_steps())}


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
        self._live_handle = None
        self._snapshot_record: Optional[Dict[str, Any]] = None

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
        if getattr(self, "_snapshot_record", None) is not None:
            rec = self._snapshot_record
            report["live_snapshot"] = {
                **rec,
                "stale": self._steps > int(rec["captured_at_step"]),
                "current": self._steps == int(rec["captured_at_step"]),
                "live_digest_now": self.live_digest(),
            }
        else:
            report["live_snapshot"] = None
        return report

    # ------------------------------------------- delivered inspection handle

    # ------------------------------------------- delivered LIVE inspection
    #
    # ALS-M1-LIVE-INSPECT/1.0: LiveSessionHandle.capture() snapshots the live
    # session at an execution boundary. The snapshot is FROZEN and detached;
    # queries run on the copy. STALE-SNAPSHOT POLICY: a snapshot is only
    # "current" while the live session has not advanced past the capture
    # step. An older snapshot is always labelled stale, never presented as
    # the current ALS state.

    def capture_live_snapshot(
        self, session_id: Optional[str] = None, boundary: str = "coordinator_stage_boundary"
    ) -> Dict[str, Any]:
        """Capture a frozen live snapshot at the current execution boundary.

        Returns the snapshot identity record: mode, contract version,
        session id, captured execution version (step), parameter digest,
        capture boundary, and the digest of the LIVE model at capture time
        (read-only canary for the no-mutation tests).
        """
        shim = self._load()
        if str(ALS_SRC) not in sys.path:
            sys.path.insert(0, str(ALS_SRC))
        from artificial_system.inspection import LiveSessionHandle, parameter_digest

        sid = session_id or f"{self.name}-episode"
        live_digest_before = parameter_digest(shim.model)
        handle = LiveSessionHandle.capture(
            model=shim.model,
            trainers={"hybrid_port_step_counter": _PortStepView(lambda: self._steps)},
            session_id=sid,
        )
        self._live_handle = handle
        self._snapshot_record = {
            "mode": "live_snapshot",
            "contract_version": LIVE_CONTRACT_VERSION,
            "session_id": sid,
            "captured_at_step": self._steps,
            "captured_digest": handle._meta["captured_digest"],
            "live_digest_at_capture": live_digest_before,
            "boundary": boundary,
            "num_parameters": handle._meta["num_parameters"],
        }
        return dict(self._snapshot_record)

    def live_query(self, name: str, **kwargs) -> Dict[str, Any]:
        """Uniform dispatch over the delivered `LiveSessionHandle.query`.
        Unsupported queries come back as {"supported": False, ...} — never
        simulated."""
        if getattr(self, "_live_handle", None) is None:
            return {"supported": False, "reason": "no live snapshot captured"}
        out = self._live_handle.query(name, **kwargs)
        # attach snapshot identity + staleness to EVERY response
        rec = getattr(self, "_snapshot_record", {})
        out["snapshot_identity"] = {
            "mode": rec.get("mode"),
            "contract_version": rec.get("contract_version"),
            "session_id": rec.get("session_id"),
            "captured_at_step": rec.get("captured_at_step"),
            "captured_digest": rec.get("captured_digest"),
            "boundary": rec.get("boundary"),
            "stale": self._steps > int(rec.get("captured_at_step", self._steps)),
            "current": self._steps == int(rec.get("captured_at_step", self._steps)),
        }
        return out

    def live_digest(self) -> str:
        """Parameter digest of the LIVE model right now (read-only canary)."""
        shim = self._load()
        if str(ALS_SRC) not in sys.path:
            sys.path.insert(0, str(ALS_SRC))
        from artificial_system.inspection import parameter_digest

        return parameter_digest(shim.model)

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
            state = None
        else:
            state = self._state
            if hasattr(state, "detach"):
                state = state.detach().cpu()
        return {
            "state": state,
            "steps": self._steps,
            "snapshot_record": dict(self._snapshot_record) if self._snapshot_record else None,
            "handle_path": self._handle_path,
        }

    def restore(self, handle: Dict[str, Any]) -> None:
        self._state = handle.get("state")
        self._steps = int(handle.get("steps", 0))
        self._snapshot_record = handle.get("snapshot_record")
        self._handle_path = handle.get("handle_path")
        self._live_handle = None  # a live handle is process-local; restored snapshots
        # are re-labelled by capture_live_snapshot on the next boundary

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
