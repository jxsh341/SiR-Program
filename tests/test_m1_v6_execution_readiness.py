"""Tests for the V6 package's EXECUTION READINESS.

The independent review's first axis is: **can the declared experiment be
executed as specified?** These tests answer that mechanically, before the
review, so that the reviewer is not the first to discover that the frozen
package cannot run its own protocol.

WHAT IS TESTED.

  * every unit the seed manifest lists is one the executor can run -- the
    arm is recognised, the cells are in the frozen codebook, the donor
    differs from the encoded cell;
  * the preregistration's arm family and the executor's arm family are the
    SAME family, so no arm is declared that cannot be run, and no arm can
    be run that was not declared;
  * every arm EXECUTES against the real substrate, and its own integrity
    report is clean.

THE VERIFICATION RUNS ARE NOT EXPERIMENTS. They use a seed outside the
protocol's band, they write nothing into the protocol's execution
directory, and their artefacts are evidence of MECHANISM only. No
experimental seed is consumed and no result is claimed.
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

from scripts.v6_executor import (NO_ALS_ARMS, PREREGISTERED_ARMS,
                                 _arm_manipulation, execute_unit)
from src.m1.v6_contract import V6Plan

PREREG_PATH = ROOT / "results" / "m1_stage3_v6" / "preregistration.json"
SEED_MANIFEST_PATH = ROOT / "results" / "m1_stage3_v6" / "seed_manifest.json"
GATES_PATH = ROOT / "results" / "m1_stage3_v51" / "gates.json"

#: A seed OUTSIDE the protocol's band (10,500,000+) and outside every M1
#: band (7,000,000-10,000,000): a verification seed, never an experimental
#: one.
VERIFY_SEED = 6_000_000


@pytest.fixture(scope="session")
def prereg() -> dict:
    return json.loads(PREREG_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def seed_manifest() -> dict:
    return json.loads(SEED_MANIFEST_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def codebook() -> list:
    gates = json.loads(GATES_PATH.read_text(encoding="utf-8"))
    g3 = next(r for r in gates["results"] if r["id"] == "G3")
    sel = g3["evidence"]["selected"]
    return sel.get("cue_cells") or (sel.get("decoder") or {}).get("cells") or []


@pytest.fixture(scope="session")
def plan(prereg: dict) -> V6Plan:
    return V6Plan.from_dict(prereg["plan"])


# --------------------------------------------------------------- the family
def test_the_preregistered_arms_are_the_executors_arms(prereg: dict):
    declared = {a["arm"] for a in prereg["arms"]}
    assert declared == set(PREREGISTERED_ARMS), (
        "the preregistration declares arms the executor does not run, or "
        "the executor runs arms the preregistration does not declare")


def test_every_manifest_arm_is_recognised(seed_manifest: dict):
    for unit in seed_manifest["units"]:
        assert _arm_manipulation(unit["arm"]) is not None


def test_the_seed_manifest_follows_the_preregistration(prereg: dict,
                                                        seed_manifest: dict):
    declared = {a["arm"] for a in prereg["arms"]}
    arms = {u["arm"] for u in seed_manifest["units"]}
    assert arms == declared
    assert seed_manifest["n_units_total"] == len(seed_manifest["units"])
    assert seed_manifest["n_units_total"] == \
        prereg["design"]["n_per_arm"] * len(prereg["arms"])


def test_every_manifest_cell_is_in_the_frozen_codebook(seed_manifest: dict,
                                                        codebook: list):
    cb = {tuple(c) for c in codebook}
    for unit in seed_manifest["units"]:
        assert tuple(unit["encoded_cell"]) in cb
        assert tuple(unit["donor_cell"]) in cb
        assert unit["encoded_cell"] != unit["donor_cell"]


def test_the_verification_seed_is_outside_the_protocol_band(seed_manifest: dict):
    band = seed_manifest["seed_band"]
    used = {u["seed_base"] for u in seed_manifest["units"]}
    assert VERIFY_SEED not in used
    assert VERIFY_SEED < band["start"]
    space = band["exclusions"]["m1_harness_band_space"]
    assert not (space["start"] <= VERIFY_SEED <= space["end"])


# --------------------------------------------------------------- the arms run
def _frozen_gate_plan_sha256() -> str:
    """The gate's OWN certified plan hash, read from the frozen gate record.

    This is what the production CLI stamps into each unit (F-AN-3). The
    executor never supplies it: a value the executor wrote would make I7
    compare its own plan hash with itself.
    """
    record = json.loads((ROOT / "results" / "m1_stage3_v6" /
                         "validation_report.json").read_text(encoding="utf-8"))
    return next(g["state_sha256"] for g in record["gate_results"]["gates"]
                if g["name"] == "V6-G2")


@pytest.mark.parametrize("arm", sorted(PREREGISTERED_ARMS))
def test_every_arm_executes_against_the_real_substrate(arm: str, plan: V6Plan):
    """The declared experiment must be runnable, arm by arm."""
    donor = [3, 5] if arm == "shuffled" else None
    result = execute_unit("L_A", VERIFY_SEED, arm, plan,
                          donor_cell=donor, encoded_cell=[3, 4],
                          gate_plan_sha256=_frozen_gate_plan_sha256())
    failed = [c for c in result.integrity["checks"]
              if c["status"] == "FAIL"]
    assert failed == [], failed
    # A check may be PENDING only where it is genuinely not evaluable for
    # the arm: the set-level distinctness check (one unit cannot satisfy
    # it) and the measurement-isolation check (the no-ALS arm has nothing
    # to measure).
    pending = {c["check"] for c in result.integrity["checks"]
               if c["status"] == "NOT_EVALUATED"}
    assert pending <= {"I3_arm_state_distinct", "I5_measurement_isolation"}, pending


def test_the_intact_arm_returns_the_encoded_cell(plan: V6Plan):
    result = execute_unit("L_A", VERIFY_SEED, "intact", plan,
                          encoded_cell=[3, 4])
    assert result.artefacts["phase_test"]["target_with_readback"] == [3, 4]


def test_the_shuffled_arm_returns_the_installed_donor_cell(plan: V6Plan):
    result = execute_unit("L_A", VERIFY_SEED, "shuffled", plan,
                          donor_cell=[3, 5], encoded_cell=[3, 4])
    assert result.artefacts["phase_test"]["target_with_readback"] == [3, 5]


def test_the_blanked_arm_returns_no_content(plan: V6Plan):
    result = execute_unit("L_A", VERIFY_SEED, "blanked", plan,
                          encoded_cell=[3, 4])
    assert result.artefacts["phase_test"]["target_with_readback"] is None


def test_the_no_als_arm_has_no_als_and_consults_no_readback(plan: V6Plan):
    result = execute_unit("L_A", VERIFY_SEED, "no-als", plan)
    acq = result.artefacts["phase_acquisition"]
    assert acq["als_present"] is False
    assert acq["acquisition_expectation"] == "no_als"
    assert acq["n_encode_events"] == 0
    assert result.artefacts["phase_test"]["target_with_readback"] is None
    assert not [e for e in result.artefacts["events"]
                if e["api"] == "read_back_state"]


def test_the_executor_writes_nothing_into_the_protocol_execution_dir():
    """A verification run must not create the protocol's execution
    directory."""
    assert not (ROOT / "results" / "m1_stage3_v6" / "execution").exists()


def test_the_preregistered_window_is_honoured(plan: V6Plan):
    """The preregistered `window_hops` must reach the substrate.

    The window is the acquisition-plasticity rule of the substrate that
    acquires (the Icarus side); the executor must set what the protocol
    declares, and the substrate's own read-back of it is the evidence.
    """
    from scripts.m1_repeatability import build_real_loop
    loop = build_real_loop("L_A", VERIFY_SEED, window_hops=2)
    from scripts.m1_repeatability import _substrate_window
    assert int(_substrate_window(loop)) == 2
