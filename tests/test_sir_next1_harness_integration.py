"""Tests for the NEXT-1 D3/D5 harness integration.

WHAT THESE TESTS PROVE
======================
* The magnitude proxy is gone: the outcome population's amplitude is the
  CURRENT CUE's amplitude, on both drivers.
* Both amplitudes are read back from the exact drive tensor at the application
  point, and the realised record carries those readback values.
* D3 changes only the ALS-visible identity, and never the substrate channel.
* The accepted combined gate runs after realised P1 capture and before every
  post-P1 phase; an incomplete realised record fails closed.

NO NEXT-1 EXPERIMENT UNIT IS EXECUTED. The full cell-run test uses the
repository's own test doubles and a tiny temporary configuration; it is a
wiring rehearsal, not an execution.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes import sir_ice_harness as harness  # noqa: E402
from prototypes import sir_next1_independence as independence  # noqa: E402
from prototypes import sir_next1_independence_gate as gate  # noqa: E402
from prototypes import sir_next1_independence_checks as checker  # noqa: E402


def a_task_item(cue: str = "A", outcome: str = "sugar",
                sequence_id: int = 0, episode: int = 0) -> harness.TaskItem:
    return harness.TaskItem(sequence_id=sequence_id, episode=episode, cue=cue,
                            outcome=outcome,
                            label=harness.OUTCOMES.index(outcome))


def a_double_driver() -> harness.DoubleSubstrateDriver:
    driver = harness.DoubleSubstrateDriver(num_neurons=15, num_nodes=5,
                                           feature_dim=6, seed=0)
    driver.reset()
    driver.set_learning(False, False)
    driver.set_next1_cue_drive_amplitudes({"A": 0.8, "B": 0.4})
    return driver


def a_small_mapping(count: int, first_identity: str = "I2") -> dict:
    """A hand-built mapping for the direct wiring tests."""
    return {"the_mapping": {str(index): first_identity for index in range(count)}}


def a_mapping_for(count: int = 20) -> dict:
    shell = [{"the_true_cue": "A" if index < 10 else "B"}
             for index in range(count)]
    return independence.generate_dissociation_mapping(
        2026, 0, independence.the_true_cue_blocks(shell))


def test_the_outcome_amplitude_is_the_cue_amplitude_on_the_double():
    """The outcome label no longer selects the magnitude."""
    driver = a_double_driver()
    for cue, expected in (("A", 0.8), ("B", 0.4)):
        for outcome in ("sugar", "bitter"):
            driver._drive(cue, outcome)
            applied = driver._last_applied_amplitudes
            assert applied["the_cue_population_amplitude"] == pytest.approx(expected)
            assert applied["the_outcome_population_amplitude"] == pytest.approx(expected)


def test_the_real_driver_reads_back_the_cue_amplitude_from_the_drive_tensor():
    """The REAL path's readback is from the tensor it passes to the substrate."""

    class FakeIcarus:
        num_neurons = 6
        neuron_index = {101: 0, 301: 4, 302: 5}
        populations = {"sugar": (301,), "bitter": (302,)}

    driver = harness.RealSubstrateDriver.__new__(harness.RealSubstrateDriver)
    driver.icarus = FakeIcarus()
    driver._next1_cue_drive_amplitudes = {"A": 0.8, "B": 0.4}
    driver.control = None
    driver._receipts = harness.ParticipationReceipts()
    driver._cue_bodies = (lambda cue="A": [101])
    for outcome in ("sugar", "bitter"):
        driver._drive("A", outcome)
        assert driver._last_applied_amplitudes == {
            "the_cue_population_amplitude": pytest.approx(0.8),
            "the_outcome_population_amplitude": pytest.approx(0.8),
        }
    for outcome in ("sugar", "bitter"):
        driver._drive("B", outcome)
        assert driver._last_applied_amplitudes == {
            "the_cue_population_amplitude": pytest.approx(0.4),
            "the_outcome_population_amplitude": pytest.approx(0.4),
        }


