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
def test_the_receipts_count_the_cued_and_driven_populations(tmp_path):
    """THE POPULATION COUNTS MUST BE MEASUREMENTS, NOT CONSTANT ZEROS.

    THIS IS THE REGRESSION TEST FOR A DEFECT THE FIRST AUTHORIZED REAL
    CELL-RUN FOUND. The pre-flight passed the gate 19/19, completed, and
    passed the independent verifier 19/19 - and still reported
    `icarus_cued_population_spikes: 0` and
    `icarus_driven_population_spikes: 0`, because TWO defects made the
    counters read an empty column list:

      1. THE REAL DRIVER'S `_drive` NEVER RECORDED THE COLUMNS. It computed
         the cue and outcome population's NEURON columns, applied the drive to
         them, and then discarded them. The counters were therefore reading
         an empty list - a MEASURED ZERO that was not a measurement at all.
      2. THE PROBE PASSED BODY IDS WHERE NEURON COLUMNS ARE REQUIRED.
         `_cue_bodies` returns the substrate's BODY ids (15957, 16327); the
         spike vector is indexed by NEURON (3719, 3890). The body ids fell
         outside the spike vector's width and were silently DROPPED.

    NEITHER DEFECT WAS VISIBLE IN THE RECEIPT: a zero is a valid receipt
    value, so every check that read it passed. The defect was only visible
    by MEASURING the population's spikes and checking the count is non-zero
    on a trial where the population was demonstrably driven.

    THE ASSERTION. After a real trial in which the cue and the outcome were
    driven, the cued and driven counts must be POSITIVE, and they must not
    exceed the total spike count. A constant zero now fails this test.
    """
    from prototypes.sir_ice_harness import RealSubstrateDriver, TaskItem

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=0)
    driver.reset()
    driver.set_learning(False, False)
    driver.present(TaskItem(0, 0, "A", "sugar", 0), 11)
    receipts = driver.receipts()

    # the total spike count is positive - the substrate responded at all
    assert receipts.icarus_total_spikes > 0, (
        f"the substrate produced no spikes at all: "
        f"{receipts.icarus_total_spikes}")
    # THE CUED POPULATION WAS DRIVEN, SO IT MUST HAVE SPIKED.
    assert receipts.icarus_cued_population_spikes, (
        "the cued population's spike count is zero after a trial that drove "
        "the cue population - the count is not being measured. This is the "
        "defect the first authorized real cell-run found.")
    assert receipts.icarus_cued_population_spikes > 0
    # AND THE DRIVEN POPULATION WAS DRIVEN TOO.
    assert receipts.icarus_driven_population_spikes, (
        "the driven population's spike count is zero after a trial that drove "
        "the outcome population - the count is not being measured.")
    assert receipts.icarus_driven_population_spikes > 0
    # the two populations' counts are parts of the total, so they cannot
    # exceed it
    assert (receipts.icarus_cued_population_spikes
            + receipts.icarus_driven_population_spikes
            <= receipts.icarus_total_spikes), (
        "the population counts exceed the total spike count - the columns are "
        "being read from the wrong tensor")


def test_the_probe_counts_the_cue_population_it_stimulated(tmp_path):
    """THE PROBE STIMULATES THE CUE, SO THE PROBE MUST COUNT IT.

    The probe presents the cue ALONE, with no outcome drive. The cued
    population's spikes must still be counted - the cue IS stimulated - and
    the driven population must not be, because it was not driven.

    This is the second half of the defect the first authorized real cell-run
    found: the probe passed the cue's BODY ids where the spike vector's
    NEURON columns are required, and the ids fell outside the vector's width
    and were silently dropped.
    """
    from prototypes.sir_ice_harness import RealSubstrateDriver

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=0)
    driver.reset()
    driver.set_learning(False, False)
    driver.probe("A", 11)
    receipts = driver.receipts()
    assert receipts.icarus_cued_population_spikes, (
        "the probe stimulated the cue population but counted no spikes in it")
    assert receipts.icarus_cued_population_spikes > 0


def test_the_receipts_carry_a_NON_EMPTY_pristine_weight_hash(tmp_path):
    """prereg §8 REQUIRES "the substrate's pristine weight hash before acquisition".

    THIS IS THE REGRESSION TEST FOR A THIRD DEFECT THE FIRST AUTHORIZED REAL
    CELL-RUN'S EVIDENCE EXPOSED. The receipt's `icarus_pristine_weight_hash`
    read the EMPTY STRING.

    THE CAUSE IS MECHANICAL, NOT LOGICAL. The substrate's `_pristine`
    attribute is set only by `initialize()`, and a CHECKPOINT LOAD produces a
    substrate whose `_pristine` is None - so `pristine_weight_hash()` returned
    '' after P3's restore. The receipt was populated at the END of the run, by
    which point the pristine matrix was no longer reachable.

    A required receipt that is present-but-empty is an ABSENT receipt, and
    preregistration S2 stops that cell's analysis on an absent receipt.

    THE ASSERTION. The receipt's pristine hash must be a non-empty hash, it
    must EQUAL the substrate's weight hash before anything has been learned,
    and it must survive a checkpoint restore - because a restore is exactly
    what erased it.
    """
    from prototypes.sir_ice_harness import RealSubstrateDriver

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=0)
    driver.reset()
    receipts = driver.receipts()
    assert receipts.icarus_pristine_weight_hash, (
        "the receipt's pristine weight hash is EMPTY - the required receipt is "
        "absent, and preregistration S2 stops the analysis on an absent one")
    assert receipts.icarus_pristine_weight_hash != ""
    # and it is the substrate's own hash, not a placeholder
    assert receipts.icarus_pristine_weight_hash == icarus.weight_hash(), (
        "the receipt's pristine hash does not match the substrate's weight "
        "hash before anything was learned")


