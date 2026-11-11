"""ICA-M1-1 location-mapping tests.

Fast tests (no substrate) pin the mapping's determinism, cue identity and
retrieval semantics. The real-substrate test is opt-in (M1_REAL_TESTS=1)
because each acquisition is a full neural simulation; when run it mirrors
Icarus's own Phase C protocol and controls.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1 import location_mapping as lm

REAL = os.environ.get("M1_REAL_TESTS") == "1"


# The cue identities, pinned verbatim against the Icarus deliverable
# (fly-cognition@8a757c7, scripts/ica_m1_experiment.py:34-37).
EXPECTED_CUES = {
    "L_A": ("GNG521", (15957, 16327)),
    "L_B": ("GNG491", (14094,)),
    "L_C": ("GNG557", (12595,)),
    "L_D": ("GNG610", (128102,)),
}


def test_cue_identities_match_the_icarus_deliverable():
    assert lm.LOCATION_CUES == EXPECTED_CUES
    assert lm.MAPPING_VERSION == "8a757c7"
    assert lm.RETRIEVAL_THRESHOLD_HZ == 41.5
    assert lm.READOUT_BODY_ID == 10331


def test_mapping_is_deterministic_and_collision_checked():
    for x in range(9):
        for y in range(7):
            assert lm.location_id_for_cell(x, y) == lm.location_id_for_cell(x, y)
            assert lm.location_id_for_cell(x, y) in lm.LOCATION_CUES
    # every grid cell resolves to a known location id (no silent fallback)
    cells = {lm.location_id_for_cell(x, y) for x in range(9) for y in range(7)}
    assert cells <= set(lm.LOCATION_IDS)
    with pytest.raises(KeyError):
        lm.cue_for_location("L_Z")


def test_mapping_table_is_explicit_with_provenance():
    table = lm.mapping_table()
    assert len(table) == 4
    for row in table:
        assert row["mapping_id"] == "ICA-M1-1"
        assert row["mapping_version"] == "8a757c7"
        assert "fly-cognition@8a757c7" in row["source"]
        assert row["innate_mn9_hz"] == 0.0  # Phase B: all four cues innately silent


def test_retrieval_semantics_frozen_threshold_plus_checks():
    # correct cue, registered, above threshold -> retrieval
    assert lm.is_retrieval(84.0, "L_A", True) is True
    assert lm.is_retrieval(41.5, "L_A", True) is True  # threshold is inclusive
    # readout alone is NOT evidence: no association registered -> no
    assert lm.is_retrieval(83.0, "L_A", False) is False
    # below threshold -> no
    assert lm.is_retrieval(0.0, "L_A", True) is False
    assert lm.is_retrieval(41.4, "L_A", True) is False
    # innate activity is not retrieval (baseline is 0.0 for all four cues)
    assert lm.is_retrieval(0.0, "L_B", True) is False


@pytest.mark.skipif(not REAL, reason="set M1_REAL_TESTS=1 to run the real Icarus substrate")
def test_real_substrate_location_acquire_retrieve_and_controls():
    """Mirrors Icarus Phase C (results/ica_m1/association.json) through the
    Hybrid mapping: acquire L_A, retrieve L_A (frozen threshold), wrong-cue
    L_B control, 5 blank trials retention."""
    from src.m1.real_icarus import RealIcarusAssociativeMemory, load_cue_populations

    pops = load_cue_populations()
    memory = RealIcarusAssociativeMemory(
        cue_populations={k: list(v[1]) for k, v in lm.LOCATION_CUES.items()},
        drive_body_ids=tuple(pops["sugar"]),
        n_trials=20,
        seed_base=3_500_000,  # disjoint from the n=1 probe's 3_300_000 base
    )
    # innate baseline on the pristine substrate: all location cues silent
    for loc in lm.LOCATION_IDS:
        pre = memory.retrieve_location(loc, seed=1)
        assert pre["readout_hz"] == 0.0, (loc, pre)
        assert pre["retrieved"] is False

    acquired = memory.acquire_location("L_A", n_trials=20, seed_base=3_500_000)
    assert acquired["n_edges"] > 0 and acquired["footprint_sha256"]
    assert acquired["location_id"] == "L_A"
    assert memory.location_of(acquired["id"]) == "L_A"

    correct = memory.retrieve_location("L_A", seed=2)
    assert correct["retrieved"] is True
    assert correct["readout_hz"] >= 41.5
    assert correct["classification"] == "correct_cue_retrieval"
    assert correct["association_registered"] is True

    wrong = memory.retrieve_location("L_B", seed=3)
    assert wrong["readout_hz"] < 41.5
    assert wrong["retrieved"] is False
    assert wrong["association_registered"] is False

    # 5 blank (no-port) trials: weight hash unchanged, retrieval persists
    from fly.api import InputEvent

    sub = memory._load()
    h0 = correct["weight_hash"]
    for i in range(5):
        sub.step(InputEvent(duration_ms=1000.0, seed=3_600_000 + i, ports=()))
    post = memory.retrieve_location("L_A", seed=4)
    assert post["weight_hash"] == h0
    assert post["retrieved"] is True
