"""Tests for the V6 gate suite.

The gate suite is what must hold BEFORE V6 is authorized to run. Its tests
have two jobs:

  * the REAL preregistration passes every gate -- the suite is not
    decorative, and the protocol as written is executable;
  * each gate FAILS on a deliberately broken preregistration -- so the
    suite is not decorative in the other direction either.

The tests read the real preregistration and the real frozen gate record.
They consume no seed, run no experiment, freeze nothing and authorize
nothing.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v6_gates import (GATES_PATH, PREREG_PATH, REQUIRED_ELEMENTS,
                             gate_v6_g1_preregistration_complete,
                             gate_v6_g2_plan_single_sourced,
                             gate_v6_g3_readback_resolves,
                             gate_v6_g4_checks_implemented,
                             gate_v6_g5_seed_band_disjoint,
                             gate_v6_g6_no_instrument,
                             gate_v6_g7_claim_vocabulary,
                             gate_v6_g8_replicates_distinct, run_v6_gates)
from src.m1.v6_contract import check_gate_result_uniform


@pytest.fixture(scope="session")
def prereg() -> dict:
    return json.loads(PREREG_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def gates_record() -> dict:
    return json.loads(GATES_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def codebook(gates_record: dict) -> list:
    g3 = next(r for r in gates_record["results"] if r["id"] == "G3")
    sel = g3["evidence"]["selected"]
    return sel.get("cue_cells") or (sel.get("decoder") or {}).get("cells") or []


# --------------------------------------------------------------- the suite
def test_the_real_preregistration_passes_every_gate():
    report = run_v6_gates()
    failed = [g for g in report["gates"] if not g["passed"]]
    assert failed == [], failed
    assert report["all_ok"] is True
    assert report["n_gates"] == 8


def test_the_suites_own_results_are_uniform():
    """The V6 contract's uniform-result check, applied to the suite itself."""
    report = run_v6_gates()
    assert report["uniform_result_check"]["passed"] is True


def test_the_suite_hashes_what_it_read():
    report = run_v6_gates()
    assert len(report["preregistration_sha256"]) == 64
    assert len(report["gates_record_sha256"]) == 64


def test_the_preregistration_claims_no_authorization(prereg: dict):
    assert prereg["execution_authorized"] is False
    assert "authorization" in prereg["authorization_note"].lower()


