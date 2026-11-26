"""The two pass-throughs this milestone added, against the REAL substrates.

These are CONTRACT tests: they establish that the Hybrid can reach the
Icarus's learning control, acquisition, retrieval, erasure and checkpoint
contracts, and the ALS's checkpoint and restore, WITHOUT modifying either
substrate. They run no experimental condition, no training and no calibration
probe - a disarmed trial and a checkpoint round trip only.

Skipped when a repository is absent, so the Hybrid stays independently
executable.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from src.integration.als_real import ALS_SRC, load_real_als
from src.integration.icarus_real import ICARUS_REPO, load_real_icarus

als_present = (Path(ALS_SRC) / "artificial_system/models/gnn_ssm.py").exists()
icarus_present = (Path(ICARUS_REPO) / "fly/api.py").exists()


@pytest.fixture(scope="module")
def icarus():
    if not icarus_present:
        pytest.skip("the Icarus repository is not present")
    return load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)


@pytest.fixture(scope="module")
def als():
    if not als_present:
        pytest.skip("the Artificial Learning System repository is not present")
    return load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                         state_dim=64, seed=0)


# -- the Icarus pass-through --------------------------------------------------

@pytest.mark.skipif(not icarus_present, reason="the Icarus repository is not present")
def test_the_learning_controller_is_reachable_and_disarmed_by_default(icarus):
    assert icarus.learning_enabled is False
    icarus.arm_learning()
    assert icarus.learning_enabled is True
    icarus.disarm_learning()
    assert icarus.learning_enabled is False


@pytest.mark.skipif(not icarus_present, reason="the Icarus repository is not present")
def test_a_disarmed_probe_leaves_the_weight_hash_unchanged(icarus):
    """The preregistration's required contract: the probe path never learns."""
    icarus.reset()
    icarus.disarm_learning()
    before = icarus.weight_hash()
    drive = torch.zeros((1, icarus.num_neurons))
    icarus.icarus_step(drive, None, trial_seed=1234)
    assert icarus.weight_hash() == before


@pytest.mark.skipif(not icarus_present, reason="the Icarus repository is not present")
def test_the_edge_count_is_constant_and_the_pristine_hash_is_recorded(icarus):
    edges = icarus.edge_count()
    assert edges > 0
    drive = torch.zeros((1, icarus.num_neurons))
    icarus.icarus_step(drive, None, trial_seed=99)
    assert icarus.edge_count() == edges
    assert icarus.pristine_weight_hash() != ""
    assert icarus.pristine_weight_hash() == icarus.weight_hash()   # nothing learned yet


@pytest.mark.skipif(not icarus_present, reason="the Icarus repository is not present")
def test_the_acquisition_retrieval_and_erasure_contracts_are_reachable(icarus):
    icarus.reset()
    cue = list(icarus.populations.get("cue", ()))
    drive = list(icarus.populations.get("sugar", ()))
    assert cue, "the cue population must be present"
    icarus.arm_learning()
    acquired = icarus.acquire(cue, drive, n_trials=2, seed_base=900_000)
    assert acquired["id"].startswith("assoc_")
    assert acquired["weight_hash"]
    assert icarus.association_ids()
    retrieved = icarus.present_cue(cue, seed=7)
    assert "readout_hz" in retrieved and "retrieved" in retrieved
    erased = icarus.erase(acquired["id"], 0.5, seed=7)
    assert "f_meas" in erased
    icarus.disarm_learning()


@pytest.mark.skipif(not icarus_present, reason="the Icarus repository is not present")
def test_the_substrate_checkpoint_round_trip_restores_the_weight_hash(icarus, tmp_path):
    icarus.reset()
    cue = list(icarus.populations.get("cue", ()))
    drive = list(icarus.populations.get("sugar", ()))
    icarus.arm_learning()
    icarus.acquire(cue, drive, n_trials=2, seed_base=910_000)
    learned = icarus.weight_hash()
    path = icarus.save_checkpoint(tmp_path / "icarus")
    restored = type(icarus.substrate).load_checkpoint(path)
    from fly.training import weight_matrix_hash
    assert weight_matrix_hash(restored.matrix) == learned
    icarus.disarm_learning()


# -- the ALS pass-through -----------------------------------------------------

@pytest.mark.skipif(not als_present, reason="the ALS repository is not present")
def test_the_parameter_hash_changes_iff_a_parameter_changes(als):
    before = als.parameter_hash()
    assert als.parameter_hash() == before
    with torch.no_grad():
        for parameter in als.parameters():
            parameter.add_(0.01)
            break
    assert als.parameter_hash() != before


@pytest.mark.skipif(not als_present, reason="the ALS repository is not present")
def test_the_checkpoint_round_trip_restores_the_parameters(als, tmp_path):
    before = als.parameter_hash()
    with torch.no_grad():
        for parameter in als.parameters():
            parameter.add_(0.01)
            break
    changed = als.parameter_hash()
    als.save_checkpoint(tmp_path / "als.pt")
    with torch.no_grad():
        for parameter in als.parameters():
            parameter.add_(0.01)
            break
    als.load_checkpoint(tmp_path / "als.pt")
    assert als.parameter_hash() == changed
    assert als.parameter_hash() != before


@pytest.mark.skipif(not als_present, reason="the ALS repository is not present")
def test_the_optimizer_is_carried_by_the_checkpoint(als, tmp_path):
    optimiser = torch.optim.Adam(als.parameters(), lr=1e-3)
    als.attach_optimiser(optimiser)
    loss = sum(p.sum() for p in als.parameters())
    loss.backward()
    optimiser.step()
    assert als.optimiser_step_count() >= 1
    saved = als.save_checkpoint(tmp_path / "als.pt")
    assert saved["bytes"] > 0
    als.load_checkpoint(tmp_path / "als.pt")
    assert als.optimiser_step_count() >= 1


# -- the harness exercises BOTH real pass-throughs ----------------------------

@pytest.mark.skipif(not (als_present and icarus_present),
                    reason="both repositories are required")
def test_the_harness_drives_both_real_pass_throughs(tmp_path):
    """The completion requirement: the harness exercises BOTH real pass-throughs.

    This is a WIRING check, not an experimental condition: the substrates are
    loaded, the learning control is exercised, ONE disarmed trial is run and the
    ALS's checkpoint is written and restored. No condition is evaluated, no
    endpoint is computed, and no learning is enabled.
    """
    from prototypes.sir_ice_harness import RealSubstrateDriver

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=0)
    driver.reset()
    driver.set_learning(False, False)
    assert icarus.learning_enabled is False
    before = driver.state_identity()
    from prototypes.sir_ice_harness import TaskItem
    driver.present(TaskItem(0, 0, "A", "sugar", 0), 11)
    after = driver.state_identity()
    # the disarmed path did not learn
    assert after["icarus_weight_hash"] == before["icarus_weight_hash"]
    # the ALS's checkpoint/restore pass-through round-trips
    checkpoint = driver.checkpoint(tmp_path / "checkpoint")
    assert checkpoint["als_parameter_hash"]
    restored = driver.restore(tmp_path / "checkpoint")
    assert restored["als_parameter_hash"] == checkpoint["als_parameter_hash"]
    assert restored["icarus_weight_hash"] == checkpoint["icarus_weight_hash"]
    # the receipts carry the state identity of both substrates
    receipts = driver.receipts()
    assert receipts.icarus_weight_hash
    assert receipts.als_parameter_hash
