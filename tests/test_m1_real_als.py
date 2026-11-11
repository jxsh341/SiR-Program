"""Test for the REAL ALS port.

The real ALS repository lives outside this project directory. The port reaches
it read-only through the existing `src/integration/als_real.py` shim. The test
skips (not fails) when the repository is not present.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.real_als import ALS_SRC, RealALSWorkingMemory


def _als_present() -> bool:
    return (ALS_SRC / "artificial_system").is_dir()


pytestmark = pytest.mark.skipif(not _als_present(), reason="the ALS repository is not present")


def test_real_als_port_steps_inspects_captures_and_probes():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    out = wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    assert out["steps"] == 1
    summary = wm.inspect_state()
    assert summary["live_state"]["steps"] == 1
    assert summary["live_state"]["norm"] > 0.0
    handle = wm.capture()
    assert "state" in handle
    wm.restore(handle)
    probe = wm.probe([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    assert "norm" in probe


def test_real_als_probe_does_not_advance_the_real_state():
    wm = RealALSWorkingMemory(node_feature_dim=6)
    wm.als_step([0.1, 0.2, 1.0, 0.0, 0.0, 0.1])
    before = wm.inspect_state()["live_state"]["norm"]
    wm.probe([0.9, 0.9, 0.0, 0.0, 0.0, 0.9])
    after = wm.inspect_state()["live_state"]["norm"]
    assert before == after
    assert wm.inspect_state()["live_state"]["steps"] == 1


def test_coordinator_runs_with_the_real_als_in_the_loop():
    from src.m1.coordinator import Coordinator, LoopConfig
    from src.m1.environment import GridFetchEnv
    from src.m1.reference import ReferenceAssociativeMemory

    env = GridFetchEnv(seed=0)
    coord = Coordinator(
        env=env,
        working_memory=RealALSWorkingMemory(node_feature_dim=6),
        associative_memory=ReferenceAssociativeMemory(),
        config=LoopConfig(),
        episode_id="real-als",
    )
    summary = coord.run()
    assert summary["objective_complete"], summary
    # the ALS state may corroborate but is never authoritative for progress
    assert coord.state.working_memory["authoritative_for_progress"] is False
