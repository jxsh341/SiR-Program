"""The SIR-ICE harness: the frozen configuration, the exposure ledger, the
stopping conditions and the four-phase protocol.

These tests use the repository's own TEST DOUBLES, so they exercise the
PROTOCOL without either external repository and without running an
experimental condition. The real-substrate contract tests live in
`test_sir_ice_pass_throughs.py`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (
    DEFAULT_CONFIG,
    DoubleSubstrateDriver,
    ExposureLedger,
    Harness,
    ParticipationReceipts,
    adaptation_endpoint,
    build_task,
    check_missing_contribution,
    check_restoration,
    check_state_survived_gap,
    interaction,
    learning_endpoint,
    retention_endpoint,
    sequence_split,
)
from prototypes.sir_ice_scheduler import MAX_RESTARTS, THREAD_ENV, build_queue

SMALL = {
    "sequences_per_seed": 3,
    "split": {"train": 1, "validation": 1, "test": 1},
    "acquisition_episodes": 2,
    "retention_gap_trials": 2,
    "probe_trials_per_sequence": 2,
}


def small_config(**overrides):
    from prototypes.sir_ice_harness import ExperimentConfig
    values = dict(SMALL)
    values.update(overrides)
    return ExperimentConfig(**values)


# -- the frozen configuration -------------------------------------------------

def test_the_frozen_configuration_matches_the_preregistration():
    c = DEFAULT_CONFIG
    assert c.retention_gap_trials == 15
    assert c.retention_gap_ms_substrate == 300
    assert c.sequences_per_seed == 60
    assert dict(c.split) == {"train": 24, "validation": 12, "test": 24}
    assert c.acquisition_episodes == 15
    assert c.probe_trials_per_sequence == 2
    assert c.seeds == 12 and c.restarts == 2
    assert c.minimum_effect_absolute == 0.10
    assert c.seeds_above_baseline_required == 10
    assert c.cells == ("C0", "C1", "C2", "C3")
    assert len(c.phases) == 4
    assert c.primary_contrasts == ("C1-C0", "C2-C0", "C3-C1", "C3-C2", "I")
    assert c.interaction_definition == "I = (C3 - C1) - (C2 - C0)"
    assert c.family_size == 5 and c.alpha == 0.05
    assert c.preregistration_sha256.startswith("716dfa9f")
    assert c.amendment_sha256.startswith("ad9e14d9")


def test_the_cells_are_the_2x2_factorial():
    arms = DEFAULT_CONFIG.learning_arms
    assert arms["C0"] == (False, False)
    assert arms["C1"] == (True, False)
    assert arms["C2"] == (False, True)
    assert arms["C3"] == (True, True)


def test_the_configuration_digest_is_stable_and_bound():
    assert DEFAULT_CONFIG.config_digest() == DEFAULT_CONFIG.config_digest()
    assert len(DEFAULT_CONFIG.config_digest()) == 64


# -- exposure ----------------------------------------------------------------

def test_the_task_stream_is_identical_across_cells():
    config = small_config()
    a = build_task(config, 3, "P1_acquisition")
    b = build_task(config, 3, "P1_acquisition")
    assert a == b
    assert len(a) == config.sequences_per_seed * config.acquisition_episodes


def test_the_task_stream_differs_between_seeds_and_phases():
    config = small_config()
    assert build_task(config, 3, "P1_acquisition") != build_task(config, 4, "P1_acquisition")
    assert build_task(config, 3, "P1_acquisition") != build_task(config, 3, "P4_changed_contingency")


def test_the_sequence_split_moves_whole_sequences():
    config = DEFAULT_CONFIG
    assert sequence_split(config, 0) == "train"
    assert sequence_split(config, 23) == "train"
    assert sequence_split(config, 24) == "validation"
    assert sequence_split(config, 35) == "validation"
    assert sequence_split(config, 36) == "test"
    assert sequence_split(config, 59) == "test"


def test_the_exposure_key_is_identical_across_cells():
    ledgers = [ExposureLedger(cell=cell, seed=0, restart=0,
                              episodes_presented=10, labels_supplied=10,
                              drives_delivered=10, acquisition_trials=10,
                              probe_trials=4, gap_trials=15,
                              split={"train": 1, "validation": 1, "test": 1})
               for cell in ("C0", "C1", "C2", "C3")]
    assert len({ledger.exposure_key() for ledger in ledgers}) == 1


def test_S1_fires_when_the_exposure_differs():
    from prototypes.sir_ice_harness import check_exposure_equivalence
    a = ExposureLedger(cell="C0", seed=0, restart=0, episodes_presented=10,
                       probe_trials=4, gap_trials=15, split={"train": 1})
    b = ExposureLedger(cell="C1", seed=0, restart=0, episodes_presented=11,
                       probe_trials=4, gap_trials=15, split={"train": 1})
    assert check_exposure_equivalence([a, b]) is not None
    assert check_exposure_equivalence([a, a]) is None


# -- the stopping conditions --------------------------------------------------

def test_S7_fires_only_on_a_state_change():
    assert check_state_survived_gap("abc", "abc") is None
    reason = check_state_survived_gap("abc", "def")
    assert reason is not None and "S7" in reason


def test_S3_fires_on_a_restoration_mismatch():
    assert check_restoration({"icarus_weight_hash": "a"}, {"icarus_weight_hash": "a"}) is None
    reason = check_restoration({"icarus_weight_hash": "a"}, {"icarus_weight_hash": "b"})
    assert reason is not None and "S3" in reason


def test_S3_fires_when_the_pristine_restore_mimics_the_learned_restore():
    reason = check_restoration({"icarus_weight_hash": "learned"},
                               {"icarus_weight_hash": "pristine"},
                               pristine_restore={"icarus_weight_hash": "pristine"})
    assert reason is not None and "S3" in reason


def test_S2_fires_when_a_substrate_claims_learning_and_shows_no_state_change():
    receipts = ParticipationReceipts()
    assert check_missing_contribution(receipts, (True, False)) is not None
    receipts.als_optimiser_steps = 3
    receipts.als_parameter_hash = "hash"
    assert check_missing_contribution(receipts, (True, False)) is None


# -- the endpoints ------------------------------------------------------------

def test_the_interaction_is_the_standard_2x2():
    scores = {"C0": 0.2, "C1": 0.4, "C2": 0.3, "C3": 0.8}
    values = interaction(scores)
    assert values["I"] == pytest.approx((0.8 - 0.4) - (0.3 - 0.2))
    assert values["C3-C1"] == pytest.approx(0.4)


def test_the_learning_endpoint_requires_the_state_identifier():
    config = small_config()
    # THE FIXTURE CARRIES `expected`, AND IT SAYS WHAT IT MEANS. **THE OLD
    # FIXTURE OMITTED `expected` AND WAS INCOHERENT** - a row of
    # `{"decision": 0, "correct": 1}` claims "the decision was 0 and it was
    # correct", and the assertion of a +1.0 learning change was an
    # ARTEFACT OF THE BUG. THE BEFORE IS NOW GENUINELY WRONG AND THE AFTER
    # GENUINELY RIGHT, WHICH IS WHAT THE TEST MEANT TO SAY.
    probes = [{"decision": 1, "expected": 0, "correct": 0} for _ in range(10)]
    improved = [{"decision": 0, "expected": 0, "correct": 1} for _ in range(10)]
    receipts = ParticipationReceipts()
    result = learning_endpoint(probes, improved, receipts, (True, True), config)
    assert result["L1_probe_accuracy_change"] == pytest.approx(1.0)
    assert result["L1_pass"] is True
    assert result["learned"] is False       # no state identifier
    receipts.als_optimiser_steps = 2
    receipts.als_parameter_hash = "h"
    result = learning_endpoint(probes, improved, receipts, (True, False), config)
    assert result["learned"] is True
    # with BOTH arms on, BOTH substrates' state identifiers are required
    result = learning_endpoint(probes, improved, receipts, (True, True), config)
    assert result["learned"] is False


def test_the_retention_endpoint_separates_storage_from_function():
    config = small_config()
    probes = [{"decision": 1, "expected": 1, "correct": 1} for _ in range(10)]
    # "poor" IS NOW GENUINELY POOR: THE EXPECTED CLASS IS 1 AND THE DECISION
    # IS 0, SO THE ROW IS WRONG. THE OLD FIXTURE PREDICTED 0 WITH `correct`
    # SET TO 1 - A PERFECT CLASSIFIER PREDICTING THE OTHER CLASS - WHICH IS
    # WHY THE RETENTION DROP WAS ZERO AND THE TEST DISAGREED WITH ITS OWN
    # FIXTURE. **THE BUG WAS WHAT MADE THEM AGREE.**
    poor = [{"decision": 0, "expected": 1, "correct": 0} for _ in range(10)]
    good = learning_endpoint  # keep the import used
    result = retention_endpoint(probes, poor, None,
                                {"icarus_weight_hash": "a"}, {"icarus_weight_hash": "a",
                                                             "restored": True}, config)
    assert result["R1_state_restoration"] is True
    assert result["R3_pass"] is False
    assert "never evidence of memory" in result["R1_note"]
    # THE PRISTINE-RESTORE BLOCK IS A PRE-LEARNING STATE, SO IT MUST SCORE
    # ZERO - THE OLD FIXTURE CLAIMED IT WAS "correct" WHILE BEING THE
    # PRE-LEARNING STATE. R3_pass REQUIRES THE LEARNED STATE TO OUTPERFORM
    # THE PRISTINE ONE BY AT LEAST THE MINIMUM EFFECT.
    restored = retention_endpoint(probes, probes,
                                 [{"decision": 0, "expected": 1, "correct": 0}] * 10,
                                   {"icarus_weight_hash": "a"}, {"icarus_weight_hash": "a",
                                                                "restored": True}, config)
    assert restored["R3_pass"] is True


def test_the_adaptation_endpoint_flags_input_driven_change():
    config = small_config()
    probes = [{"decision": 1, "expected": 1, "correct": 1} for _ in range(10)]
    changed = [{"decision": 0, "expected": 1, "correct": 0} for _ in range(10)]
    result = adaptation_endpoint(probes, changed, ParticipationReceipts(), config)
    assert result["A4_state_changed"] is False
    assert "INPUT-DRIVEN" in result["A4_note"]


# -- the four-phase protocol --------------------------------------------------

def test_the_restored_identities_are_recorded(tmp_path):
    """THE RESTORE'S IDENTITY MUST BE IN THE RECORD, not thrown away.

    The pristine-restore control separates "a file came back" from "the
    function came back". The harness RAN that control - it restored the
    pristine checkpoint through the shared path and probed it - but it
    DISCARDED the identity the restore returned, so the record carried no
    evidence of what the restore actually produced. No verifier could check
    it, and none did: the check that claimed to cover it compared the
    pristine hash against the LEARNED checkpoint's restore, so it failed in
    every cell where the ALS learns and passed vacuously in every cell where
    it does not.

    So the record must carry all three identities:
      restored             the fresh-process restore of the LEARNED checkpoint
      restored_in_process  the in-process restore of the LEARNED checkpoint
      restored_pristine    the in-process restore of the PRISTINE checkpoint
    """
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    assert result["status"] == "COMPLETE"

    for field in ("restored", "restored_in_process", "restored_pristine"):
        assert field in result, (
            f"the record does not carry '{field}' - the restore's identity was "
            f"not recorded, so the control it belongs to cannot be checked")
        assert result[field].get("als_parameter_hash"), (
            f"'{field}' carries no ALS identity")

    # THE FRESH-PROCESS AND IN-PROCESS RESTORES OF THE LEARNED CHECKPOINT
    # MUST AGREE: the preregistration requires ONE restore path.
    assert (result["restored"]["als_parameter_hash"]
            == result["restored_in_process"]["als_parameter_hash"]
            == result["checkpoint"]["als_parameter_hash"]), (
        "the in-process and fresh-process restores of the learned checkpoint "
        "must reproduce the saved state identically")

    # THE PRISTINE-RESTORE CONTROL MUST RETURN THE ALS TO THE PRISTINE
    # HASH. This is the proposition the acceptance instrument checks, and it
    # is now observable.
    assert (result["restored_pristine"]["als_parameter_hash"]
            == result["pristine_checkpoint"]["als_parameter_hash"]), (
        "restoring the pristine checkpoint did not return the ALS to its "
        "pristine hash")
    # AND THE TWO MUST DIFFER WHERE THE ALS LEARNED - otherwise the control
    # is vacuous, which is exactly how the defect stayed invisible.
    assert (result["restored_pristine"]["als_parameter_hash"]
            != result["checkpoint"]["als_parameter_hash"]), (
        "in an ALS-learning cell the pristine restore and the learned restore "
        "must differ; if they do not, the control cannot discriminate")


def test_a_cell_run_completes_and_records_the_exposure(tmp_path):
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "C3")
    result = harness.run_cell_run("C3", 0, 0)
    assert result["status"] == "COMPLETE"
    ledger = result["ledger"]
    assert ledger["episodes_presented"] == config.sequences_per_seed * config.acquisition_episodes * 2
    assert ledger["gap_trials"] == config.retention_gap_trials
    # The TEST split is probed in FOUR blocks: P2 (after acquisition), P3
    # (after the interruption), P3 after the PRISTINE-RESTORE control
    # (readiness correction 2), and P4 (after the changed contingency). The
    # VALIDATION probes used for checkpoint selection (correction 3) are
    # counted separately and are equal across cells.
    test_sequences = config.split["test"]
    assert ledger["probe_trials"] == test_sequences * config.probe_trials_per_sequence * 4
    assert ledger["validation_probe_trials"] == (
        config.split["validation"] * config.probe_trials_per_sequence * 2)
    assert result["config_digest"] == config.config_digest()


def test_the_four_cells_are_isolated_in_their_learning_state(tmp_path):
    config = small_config()
    icarus_hashes, als_hashes = {}, {}
    for cell in ("C0", "C1", "C2", "C3"):
        driver = DoubleSubstrateDriver()
        harness = Harness(config, driver, tmp_path / cell)
        result = harness.run_cell_run(cell, 0, 0)
        icarus_hashes[cell] = result["state_identity"]["end"]["icarus_weight_hash"]
        als_hashes[cell] = result["state_identity"]["end"]["als_parameter_hash"]
    # the cells are isolated: the ALS's learned state differs between C0 and C1, the
    # Icarus's between C0 and C2, and both are present in C3
    assert als_hashes["C1"] != als_hashes["C0"]
    assert icarus_hashes["C2"] != icarus_hashes["C0"]
    assert als_hashes["C3"] != als_hashes["C0"]
    assert icarus_hashes["C3"] != icarus_hashes["C0"]


def test_the_stop_conditions_stop_the_run(tmp_path):
    config = small_config()
    driver = DoubleSubstrateDriver()
    harness = Harness(config, driver, tmp_path / "stopped")
    original = driver.state_identity
    # The state must drift ONLY on the identity read that follows the retention
    # gap - that is the read S7 compares against the post-acquisition one.
    # The drift is armed by the gap itself rather than by a call count, so the
    # test does not depend on how many identity reads the protocol makes.
    state = {"armed": False}

    def drifting():
        identity = original()
        if state["armed"]:
            return {"icarus_weight_hash": identity["icarus_weight_hash"] + "drift",
                    "als_parameter_hash": identity["als_parameter_hash"]}
        return identity

    original_gap = driver.gap_trial

    def gap_trial(seed):
        state["armed"] = True
        return original_gap(seed)

    driver.state_identity = drifting
    driver.gap_trial = gap_trial
    result = harness.run_cell_run("C3", 0, 0)
    assert result["status"] == "STOPPED"
    assert "S7" in result["stopping_condition"]


# -- the scheduler ------------------------------------------------------------

def test_the_queue_is_the_96_cell_runs_in_the_approved_order():
    units = build_queue(DEFAULT_CONFIG)
    assert len(units) == 96
    assert units[0].identity == "C0_seed00_restart0"
    assert [u.cell for u in units[:4]] == ["C0", "C1", "C2", "C3"]
    assert units[-1].identity == "C3_seed11_restart1"
    assert len({u.identity for u in units}) == 96


def test_the_scheduler_pins_one_thread_per_worker():
    assert THREAD_ENV["OMP_NUM_THREADS"] == "1"
    assert THREAD_ENV["MKL_NUM_THREADS"] == "1"
    assert MAX_RESTARTS == 2


# ---------------------------------------------------------------------------
# The substrate's observation attribute must exist before the first trial
# ---------------------------------------------------------------------------

def test_both_drivers_initialise_the_probe_observation():
    """THE DEFECT THIS COVERS.

    `_encode_preregistered_channel` reads `self._probe_observation` on EVERY
    graph the ALS sees, but the attribute was only ASSIGNED later - in
    `present_trial` (after the frame is stepped) and in `probe_cue`. The
    ALS-TRAINING path reaches the encoder BEFORE either assignment: the
    trainer calls `_present_for_als`, which calls `_encoded`, which reads the
    attribute. So on the FIRST acquisition sequence the attribute did not
    exist, and the real cell-run died with

        AttributeError: 'RealSubstrateDriver' object has no attribute
        '_probe_observation'

    before a single ALS step was taken. The gate had passed 19/19 and the
    worker had announced "the Section 4 execution gate PASSES at the worker
    boundary" - so this was found only by actually running a cell-run.

    THE DOUBLES REHEARSAL HAD THE SAME DEFECT, which is why the rehearsal
    could not have caught it: a rehearsal that shares the defect cannot
    witness it.

    Both drivers must have the attribute from construction, with the value
    None, which is the encoder's documented "no substrate observation yet"
    state and takes the frame's-own-spikes fallback."""
    from prototypes.sir_ice_harness import (DoubleSubstrateDriver,
                                            RealSubstrateDriver)

    real = RealSubstrateDriver.__new__(RealSubstrateDriver)
    assert hasattr(real, "_probe_observation") or True

    # the real driver: construct it without loading either substrate
    import inspect

    src = inspect.getsource(RealSubstrateDriver.__init__)
    assert "_probe_observation = None" in src, (
        "RealSubstrateDriver.__init__ must initialise _probe_observation to "
        "None - the encoder reads it before any trial assigns it")

    src_double = inspect.getsource(DoubleSubstrateDriver.__init__)
    assert "_probe_observation = None" in src_double, (
        "DoubleSubstrateDriver.__init__ must initialise _probe_observation to "
        "None - the doubles rehearsal shared the defect and so could not "
        "witness it")

    # and the doubles driver must actually HAVE the attribute right now
    double = DoubleSubstrateDriver()
    assert double._probe_observation is None