def test_d3_writes_the_visible_identity_without_touching_the_substrate_channel():
    """The generated identity is the ALS's cue feature; the channel stays last."""
    driver = a_double_driver()
    driver.configure_next1_independence(a_small_mapping(1, "I2"),
                                        independence.THE_DEFAULT_IDENTITY_SET, 1)
    item = a_task_item(cue="A")
    visible = driver._next1_visible_identity(item.cue)
    assert visible != item.cue and visible in independence.THE_DEFAULT_IDENTITY_SET
    graph = driver._present_for_als(item)
    column = independence.THE_DEFAULT_IDENTITY_SET.index(visible)
    assert graph.node_features[:, column].tolist() == [1.0] * driver._num_nodes
    # The true A/B columns and the reserved substrate-channel column are not
    # carrying the identity.
    assert graph.node_features[:, 0].sum().item() == 0.0
    assert graph.node_features[:, 1].sum().item() == 0.0
    assert column != driver._feature_dim - 1


def test_the_realised_record_carries_the_actual_applied_amplitudes():
    """The record's provenance is the drive tensor's readback, not a default."""
    driver = a_double_driver()
    driver.configure_next1_independence(a_small_mapping(1),
                                        independence.THE_DEFAULT_IDENTITY_SET, 1)
    item = a_task_item(cue="A", outcome="bitter")
    driver._present_for_als(item)
    evidence = driver.next1_independence_evidence()
    record = evidence["the_records"][0]
    assert record["the_true_cue"] == "A"
    assert record["the_outcome"] == "bitter"
    assert record["the_drive"]["the_source_values"] == {
        "the_cue_population_amplitude": pytest.approx(0.8),
        "the_outcome_population_amplitude": pytest.approx(0.8),
    }
    assert record["the_drive"]["the_magnitude"] == pytest.approx(0.8)
    assert evidence["the_cue_magnitudes"] == {"A": pytest.approx(0.8)}


def test_a_short_realised_record_fails_the_gate():
    """The planned count is bound before P1; a short capture cannot pass."""
    driver = a_double_driver()
    driver.configure_next1_independence(a_small_mapping(2),
                                        independence.THE_DEFAULT_IDENTITY_SET, 2)
    driver._present_for_als(a_task_item(cue="A"))
    evidence = driver.next1_independence_evidence()
    with pytest.raises(gate.PreDispatchGateError) as the_error:
        gate.the_pre_dispatch_gate(evidence)
    assert "must not be dispatched" in str(the_error.value)


def test_the_misaligned_control_records_the_actual_misrouted_amplitude():
    """The control's evidence describes the real tensor, including the routing."""
    class FakeIcarus:
        num_neurons = 6
        neuron_index = {101: 0, 301: 4, 302: 5}
        populations = {"sugar": (301,), "bitter": (302,)}

    driver = harness.RealSubstrateDriver.__new__(harness.RealSubstrateDriver)
    driver.icarus = FakeIcarus()
    driver._next1_cue_drive_amplitudes = {"A": 0.8, "B": 0.4}
    driver.control = "misaligned_drive"
    driver._receipts = harness.ParticipationReceipts()
    driver._cue_bodies = (lambda cue="A": [101])
    # Five trials per cue keep D3's exact five-identity balance satisfiable and
    # give the permutation test a genuinely non-trivial outcome stream.
    driver.configure_next1_independence(a_mapping_for(10),
                                        independence.THE_DEFAULT_IDENTITY_SET, 10)
    for index in range(10):
        cue = "A" if index < 5 else "B"
        outcome = "sugar" if cue == "A" else "bitter"
        item = a_task_item(cue=cue, outcome=outcome, sequence_id=index)
        driver._drive(item.cue, item.outcome)
        assert driver._last_applied_amplitudes == {
            "the_cue_population_amplitude": 0.0,
            "the_outcome_population_amplitude": 0.0,
        }
        expected_other = "bitter" if outcome == "sugar" else "sugar"
        expected_amplitude = 0.8 if cue == "A" else 0.4
        assert driver._last_misrouted_drive == {
            "the_population": expected_other,
            "the_amplitude": pytest.approx(expected_amplitude),
        }
        driver._record_next1_trial(item)
    evidence = driver.next1_independence_evidence()
    assert evidence["the_control_arm"] == "misaligned_drive"
    assert evidence["the_cue_magnitudes"] == {
        "A": pytest.approx(0.8), "B": pytest.approx(0.4)}
    record = evidence["the_records"][0]
    assert record["the_drive"]["the_schema"] == \
        "sir-next1-misaligned-drive-control-v1"
    assert record["the_drive"]["the_rule"] == "the_misrouted_population_amplitude"
    assert record["the_drive"]["the_source_values"] == {
        "the_cue_population_amplitude": 0.0,
        "the_outcome_population_amplitude": 0.0,
        "the_misrouted_population_amplitude": pytest.approx(0.8),
    }
    assert record["the_drive"]["the_control"] == {
        "the_name": "misaligned_drive",
        "the_misrouted_population": "bitter",
        "the_true_cue_population_amplitude": 0.0,
        "the_true_outcome_population_amplitude": 0.0,
        "the_intentional": True,
    }
    # The ordinary D5 checker must reject this control evidence.
    with pytest.raises(checker.IndependenceCheckError):
        checker.check_drive_provenance(
            evidence["the_records"], evidence["the_cue_magnitudes"])
    # The explicit control gate accepts it, and records that ordinary refusal.
    report = gate.the_pre_dispatch_gate(evidence)
    assert report["the_verdict"] == "PASS"
    control_report = report["the_reports"]["the_misaligned_drive_control"]
    assert control_report["the_reports"][
        "the_ordinary_d5_check_refuses_this_control"]["the_verdict"] == "PASS"
    assert control_report["the_reports"][
        "the_misaligned_drive_provenance"]["the_verdict"] == "PASS"
    # Removing the control marker returns the evidence to the ordinary path,
    # where its third source name and zeroed amplitudes are refused.
    the_ordinary_evidence = dict(evidence)
    the_ordinary_evidence.pop("the_control_arm")
    with pytest.raises(gate.PreDispatchGateError) as the_error:
        gate.the_pre_dispatch_gate(the_ordinary_evidence)
    assert "the outcome-blind-drive pre-dispatch gate refused" in str(the_error.value)


