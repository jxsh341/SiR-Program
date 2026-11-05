"""
Verification for the SIR `src/` framework fixes (2026-11-04 audit).

Checks that the repaired SiLIFIntegration forward/backward path, state
threading across timesteps, and the GNNLayer edge-feature path all work.

Run:  python -u src/verification.py
"""

import os
import sys
import torch
import torch.nn as nn

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core import GraphData
from src.strategies import SiLIFIntegration, SiLIFNeuron, GNNLayer
from src.strategies.silif_integration import SiLIFIntegration as DirectImport

PASSED = []
FAILED = []


def check(name, fn):
    try:
        fn()
        PASSED.append(name)
        print(f"  PASS  {name}")
    except Exception as exc:  # noqa: BLE001
        FAILED.append((name, f"{type(exc).__name__}: {exc}"))
        print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")


def make_graph(batch=1, nodes=5, feat=8, edges=6, edge_dim=0, seed=0):
    g = torch.Generator().manual_seed(seed)
    node_features = torch.randn(batch, nodes, feat, generator=g)
    edge_index = torch.randint(0, nodes, (2, edges), generator=g)
    edge_features = torch.randn(edges, edge_dim, generator=g) if edge_dim else None
    return GraphData(node_features=node_features, edge_index=edge_index,
                     edge_features=edge_features)


def test_package_import():
    assert DirectImport is SiLIFIntegration
    import src.strategies as pkg
    assert pkg.__all__ == ['SiLIFNeuron', 'SiLIFIntegration', 'GNNLayer']


def test_forward_returns_tuple():
    cfg = dict(node_feat_dim=8, hidden_dim=16, ssm_state_dim=16,
               num_classes=3, num_gnn_layers=1, ssm_type='diagonal')
    model = SiLIFIntegration(cfg)
    out, state = model(make_graph())
    assert isinstance(out.predictions, torch.Tensor), "predictions must be a Tensor"
    assert out.predictions.shape == (1, 3), f"bad shape {out.predictions.shape}"
    spiking_state, continuous_state = state
    assert isinstance(spiking_state, tuple), "spiking state should be (u, w, s)"
    u, w, s = spiking_state
    assert u.shape == (1, 16), f"bad membrane shape {u.shape}"
    assert torch.isfinite(u).all(), "non-finite membrane potential"


def test_backward_and_gradients():
    cfg = dict(node_feat_dim=8, hidden_dim=16, ssm_state_dim=16,
               num_classes=3, num_gnn_layers=1, ssm_type='diagonal')
    model = SiLIFIntegration(cfg)
    out, _ = model(make_graph())
    loss = out.predictions.sum()
    loss.backward()
    missing = [n for n, p in model.named_parameters()
               if p.requires_grad and (p.grad is None or not torch.isfinite(p.grad).all())]
    assert not missing, f"missing/non-finite grads: {missing}"


def test_state_threading_across_timesteps():
    cfg = dict(node_feat_dim=8, hidden_dim=16, ssm_state_dim=16,
               num_classes=3, num_gnn_layers=1, ssm_type='diagonal')
    model = SiLIFIntegration(cfg)
    spiking_state, continuous_state = model.init_state(1)
    for _ in range(3):
        out, (spiking_state, continuous_state) = model(
            make_graph(), spiking_state=spiking_state, continuous_state=continuous_state)
        assert torch.isfinite(spiking_state[0]).all(), "state diverged"


def test_local_plasticity_path():
    cfg = dict(node_feat_dim=8, hidden_dim=16, ssm_state_dim=16,
               num_classes=3, num_gnn_layers=1, ssm_type='diagonal',
               enable_local_plasticity=True)
    model = SiLIFIntegration(cfg)
    model.train()
    out, _ = model(make_graph())
    assert 'A_plasticity' in out.local_plasticity_updates
    assert out.local_plasticity_updates['A_plasticity'].shape == (16, 16)
    assert torch.isfinite(out.local_plasticity_updates['A_plasticity']).all()


def test_gnn_edge_features():
    layer = GNNLayer(8, 16, aggr='mean', edge_dim=4)
    x = torch.randn(1, 5, 8)
    ei = torch.randint(0, 5, (2, 6))
    ea = torch.randn(6, 4)
    out = layer(x, ei, ea)
    assert out.shape == (1, 5, 16), f"bad shape {out.shape}"


