"""
Contract tests for the SIR `src/` framework.

These cover the interface guarantees that the prototype experiments rely on.
They are the regression guard for the 2026-11-04 audit, which found that
`SiLIFIntegration.forward()` crashed on every call (it passed the (u, w, s)
state tuple to `nn.Linear` instead of a Tensor).

Run:  pytest tests/ -q
"""

import os
import sys

import pytest
import torch
import torch.nn as nn

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.core import (
    GraphData,
    IntegrationOutput,
    IntegrationStrategy,
    SpikingNeuronBase,
    SSMBase,
    SurrogateGradients,
    get_surrogate_fn,
)
from src.strategies import GNNLayer, SiLIFIntegration, SiLIFNeuron
from src.strategies.silif_integration import SiLIFIntegration as DirectImport

CONFIG = dict(
    node_feat_dim=8,
    hidden_dim=16,
    ssm_state_dim=16,
    num_classes=3,
    num_gnn_layers=1,
    ssm_type='diagonal',
)


def make_graph(batch=1, nodes=5, feat=8, edges=6, edge_dim=0, seed=0):
    g = torch.Generator().manual_seed(seed)
    return GraphData(
        node_features=torch.randn(batch, nodes, feat, generator=g),
        edge_index=torch.randint(0, nodes, (2, edges), generator=g),
        edge_features=torch.randn(edges, edge_dim, generator=g) if edge_dim else None,
    )


@pytest.fixture
def model():
    torch.manual_seed(42)
    return SiLIFIntegration(CONFIG)


# --------------------------------------------------------------------------
# Package surface
# --------------------------------------------------------------------------

def test_package_exports_are_stable():
    import src.strategies as pkg
    assert pkg.__all__ == ['SiLIFNeuron', 'SiLIFIntegration', 'GNNLayer']
    assert DirectImport is SiLIFIntegration


def test_core_abstract_bases_are_abstract():
    for cls in (SpikingNeuronBase, SSMBase, IntegrationStrategy):
        with pytest.raises(TypeError):
            cls()


# --------------------------------------------------------------------------
# GraphData schema
# --------------------------------------------------------------------------

def test_graphdata_defaults():
    g = GraphData(node_features=torch.zeros(2, 3), edge_index=torch.zeros(2, 0, dtype=torch.long))
    assert g.metadata == {}
    assert g.edge_features is None
    assert g.node_mask is None


def test_graphdata_edge_features_accepted():
    g = GraphData(node_features=torch.zeros(2, 3),
                  edge_index=torch.zeros(2, 0, dtype=torch.long),
                  edge_features=torch.zeros(0, 4))
    assert g.edge_features.shape == (0, 4)


# --------------------------------------------------------------------------
# SiLIFIntegration forward / backward contract
# --------------------------------------------------------------------------

def test_forward_returns_output_and_state(model):
    out, state = model(make_graph())
    assert isinstance(out, IntegrationOutput)
    assert isinstance(out.predictions, torch.Tensor)
    assert out.predictions.shape == (1, 3)
    spiking_state, continuous_state = state
    assert isinstance(spiking_state, tuple) and len(spiking_state) == 3
    u, w, s = spiking_state
    assert u.shape == (1, 16)
    assert torch.isfinite(u).all()


def test_output_spiking_state_is_a_tensor(model):
    """Regression: IntegrationOutput.spiking_state must be a Tensor, not a tuple.

    final_experiment.py and extended_experiment.py compute the spike-ratio
    metric as `output.spiking_state.abs().mean()`, which raises AttributeError
    on a tuple.
    """
    out, _ = model(make_graph())
    assert isinstance(out.spiking_state, torch.Tensor)
    assert out.spiking_state.shape == (1, 16)


def test_surrogate_gradient_is_finite(model):
    out, _ = model(make_graph())
    for name, grad in out.surrogate_gradients.items():
        assert isinstance(grad, torch.Tensor), name
        assert torch.isfinite(grad).all(), name


def test_backward_gives_finite_grads_to_all_parameters(model):
    out, _ = model(make_graph())
    out.predictions.sum().backward()
    missing = [
        n for n, p in model.named_parameters()
        if p.requires_grad and (p.grad is None or not torch.isfinite(p.grad).all())
    ]
    assert not missing, f"missing or non-finite gradients: {missing}"


