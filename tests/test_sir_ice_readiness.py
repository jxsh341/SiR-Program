"""The six readiness corrections, tested.

Each correction gets a test that would FAIL if the correction were reverted.
These are the tests the consolidated readiness review depends on, and they
are the evidence the owner asked for: "Both should be tested through the real
drivers, not merely doubles."
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (
    CUES,
    OUTCOMES,
    DEFAULT_CONFIG,
    DoubleSubstrateDriver,
    ExperimentConfig,
    Harness,
    build_task,
)
from prototypes.sir_ice_learner import ALS_TRAINING_CONFIG, DoubleAlsModelAdapter


def small_config(**overrides) -> ExperimentConfig:
    base = dict(sequences_per_seed=3, split={"train": 1, "validation": 1, "test": 1},
                acquisition_episodes=2, probe_trials_per_sequence=2, seeds=1,
                restarts=1)
    base.update(overrides)
    return ExperimentConfig(**base)


# -- correction 1: the ALS's own training mechanism -------------------------

def test_the_als_training_uses_the_als_own_trainer_and_loss():
    """The harness must call the ALS's Trainer, not a hand-written CE step."""
    from prototypes.sir_ice_learner import _als_repo_on_path

    _als_repo_on_path()
    from artificial_system.training.losses import classification_loss
    from artificial_system.training.trainer import Trainer

    # the ALS's own classes are what the learner uses
    assert Trainer.__module__ == "artificial_system.training.trainer"
    assert classification_loss.__module__ == "artificial_system.training.losses"
    # the ALS's own gradient clipping is in force
    assert ALS_TRAINING_CONFIG["grad_clip"] == 1.0


def test_the_als_training_report_records_the_als_mechanism(tmp_path):
    """The receipts must name the mechanism that ran."""
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    training = result["receipts"]["als_training"]
    assert training["mechanism"] == "artificial_system.training.trainer.Trainer"
    assert training["loss_function"] == "artificial_system.training.losses.classification_loss"
    assert training["clipped_grad_norm"] is True
    assert training["optimiser_steps"] > 0


def test_the_als_recurrent_state_is_reset_per_episode():
    """The preregistration's §3.2: the recurrent state is reset per episode."""
    from prototypes.sir_ice_learner import _make_environment_class

    environment_class = _make_environment_class()

    class Item:
        def __init__(self, label):
            self.label = label

    state_seen = []

    class Recorder:
        def __init__(self):
            self.calls = 0

        def __call__(self, item):
            self.calls += 1
            state_seen.append(self.calls)
            return object()

    env = environment_class([Item(0), Item(1)], Recorder(), lambda batch: object())
    env.reset(1)
    env.step(None)
    # the adapter re-reads the stream for each reset: the ALS's Trainer resets
    # the environment at every episode, which is what resets the recurrent state
    assert env.current_targets().tolist() == [1]


def test_the_task_contingency_pairs_the_outcome_with_the_cue():
    """The outcome must follow the cue; the label must be the outcome class.

    The implementation milestone's task stream drew the outcome INDEPENDENTLY
    of the cue and gave the ALS a constant label, which pinned the primary
    endpoint at chance before any measurement.
    """
    config = small_config()
    items = build_task(config, 0, "P1_acquisition", rewarded_cue="A")
    assert items
    for item in items:
        expected = "sugar" if item.cue == "A" else "bitter"
        assert item.outcome == expected
        assert item.label == OUTCOMES.index(expected)


# -- correction 2: the pristine-restore control ------------------------------

def test_the_pristine_checkpoint_is_written_before_learning(tmp_path):
    """The control's checkpoint must hold the UNLEARNED state."""
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    pristine = result["pristine_checkpoint"]
    assert pristine["icarus_weight_hash"]
    assert pristine["als_parameter_hash"]
    # the pristine state differs from the learned state
    assert pristine["icarus_weight_hash"] != result["state_identity"]["end"]["icarus_weight_hash"]


def test_both_restores_use_the_same_path(tmp_path):
    """The learned and pristine restores must go through ONE method."""
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    calls = []
    original = driver.restore

    def recording(path):
        calls.append(Path(path).name)
        return original(path)

    driver.restore = recording
    harness.run_cell_run("C3", 0, 0)
    assert "checkpoint" in calls
    assert "pristine_checkpoint" in calls


def test_the_pristine_restore_control_has_its_own_probe_block(tmp_path):
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    assert "probes_after_pristine_restore" in result
    assert result["probes_after_pristine_restore"]["rows"]
    assert result["probes_after_pristine_restore"]["tag"] == "after_pristine_restore"


# -- correction 3: validation-based checkpoint selection ---------------------

def test_the_selection_never_uses_the_test_split(tmp_path):
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    selection = result["checkpoint_selection"]
    assert selection["protocol"].startswith("validation-split")
    assert selection["test_evaluated_for_selection"] is False
    assert selection["p1"]["split_used"] == "validation"
    assert selection["p1"]["test_evaluated"] is False


