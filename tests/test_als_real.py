"""The REAL Artificial Learning System, behind the adapter's protocol.

Skipped when the ALS repository is absent, so the Hybrid Integration
Prototype stays independently executable.

What these establish:
 - the real ALS satisfies the adapter's `ALSSubstrate` protocol;
 - the schema adaptations the wrapper performs are correct (batched
   `[B, N, F]` input is flattened with the batch vector rebuilt, and the
   ALS's own validation accepts the result);
 - node identity survives the boundary - the frame's features are the
   ALS's per-node embeddings, not a pooled summary;
 - gradients reach the real ALS's parameters through the adapter.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import torch

from src.core import GraphData
from src.integration.als_real import ALS_SRC, RealALSShim, load_real_als
from src.integration.protocols import (
    ALSFrame,
    ContractViolation,
    validate_als_substrate,
)

pytestmark = pytest.mark.skipif(
    not (Path(ALS_SRC) / "artificial_system/models/gnn_ssm.py").exists(),
    reason="the Artificial Learning System repository is not present",
)

N, F, H = 6, 8, 16


@pytest.fixture(scope="module")
def shim():
    return load_real_als(node_feature_dim=F, hidden_dim=H, layers=2,
                          state_dim=H, num_actions=2, dt=1.0, seed=0)


def _graph(batch: int = 1, features: int = F) -> GraphData:
    g = torch.Generator().manual_seed(3)
    edges = torch.tensor([[0, 1, 2, 3, 4, 5, 0], [1, 2, 3, 4, 5, 0, 2]],
                         dtype=torch.long)
    if batch == 1:
        return GraphData(node_features=torch.randn(N, features, generator=g),
                         edge_index=edges)
    return GraphData(node_features=torch.randn(batch, N, features, generator=g),
                     edge_index=edges)


def test_the_real_als_satisfies_the_protocol(shim):
    report = validate_als_substrate(shim, num_nodes=N)
    assert report["valid"] is True
    assert report["shape_probe_run"] is True, \
        "the shape probe was SKIPPED - that would be a false PASS"
    assert report["inferred_input_width"] == F


def test_the_frame_carries_per_node_features(shim):
    frame, state = shim.als_step(_graph())
    assert isinstance(frame, ALSFrame)
    assert frame.node_features.dim() == 3
    assert frame.node_features.shape == (1, N, H)
    assert state is not None


def test_node_identity_survives_the_boundary(shim):
    """The frame's features must be the ALS's PER-NODE embeddings. A pooled
    summary would pass a shape check while destroying node identity."""
    frame, _ = shim.als_step(_graph())
    aux = shim.last_aux
    assert aux is not None
    node_embeddings = aux["node_embeddings"]
    assert node_embeddings.shape == (N, H)
    assert torch.allclose(frame.node_features[0], node_embeddings, atol=1e-6)


def test_a_batched_graph_is_flattened_with_its_batch_vector_rebuilt(shim):
    """The adapter's contract probes with `[B, N, F]`; the ALS declares
    `[N, F]` with a disjoint-union batch vector. The wrapper must bridge
    the two without breaking the ALS's own validation."""
    frame, _ = shim.als_step(_graph(batch=2))
    # [B, N, H] - the batch dimension is real, and the frame keeps it.
    assert frame.node_features.shape == (2, N, H)
    # The ALS's own GraphData.validate() must accept what we built.
    from artificial_system.data.schema import GraphData as ALSGraphData
    converted, batch_shape = RealALSShim._to_als_graph(_graph(batch=2))
    assert isinstance(converted, ALSGraphData)
    converted.validate()
    assert converted.node_features.shape == (2 * N, F)
    assert converted.batch is not None
    assert int(converted.batch.max()) == 1
    assert batch_shape == (2, N)