def test_state_threads_across_timesteps(model):
    spiking_state, continuous_state = model.init_state(1)
    for _ in range(3):
        out, (spiking_state, continuous_state) = model(
            make_graph(), spiking_state=spiking_state, continuous_state=continuous_state)
        assert torch.isfinite(spiking_state[0]).all()


def test_init_state_shape_matches_forward_state(model):
    """init_state() must return the same state TYPE that forward() returns."""
    spiking_state, _ = model.init_state(1)
    assert isinstance(spiking_state, tuple) and len(spiking_state) == 3
    _, returned = model(make_graph(), spiking_state=spiking_state)
    assert isinstance(returned[0], tuple) and len(returned[0]) == 3


def test_init_state_batch_dimension(model):
    spiking_state, continuous_state = model.init_state(5)
    assert spiking_state[0].shape[0] == 5
    assert continuous_state.shape[0] == 5


def test_local_plasticity_produces_finite_updates():
    cfg = dict(CONFIG, enable_local_plasticity=True)
    torch.manual_seed(42)
    m = SiLIFIntegration(cfg)
    m.train()
    out, _ = m(make_graph())
    assert 'A_plasticity' in out.local_plasticity_updates
    upd = out.local_plasticity_updates['A_plasticity']
    assert upd.shape == (16, 16)
    assert torch.isfinite(upd).all()


# --------------------------------------------------------------------------
# GNNLayer
# --------------------------------------------------------------------------

@pytest.mark.parametrize('aggr', ['mean', 'sum', 'max'])
def test_gnn_aggregation_modes(aggr):
    layer = GNNLayer(8, 16, aggr=aggr)
    out = layer(torch.randn(1, 5, 8), torch.randint(0, 5, (2, 6)))
    assert out.shape == (1, 5, 16)
    assert torch.isfinite(out).all()


def test_gnn_with_edge_features():
    layer = GNNLayer(8, 16, aggr='mean', edge_dim=4)
    out = layer(torch.randn(1, 5, 8), torch.randint(0, 5, (2, 6)), torch.randn(6, 4))
    assert out.shape == (1, 5, 16)


def test_gnn_edge_dim_mismatch_raises_value_error():
    layer = GNNLayer(8, 16, aggr='mean', edge_dim=0)
    with pytest.raises(ValueError, match='edge_dim'):
        layer(torch.randn(1, 5, 8), torch.randint(0, 5, (2, 6)), torch.randn(6, 4))


def test_gnn_batched_edge_index_offsets():
    layer = GNNLayer(8, 16)
    x = torch.randn(3, 5, 8)
    edge_index = torch.randint(0, 5, (3, 2, 6))
    out = layer(x, edge_index)
    assert out.shape == (3, 5, 16)


# --------------------------------------------------------------------------
# SiLIF neuron
# --------------------------------------------------------------------------

@pytest.mark.parametrize('ssm_type', ['diagonal', 'hippo', 's4d', 'leaky'])
def test_silif_neuron_all_ssm_types(ssm_type):
    neuron = SiLIFNeuron(state_dim=8, input_dim=8, ssm_type=ssm_type)
    spikes, state = neuron(torch.randn(1, 8) * 5, torch.zeros(1, 8))
    assert isinstance(state, tuple) and len(state) == 3
    assert spikes.shape == (1, 8)
    assert torch.isfinite(state[0]).all()


def test_silif_neuron_accepts_tuple_state():
    neuron = SiLIFNeuron(state_dim=8, input_dim=8)
    state = (torch.zeros(1, 8), torch.zeros(1, 8), torch.zeros(1, 8))
    spikes, new_state = neuron(torch.randn(1, 8), state)
    assert isinstance(new_state, tuple)


# --------------------------------------------------------------------------
# Surrogate gradients
# --------------------------------------------------------------------------

@pytest.mark.parametrize('name', ['fast_sigmoid', 'piecewise_linear', 'exponential',
                                  'arctangent', 'atan'])
def test_surrogate_gradients_are_finite(name):
    fn = get_surrogate_fn(name)
    vals = fn(torch.randn(64) * 5)
    assert torch.isfinite(vals).all()


def test_unknown_surrogate_raises():
    with pytest.raises(ValueError, match='Unknown surrogate'):
        get_surrogate_fn('does_not_exist')


def test_surrogate_gradient_shapes():
    mem = torch.randn(10, 4)
    assert SurrogateGradients.fast_sigmoid(mem).shape == mem.shape
    assert SurrogateGradients.piecewise_linear(mem).shape == mem.shape
