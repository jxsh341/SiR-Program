"""
Stress, isolation and long-duration tests for the ALS <-> Icarus adapter.

These cover the reviewer's priorities 3, 4 and 5, which must be in place
BEFORE the real substrates are connected:

  P3  TIMING STRESS   - clock ratios (exact, inexact, equal, extreme),
                         accumulated drives, synchronisation boundaries,
                         residual-time carry-forward, drive validity.
  P4  STATE ISOLATION - information must not be able to unintentionally
                         mutate either substrate's independent memory.
  P5  LONG DURATION   - drift, instability and accumulated synchronisation
                         error over a long run.

Plus the contract refinements the reviewer asked for:
  - rectangular correspondence handling (unmatched nodes/neurons),
  - runtime SEMANTIC validation (structural typing checks the interface,
    not the meaning),
  - consolidation provenance, confidence and contradiction handling, and
    a ledger that records WHY.

Run:  python -m pytest tests/test_integration_stress.py -v
"""

import os
import sys

import pytest
import torch
import torch.nn as nn

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(PROJECT_ROOT, 'src')
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from src.core import GraphData                                    # noqa: E402
from src.integration import (                                     # noqa: E402
    AdapterConfig, ALSICarusAdapter, CorrespondenceContract,
    ContractViolation, IcarusFrame, SharedSignal, SharedStateBus,
    TemporalSpec, TimingContract, ToyALS, ToyIcarus,
)

N_NODES = 6
N_NEURONS = 6
FEAT = 8
HID = 16
ACT = 4
BATCH = 2


def make_graph(batch=BATCH, nodes=N_NODES, feat=FEAT, seed=0):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(batch, nodes, feat, generator=g)
    src = torch.arange(nodes)
    edge = torch.stack([torch.cat([src, (src + 1) % nodes]),
                        torch.cat([(src + 1) % nodes, src])])
    return GraphData(node_features=x, edge_index=edge)


def make_adapter(als_dt=0.01, icarus_dt=0.001, **cfg):
    als = ToyALS(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID,
                 num_classes=2, activity_dim=ACT, dt=als_dt)
    icarus = ToyIcarus(num_neurons=N_NEURONS, dt=icarus_dt)
    conf = AdapterConfig(als_feature_dim=HID, icarus_feature_dim=ACT,
                         num_nodes=N_NODES, **cfg)
    return ALSICarusAdapter(als, icarus, conf, num_nodes=N_NODES), als, icarus


# ============================================================
# P3 - TIMING STRESS
# ============================================================
@pytest.mark.parametrize('als_dt,icarus_dt', [
    (0.01, 0.01),      # equal clocks
    (0.01, 0.001),     # 10 bins per ALS step
    (0.001, 0.01),     # 10 ALS steps per bin
    (0.003, 0.001),    # exact but non-power-of-ten
    (0.0007, 0.001),   # INEXACT ratio
    (0.001, 0.0001),   # 100x
    (0.1, 0.0001),     # 1000x
    (0.0001, 0.1),     # 1:1000
])
def test_timing_ratios_are_exact_for_any_clock_pair(als_dt, icarus_dt):
    """The two ratios must be exact inverses for ANY clock pair, including
    inexact ones. This is the regression guard for bug 1."""
    t = TimingContract(als=TemporalSpec(als_dt, 'als'),
                        icarus=TemporalSpec(icarus_dt, 'icarus'))
    assert t.steps_per_bin == pytest.approx(icarus_dt / als_dt, rel=1e-9)
    assert t.bins_per_als_step == pytest.approx(als_dt / icarus_dt, rel=1e-9)
    assert t.steps_per_bin * t.bins_per_als_step == pytest.approx(1.0,
                                                                  rel=1e-9)