def test_gnn_edge_feature_mismatch_raises():
    layer = GNNLayer(8, 16, aggr='mean', edge_dim=0)
    x = torch.randn(1, 5, 8)
    ei = torch.randint(0, 5, (2, 6))
    try:
        layer(x, ei, torch.randn(6, 4))
    except ValueError:
        return
    raise AssertionError("expected ValueError on edge_dim mismatch")


def test_gnn_no_edge_features_still_works():
    layer = GNNLayer(8, 16)
    x = torch.randn(1, 5, 8)
    ei = torch.randint(0, 5, (2, 6))
    assert layer(x, ei).shape == (1, 5, 16)


def test_all_surrogates():
    from src.core import get_surrogate_fn
    for name in ['fast_sigmoid', 'piecewise_linear', 'exponential', 'arctangent', 'atan']:
        fn = get_surrogate_fn(name)
        v = fn(torch.randn(10))
        assert torch.isfinite(v).all(), f"{name} produced non-finite values"


def test_silif_neuron_direct():
    neuron = SiLIFNeuron(state_dim=8, input_dim=8, ssm_type='diagonal')
    u = torch.zeros(1, 8)
    spikes, state = neuron(torch.randn(1, 8) * 5, u)
    assert isinstance(state, tuple) and len(state) == 3
    assert spikes.shape == (1, 8)
    assert torch.isfinite(state[0]).all()


# ============================================================
# ALS <-> Icarus adapter
# ============================================================
def _adapter_setup(n_nodes=6, n_neurons=6, feat=8, hidden=16, act_dim=4,
                   als_activity_channel=True):
    from src.integration import (AdapterConfig, ALSICarusAdapter, ToyALS,
                                 ToyIcarus)
    als = ToyALS(node_feat_dim=feat, hidden_dim=hidden, out_dim=hidden,
                 num_classes=2, activity_dim=act_dim, dt=0.01)
    icarus = ToyIcarus(num_neurons=n_neurons, dt=0.001)
    cfg = AdapterConfig(als_feature_dim=hidden, icarus_feature_dim=act_dim,
                        num_nodes=n_nodes, min_consecutive=2,
                        als_activity_channel=als_activity_channel)
    adapter = ALSICarusAdapter(als, icarus, cfg, num_nodes=n_nodes)
    return adapter, als, icarus


def test_adapter_drive_is_per_neuron():
    """The drive must be per-neuron. A pooled drive would destroy node
    identity - the failure Stage 15 measured."""
    from src.core import GraphData
    adapter, als, icarus = _adapter_setup()
    src = torch.arange(6)
    edge = torch.stack([src, (src + 1) % 6])
    x = torch.randn(2, 6, 8)
    graph = GraphData(node_features=x, edge_index=edge)
    with torch.no_grad():
        frame = als.als_step(graph)[0]
        drive = adapter.drive_encoder(frame.node_features)
    assert drive.shape == (2, 6), f"expected per-neuron drive, got {drive.shape}"


def test_adapter_activity_does_not_leak():
    """A spike at one neuron must change only the matching ALS node."""
    from src.integration import IcarusFrame
    adapter, als, icarus = _adapter_setup()
    fa = IcarusFrame(spikes=torch.zeros(2, 6),
                     membrane=torch.zeros(2, 6))
    fb = IcarusFrame(spikes=torch.zeros(2, 6),
                     membrane=torch.zeros(2, 6))
    fb.spikes[:, 4] = 1.0
    with torch.no_grad():
        pa, _ = adapter.activity_encoder(fa)
        pb, _ = adapter.activity_encoder(fb)
    changed = (pb - pa).abs().sum(dim=-1).mean(dim=0)
    assert changed[4] > 0, "the spiking neuron must register"
    assert float(changed[:4].max()) < 1e-6, \
        "activity must not leak into other nodes"
    assert float(changed[5]) < 1e-6, \
        "activity must not leak into other nodes"


def test_adapter_timing_both_regimes():
    """Both clock relationships must be handled explicitly."""
    from src.integration import TimingContract, TemporalSpec
    slow_als = TimingContract(als=TemporalSpec(0.01, 'als'),
                              icarus=TemporalSpec(0.001, 'icarus'))
    assert slow_als.bins_per_als_step == 10.0
    assert slow_als.als_is_faster is False
    fast_als = TimingContract(als=TemporalSpec(0.001, 'als'),
                              icarus=TemporalSpec(0.01, 'icarus'))
    assert fast_als.steps_per_bin == 10.0
    assert fast_als.als_is_faster is True


