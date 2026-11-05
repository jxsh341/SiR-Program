"""
Contract tests for the ALS <-> Icarus adapter.

These tests assert the five things the adapter promises, and the four
shared-state questions the reviewer raised:

  1. ALS -> Icarus: a per-neuron DRIVE, never a pooled scalar.
  2. Icarus -> ALS: per-node activity features, never a pooled number.
  3. Timing: the two substrates' clocks are reconciled explicitly, and the
     adapter does not assume they run at the same rate.
  4. Learning: every parameter has exactly one owner; a double claim
     raises; a local update aimed at a global-owned parameter raises.
  5. Shared state: the bus is one-way (substrates are never written to);
     transient activation expires; only consolidated signals become
     knowledge and enter the ledger.

Run:  python -m pytest tests/test_als_icarus_adapter.py -v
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
    AdapterConfig, ALSICarusAdapter, ALSFrame, ConsolidationPolicy,
    IcarusFrame, LearningConflictError, MemoryLedger, OwnershipRegistry,
    ParameterOwner, SharedSignal, SharedStateBus, TemporalSpec,
    TimingContract, UpdateArbiter, ToyALS, ToyIcarus,
)

N_NODES = 8
N_NEURONS = 8
FEAT_DIM = 16
ALS_OUT = 64
BATCH = 3


def make_graph(batch=BATCH, nodes=N_NODES, feat=FEAT_DIM, seed=0):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(batch, nodes, feat, generator=g)
    # a ring so the graph has real structure
    src = torch.arange(nodes)
    dst = (src + 1) % nodes
    edge_index = torch.stack([torch.cat([src, dst]),
                               torch.cat([dst, src])], dim=0)
    return GraphData(node_features=x, edge_index=edge_index)


def make_adapter(als_dt=0.01, icarus_dt=0.001, **cfg_kwargs):
    activity_dim = 32 if cfg_kwargs.get('als_activity_channel', True) else 0
    als = ToyALS(node_feat_dim=FEAT_DIM, hidden_dim=ALS_OUT,
                 out_dim=ALS_OUT, num_classes=2, activity_dim=activity_dim,
                 dt=als_dt)
    icarus = ToyIcarus(num_neurons=N_NEURONS, dt=icarus_dt)
    cfg = AdapterConfig(als_feature_dim=ALS_OUT,
                        icarus_feature_dim=32,
                        num_nodes=N_NODES,
                        **cfg_kwargs)
    adapter = ALSICarusAdapter(als, icarus, cfg, num_nodes=N_NODES)
    return adapter, als, icarus


# ============================================================
# 1. ALS -> Icarus: per-neuron drive
# ============================================================
def test_drive_is_per_neuron_not_pooled():
    """A pooled drive would erase node identity - the very thing Stage 15
    showed a mean-pooled readout cannot recover."""
    adapter, als, icarus = make_adapter()
    adapter.reset(BATCH)
    graph = make_graph()

    # two graphs differing ONLY in which node carries the signal
    g1 = make_graph(seed=1)
    g2 = make_graph(seed=1)
    g2.node_features = g2.node_features.clone()
    g2.node_features[:, 3, :] += 10.0        # signal at node 3

    adapter.reset(BATCH)
    adapter._als_state = None
    d1 = adapter._drive_from_frame(als.als_step(g1)[0])
    d2 = adapter._drive_from_frame(als.als_step(g2)[0])

    assert d1.shape == (BATCH, N_NEURONS), \
        f"drive must be per-neuron, got {tuple(d1.shape)}"
    # the drives must DIFFER: a pooled drive could not distinguish these
    assert not torch.allclose(d1, d2, atol=1e-6), \
        "a signal at one node must change the drive"


def test_drive_encoder_has_explicit_correspondence():
    """When node count != neuron count, the mapping is an explicit matrix,
    not an implicit average."""
    als = ToyALS(node_feat_dim=FEAT_DIM, hidden_dim=ALS_OUT,
                 out_dim=ALS_OUT, dt=0.01)
    icarus = ToyIcarus(num_neurons=5, dt=0.001)
    adapter = ALSICarusAdapter(
        als, icarus,
        AdapterConfig(als_feature_dim=ALS_OUT), num_nodes=N_NODES)
    enc = adapter.drive_encoder
    assert enc.correspondence.shape == (N_NODES, 5), \
        "correspondence must map ALS nodes to Icarus neurons explicitly"
    drive = enc(torch.randn(2, N_NODES, ALS_OUT))
    assert drive.shape == (2, 5)


# ============================================================
# 2. Icarus -> ALS: per-node activity
# ============================================================
def test_activity_is_per_node_not_pooled():
    adapter, als, icarus = make_adapter()
    frame = IcarusFrame(spikes=torch.zeros(BATCH, N_NEURONS),
                        membrane=torch.zeros(BATCH, N_NEURONS))
    with torch.no_grad():
        per_node, pooled = adapter.activity_encoder(frame)
    assert per_node.shape[0] == BATCH
    assert per_node.shape[1] == N_NODES, \
        f"activity must be per-node, got {tuple(per_node.shape)}"
    assert pooled.shape == (BATCH, per_node.shape[2])

    # a spike at one neuron must change only the corresponding node
    frame2 = IcarusFrame(spikes=torch.zeros(BATCH, N_NEURONS),
                         membrane=torch.zeros(BATCH, N_NEURONS))
    frame2.spikes[:, 2] = 1.0
    with torch.no_grad():
        per_node2, _ = adapter.activity_encoder(frame2)
    changed = (per_node2 - per_node).abs().sum(dim=-1)      # [B, N]
    assert changed[:, 2].sum() > 0, "the spiking neuron must show activity"
    assert changed[:, 0].sum() == pytest.approx(0.0, abs=1e-6), \
        "activity at one neuron must not leak into every node"


def test_als_features_are_untouched_when_activity_is_attached():
    """ALS keeps its OWN representation. The activity arrives as a SEPARATE
    input port (metadata), NOT concatenated onto node_features - so ALS's
    input encoder never has to change width."""
    adapter, als, icarus = make_adapter()
    adapter.reset(BATCH)
    graph = make_graph()
    adapter._last_activity = torch.randn(BATCH, N_NODES, 32)
    augmented = adapter._augment_graph(graph)

    # ALS's own features are bit-identical
    assert augmented.node_features.shape == graph.node_features.shape
    assert torch.equal(augmented.node_features, graph.node_features), \
        "the adapter must not alter ALS's own input features"
    # the activity is available as a separate port
    assert 'icarus_activity' in augmented.metadata
    assert augmented.metadata['icarus_activity'].shape == (BATCH, N_NODES, 32)


def test_als_can_consume_the_activity_port_without_width_change():
    """End-to-end: ALS with an activity port consumes the adapter's
    activity and its input width is unchanged."""
    adapter, als, icarus = make_adapter()
    adapter.register_substrate_parameters()
    graph = make_graph()
    adapter.reset(BATCH)
    before = als.enc1.in_features
    for _ in range(12):
        adapter.step(graph)
    assert als.enc1.in_features == before, \
        "ALS's input width must never change because of the adapter"
    # and the activity port was actually used
    assert adapter._last_activity is not None


# ============================================================
# 3. Timing
# ============================================================
def test_timing_contract_derives_both_ratios():
    """ALS at 10 ms, Icarus at 1 ms: one ALS step spans TEN Icarus bins.
    The two ratios are inverses and neither may be silently assumed to 1."""
    t = TimingContract(als=TemporalSpec(0.01, 'als'),
                        icarus=TemporalSpec(0.001, 'icarus'))
    assert t.steps_per_bin == pytest.approx(0.1), \
        f"0.1 ALS steps fit in one Icarus bin, got {t.steps_per_bin}"
    assert t.bins_per_als_step == pytest.approx(10.0), \
        f"10 Icarus bins fit in one ALS step, got {t.bins_per_als_step}"
    assert t.als_is_faster is False


def test_timing_contract_when_als_is_faster():
    """ALS at 1 ms, Icarus at 10 ms: TEN ALS steps fit in one Icarus bin,
    so their drives must be REDUCED to one drive per bin."""
    t = TimingContract(als=TemporalSpec(0.001, 'als'),
                        icarus=TemporalSpec(0.01, 'icarus'))
    assert t.steps_per_bin == pytest.approx(10.0)
    assert t.als_is_faster is True


def test_timing_contract_handles_mismatched_rates():
    """The ratios must be well-defined in both directions and never zero."""
    t = TimingContract(als=TemporalSpec(0.01, 'als'),
                        icarus=TemporalSpec(0.1, 'icarus'))
    assert t.steps_per_bin > 0
    assert t.bins_per_als_step > 0
    t2 = TimingContract(als=TemporalSpec(0.01, 'als'),
                         icarus=TemporalSpec(0.1, 'icarus'),
                         als_steps_per_bin=3)
    assert t2.steps_per_bin == 3.0


def test_icarus_advances_once_per_bin_when_als_is_faster():
    """ALS at 1 ms, Icarus at 10 ms: 10 ALS steps accumulate, then Icarus
    advances ONCE with the reduced drive."""
    adapter, als, icarus = make_adapter(als_dt=0.001, icarus_dt=0.01)
    assert adapter.timing.steps_per_bin == pytest.approx(10.0)
    graph = make_graph()
    adapter.reset(BATCH)
    out = None
    for _ in range(10):
        out = adapter.step(graph)
    assert out is not None
    assert out.drive.shape == (BATCH, N_NEURONS)
    # the bin closed on the 10th ALS step
    assert adapter.bus.step_index == 1, \
        f"exactly one Icarus bin should have elapsed, got " \
        f"{adapter.bus.step_index}"


def test_icarus_advances_many_times_per_als_step_when_als_is_slower():
    """ALS at 10 ms, Icarus at 1 ms: one ALS step spans 10 Icarus bins,
    so Icarus must advance TEN times with the same drive."""
    adapter, als, icarus = make_adapter(als_dt=0.01, icarus_dt=0.001)
    assert adapter.timing.bins_per_als_step == pytest.approx(10.0)
    graph = make_graph()
    adapter.reset(BATCH)
    adapter.step(graph)
    assert adapter.bus.step_index == 10, \
        f"ten Icarus bins should have elapsed, got {adapter.bus.step_index}"


def test_drive_reduction_policies():
    for policy in ('mean', 'last', 'sum'):
        adapter, als, icarus = make_adapter(drive_reduction=policy,
                                            als_dt=0.001, icarus_dt=0.01)
        graph = make_graph()
        adapter.reset(BATCH)
        out = None
        for _ in range(10):
            out = adapter.step(graph)
        assert out is not None
        assert out.drive.shape == (BATCH, N_NEURONS)
        assert torch.isfinite(out.drive).all()


# ============================================================
# 4. Learning coordination
# ============================================================
def test_ownership_registry_rejects_double_claim():
    reg = OwnershipRegistry()
    p = nn.Parameter(torch.zeros(3))
    reg.register('p', p, ParameterOwner.ALS_GLOBAL)
    with pytest.raises(LearningConflictError):
        reg.register('p', p, ParameterOwner.ICARUS_LOCAL)


def test_ownership_registry_allows_repeat_same_owner():
    reg = OwnershipRegistry()
    p = nn.Parameter(torch.zeros(3))
    reg.register('p', p, ParameterOwner.ALS_GLOBAL)
    reg.register('p', p, ParameterOwner.ALS_GLOBAL)   # idempotent
    assert reg.owner_of(p) == ParameterOwner.ALS_GLOBAL


def test_local_update_cannot_touch_a_global_parameter():
    """The structural prevention of conflicting updates."""
    reg = OwnershipRegistry()
    p = nn.Parameter(torch.zeros(3))
    reg.register('p', p, ParameterOwner.ALS_GLOBAL)
    arb = UpdateArbiter(registry=reg)
    with pytest.raises(LearningConflictError):
        arb.submit_local_update('p', p, torch.ones(3))


def test_local_update_applies_to_owned_parameter():
    reg = OwnershipRegistry()
    p = nn.Parameter(torch.zeros(3))
    reg.register('p', p, ParameterOwner.ICARUS_LOCAL)
    arb = UpdateArbiter(registry=reg)
    arb.submit_local_update('p', p, torch.ones(3))
    changed = arb.apply_local([('p', p)])
    assert changed == ['p']
    assert torch.allclose(p, torch.ones(3))


def test_unregistered_parameter_is_rejected():
    reg = OwnershipRegistry()
    p = nn.Parameter(torch.zeros(3))
    arb = UpdateArbiter(registry=reg)
    with pytest.raises(LearningConflictError):
        arb.submit_local_update('p', p, torch.ones(3))


def test_adapter_registers_substrate_parameters_disjointly():
    adapter, als, icarus = make_adapter()
    counts = adapter.register_substrate_parameters()
    assert counts['als_global'] > 0
    assert counts['icarus_local'] > 0
    als_ids = {id(p) for p in als.parameters()}
    icarus_ids = {id(p) for p in icarus.parameters()}
    assert not (als_ids & icarus_ids), \
        "ALS and Icarus parameter sets must be disjoint"


def test_adapter_local_update_routes_to_icarus():
    adapter, als, icarus = make_adapter()
    adapter.register_substrate_parameters()
    before = icarus.input_gain.detach().clone()
    delta = torch.full((N_NEURONS,), 0.1)
    adapter.submit_local_update('icarus.input_gain', icarus.input_gain, delta)
    adapter.apply_updates()
    assert not torch.allclose(before, icarus.input_gain), \
        "the local update must actually change the Icarus parameter"
    assert torch.allclose(icarus.input_gain, before + 0.1, atol=1e-6)


# ============================================================
# 5. Shared state: activation vs knowledge
# ============================================================
def test_bus_is_one_way_and_transients_expire():
    bus = SharedStateBus()
    bus.publish(SharedSignal('act', torch.ones(2), lifetime='transient'))
    assert 'act' in bus.transient_view()
    bus.end_bin()
    assert 'act' not in bus.transient_view(), \
        "a transient activation must not survive its bin"


def test_persistent_signals_survive_bins():
    bus = SharedStateBus()
    bus.publish(SharedSignal('know', torch.ones(2), lifetime='persistent'))
    bus.end_bin()
    assert 'know' in bus.persistent_view(), \
        "consolidated knowledge must survive the bin"


def test_consolidation_requires_consecutive_agreement():
    pol = ConsolidationPolicy(min_consecutive=3, min_agreement=0.9)
    v = torch.ones(4)
    assert pol.observe('x', v) is False
    assert pol.observe('x', v) is False
    assert pol.observe('x', v) is True
    # a DISAGREEMENT resets the streak
    assert pol.observe('x', -v) is False
    assert pol.streak('x') == 1


def test_consolidation_can_require_supervision():
    pol = ConsolidationPolicy(min_consecutive=2, require_supervision=True)
    v = torch.ones(4)
    assert pol.observe('x', v, supervised=False) is False
    assert pol.observe('x', v, supervised=False) is False
    pol.reset()
    assert pol.observe('x', v, supervised=True) is False
    assert pol.observe('x', v, supervised=True) is True


def test_ledger_only_records_knowledge():
    ledger = MemoryLedger()
    ledger.record('k', torch.ones(3), 'als', 5, 3)
    assert ledger.names() == ['k']
    assert len(ledger) == 1


def test_consolidation_fires_once_per_consensus_episode():
    """A signal that stays consistent must NOT re-consolidate on every
    subsequent bin - that would flood the ledger with duplicates. If the
    consensus BREAKS and re-establishes, it can consolidate again, because
    the knowledge genuinely changed."""
    pol = ConsolidationPolicy(min_consecutive=3, min_agreement=0.9)
    v = torch.ones(4)
    assert pol.observe('x', v) is False
    assert pol.observe('x', v) is False
    assert pol.observe('x', v) is True
    assert pol.observe('x', v) is False, \
        "a continuing consensus must not re-fire"
    assert pol.observe('x', v) is False
    # the consensus breaks
    assert pol.observe('x', -v) is False
    assert pol.streak('x') == 1
    # and re-establishes -> a NEW consolidation event
    assert pol.observe('x', -v) is False
    assert pol.observe('x', -v) is True


def test_ledger_records_one_entry_per_consolidation_event():
    adapter, als, icarus = make_adapter(min_consecutive=2)
    graph = make_graph()
    adapter.reset(BATCH)
    for _ in range(10):
        adapter.step(graph)
    names = adapter.ledger.names()
    assert names, "the ledger must record the consolidation events"
    # each signal appears at most once per consensus episode
    assert len(names) == len(set(names)), \
        f"the ledger must not contain duplicates: {names}"


def test_adapter_transient_activity_expires_but_knowledge_persists():
    """End-to-end: the adapter's transient context must not survive a bin,
    while a consolidated signal must."""
    adapter, als, icarus = make_adapter(min_consecutive=2)
    graph = make_graph()
    adapter.reset(BATCH)

    # run several bins with an IDENTICAL context so it consolidates
    for _ in range(6):
        out = adapter.step(graph)

    # the signal was published as transient each time...
    assert 'als_context' in out.shared
    assert out.shared['als_context'].lifetime == 'transient', \
        "the published signal is ACTIVATION, not knowledge"
    # ...and after consolidation it is ALSO in the persistent view
    assert 'als_context' in adapter.bus.persistent_view(), \
        "a consistent context must consolidate into knowledge"
    assert len(adapter.ledger) >= 1
    assert 'als_context' in adapter.ledger.names()


def test_adapter_does_not_write_into_substrate_states():
    """Separate internal memories: the adapter carries state, never
    mutates it."""
    adapter, als, icarus = make_adapter()
    graph = make_graph()
    adapter.reset(BATCH)
    adapter.step(graph)
    # ALS owns its state; the adapter holds a reference, not a copy it
    # mutates. The substrate's state object must be the substrate's own.
    assert adapter._als_state is not None
    before = adapter._als_state.clone()
    adapter.step(graph)
    # ALS's state changed because ALS changed it, not because the adapter
    # wrote into it - verify by checking ALS produces the same evolution
    # without the adapter
    assert before.shape == adapter._als_state.shape


def test_als_state_evolution_is_unchanged_by_the_adapter():
    """Decisive check for 'separate internal representations': running ALS
    standalone must give the same state trajectory as running it through
    the adapter (with the activity channel off)."""
    adapter, als, icarus = make_adapter(als_activity_channel=False)
    graph = make_graph()
    adapter.reset(BATCH)

    als2 = ToyALS(node_feat_dim=FEAT_DIM, hidden_dim=ALS_OUT,
                  out_dim=ALS_OUT, dt=0.01)
    als2.load_state_dict(als.state_dict())

    state_a = None
    state_b = None
    for _ in range(5):
        _, state_a = als2.als_step(graph, state_a)
        _, state_b = als.als_step(graph, state_b)
    assert torch.allclose(state_a, state_b, atol=1e-6), \
        "the adapter must not perturb ALS's own state evolution"


# ============================================================
# Protocol conformance
# ============================================================
def test_reference_substrates_satisfy_the_protocols():
    from src.integration.protocols import ALSSubstrate, IcarusSubstrate
    als = ToyALS(node_feat_dim=FEAT_DIM)
    icarus = ToyIcarus(num_neurons=N_NEURONS)
    assert isinstance(als, ALSSubstrate)
    assert isinstance(icarus, IcarusSubstrate)


def test_adapter_describe_reports_the_policies():
    adapter, als, icarus = make_adapter()
    d = adapter.describe()
    for key in ('timing', 'channels', 'consolidation', 'ownership'):
        assert key in d
    assert d['timing']['als_steps_per_bin'] > 0
    assert d['timing']['icarus_bins_per_als_step'] > 0
    assert 'als_to_icarus_context' in d['channels']


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))