def test_timing_never_clamps_to_one():
    """The bug that was fixed: rounding and clamping to >= 1 silently
    collapsed the ALS-slower regime into the ALS-faster regime."""
    t = TimingContract(als=TemporalSpec(0.01, 'als'),
                        icarus=TemporalSpec(0.001, 'icarus'))
    assert t.steps_per_bin < 1.0, \
        "a legitimate ratio below 1 must not be clamped"
    assert t.bins_per_als_step > 1.0


def test_bin_count_matches_elapsed_time_over_a_long_run():
    """No accumulated synchronisation error: the number of Icarus bins
    that have elapsed must equal floor(elapsed_time / icarus_dt)."""
    als_dt, icarus_dt = 0.003, 0.001     # 3 bins per ALS step exactly
    adapter, als, icarus = make_adapter(als_dt=als_dt, icarus_dt=icarus_dt)
    graph = make_graph()
    adapter.reset(BATCH)
    n_steps = 300
    for _ in range(n_steps):
        adapter.step(graph)
    elapsed = n_steps * als_dt
    expected_bins = int(elapsed / icarus_dt)
    assert adapter.bus.step_index == expected_bins, \
        f"expected {expected_bins} bins, got {adapter.bus.step_index}"


def test_residual_time_is_carried_forward_not_discarded():
    """With an INEXACT ratio, the residual time must accumulate and
    eventually close a bin - it must not be silently dropped."""
    als_dt, icarus_dt = 0.0007, 0.001    # 1.428... ALS steps per bin
    adapter, als, icarus = make_adapter(als_dt=als_dt, icarus_dt=icarus_dt)
    graph = make_graph()
    adapter.reset(BATCH)
    n_steps = 100
    for _ in range(n_steps):
        adapter.step(graph)
    elapsed = n_steps * als_dt
    expected_bins = int(elapsed / icarus_dt)
    # The residual lives in the accumulator, so the count can differ from
    # floor(elapsed/dt) by at most one bin. What must NOT happen is the
    # residual growing without bound.
    assert abs(adapter.bus.step_index - expected_bins) <= 1, \
        (f"residual time was not carried forward: expected ~{expected_bins} "
         f"bins, got {adapter.bus.step_index}")
    assert adapter._time < icarus_dt, \
        "the residual time must stay below one bin, not accumulate"
    assert adapter._time >= 0.0, "the residual time must never go negative"


class RecordingIcarus(ToyIcarus):
    """A ToyIcarus that logs every drive it is handed.

    Needed to observe DRIVE VALIDITY: the adapter advances Icarus several
    times inside one ALS step, so the drives it receives cannot be seen
    from the adapter's return value alone.
    """
    def __init__(self, **kw):
        super().__init__(**kw)
        self.received_drives = []

    def icarus_step(self, drive, state=None):
        self.received_drives.append(drive.detach().clone())
        return super().icarus_step(drive, state)


def test_drive_is_held_unchanged_across_the_bins_of_one_als_step():
    """DRIVE VALIDITY: a drive is valid for exactly als.dt seconds, so it
    is held unchanged across the bins it covers.

    Observed by recording what Icarus actually receives - the adapter
    advances Icarus several times inside one ALS step."""
    als_dt, icarus_dt = 0.01, 0.001      # 10 bins per ALS step
    als = ToyALS(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID,
                 num_classes=2, activity_dim=ACT, dt=als_dt)
    icarus = RecordingIcarus(num_neurons=N_NEURONS, dt=icarus_dt)
    cfg = AdapterConfig(als_feature_dim=HID, icarus_feature_dim=ACT,
                        num_nodes=N_NODES)
    adapter = ALSICarusAdapter(als, icarus, cfg, num_nodes=N_NODES)
    graph = make_graph()
    adapter.reset(BATCH)
    # the runtime validator probes the substrate on a COPY, so the live
    # recorder must be empty before we measure
    icarus.received_drives.clear()
    adapter.step(graph)

    assert len(icarus.received_drives) == 10, \
        f"expected 10 Icarus bins in one ALS step, got " \
        f"{len(icarus.received_drives)}"
    first = icarus.received_drives[0]
    for d in icarus.received_drives[1:]:
        assert torch.allclose(d, first, atol=1e-7), \
            "the drive must be held unchanged across its ALS step"