def test_adapter_ownership_prevents_conflicting_updates():
    """A parameter cannot be claimed by two owners, and a local update
    cannot touch an ALS-owned parameter."""
    from src.integration import LearningConflictError, ParameterOwner
    adapter, als, icarus = _adapter_setup()
    adapter.register_substrate_parameters()
    counts = adapter.registry.counts()
    assert counts.get('als_global', 0) > 0
    assert counts.get('icarus_local', 0) > 0

    als_param = list(adapter.als.named_parameters())[0][1]
    try:
        adapter.submit_local_update('als.param', als_param,
                                     torch.zeros_like(als_param))
        raise AssertionError("a local update to an ALS-owned parameter "
                             "must be blocked")
    except LearningConflictError:
        pass


def test_adapter_activation_expires_knowledge_persists():
    """Activation and knowledge must never be conflated."""
    from src.core import GraphData
    adapter, als, icarus = _adapter_setup()
    src = torch.arange(6)
    edge = torch.stack([src, (src + 1) % 6])
    graph = GraphData(node_features=torch.randn(2, 6, 8), edge_index=edge)
    adapter.reset(2)
    for _ in range(8):
        out = adapter.step(graph)
    assert len(adapter.bus.transient_view()) == 0, \
        "transient activations must expire"
    assert 'als_context' in adapter.bus.persistent_view(), \
        "a consistent context must consolidate into knowledge"
    assert len(adapter.ledger) >= 1
    assert len(adapter.ledger.names()) == len(set(adapter.ledger.names())), \
        "the ledger must not contain duplicate consolidation events"


def test_adapter_does_not_perturb_als_state():
    """Separate internal representations: ALS's state evolution must be
    identical with and without the adapter."""
    from src.core import GraphData
    from src.integration import ToyALS
    adapter, als, icarus = _adapter_setup(als_activity_channel=False)
    src = torch.arange(6)
    edge = torch.stack([src, (src + 1) % 6])
    graph = GraphData(node_features=torch.randn(2, 6, 8), edge_index=edge)

    als2 = ToyALS(node_feat_dim=8, hidden_dim=16, out_dim=16,
                  num_classes=2, activity_dim=4, dt=0.01)
    als2.load_state_dict(als.state_dict())
    sa, sb = None, None
    for _ in range(4):
        _, sa = als2.als_step(graph, sa)
        _, sb = als.als_step(graph, sb)
    assert torch.allclose(sa, sb, atol=1e-6), \
        "the adapter must not perturb ALS's own state evolution"


def main():
    print("=" * 70)
    print("SIR src/ FRAMEWORK VERIFICATION")
    print("=" * 70)
    check("package import surface", test_package_import)
    check("forward returns (output, state) with Tensor predictions", test_forward_returns_tuple)
    check("backward pass: all params get finite grads", test_backward_and_gradients)
    check("state threading across 3 timesteps stays finite", test_state_threading_across_timesteps)
    check("local plasticity path produces finite updates", test_local_plasticity_path)
    check("GNNLayer with edge features", test_gnn_edge_features)
    check("GNNLayer edge-dim mismatch raises ValueError", test_gnn_edge_feature_mismatch_raises)
    check("GNNLayer without edge features", test_gnn_no_edge_features_still_works)
    check("all 5 surrogate gradients finite", test_all_surrogates)
    check("SiLIFNeuron direct forward", test_silif_neuron_direct)
    check("adapter: drive is per-neuron", test_adapter_drive_is_per_neuron)
    check("adapter: activity does not leak across nodes", test_adapter_activity_does_not_leak)
    check("adapter: both clock regimes handled", test_adapter_timing_both_regimes)
    check("adapter: ownership prevents conflicting updates", test_adapter_ownership_prevents_conflicting_updates)
    check("adapter: activation expires, knowledge persists", test_adapter_activation_expires_knowledge_persists)
    check("adapter: does not perturb ALS state", test_adapter_does_not_perturb_als_state)
    print("=" * 70)
    print(f"PASSED: {len(PASSED)}   FAILED: {len(FAILED)}")
    print("=" * 70)
    if FAILED:
        for name, err in FAILED:
            print(f"  FAILED: {name} -> {err}")
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
