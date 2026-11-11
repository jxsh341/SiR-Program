"""Verification of the REAL ALS inspection integration.

The delivered query API is `artificial_system.inspection.SystemHandle`
(M1-b, TECHNICAL_REPORT §10): `load`, `summary`, `probe(dataset)`,
`inspect_state(dataset)`. It is wired into the coordinator's inspection
pathway through `RealALSWorkingMemory.inspect_state()`.

These tests pin the requirements from the Stage 1 assignment:
  1. the actual delivered API is used (no invented methods);
  2. inspection is read-only - it does not change model state;
  3. inspection does not change subsequent behaviour;
  4. unsupported queries are documented, not simulated.
"""

from __future__ import annotations

import os
import sys

import pytest
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.real_als import (
    DEFAULT_INSPECTION_CHECKPOINT,
    SUPPORTED_INSPECTION_QUERIES,
    RealALSWorkingMemory,
)


def _als_present() -> bool:
    from src.m1.real_als import ALS_SRC

    return (ALS_SRC / "artificial_system").is_dir() and DEFAULT_INSPECTION_CHECKPOINT.exists()


pytestmark = pytest.mark.skipif(
    not _als_present(), reason="the ALS repository or its checkpoint is not present"
)


def _param_hash(model) -> str:
    import hashlib

    h = hashlib.sha256()
    for p in model.parameters():
        h.update(p.detach().cpu().numpy().tobytes())
    return h.hexdigest()


def _history(n: int = 6):
    return [
        [0.1 * (i + 1), 0.2, 1.0 if i % 2 else 0.0, 0.0, 0.0, 0.1 * (i + 1)] for i in range(n)
    ], [i % 2 for i in range(n)]


def test_delivered_inspection_api_is_wired_into_the_port():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    handle = wm.attach_inspection_handle()
    # the delivered class and its exact method set
    assert type(handle).__name__ == "SystemHandle"
    assert sorted(SUPPORTED_INSPECTION_QUERIES) == ["inspect_state", "load", "probe", "summary"]

    summary = wm.inspection_summary()
    assert summary["step"] == 3200 and summary["seed"] == 0
    assert summary["num_parameters"] > 0

    feats, labels = _history()
    ds = wm.build_history_dataset(feats, labels)
    state = wm.inspection_state(ds, delay=1)
    assert "state_norms" in state and "accuracy" in state and "decode" in state
    probe = wm.inspection_probe(ds)
    assert isinstance(probe, dict)

    report = wm.inspect_state()
    assert report["checkpoint_handle"] is not None
    assert report["checkpoint_handle"]["summary"]["step"] == 3200
    assert report["authoritative_for_progress"] is False


def test_unsupported_queries_are_documented_not_simulated():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    out = wm.unsupported_query("planner_state")
    assert out["supported"] is False
    assert out["query"] == "planner_state"
    assert "inspect_state" in out["supported_queries"]


def test_inspection_does_not_change_model_state():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.attach_inspection_handle()
    before = _param_hash(wm._handle.model)
    feats, labels = _history()
    ds = wm.build_history_dataset(feats, labels)
    wm.inspection_probe(ds)
    wm.inspection_state(ds, delay=1)
    wm.inspection_summary()
    after = _param_hash(wm._handle.model)
    assert before == after, "inspection changed the model parameters"


def test_inspection_does_not_change_subsequent_behaviour():
    """Two identical stepping sessions; one is inspected in between. The next
    step must produce the same output in both."""
    a = RealALSWorkingMemory(node_feature_dim=6)
    b = RealALSWorkingMemory(node_feature_dim=6)
    feats, labels = _history()
    for f in feats[:3]:
        a.als_step(f)
        b.als_step(f)

    b.attach_inspection_handle()
    ds = b.build_history_dataset(feats, labels)
    b.inspection_state(ds, delay=1)
    b.inspection_probe(ds)
    b.inspect_state()

    step = [0.9, 0.8, 1.0, 0.0, 0.0, 0.9]
    out_a = a.als_step(step)
    out_b = b.als_step(step)
    assert torch.allclose(
        out_a["state"].detach(), out_b["state"].detach()
    ), "inspection changed subsequent stepping behaviour"
    assert out_a["steps"] == out_b["steps"]


def test_coordinator_inspection_pathway_carries_the_handle_report():
    from src.m1.coordinator import Coordinator, LoopConfig
    from src.m1.environment import GridFetchEnv
    from src.m1.reference import ReferenceAssociativeMemory

    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.attach_inspection_handle()
    coord = Coordinator(
        env=GridFetchEnv(seed=0),
        working_memory=wm,
        associative_memory=ReferenceAssociativeMemory(),
        config=LoopConfig(),
        episode_id="als-inspection",
    )
    coord.step_once()
    inspect = coord.state.working_memory.get("inspect")
    assert inspect is not None
    assert inspect["source"] == "real-als-gnn-ssm"
    assert inspect["checkpoint_handle"]["summary"]["step"] == 3200
    assert inspect["authoritative_for_progress"] is False