# --------------------------------------------------------------- each gate
def test_G1_fails_when_an_element_is_missing(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken.pop("decision_rule")
    r = gate_v6_g1_preregistration_complete(broken)
    assert r.passed is False
    assert "decision_rule" in r.detail


def test_G1_fails_when_the_preregistration_claims_an_authorization(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["execution_authorized"] = True
    r = gate_v6_g1_preregistration_complete(broken)
    assert r.passed is False
    assert "authorization" in r.detail


def test_G2_fails_when_the_plan_has_no_acquisition_budget(prereg: dict):
    """F11: the budget must come from the preregistration."""
    broken = copy.deepcopy(prereg)
    broken["plan"]["acquisition_budget"] = None
    r = gate_v6_g2_plan_single_sourced(broken)
    assert r.passed is False
    assert "acquisition budget" in r.detail


def test_G2_fails_when_the_plan_has_no_interrupt_point(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["plan"]["interrupt_after"] = None
    r = gate_v6_g2_plan_single_sourced(broken)
    assert r.passed is False
    assert "interrupt point" in r.detail


def test_G2_fails_when_the_recorded_plan_hash_disagrees(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["plan"]["plan_sha256"] = "0" * 64
    r = gate_v6_g2_plan_single_sourced(broken)
    assert r.passed is False
    assert "plan hash" in r.detail


def test_G2_hashes_the_same_plan_the_executor_will_run(prereg: dict):
    """The gate's plan identity must be the EXECUTOR's plan identity.

    The gate hashed the RAW preregistration dict while the executor
    stamped the NORMALISED V6Plan projection -- two answers for one
    plan, because the raw dict carries keys V6Plan does not model. The
    gate's "single-sourced" claim was then about a hash nothing else
    used. ONE plan, ONE hash: the gate must name the plan the executor
    will actually run.
    """
    from src.m1.v6_contract import V6Plan, plan_hash
    r = gate_v6_g2_plan_single_sourced(prereg)
    executor_sha = plan_hash(V6Plan.from_dict(prereg["plan"]).to_dict())
    assert r.state_sha256 == executor_sha, (
        "the gate names a different plan hash than the executor stamps: "
        f"{r.state_sha256} != {executor_sha}")


def test_G2_rejects_a_recorded_plan_hash_the_executor_would_not_stamp(
        prereg: dict):
    """A preregistration that records the RAW hash must be refused.

    The recorded hash must be the one the executor stamps, otherwise the
    preregistration and the execution disagree about which plan was
    authorised -- and the gate's check would pass over the disagreement.
    """
    import copy
    from src.m1.v6_contract import plan_hash
    broken = copy.deepcopy(prereg)
    broken["plan"]["plan_sha256"] = plan_hash(broken["plan"])  # the RAW hash
    r = gate_v6_g2_plan_single_sourced(broken)
    assert r.passed is False
    assert "plan hash" in r.detail


def test_G2_passes_on_the_real_preregistration(prereg: dict):
    r = gate_v6_g2_plan_single_sourced(prereg)
    assert r.passed is True
    assert r.state_sha256


def test_G3_fails_when_the_selection_carries_no_decoder(prereg: dict,
                                                         gates_record: dict):
    broken = copy.deepcopy(gates_record)
    g3 = next(r for r in broken["results"] if r["id"] == "G3")
    g3["evidence"]["selected"]["decoder"] = None
    r = gate_v6_g3_readback_resolves(prereg, broken)
    assert r.passed is False
    assert "does not resolve" in r.detail


def test_G3_fails_when_the_preregistration_names_a_different_decoder(
        prereg: dict, gates_record: dict):
    broken = copy.deepcopy(prereg)
    broken["frozen_readback"]["candidate"] = "ORACLE"
    r = gate_v6_g3_readback_resolves(broken, gates_record)
    assert r.passed is False
    assert "does not match" in r.detail


def test_G3_pins_an_identity_the_frozen_record_lacks(prereg: dict,
                                                     gates_record: dict):
    g3 = next(r for r in gates_record["results"] if r["id"] == "G3")
    assert (g3["evidence"]["selected"]["decoder"] or {}).get("sha256") is None
    r = gate_v6_g3_readback_resolves(prereg, gates_record)
    assert r.passed is True
    assert r.state_sha256 and len(r.state_sha256) == 64


def test_G4_fails_when_a_check_is_not_declared(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["checks"] = [c for c in broken["checks"]
                        if c != "I1_acquisition_observed"]
    r = gate_v6_g4_checks_implemented(broken)
    assert r.passed is False
    assert "I1_acquisition_observed" in r.detail


def test_G4_fails_when_an_unknown_check_is_declared(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["checks"].append("I99_made_up")
    r = gate_v6_g4_checks_implemented(broken)
    assert r.passed is False
    assert "I99_made_up" in r.detail


def test_G5_fails_when_the_band_collides_with_another_protocol(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["seed_band"]["start"] = 3_300_000
    r = gate_v6_g5_seed_band_disjoint(broken)
    assert r.passed is False
    assert "icarus_protocol_base" in r.detail


def test_G5_fails_when_the_band_collides_with_the_m1_band_space(prereg: dict):
    """The M1 harness's grid bands occupy 7,200,000 upward: 9,000,000 is
    the `definition` grid's band START, and a band start is not a band
    end."""
    broken = copy.deepcopy(prereg)
    broken["seed_band"]["start"] = 9_000_000
    r = gate_v6_g5_seed_band_disjoint(broken)
    assert r.passed is False
    assert "m1_harness_band_space" in r.detail


def test_the_draft_band_would_have_collided(prereg: dict):
    """A permanent guard on the mistake the freeze step caught."""
    draft = 9_000_000
    space = prereg["seed_band"]["exclusions"]["m1_harness_band_space"]
    assert space["start"] <= draft <= space["end"], \
        "the draft band must remain inside the excluded M1 band space, so "\
        "this test keeps failing if the exclusion is ever weakened"


def test_G5_fails_when_an_exclusion_states_no_kind(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["seed_band"]["exclusions"]["mystery"] = 12345
    r = gate_v6_g5_seed_band_disjoint(broken)
    assert r.passed is False
    assert "mystery" in r.detail


def test_G5_fails_when_the_band_is_not_specified(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["seed_band"]["step"] = None
    r = gate_v6_g5_seed_band_disjoint(broken)
    assert r.passed is False


def test_G5_passes_on_the_real_band(prereg: dict):
    r = gate_v6_g5_seed_band_disjoint(prereg)
    assert r.passed is True


def test_G6_fails_when_the_preregistration_declares_an_instrument(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["instruments"] = {"oracle": True}
    r = gate_v6_g6_no_instrument(broken)
    assert r.passed is False
    assert "instrument" in r.detail


def test_G7_fails_when_a_conclusion_branch_is_missing(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["conclusions"].pop("inconclusive")
    r = gate_v6_g7_claim_vocabulary(broken)
    assert r.passed is False
    assert "inconclusive" in r.detail


def test_G7_fails_when_the_decision_rule_is_incomplete(prereg: dict):
    broken = copy.deepcopy(prereg)
    broken["decision_rule"].pop("chance_rate")
    r = gate_v6_g7_claim_vocabulary(broken)
    assert r.passed is False
    assert "chance_rate" in r.detail


def test_G8_fails_when_two_replicates_share_a_cell(prereg: dict, codebook: list):
    """The determinism finding: the replicates must be DISTINCT cells."""
    broken = copy.deepcopy(prereg)
    broken["design"]["replicates"][1]["encoded_cell"] = \
        broken["design"]["replicates"][0]["encoded_cell"]
    r = gate_v6_g8_replicates_distinct(broken, codebook)
    assert r.passed is False
    assert "not distinct" in r.detail


def test_G8_fails_when_a_donor_equals_its_encoded_cell(prereg: dict,
                                                         codebook: list):
    broken = copy.deepcopy(prereg)
    broken["design"]["replicates"][0]["donor_cell"] = \
        broken["design"]["replicates"][0]["encoded_cell"]
    r = gate_v6_g8_replicates_distinct(broken, codebook)
    assert r.passed is False
    assert "equals the encoded cell" in r.detail


def test_G8_fails_when_a_cell_is_not_in_the_frozen_codebook(prereg: dict,
                                                            codebook: list):
    broken = copy.deepcopy(prereg)
    broken["design"]["replicates"][0]["encoded_cell"] = [9, 9]
    r = gate_v6_g8_replicates_distinct(broken, codebook)
    assert r.passed is False
    assert "frozen codebook" in r.detail


def test_the_real_replicates_are_eight_distinct_codebook_cells(prereg: dict,
                                                               codebook: list):
    reps = prereg["design"]["replicates"]
    encoded = {tuple(r["encoded_cell"]) for r in reps}
    assert len(encoded) == 8
    assert encoded <= {tuple(c) for c in codebook}
    for r in reps:
        assert r["donor_cell"] != r["encoded_cell"]


def test_the_four_characterized_locations_are_among_the_replicates(prereg: dict):
    """The first four replicates are the four characterized locations, so
    the task-level secondary endpoint stays comparable with the M1 grid."""
    locs = [r["location"] for r in prereg["design"]["replicates"]
            if r.get("location")]
    assert locs == ["L_A", "L_B", "L_C", "L_D"]