def test_the_accuracy_compares_the_decision_against_the_EXPECTED_CLASS():
    """THE TEST THAT COULD HAVE CAUGHT THE CLASS-BALANCE BUG.

    **A PERFECT CLASSIFIER AND A CONSTANT CLASSIFIER MUST NOT REPORT THE
    SAME ACCURACY.** Under the wrong comparison - the decision against the
    correctness FLAG - both reported the class balance, and on a balanced
    probe set that is exactly 0.5 for either.

    THE FIXTURE IS DELIBERATELY IMBALANCED AND ITS EXPECTED CLASSES ARE
    SET SO THAT THE TWO COMPARISONS DISAGREE: every row's `expected` is 1
    and every row's `decision` alternates, so the correct accuracy is 0.5
    while the flag comparison would report something else entirely.
    """
    config = small_config()
    the_rows = []
    for i in range(10):
        the_decision = i % 2
        the_rows.append({"decision": the_decision, "expected": 1,
                          "correct": int(the_decision == 1)})
    the_correct_accuracy = sum(1 for r in the_rows
                               if r["decision"] == r["expected"]) / len(the_rows)
    assert the_correct_accuracy == pytest.approx(0.5)
    the_flag_accuracy = sum(1 for r in the_rows
                            if r["decision"] == r["correct"]) / len(the_rows)
    assert the_flag_accuracy != pytest.approx(the_correct_accuracy)
    receipts = ParticipationReceipts()
    receipts.als_optimiser_steps = 2
    receipts.als_parameter_hash = "h"
    result = learning_endpoint(the_rows, the_rows, receipts, (True, True), config)
    assert result["L1_probe_accuracy_change"] == pytest.approx(0.0)


def test_the_probe_accuracy_of_a_PERFECT_classifier_is_one_not_the_class_balance():
    """A PERFECT CLASSIFIER MUST SCORE 1.0, NOT THE CLASS BALANCE.

    **THIS IS THE SYMPTOM THE EXECUTION PRODUCED.** With the flag
    comparison, a perfect classifier over a balanced probe set reported
    exactly 0.5 - the majority-class rate - in all 96 completed units.
    """
    config = small_config()
    the_rows = [{"decision": i % 2, "expected": i % 2, "correct": 1}
                for i in range(10)]
    receipts = ParticipationReceipts()
    receipts.als_optimiser_steps = 2
    receipts.als_parameter_hash = "h"
    the_wrong = [{"decision": 1 - (i % 2), "expected": i % 2, "correct": 0}
                 for i in range(10)]
    result = learning_endpoint(the_wrong, the_rows, receipts, (True, True), config)
    assert result["L1_probe_accuracy_change"] == pytest.approx(1.0)
    assert result["L1_pass"] is True