def test_the_misaligned_control_cannot_route_to_the_true_outcome_population():
    """A routing record that reaches the true outcome population is refused."""
    from prototypes.sir_next1_independence import derive_misaligned_drive
    with pytest.raises(ValueError) as the_error:
        derive_misaligned_drive(
            "A", {"A": 0.8}, "bitter",
            the_source_values={
                "the_cue_population_amplitude": 0.0,
                "the_outcome_population_amplitude": 0.0,
                "the_misrouted_population_amplitude": 0.8,
            },
            the_misrouted_population="bitter")
    assert "TRUE outcome population" in str(the_error.value)


def test_the_full_cell_run_gates_after_realised_p1_and_freezes_the_stream(tmp_path):
    """The accepted gate sits between P1 and every post-P1 phase."""
    config = replace(harness.DEFAULT_CONFIG,
                     sequences_per_seed=4,
                     split={"train": 2, "validation": 1, "test": 1},
                     acquisition_episodes=5,
                     probe_trials_per_sequence=1,
                     retention_gap_trials=0)
    driver = a_double_driver()
    outdir = tmp_path / "next1_gate_cell"
    run = harness.Harness(config, driver, outdir,
                          telemetry=harness.PhaseTelemetry(enabled=False))
    result = run.run_cell_run("C0", 0, 0,
                              next1_master_seed=2026,
                              next1_cue_amplitudes={"A": 0.8, "B": 0.4})
    report = result["next1_independence"]["the_pre_dispatch_gate"]
    evidence = result["next1_independence"]["the_realised_evidence"]
    assert report["the_verdict"] == "PASS"
    assert report["the_gates_that_ran"] == [
        "the_identity_dissociation", "the_outcome_blind_drive"]
    # The frozen stream is P1 only, with the actual applied amplitudes.
    assert len(evidence["the_records"]) == config.sequences_per_seed * config.acquisition_episodes
    assert evidence["the_expected_trial_count"] == len(evidence["the_records"])
    assert set(evidence["the_cue_magnitudes"]) == {"A", "B"}
    assert evidence["the_cue_magnitudes"]["A"] == pytest.approx(0.8)
    assert evidence["the_cue_magnitudes"]["B"] == pytest.approx(0.4)
    for record in evidence["the_records"]:
        cue = record["the_true_cue"]
        magnitude = evidence["the_cue_magnitudes"][cue]
        assert record["the_drive"]["the_magnitude"] == pytest.approx(magnitude)
        assert record["the_drive"]["the_source_values"][
            "the_outcome_population_amplitude"] == pytest.approx(magnitude)
    # The gate ran before the run completed, and its report is in the artefact.
    artefact = json.loads(next(outdir.glob("**/cell_run.json")).read_text(
        encoding="utf-8"))
    assert artefact["next1_independence"]["the_pre_dispatch_gate"]["the_verdict"] == "PASS"
