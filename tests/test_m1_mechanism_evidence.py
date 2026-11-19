"""Tests for the MECHANISM evidence -- which synapses changed.

The readout is correlational: it says the cue's response grew, not WHY.
The mechanism claim is that the registered arm works by making
PRE-EXISTING but previously unreachable leg-2 synapses into the readout
eligible for potentiation. These tests pin that measurement, including the
distinction the claim depends on: an edge from a cue 1-hop target INTO the
readout is the arm's edge (leg-2), while an edge from the cue itself into
the readout is leg-1 and is a different mechanism.
"""

import sys
from pathlib import Path

import pytest
import scipy.sparse as sparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import _mechanism_evidence

NODES = [10, 20, 30, 40]   # 10 = cue, 20 = a cue 1-hop target, 40 = readout
READOUT = 40


def _m(entries):
    """A sparse matrix from (row, col, value) triples."""
    return sparse.csr_matrix(([v for _, _, v in entries],
                              ([r for r, _, _ in entries],
                               [c for _, c, _ in entries])),
                             shape=(len(NODES), len(NODES)))


def test_a_leg2_edge_into_the_readout_is_counted_and_its_pristine_weight_stated():
    before = _m([(0, 1, 1.0),        # cue -> leg-1 target
                 (1, 3, 0.5)])       # leg-1 target -> readout (PRE-EXISTING)
    after = _m([(0, 1, 1.0),
                (1, 3, 0.9)])       # the arm strengthened it
    ev = _mechanism_evidence(before, after, NODES, READOUT, [10])
    assert ev["n_leg2_into_readout"] == 1
    edge = ev["leg2_into_readout_edges"][0]
    assert edge["source_body_id"] == 20
    assert edge["pristine_weight"] == pytest.approx(0.5)
    assert edge["delta"] == pytest.approx(0.4)
    assert edge["pre_existing"] is True
    assert edge["inhibitory"] is False
    assert ev["all_leg2_edges_pre_existing"] is True


def test_a_direct_cue_to_readout_edge_is_leg1_NOT_leg2():
    """The two mechanisms must not be conflated. A cue->readout edge is the
    LEG-1 mechanism, which the arm does not create."""
    before = _m([(0, 3, 0.2)])       # cue -> readout directly
    after = _m([(0, 3, 0.7)])
    ev = _mechanism_evidence(before, after, NODES, READOUT, [10])
    assert ev["n_leg2_into_readout"] == 0
    assert ev["n_leg1_into_readout"] == 1
    assert ev["leg1_into_readout_edges"][0]["source_body_id"] == 10


def test_an_edge_with_no_pristine_weight_is_reported_as_not_pre_existing():
    """Under this plasticity rule a non-structural edge (zero pristine
    weight) cannot be strengthened, so an edge with no pristine weight
    would falsify the pre-existence claim -- it must be visible."""
    before = _m([(0, 1, 1.0), (1, 3, 0.0)])
    after = _m([(0, 1, 1.0), (1, 3, 0.4)])
    ev = _mechanism_evidence(before, after, NODES, READOUT, [10])
    edge = ev["leg2_into_readout_edges"][0]
    assert edge["pristine_weight"] == pytest.approx(0.0)
    assert edge["pre_existing"] is False
    assert ev["all_leg2_edges_pre_existing"] is False


def test_an_inhibitory_pristine_edge_is_still_pre_existing():
    """An inhibitory synapse is a synapse: the claim is about existence,
    not about sign."""
    before = _m([(0, 1, 1.0), (1, 3, -0.3)])
    after = _m([(0, 1, 1.0), (1, 3, -0.1)])
    ev = _mechanism_evidence(before, after, NODES, READOUT, [10])
    edge = ev["leg2_into_readout_edges"][0]
    assert edge["pre_existing"] is True
    assert edge["inhibitory"] is True


def test_an_edge_from_a_non_target_is_not_counted_as_the_arms_edge():
    """Only an edge FROM one of the cue's 1-hop targets is the arm's
    edge. An edge from an unrelated neuron into the readout is neither
    leg-1 nor the arm's leg-2."""
    before = _m([(0, 1, 1.0), (2, 3, 0.1)])
    after = _m([(0, 1, 1.0), (2, 3, 0.6)])
    ev = _mechanism_evidence(before, after, NODES, READOUT, [10])
    assert ev["n_leg2_into_readout"] == 0
    assert ev["n_leg1_into_readout"] == 0


def test_no_change_means_no_mechanism():
    before = _m([(0, 1, 1.0)])
    after = _m([(0, 1, 1.0)])
    ev = _mechanism_evidence(before, after, NODES, READOUT, [10])
    assert ev["n_changed_edges"] == 0
    assert ev["n_leg2_into_readout"] == 0


def test_an_unmeasurable_cue_or_readout_reports_the_failure_rather_than_a_zero():
    """An empty measurement is not a measurement: if the cue bodies are not
    in the node set, the function must SAY so rather than report zero
    leg-2 edges, which would read as a clean negative."""
    before = _m([(0, 1, 1.0)])
    ev = _mechanism_evidence(before, before, NODES, READOUT, [999])
    assert "measurement_failed" in ev
    ev2 = _mechanism_evidence(before, before, NODES, 999, [10])
    assert "measurement_failed" in ev2