def test_gradients_reach_the_real_als(shim):
    shim.model.zero_grad(set_to_none=True)
    # TWO steps, not one, and the state must be THREADED between them.
    # The SSM's decay parameter (`A_raw`) enters the state as
    # `state * effective_decay`, and the initial state is ZEROS - so on
    # the first step the decay is multiplied by zero and its gradient is
    # exactly zero. A one-step test would wrongly report that parameter as
    # dead. (The shim keeps no internal state: the caller carries it, as
    # the protocol requires.)
    _, state = shim.als_step(_graph())
    shim.als_step(_graph(), state)
    loss = shim.last_logits.sum()
    loss.backward()
    named = list(shim.named_parameters())
    with_grad = [n for n, p in named
                 if p.grad is not None and float(p.grad.abs().sum()) > 0]
    assert len(named) > 0
    assert len(with_grad) == len(named), (
        f"only {len(with_grad)}/{len(named)} real ALS parameters received "
        f"a gradient; missing: "
        f"{[n for n, _ in named if n not in with_grad]}")


def test_the_ssm_decay_parameter_needs_a_second_step(shim):
    """Pins the finding above, so it is not rediscovered as a bug: on the
    FIRST step the SSM's decay multiplies a zero initial state and cannot
    affect the output."""
    shim.model.zero_grad(set_to_none=True)
    shim.als_step(_graph())
    shim.last_logits.sum().backward()
    decay = [(n, p) for n, p in shim.named_parameters()
             if "A_raw" in n or "A_matrix" in n]
    assert decay, "the SSM's A parameter was not found - the model changed?"
    for name, p in decay:
        assert p.grad is None or float(p.grad.abs().sum()) == 0.0, (
            f"{name} received a gradient on the first step; the zero "
            f"initial state should have decoupled it")


def test_a_non_tensor_feature_rank_is_rejected(shim):
    bad = GraphData(node_features=torch.randn(2, 3, 4, 5),
                    edge_index=torch.zeros(2, 0, dtype=torch.long))
    with pytest.raises(ValueError):
        shim.als_step(bad)


def test_batching_is_equivalent_to_the_per_sample_loop(shim):
    """Batching is only legitimate if it is MATHEMATICALLY EQUIVALENT to
    the per-sample loop. This is the same discipline the ablation harness
    uses, applied to the real ALS.

    The failure this catches is real: the ALS's message passing indexes
    `h[src]`, so a disjoint union needs every graph's edges shifted by
    its own node offset. Without the offset, messages leak ACROSS the
    batch elements - the batched result differs from the per-sample one,
    while still passing every shape check.
    """
    shim.model.eval()
    g = torch.Generator().manual_seed(11)
    feats = torch.randn(3, N, F, generator=g)
    edges = torch.tensor([[0, 1, 2, 3, 4, 5, 0], [1, 2, 3, 4, 5, 0, 2]],
                         dtype=torch.long)

    with torch.no_grad():
        # Batched: one call, state initialised for the batch.
        batched_graph = GraphData(node_features=feats, edge_index=edges)
        st_b = shim.model.initial_state(3)
        shim.als_step(batched_graph, st_b)
        logits_b = shim.last_logits.clone()

        # Per sample: each starts from ITS OWN freshly initialised state.
        # (Threading the batched state into the single-sample calls would
        # be a shape mismatch, not a comparison.)
        per = []
        for b in range(3):
            single = GraphData(node_features=feats[b], edge_index=edges)
            st1 = shim.model.initial_state(1)
            shim.als_step(single, st1)
            per.append(shim.last_logits.clone())

    assert logits_b.shape[0] == 3
    for b in range(3):
        assert torch.allclose(logits_b[b], per[b][0], atol=1e-5), (
            f"sample {b}: batched {logits_b[b].tolist()} != "
            f"per-sample {per[b][0].tolist()}")


def test_the_frame_shape_is_restored_after_batching(shim):
    frame, _ = shim.als_step(_graph(batch=3))
    assert frame.node_features.dim() == 3
    assert frame.node_features.shape == (3, N, H)
    # the single-graph case keeps a leading batch dimension of 1
    frame1, _ = shim.als_step(_graph(batch=1))
    assert frame1.node_features.shape == (1, N, H)
