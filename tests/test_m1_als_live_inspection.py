"""ALS-M1-LIVE-INSPECT/1.0 integration tests against the REAL ALS.

The delivered interface (artificial_cns commits 55d7086 / f901870) is
`inspection.LiveSessionHandle.capture(model, optimizer, trainers, envs,
session_id)` with `query(name, **kwargs)` dispatch over
summary / probe / inspect_state / state_digest / availability, contract
version "ALS-M1-LIVE-INSPECT/1.0".

These tests verify, on the real implementation: capture at a boundary,
query schemas, unsupported-query behaviour, snapshot identity and digest
preservation, no mutation of the live model, subsequent-execution
equivalence, stale-snapshot marking, and checkpoint compatibility.
"""

from __future__ import annotations

import os
import sys

import pytest
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.real_als import (
    DEFAULT_INSPECTION_CHECKPOINT,
    LIVE_CONTRACT_VERSION,
    SUPPORTED_LIVE_QUERIES,
    RealALSWorkingMemory,
)


def _als_present() -> bool:
    from src.m1.real_als import ALS_SRC

    return (ALS_SRC / "artificial_system").is_dir()


pytestmark = pytest.mark.skipif(not _als_present(), reason="the ALS repository is not present")


def test_capture_returns_snapshot_identity_at_a_boundary():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    rec = wm.capture_live_snapshot(session_id="test-session", boundary="test_boundary")
    assert rec["mode"] == "live_snapshot"
    assert rec["contract_version"] == LIVE_CONTRACT_VERSION == "ALS-M1-LIVE-INSPECT/1.0"
    assert rec["session_id"] == "test-session"
    assert rec["captured_at_step"] == 1
    assert rec["boundary"] == "test_boundary"
    assert rec["captured_digest"] and len(rec["captured_digest"]) == 64
    # the captured digest equals the live model's digest at capture time
    assert rec["captured_digest"] == rec["live_digest_at_capture"] == wm.live_digest()


def test_query_schemas_and_unsupported_behaviour():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    wm.capture_live_snapshot(session_id="q")
    for name in ("summary", "availability", "state_digest"):
        out = wm.live_query(name)
        assert out["supported"] is True, (name, out)
        assert out["mode"] == "live_snapshot"
        assert out["contract_version"] == LIVE_CONTRACT_VERSION
        assert "snapshot_identity" in out
    # probe / inspect_state require a dataset argument
    for name in ("probe", "inspect_state"):
        out = wm.live_query(name)
        assert out["supported"] is False and "dataset" in out["reason"]
    # unknown queries are explicit, never simulated
    out = wm.live_query("planner_state")
    assert out["supported"] is False
    assert "supported queries" in out["reason"]
    assert set(SUPPORTED_LIVE_QUERIES) == {
        "summary", "probe", "inspect_state", "state_digest", "availability"
    }


def test_live_query_attaches_snapshot_identity_and_staleness():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    wm.capture_live_snapshot(session_id="s")
    out = wm.live_query("summary")
    ident = out["snapshot_identity"]
    assert ident["current"] is True and ident["stale"] is False
    assert ident["captured_at_step"] == 1
    # the live session advances: the snapshot must now be labelled STALE
    wm.als_step([0.2, 0.2, 0.0, 0.0, 0.0, 0.2])
    out2 = wm.live_query("summary")
    assert out2["snapshot_identity"]["stale"] is True
    assert out2["snapshot_identity"]["current"] is False
    # the captured digest is frozen and unchanged by the advancing session
    assert out2["snapshot_identity"]["captured_digest"] == ident["captured_digest"]


def test_inspection_does_not_mutate_the_live_model_or_optimizer_counters():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    before = wm.live_digest()
    wm.capture_live_snapshot(session_id="ro")
    wm.live_query("summary")
    wm.live_query("availability")
    wm.live_query("state_digest")
    feats, labels = [0.1, 0.2, 1.0, 0.0, 0.0, 0.1], [1]
    # the LIVE model was built with the port's dims (6), not the checkpoint's
    ds = wm.build_history_dataset([feats] * 6, labels * 6, node_feature_dim=6, num_nodes=1)
    wm.live_query("inspect_state", dataset=ds, delay=1)
    wm.live_query("probe", dataset=ds)
    wm.live_query("nonsense")
    after = wm.live_digest()
    assert before == after, "live inspection mutated the live model"
    assert wm._steps == 1, "inspection advanced the port's step counter"


def test_subsequent_execution_is_equivalent_to_an_uninspected_twin():
    a = RealALSWorkingMemory(node_feature_dim=6)
    b = RealALSWorkingMemory(node_feature_dim=6)
    step = [0.1, 0.2, 1.0, 0.0, 0.0, 0.1]
    a.als_step(step)
    b.als_step(step)
    # inspect b in between (capture + every supported query)
    b.capture_live_snapshot(session_id="twin")
    b.live_query("summary")
    b.live_query("availability")
    b.live_query("state_digest")
    ds = b.build_history_dataset([step] * 6, [0, 1] * 3, node_feature_dim=6, num_nodes=1)
    b.live_query("inspect_state", dataset=ds, delay=1)
    b.live_query("probe", dataset=ds)
    nxt = [0.9, 0.8, 1.0, 0.0, 0.0, 0.9]
    out_a = a.als_step(nxt)
    out_b = b.als_step(nxt)
    assert torch.allclose(out_a["state"].detach(), out_b["state"].detach())
    assert out_a["steps"] == out_b["steps"] == 2


def test_checkpoint_inspection_still_works_alongside_live_inspection():
    if not DEFAULT_INSPECTION_CHECKPOINT.exists():
        pytest.skip("no ALS checkpoint present")
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.attach_inspection_handle()  # SystemHandle (checkpoint mode) unchanged
    assert wm.inspection_summary()["step"] == 3200
    wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    wm.capture_live_snapshot(session_id="both")
    report = wm.inspect_state()
    # both modes coexist and are labelled distinctly
    assert report["checkpoint_handle"] is not None
    assert report["live_snapshot"] is not None
    assert report["live_snapshot"]["mode"] == "live_snapshot"
    assert report["checkpoint_handle"]["summary"]["step"] == 3200
    assert report["authoritative_for_progress"] is False