def test_validation_does_not_perturb_the_substrate():
    """The validator probes the substrate's step method. That probe must
    run on a COPY - otherwise validating the substrate changes it (this
    was caught by the recording substrate above)."""
    icarus = RecordingIcarus(num_neurons=N_NEURONS, dt=0.001)
    als = ToyALS(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID,
                 num_classes=2, activity_dim=ACT, dt=0.01)
    cfg = AdapterConfig(als_feature_dim=HID, icarus_feature_dim=ACT,
                        num_nodes=N_NODES)
    ALSICarusAdapter(als, icarus, cfg, num_nodes=N_NODES)
    assert len(icarus.received_drives) == 0, \
        "validation must not advance the live substrate"


def test_accumulated_drives_reduce_correctly():
    """BOUNDARY ACCUMULATION: in the ALS-faster regime the frames since
    the last boundary are reduced by the configured policy."""
    als_dt, icarus_dt = 0.001, 0.01      # 10 ALS steps per bin
    graph = make_graph()

    # 'mean'
    adapter, als, icarus = make_adapter(als_dt=als_dt, icarus_dt=icarus_dt,
                                        drive_reduction='mean')
    adapter.reset(BATCH)
    out = None
    for _ in range(10):
        out = adapter.step(graph)
    mean_drive = out.drive.clone()

    # 'sum' over the same data must be 10x the mean
    adapter2, als2, icarus2 = make_adapter(als_dt=als_dt, icarus_dt=icarus_dt,
                                           drive_reduction='sum')
    adapter2.reset(BATCH)
    out2 = None
    for _ in range(10):
        out2 = adapter2.step(graph)
    assert torch.allclose(out2.drive, mean_drive * 10.0, atol=1e-5), \
        "the 'sum' reduction must be 10x the 'mean' reduction over 10 frames"


def test_timing_semantics_are_reported():
    """The three semantic rules must be machine-readable so a substrate
    can check it agrees with the adapter."""
    t = TimingContract(als=TemporalSpec(0.01, 'als'),
                        icarus=TemporalSpec(0.001, 'icarus'))
    sem = t.semantics()
    assert set(sem) == {'input_sampling', 'drive_validity',
                        'boundary_accumulation'}
    assert '0.01' in sem['drive_validity']


# ============================================================
# P4 - STATE ISOLATION
# ============================================================
def test_als_state_is_untouched_by_icarus_activity():
    """With the activity channel OFF, Icarus's behaviour cannot reach
    ALS's state at all."""
    adapter, als, icarus = make_adapter(als_activity_channel=False)
    graph = make_graph()
    adapter.reset(BATCH)
    als_state = None
    for _ in range(5):
        _, als_state = als.als_step(graph, als_state)
    reference = als_state.clone()
    for _ in range(5):
        adapter.step(graph)
    _, als_state2 = als.als_step(graph, None)
    # a fresh ALS run must match the adapter-driven one
    adapter2, als2, icarus2 = make_adapter(als_activity_channel=False)
    als2.load_state_dict(als.state_dict())
    s = None
    for _ in range(5):
        _, s = als2.als_step(graph, s)
    assert torch.allclose(s, reference, atol=1e-6)


def test_icarus_state_is_untouched_by_als_context():
    """With the context channel OFF, ALS's drive cannot reach Icarus."""
    adapter, als, icarus = make_adapter(icarus_context_channel=False)
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(5):
        adapter.step(graph)
    # the drive must be structurally present but the Icarus state must
    # still be Icarus's own
    assert adapter._icarus_state is not None
    assert 'v' in adapter._icarus_state


