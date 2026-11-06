"""The REAL Project Icarus, driven through the adapter's protocol.

These tests run against the actual repository at
`C:\\Users\\user\\fly-cognition` when it is present, and are SKIPPED when it
is not - the Hybrid Integration Prototype must remain independently
executable.

What they establish:
 - the real substrate satisfies the adapter's `IcarusSubstrate` protocol;
 - one adapter step runs one real trial and returns a well-formed frame;
 - the three-rate reduction reports its own cost rather than hiding it;
 - the anatomical correspondence does not leak activity between nodes;
 - the substrate's own plasticity is NOT triggered by a plain step.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch

from src.integration.icarus_real import (
    ICARUS_REPO,
    MN9_L,
    PopulationRateQuantiser,
    RealIcarusSubstrate,
    anatomical_correspondence,
    load_real_icarus,
)
from src.integration.protocols import IcarusFrame, validate_icarus_substrate

pytestmark = pytest.mark.skipif(
    not (Path(ICARUS_REPO) / "fly/api.py").exists(),
    reason="the Project Icarus repository is not present",
)

TRIAL_MS = 20.0


@pytest.fixture(scope="module")
def substrate():
    return load_real_icarus(run="run-007", trial_duration_ms=TRIAL_MS, seed=0)


def test_the_real_substrate_satisfies_the_protocol(substrate):
    report = validate_icarus_substrate(substrate)
    assert report["valid"] is True
    assert report["num_neurons"] == substrate.num_neurons
    assert report["num_neurons"] > 1000


def test_the_named_populations_are_present(substrate):
    """The anatomical wiring needs the real GRN populations, and the
    traced motor neuron."""
    for name in ("cue", "sugar", "bitter"):
        assert substrate.populations[name], f"{name} population is empty"
    assert MN9_L in substrate.neuron_index
    assert substrate.describe()["readout_present"] is True


def test_one_step_runs_one_trial_and_returns_a_well_formed_frame(substrate):
    drive = torch.zeros(1, substrate.num_neurons)
    frame, state = substrate.icarus_step(drive)
    assert isinstance(frame, IcarusFrame)
    assert frame.spikes.dim() == 2
    assert frame.spikes.shape == (1, substrate.num_neurons)
    assert torch.isfinite(frame.spikes).all()
    assert state.trial_index >= 1
    # A trial with no stimulation must not manufacture spikes.
    assert float(frame.spikes.sum()) == 0.0


def test_stimulation_produces_spikes_in_the_stimulated_population(substrate):
    """Drive the cue population hard; its neurons must fire."""
    substrate.reset()
    drive = torch.zeros(1, substrate.num_neurons)
    cue_cols = [substrate.neuron_index[b] for b in substrate.populations["cue"]]
    assert cue_cols
    drive[0, cue_cols] = 4.0            # 4 * 250 Hz = 1000 Hz
    frame, _ = substrate.icarus_step(drive)
    assert substrate.last_rates["cue"] == pytest.approx(1000.0)
    assert float(frame.spikes.sum()) > 0.0, \
        "a 1000 Hz drive on the cue population produced no spikes"


def test_the_quantiser_reports_the_cost_of_the_reduction():
    """Three rates cannot carry a per-neuron drive. The reduction must say
    so, with the within-population spread it discarded."""
    neuron_index = {10: 0, 11: 1, 12: 2, 13: 3}
    q = PopulationRateQuantiser({'cue': [10, 11]}, neuron_index,
                                hz_per_drive=100.0, max_hz=1000.0)
    drive = torch.tensor([[0.0, 10.0, 0.0, 0.0]])   # neurons 0 and 1 are the cue
    rates, report = q.rates(drive)
    assert rates["cue"] == pytest.approx(500.0)      # mean(0,10)*100
    rep = report["cue"]
    assert rep.neurons_in_population == 2
    assert rep.neurons_driven == 1                   # only one was positive
    assert rep.per_neuron_spread > 0.0               # the spread was real
    assert rep.delivered_rate_hz == pytest.approx(500.0)


def test_negative_drive_stimulates_nothing():
    neuron_index = {10: 0}
    q = PopulationRateQuantiser({'cue': [10]}, neuron_index, hz_per_drive=100.0)
    rates, _ = q.rates(torch.tensor([[-5.0]]))
    assert rates["cue"] == 0.0


def test_the_anatomical_correspondence_does_not_leak_between_nodes():
    """The pooling failure this programme already measured: a uniform
    mixture leaks every neuron's activity into every node. The anatomical
    map must not do that."""
    neuron_index = {10: 0, 11: 1, 12: 2}
    populations = {'cue': [10], 'sugar': [11], 'bitter': [12]}
    c = anatomical_correspondence(['cue', 'sugar', 'bitter'],
                                  populations, neuron_index, num_neurons=3)
    assert c.shape == (3, 3)
    assert c[0, 0] == 1.0 and c[1, 1] == 1.0 and c[2, 2] == 1.0
    assert float(c[0, 1]) == 0.0 and float(c[0, 2]) == 0.0
    # Every neuron belongs to exactly one node.
    assert float(c.sum()) == 3.0


def test_a_plain_step_does_not_learn(substrate):
    """`step()` must never change the weights. If it did, every probe
    would be a training run."""
    substrate.reset()
    before = substrate.substrate.export_state()["weight_hash"]
    drive = torch.zeros(1, substrate.num_neurons)
    substrate.icarus_step(drive)
    after = substrate.substrate.export_state()["weight_hash"]
    assert before == after


def test_the_substrate_reports_no_torch_parameters(substrate):
    """The real substrate's weights are a sparse matrix. It must not
    pretend to have torch parameters for a global optimiser to touch."""
    assert list(substrate.parameters()) == []
    assert list(substrate.named_parameters()) == []