def test_the_pristine_hash_SURVIVES_a_checkpoint_restore(tmp_path):
    """THE PRISTINE HASH MUST SURVIVE THE RESTORE THAT ERASED IT.

    P3 restores the substrate from a checkpoint, and that restore is what
    produced a substrate whose `_pristine` is None. The receipt's pristine
    hash is therefore CAPTURED AT RESET, and the captured value is what the
    receipt reports - so a restore cannot empty it.
    """
    from prototypes.sir_ice_harness import RealSubstrateDriver

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=0)
    driver.reset()
    before = driver.receipts().icarus_pristine_weight_hash
    assert before, "the pristine hash was empty before the restore"

    out = Path(tmp_path) / "ckpt"
    out.mkdir(parents=True, exist_ok=True)
    driver.pristine_checkpoint(out)
    driver.restore(out)
    after = driver.receipts().icarus_pristine_weight_hash
    assert after == before, (
        f"the pristine hash changed across the restore: {before!r} -> {after!r}. "
        "The hash must be captured at reset, because a checkpoint load "
        "produces a substrate whose `_pristine` is None.")


def test_the_readout_receipt_is_the_readout_population_rate(tmp_path):
    """THE READOUT RECEIPT MUST BE THE READOUT'S RATE, NOT THE MEAN RATE.

    prereg §8 requires "the per-node response for the cued, driven and
    readout populations". The receipt's `icarus_readout_hz` held
    `frame.spikes.mean() * 1000` - the mean spike rate over EVERY neuron in
    the substrate. That is a DIFFERENT QUANTITY UNDER THE READOUT'S NAME,
    which is worse than an absent one: it looks like a measurement of the
    readout and is not.

    THE ASSERTION. The receipt's readout rate must be the rate at the
    READOUT'S OWN COLUMN - the MN9_L column, the same one the
    preregistered channel uses - and it must DIFFER from the whole-brain
    mean whenever the two differ.
    """
    import torch

    from prototypes.sir_ice_harness import RealSubstrateDriver, TaskItem
    from src.m1.location_mapping import READOUT_BODY_ID

    icarus = load_real_icarus(run="run-007", trial_duration_ms=20.0, seed=0)
    als = load_real_als(node_feature_dim=6, hidden_dim=16, layers=2,
                        state_dim=64, seed=0)
    driver = RealSubstrateDriver(icarus, als, num_nodes=8, feature_dim=6, seed=0)
    driver.reset()
    driver.set_learning(False, False)
    driver.present(TaskItem(0, 0, "A", "sugar", 0), 11)
    receipts = driver.receipts()

    # THE READOUT'S COLUMN IS THE MN9_L NEURON - AND THE ASSERTION IS ON THE
    # ATTRIBUTE THE DRIVER ACTUALLY USES. Asserting on the METHOD would pass
    # even if the attribute the accumulation reads were empty, and a test
    # that cannot see the defect it is meant to catch is not a test.
    columns = list(driver._readout_columns)
    assert columns, (
        "the readout has no neuron columns - the receipt cannot be measuring "
        "the readout population")
    # and the attribute agrees with the method that computes it
    assert columns == list(driver._readout_neuron_columns()), (
        "the driver's readout columns disagree with the method that computes "
        "them")
    idx = int(icarus.neuron_index[int(READOUT_BODY_ID)])
    assert idx in [int(c) for c in columns], (
        f"the receipt's readout columns {columns} do not include MN9_L's "
        f"neuron column {idx}")

    # AND THE RECORDED RATE IS THE READOUT'S OWN, NOT THE WHOLE-BRAIN MEAN.
    #
    # The rate is measured on a frame the test drives itself, through the
    # driver's OWN accumulation path, so the assertion is about the receipt's
    # arithmetic and not about a particular run's numbers.
    import torch

    from src.integration.protocols import IcarusFrame

    frame = IcarusFrame(
        spikes=torch.zeros((1, icarus.num_neurons)),
        membrane=icarus._final_membrane(),
        spiking_state=None, step_index=0, trace=None)
    # a spike ONLY in the readout's own column
    frame.spikes[0, columns[0]] = 1.0
    duration_s = 0.001
    own = float(frame.spikes[..., columns].float().sum().item()) / (
        duration_s * len(columns))
    whole_mean = float(frame.spikes.mean().item()) * 1000.0
    assert abs(own - whole_mean) > 1e-6, (
        "the test frame must distinguish the readout's own rate from the "
        "whole-brain mean, or it proves nothing")

    driver._readout_hz = 0.0
    driver._total_spikes = 0
    driver._accumulate_spikes(frame, [], [])
    assert abs(driver._readout_hz - own) < 1e-6, (
        f"the accumulated readout rate {driver._readout_hz} is not the readout "
        f"population's own rate {own}")
    assert abs(driver._readout_hz - whole_mean) > 1e-6, (
        "the readout rate is the WHOLE-BRAIN MEAN")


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