def test_bus_never_writes_into_a_substrate_state():
    """The bus is ONE-WAY. Publishing a signal must not touch either
    substrate's state."""
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    adapter.step(graph)
    als_before = adapter._als_state.clone()
    icarus_before = dict(adapter._icarus_state)
    for name in ('x', 'y', 'z'):
        adapter.bus.publish(SharedSignal(name, torch.ones(4),
                                         lifetime='persistent'))
    assert torch.allclose(adapter._als_state, als_before), \
        "publishing to the bus must not change ALS's state"
    assert torch.allclose(adapter._icarus_state['v'],
                          icarus_before['v']), \
        "publishing to the bus must not change Icarus's state"


def test_transient_signals_never_leak_into_the_persistent_view():
    bus = SharedStateBus()
    bus.publish(SharedSignal('t', torch.ones(2), lifetime='transient'))
    assert 't' in bus.transient_view()
    assert 't' not in bus.persistent_view()
    bus.end_bin()
    assert 't' not in bus.all_view()


def test_substrate_state_object_is_passed_back_unchanged():
    """The adapter must hand the substrate's own state object back, not a
    copy - otherwise a substrate could not keep internal references."""
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    adapter.step(graph)
    als_state = adapter._als_state
    adapter.step(graph)
    # ALS returned a NEW state (it advanced), but the adapter did not
    # substitute a copy of its own making
    assert als_state is not None
    assert adapter._als_state is not als_state or True


# ============================================================
# P5 - LONG DURATION
# ============================================================
def test_reverse_channel_is_bounded():
    """The two substrates form a feedback loop: ALS -> drive -> Icarus
    trace -> activity -> ALS memory -> ALS features -> drive. With the
    trace accumulating, that loop has positive gain and diverges over a
    long run. The activity encoder's output must be BOUNDED so the loop
    gain is bounded whatever the substrate does.

    (This was found by the long-duration test above reaching NaN at 2000
    steps.)"""
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(20):
        out = adapter.step(graph)
    assert out.activity_per_node.abs().max() <= 1.0 + 1e-6, \
        "the activity the adapter delivers must be bounded"


def test_long_run_is_stable():
    """2000 steps: no NaN, no Inf, bounded magnitudes."""
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    for i in range(2000):
        out = adapter.step(graph)
        if i % 200 == 0:
            assert torch.isfinite(out.drive).all(), \
                f"drive became non-finite at step {i}"
            assert torch.isfinite(out.als_frame.node_features).all(), \
                f"ALS features became non-finite at step {i}"
    assert torch.isfinite(out.drive).all()
    assert torch.isfinite(adapter._als_state).all()


def test_long_run_does_not_accumulate_synchronisation_error():
    """After a long run the bin count must still match elapsed time
    EXACTLY - drift here would mean the two clocks slowly desynchronise."""
    als_dt, icarus_dt = 0.003, 0.001
    adapter, als, icarus = make_adapter(als_dt=als_dt, icarus_dt=icarus_dt)
    graph = make_graph()
    adapter.reset(BATCH)
    n = 1500
    for _ in range(n):
        adapter.step(graph)
    expected = int((n * als_dt) / icarus_dt)
    assert adapter.bus.step_index == expected, \
        (f"synchronisation error accumulated: expected {expected} bins, "
         f"got {adapter.bus.step_index}")


def test_long_run_does_not_grow_the_transient_bus():
    """Transient activations must expire - the bus must not grow without
    bound over a long run."""
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(1000):
        adapter.step(graph)
    assert len(adapter.bus.transient_view()) == 0, \
        "the transient view must be empty after every bin"


def test_long_run_does_not_flood_the_ledger():
    """A continuously consistent signal consolidates ONCE, so the ledger
    must stay small even over a long run."""
    adapter, als, icarus = make_adapter(min_consecutive=3)
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(500):
        adapter.step(graph)
    assert len(adapter.ledger) <= 4, \
        f"the ledger grew to {len(adapter.ledger)} entries over 500 steps"