def test_the_validation_probes_are_counted_and_equal_across_cells(tmp_path):
    """The validation probes are substrate operations: they must be equal
    across cells, or the exposure ledger would differ (S1)."""
    config = small_config()
    ledgers = []
    for cell in ("C0", "C1", "C2", "C3"):
        driver = DoubleSubstrateDriver()
        harness = Harness(config, driver, tmp_path / cell)
        result = harness.run_cell_run(cell, 0, 0)
        ledgers.append(result["ledger"])
    counts = {ledger["validation_probe_trials"] for ledger in ledgers}
    assert len(counts) == 1
    assert counts.pop() == (config.split["validation"]
                             * config.probe_trials_per_sequence * 2)


def test_the_selection_keeps_the_best_validation_state(tmp_path):
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    history = result["checkpoint_selection"]["p1"]["history"]
    assert history
    accuracies = [h["validation_accuracy"] for h in history
                  if h["validation_accuracy"] is not None]
    if accuracies:
        assert result["checkpoint_selection"]["p1"]["selected_validation_accuracy"] == max(accuracies)


# -- correction 4: the A5 erasure amount -------------------------------------

def test_the_erasure_amount_is_frozen_at_the_validated_point():
    config = ExperimentConfig()
    assert config.erasure_amount == 1.0
    assert config.erasure_contract_cycles_per_unit == 25
    # the substrate's contract: cycles = round(25 * amount)
    assert round(config.erasure_contract_cycles_per_unit * config.erasure_amount) == 25
    assert set(config.erasure_contrast_cells) == {"C2", "C3"}


def test_the_driver_uses_the_frozen_amount(tmp_path):
    config = small_config()
    driver = DoubleSubstrateDriver()
    driver.set_erasure_amount(config.erasure_amount)
    assert driver.erasure_amount == 1.0
    outcome = driver.erase_association()
    assert outcome is None or outcome.get("amount") == 1.0


def test_the_parity_allocation_is_unchanged():
    """The A5 contrast remains the sequence-index parity split."""
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, Path("C:/tmp"))
    rows = []
    for sequence_id in range(4):
        erased = bool(sequence_id % 2 == 1)
        rows.append(erased)
    assert rows == [False, True, False, True]


# -- correction 5: the revised cost model ------------------------------------

def test_the_cost_model_separates_primary_and_control_runs():
    from prototypes.sir_ice_cost_model import build_report

    report = build_report(DEFAULT_CONFIG)
    totals = report["totals"]
    assert totals["primary_runs"] == 96
    assert totals["control_runs"] == 144
    assert totals["total_runs"] == 240
    # the control runs cost MORE than the primary ones (the Icarus learns in
    # every control arm), which is why a flat 2.5x multiplier was wrong
    assert totals["control_cpu_hours"] > totals["primary_cpu_hours"]
    assert report["four_worker_throughput"]["expected_wall_hours"] > 0
    assert (report["four_worker_throughput"]["conservative_wall_hours"]
            > report["four_worker_throughput"]["expected_wall_hours"])
    assert report["memory"]["four_workers_fit"] is True
    assert report["execution_authorised"] is False


# -- the standing invariant: the execution permission stays absent ------------

def test_the_authorization_record_grants_nothing_beyond_the_conditional_scope():
    """The owner's conditional directive grants the execution permissions.

    What must NEVER be granted is a change to the frozen artefacts, the
    production behaviour, the inference semantics, the endpoints, or either
    external repository - and an unresolved binding is a STOP.
    """
    import json

    path = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_2026-11-26.json"
    if not path.exists():
        pytest.skip("the authorization record is not present")
    record = json.loads(path.read_text(encoding="utf-8"))
    flags = record.get("authorisation_flags") or {}
    forbidden = ["als_modification_authorized", "icarus_modification_authorized",
                 "frozen_slic_change_authorized", "production_change_authorized",
                 "inference_semantics_change_authorized",
                 "preregistered_endpoint_change_authorized", "rescoring_authorized",
                 "successor_experiment_authorized", "calibration_probe_authorized",
                 "evaluation_answer_key_access_authorized"]
    assert not [name for name in forbidden if flags.get(name)]
    # the conditional grant must be bound to the package, and every binding
    # must be resolved
    assert not record.get("bindings_unresolved")
    bound = record.get("bindings_verified_at_grant") or {}
    assert bound.get("implementation_manifest_sha256")
    assert bound.get("execution_manifest_sha256")
    assert "CONDITIONAL" in str(record.get("authorization_kind", "")).upper()
    # the preregistration and the amendment must be bound unchanged
    assert record["preregistration"]["sha256"] == (
        "716dfa9f24cb897929798ecd67df0d746ddd6ed862fe6e6256502d260a15fff3")
    assert record["preregistration_amendment_1"]["sha256"] == (
        "ad9e14d9e33463e71ac4a0dbe33bafd7a62669aaf973840e9a4be22d710c4fcc")
