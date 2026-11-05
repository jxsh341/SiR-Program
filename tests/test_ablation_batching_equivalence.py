"""
The ablation harness batches its forward pass for speed. That is only
legitimate if batching is MATHEMATICALLY EQUIVALENT to the per-sample
loop, and that equivalence is a claim that must be TESTED, not asserted.

WHAT IS EQUIVALENT AND WHY
---------------------------
Every substrate in the ablation is independent along the batch dimension:
the ALS's continuous memory, the Icarus's neurons and the adapter's
shared-state bus all carry per-sample state. So a batched forward pass
computes the same function as N separate forward passes, and the only
differences are floating-point non-associativity.

This matters because the batched protocol cut the wall-clock ~25x, which
is what made n=23 seeds x 3 restarts x 8 arms affordable. If batching
changed the semantics, the entire protocol-v2 result would be measuring
something different from protocol v1 - and the two sets are not
comparable.

WHAT IS NOT EQUIVALENT
-----------------------
The NUMBER OF GRADIENT UPDATES. A batched epoch does far fewer updates
than a per-sample epoch. That is not a bug in the forward pass; it is a
property of the training protocol, and it is why the training minibatch
size is an explicit, recorded parameter rather than an implementation
detail. (It was also the cause of a real failure: batching without
restoring the updates left the TRAIN accuracy at the baseline.)

Run:
  python -m pytest tests/test_ablation_batching_equivalence.py -v
"""

import os
import sys

import pytest
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'prototypes'))
sys.path.insert(0, ROOT)

torch.set_num_threads(1)

from ablation_als_icarus_integration import (               # noqa: E402
    ALSSubstrate, ContextGatedALS, ContextGatedIcarus,
    IcarusSubstrate, batched_sequence, generate_contextual_memory_task,
    static_graph_lists,
)
from src.core import GraphData                              # noqa: E402
from src.integration import AdapterConfig                   # noqa: E402

SEEDS = 3
N_NODES = 12
TASK_FEAT_DIM = 4
ACTIVITY_DIM = 8


@pytest.fixture(scope='module')
def data():
    features, targets, context, edge = generate_contextual_memory_task(
        N_NODES, 8, 3, seed=7)
    return features, targets, edge


def _als_sequences(data):
    """The ALS's output for each sample, computed one at a time."""
    features, targets, edge = data
    gl = static_graph_lists(features, edge)
    torch.manual_seed(42)
    model = ContextGatedALS(seed=42)
    outs = []
    for b in range(features.shape[1]):
        out, _ = model(gl[b])
        outs.append(out.detach().clone())
    return torch.cat(outs, dim=0)


def _als_batched(data):
    """The ALS's output for the same samples, computed as one batch."""
    features, targets, edge = data
    torch.manual_seed(42)
    model = ContextGatedALS(seed=42)
    out, _ = model(batched_sequence(features, edge, list(range(
        features.shape[1]))))
    return out.detach()


def test_batched_als_matches_per_sample(data):
    """The batched ALS forward pass equals the per-sample one."""
    a = _als_sequences(data)
    b = _als_batched(data)
    assert a.shape == b.shape
    assert torch.allclose(a, b, atol=1e-5), \
        f"batched ALS differs from per-sample by {float((a - b).abs().max())}"


def test_batched_sequence_shapes(data):
    """batched_sequence returns one graph per timestep, with the batch
    on the node-feature dimension."""
    features, targets, edge = data
    idx = [0, 2, 4]
    seq = batched_sequence(features, edge, idx)
    assert len(seq) == features.shape[0]
    for t, g in enumerate(seq):
        assert g.node_features.shape[0] == len(idx)
        assert g.node_features.shape[1] == features.shape[2]
        # and the contents are the right samples
        assert torch.allclose(g.node_features[0], features[t, idx[0]])
        assert torch.allclose(g.node_features[1], features[t, idx[1]])


def test_batched_adapter_matches_per_sample(data):
    """The batched ADAPTER forward pass equals the per-sample one.

    This is the one that matters: the adapter is the thing being
    ablated, and it holds per-step state (the ALS's memory, the Icarus's
    membrane and trace, the shared bus). If the bus or the substrates
    leaked across the batch dimension, this test would fail - and the
    protocol-v2 numbers would be measuring cross-sample contamination.
    """
    features, targets, edge = data
    n = features.shape[1]

    def run(seq):
        torch.manual_seed(42)
        als_sub = ALSSubstrate(seed=42, activity_dim=ACTIVITY_DIM)
        icarus_sub = IcarusSubstrate(seed=42, leak=0.995)
        cfg = AdapterConfig(als_feature_dim=TASK_FEAT_DIM,
                            icarus_feature_dim=ACTIVITY_DIM,
                            num_nodes=N_NODES,
                            icarus_context_channel=True,
                            als_activity_channel=True,
                            share_activations=True,
                            share_knowledge=False,
                            min_consecutive=2)
        from src.integration import ALSICarusAdapter
        adapter = ALSICarusAdapter(als_sub, icarus_sub, cfg,
                                   num_nodes=N_NODES)
        icarus_sub.bus = adapter.bus
        batch = seq[0].node_features.size(0) if seq[0].node_features.dim() == 3 \
            else 1
        adapter.reset(batch)
        als_sub.reset()
        last = None
        for g in seq:
            last = adapter.step(g)
        return last.activity_per_node.detach().clone(), \
            adapter._icarus_state['trace'].detach().clone(), \
            adapter.als.readout().detach().clone()

    gl = static_graph_lists(features, edge)
    per_sample = []
    for b in range(n):
        act, trace, out = run([GraphData(node_features=g.node_features,
                                         edge_index=edge) for g in gl[b]])
        per_sample.append((act, trace, out))
    per_act = torch.cat([p[0] for p in per_sample], dim=0)
    per_trace = torch.cat([p[1] for p in per_sample], dim=0)
    per_out = torch.cat([p[2] for p in per_sample], dim=0)

    b_act, b_trace, b_out = run(batched_sequence(features, edge,
                                                  list(range(n))))

    assert torch.allclose(per_act, b_act, atol=1e-5), \
        f"activity differs by {float((per_act - b_act).abs().max())}"
    assert torch.allclose(per_trace, b_trace, atol=1e-5), \
        f"trace differs by {float((per_trace - b_trace).abs().max())}"
    assert torch.allclose(per_out, b_out, atol=1e-5), \
        f"readout differs by {float((per_out - b_out).abs().max())}"