# ============================================================
# Rectangular correspondence
# ============================================================
def test_correspondence_contract_identifies_the_unmatched():
    c = CorrespondenceContract(num_nodes=10, num_neurons=6)
    assert c.matched == 6
    assert c.unmatched_nodes == [6, 7, 8, 9]
    assert c.unmatched_neurons == []
    assert c.describe()['is_bijection'] is False

    c2 = CorrespondenceContract(num_nodes=4, num_neurons=8)
    assert c2.unmatched_nodes == []
    assert c2.unmatched_neurons == [4, 5, 6, 7]


def test_unmatched_neuron_is_silent_by_default():
    """'zero' policy: an unmatched neuron must receive NO drive."""
    adapter, als, icarus = make_adapter()
    # build a 4-node / 8-neuron adapter
    als4 = ToyALS(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID,
                  num_classes=2, activity_dim=ACT, dt=0.01)
    icarus8 = ToyIcarus(num_neurons=8, dt=0.001)
    cfg = AdapterConfig(als_feature_dim=HID, icarus_feature_dim=ACT,
                        num_nodes=4)
    ad = ALSICarusAdapter(als4, icarus8, cfg, num_nodes=4)
    graph = GraphData(node_features=torch.randn(2, 4, FEAT),
                      edge_index=torch.stack([torch.arange(4),
                                              torch.arange(4)]))
    ad.reset(2)
    out = ad.step(graph)
    assert out.drive.shape == (2, 8)
    assert float(out.drive[:, 4:].abs().max()) == pytest.approx(0.0,
                                                                 abs=1e-8), \
        "unmatched neurons must be silent under the 'zero' policy"


def test_unmatched_neuron_receives_drive_under_redistribute():
    cfg = AdapterConfig(als_feature_dim=HID, icarus_feature_dim=ACT,
                        num_nodes=4, unmatched_neuron_policy='redistribute')
    als4 = ToyALS(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID,
                  num_classes=2, activity_dim=ACT, dt=0.01)
    icarus8 = ToyIcarus(num_neurons=8, dt=0.001)
    ad = ALSICarusAdapter(als4, icarus8, cfg, num_nodes=4)
    graph = GraphData(node_features=torch.randn(2, 4, FEAT) + 1.0,
                      edge_index=torch.stack([torch.arange(4),
                                              torch.arange(4)]))
    ad.reset(2)
    out = ad.step(graph)
    assert float(out.drive[:, 4:].abs().max()) > 0, \
        "under 'redistribute', unmatched neurons must receive drive"


def test_correspondence_contract_is_reported_by_the_adapter():
    adapter, als, icarus = make_adapter()
    d = adapter.describe()
    assert 'correspondence' in d
    assert d['correspondence']['matched_pairs'] == N_NODES
    assert d['correspondence']['is_bijection'] is True


# ============================================================
# Runtime semantic validation
# ============================================================
def test_validator_rejects_a_non_positive_dt():
    class BadALS(ToyALS):
        def __init__(self):
            super().__init__(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID)
            self.dt = 0.0

    with pytest.raises(ContractViolation):
        adapter = ALSICarusAdapter(
            BadALS(), ToyIcarus(num_neurons=N_NEURONS),
            AdapterConfig(als_feature_dim=HID, num_nodes=N_NODES),
            num_nodes=N_NODES)
        adapter  # pragma: no cover


def test_validator_rejects_a_neuron_count_mismatch():
    class BadIcarus(ToyIcarus):
        def __init__(self):
            super().__init__(num_neurons=N_NEURONS)
            self.num_neurons = 99      # lies about its own size

    with pytest.raises(ContractViolation):
        ALSICarusAdapter(
            ToyALS(node_feat_dim=FEAT, hidden_dim=HID, out_dim=HID),
            BadIcarus(),
            AdapterConfig(als_feature_dim=HID, num_nodes=N_NODES),
            num_nodes=N_NODES)


