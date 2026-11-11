"""Stage 2 coordinator integration tests.

Combined ALS + Icarus operation, state attribution (the two memory mechanisms
stay separate), inspection/retrieval metadata in the cognitive state, journal
integrity, and negative-control discrimination. The ALS port is the REAL
model; the Icarus side uses a LABELLED MOCK for the fast path (the real
substrate test lives in test_m1_location_mapping.py, opt-in).
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.coordinator import Coordinator, LoopConfig
from src.m1.environment import GridFetchEnv
from src.m1.reference import ReferenceAssociativeMemory


def _als_present() -> bool:
    from src.m1.real_als import ALS_SRC

    return (ALS_SRC / "artificial_system").is_dir()


requires_als = pytest.mark.skipif(not _als_present(), reason="the ALS repository is not present")


class _MockIcarusLocationMemory(ReferenceAssociativeMemory):
    """LABELLED MOCK of the location-aware Icarus port (fast path). The real
    substrate contract is tested in test_m1_location_mapping.py."""

    def __init__(self):
        super().__init__()
        self.mock = True

    def retrieve_location(self, location_id, seed=0):
        return {
            "supported": True,
            "location_id": location_id,
            "grn": "GNG521",
            "cue_body_ids": [15957, 16327],
            "readout_hz": 84.0,
            "threshold_hz": 41.5,
            "innate_mn9_hz": 0.0,
            "association_registered": True,
            "associations": ["assoc_mock"],
            "retrieved": True,
            "classification": "correct_cue_retrieval",
            "mapping_id": "ICA-M1-1",
            "mapping_version": "8a757c7",
        }


@requires_als
def test_coordinator_records_als_live_inspection_with_full_provenance():
    from src.m1.real_als import RealALSWorkingMemory

    coord = Coordinator(
        env=GridFetchEnv(seed=0),
        working_memory=RealALSWorkingMemory(node_feature_dim=6),
        associative_memory=ReferenceAssociativeMemory(),
        config=LoopConfig(),
        episode_id="stage2-als",
    )
    coord.step_once()
    insp = coord.state.als_inspection
    assert insp["owner"] == "ALS"
    assert insp["snapshot"]["mode"] == "live_snapshot"
    assert insp["snapshot"]["contract_version"] == "ALS-M1-LIVE-INSPECT/1.0"
    assert insp["snapshot"]["captured_digest"]
    assert insp["summary_supported"] is True
    assert insp["unsupported_query_example"]["supported"] is False
    # the env hash recorded at the stage-2 boundary matches the journal event
    # (the env advances later in the step, so compare against the journal)
    events = [e for e in coord.journal.entries if e.kind == "als_live_inspection"]
    assert events and events[0].actor == "als"
    assert insp["env_state_hash"] == events[0].payload["env_state_hash"]
    assert len(insp["env_state_hash"]) == 64
    assert events[0].payload["contract_version"] == "ALS-M1-LIVE-INSPECT/1.0"
    assert coord.journal.verify_chain()


def test_coordinator_records_icarus_retrieval_separately_from_als_state():
    coord = Coordinator(
        env=GridFetchEnv(seed=0),
        working_memory=None,
        associative_memory=_MockIcarusLocationMemory(),
        config=LoopConfig(),
        episode_id="stage2-icarus",
    )
    coord.step_once()
    ret = coord.state.icarus_retrieval
    assert ret["owner"] == "Icarus"
    assert ret["retrieved"] is True and ret["readout_hz"] == 84.0
    assert ret["threshold_hz"] == 41.5
    assert ret["mapping_id"] == "ICA-M1-1" and ret["mapping_version"] == "8a757c7"
    # the two memory mechanisms are NOT merged:
    assert "icarus_retrieval" not in coord.state.working_memory
    assert "als_inspection" not in coord.state.retrieved_memories[0]
    events = [e for e in coord.journal.entries if e.kind == "icarus_retrieval"]
    assert events and events[0].actor == "icarus"
    assert events[0].payload["readout_hz"] == 84.0
    assert coord.journal.verify_chain()


@requires_als
def test_combined_real_als_plus_location_memory_end_to_end():
    from src.m1.real_als import RealALSWorkingMemory

    coord = Coordinator(
        env=GridFetchEnv(seed=0),
        working_memory=RealALSWorkingMemory(node_feature_dim=6),
        associative_memory=_MockIcarusLocationMemory(),
        config=LoopConfig(),
        episode_id="stage2-combined",
    )
    summary = coord.run()
    assert summary["objective_complete"], summary
    assert coord.state.als_inspection["snapshot"]["mode"] == "live_snapshot"
    assert coord.state.icarus_retrieval["owner"] == "Icarus"
    # the ALS snapshot from the LAST capture is marked stale once the session
    # advanced past it - never presented as current
    insp = coord.state.working_memory["inspect"]
    assert insp["live_snapshot"] is not None
    assert insp["live_snapshot"]["stale"] is True  # session advanced after capture
    assert coord.journal.verify_chain()


def test_negative_controls_still_discriminate():
    from src.m1.experiment import run_impossible_condition

    result = run_impossible_condition(0)
    assert result["passed"]
    assert result["impossible"]["stopped_reason"].startswith("GOAL_UNREACHABLE")
    assert result["reachable_control"]["objective_complete"]