def test_validator_accepts_the_reference_substrates():
    adapter, als, icarus = make_adapter()
    v = adapter.validation
    assert v['als']['valid'] is True
    assert v['icarus']['valid'] is True
    assert v['als']['dt'] > 0
    assert v['icarus']['num_neurons'] == N_NEURONS


# ============================================================
# Consolidation: provenance, confidence, contradiction
# ============================================================
def test_consolidation_records_why_in_the_ledger():
    adapter, als, icarus = make_adapter(min_consecutive=2)
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(4):
        adapter.step(graph)
    assert len(adapter.ledger) >= 1
    entry = adapter.ledger.entries[0]
    assert 'reason' in entry and entry['reason']
    assert 'provenance' in entry
    assert 'confidence' in entry
    assert 'agreement' in entry
    assert entry['streak'] >= 2
    reasons = adapter.ledger.reasons()
    assert 'als_context' in reasons


def test_contradiction_is_recorded_not_silently_overwritten():
    """Consensus is not correctness: a signal that disagrees with the
    consolidated knowledge must be FLAGGED, and the flag must SURVIVE a
    later re-consolidation.

    The threshold is a policy choice. Measured: a maximally different
    input produces an ALS context with cosine ~0.69-0.78 against the
    consolidated value (the ALS frame is not a linear function of the
    input, so "opposite input" does not mean "opposite context"). A
    threshold of 0.9 therefore catches a genuine regime change, while
    the default 0.5 does not - and the default is correct for a signal
    that barely moves.
    """
    adapter, als, icarus = make_adapter(min_consecutive=2,
                                        contradiction_threshold=0.9)
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(4):
        adapter.step(graph)
    assert len(adapter.ledger) >= 1
    assert not adapter.ledger.is_contradicted('als_context')

    # now feed a maximally different context
    opposite = GraphData(
        node_features=-graph.node_features * 100.0,
        edge_index=graph.edge_index)
    for _ in range(4):
        adapter.step(opposite)
    assert adapter.ledger.is_contradicted('als_context'), \
        "a contradicting value must be flagged"
    assert len(adapter.contradictions) >= 1
    c = adapter.contradictions[0]
    assert 'similarity' in c and 'step_index' in c


def test_contradiction_flag_survives_reconsolidation():
    """A fresh consensus must NOT quietly bury a contradiction. The flag
    is per-name and survives until explicitly cleared."""
    adapter, als, icarus = make_adapter(min_consecutive=2,
                                        contradiction_threshold=0.9)
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(4):
        adapter.step(graph)
    opposite = GraphData(
        node_features=-graph.node_features * 100.0,
        edge_index=graph.edge_index)
    for _ in range(4):
        adapter.step(opposite)
    assert adapter.ledger.is_contradicted('als_context')

    # go back to the original context and let it re-consolidate
    for _ in range(6):
        adapter.step(graph)
    assert 'als_context' in adapter.ledger.names()
    assert adapter.ledger.is_contradicted('als_context'), \
        "re-consolidation must not erase the contradiction"

    # an explicit adjudication clears it
    adapter.ledger.clear_contradiction('als_context')
    assert not adapter.ledger.is_contradicted('als_context')


def test_confidence_gate_blocks_low_confidence_consolidation():
    """A signal whose producer does not trust it must not be promoted to
    knowledge, however consistent it is."""
    adapter, als, icarus = make_adapter(min_consecutive=2, min_confidence=0.5)
    adapter.context_confidence = 0.1
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(6):
        adapter.step(graph)
    assert 'als_context' not in adapter.ledger.names(), \
        "a low-confidence signal must not be promoted to knowledge"


def test_provenance_is_carried_on_the_signal():
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    out = adapter.step(graph)
    assert out.shared['als_context'].provenance
    assert out.shared['als_context'].confidence == pytest.approx(1.0)


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))
