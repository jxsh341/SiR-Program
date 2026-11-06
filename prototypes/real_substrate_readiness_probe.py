"""READINESS PROBE: the REAL ALS and the REAL Project Icarus, against the
Hybrid Prototype's integration contract.

This is reconnaissance, not integration. It answers one question with
measurements instead of assumptions:

    What would actually have to change in the ALS and Icarus repositories
    before the existing adapter could drive them?

It touches neither repository. It imports them read-only, wraps them in
shims written HERE, and reports what the contract says about each.

METHOD
------
1. ALS    : wrap the real `GraphTemporalModel` in a shim exposing
            `als_step`/`dt`/`parameters`, and run the Hybrid Prototype's
            own `validate_als_substrate`. Then check gradient flow.
2. ICARUS : inspect the real `FlySubstrate` for the members the contract
            requires (`icarus_step`, `num_neurons`, `dt`), then attempt
            the validator. Then test whether its memory horizon survives
            being driven in bins - because the adapter's whole mechanism
            depends on the substrate's state carrying across steps.
3. CROSS  : test whether a gradient can cross the ALS -> Icarus boundary
            at all, given that ALS is torch and Icarus is numpy/scipy.

Run:
    python prototypes/real_substrate_readiness_probe.py --out <json>
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Dict, Optional

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

ALS_SRC = Path(r"C:\Users\user\Artificial Learning System\artificial_cns\src")
ICARUS_ROOT = Path(r"C:\Users\user\fly-cognition")

import torch  # noqa: E402

from src.core import GraphData as SIRGraphData  # noqa: E402
from src.integration.protocols import (  # noqa: E402
    ALSFrame,
    ContractViolation,
    IcarusFrame,
    validate_als_substrate,
    validate_icarus_substrate,
)


# ===========================================================================
# ALS shim: exposes the real GraphTemporalModel through the Hybrid
# Prototype's ALSSubstrate protocol.
# ===========================================================================

class RealALSShim:
    """Adapts the real ALS `GraphTemporalModel` to the adapter's contract.

    The ALS is a torch model whose `step()` returns
    `(logits, state, aux)`. The adapter's protocol wants
    `als_step(graph, state) -> (ALSFrame, state)` with 3-D node features.
    The mapping is: the ALS's per-node embeddings become the frame's node
    features, unsqueezed to `[B, N, H]`. Node identity is PRESERVED - no
    pooling happens at this boundary.
    """

    def __init__(self, model, dt: float = 1.0):
        self.model = model
        self.dt = dt
        self._step_index = 0

    @staticmethod
    def _to_als_graph(graph: SIRGraphData):
        """SIR GraphData -> the ALS's own GraphData class.

        TWO REAL SCHEMA DIFFERENCES, both measured by this probe:

        1. `num_graphs`. The ALS's GraphData carries it; the Hybrid
           Prototype's GraphData does NOT have that field (it has
           node_features, edge_index, edge_features, node_mask, batch,
           metadata). Default it.

        2. NODE-FEATURE RANK. The adapter's contract probes the ALS with
           `[B, N, F]` node features (batched). The ALS's GraphData
           declares `node_features: Float tensor [N, F_node]` - a SINGLE
           graph, with a `batch` vector for disjoint-union batching. So a
           batched `[B, N, F]` input must be flattened to `[B*N, F]` and
           the batch vector rebuilt, or the ALS's own validation and its
           LayerNorm-batched message passing break.

        This is a representation incompatibility that must be handled by
        an adapter, not by assuming the two schemas agree.
        """
        from artificial_system.data.schema import GraphData as ALSGraphData

        nf = graph.node_features
        batch_vec = graph.batch
        num_graphs = int(getattr(graph, "num_graphs", 1))

        if nf.dim() == 3:
            # [B, N, F] -> [B*N, F], synthesising the disjoint-union batch
            # vector if the substrate did not supply one.
            B, N, F = nf.shape
            nf = nf.reshape(B * N, F)
            if batch_vec is None:
                batch_vec = torch.arange(B, device=nf.device).repeat_interleave(N)
            num_graphs = max(num_graphs, B)
        elif nf.dim() != 2:
            raise ValueError(f"node_features must be 2-D or 3-D, got {tuple(nf.shape)}")

        return ALSGraphData(
            node_features=nf,
            edge_index=graph.edge_index,
            edge_features=graph.edge_features,
            node_mask=graph.node_mask,
            batch=batch_vec,
            num_graphs=num_graphs,
            metadata=graph.metadata or {},
        )

    def als_step(self, graph: SIRGraphData, state: Optional[Any] = None):
        logits, new_state, aux = self.model.step(
            self._to_als_graph(graph), state, return_aux=True
        )
        node_embeddings = aux["node_embeddings"]          # [N, H]
        if node_embeddings.dim() == 2:
            node_features = node_embeddings.unsqueeze(0)  # [1, N, H]
        else:
            node_features = node_embeddings
        frame = ALSFrame(
            node_features=node_features,
            continuous_state=new_state,
            step_index=self._step_index,
        )
        self._step_index += 1
        self.last_logits = logits
        return frame, new_state

    def parameters(self):
        return self.model.parameters()

    def named_parameters(self):
        return self.model.named_parameters()

    def modules(self):
        """The validator's `_infer_input_width` walks `substrate.modules()`
        looking for the first nn.Linear. The shim must expose it, or the
        validator cannot infer the ALS's input width and would skip the
        shape probe entirely - a false PASS."""
        return self.model.modules()


# ===========================================================================
# Icarus: the real substrate, inspected honestly.
# ===========================================================================

def inspect_icarus() -> Dict[str, Any]:
    """What does the real FlySubstrate expose?"""
    sys.path.insert(0, str(ICARUS_ROOT))
    from fly.api import (  # noqa: E402
        API_VERSION,
        SCHEMA_VERSION,
        FlySubstrate,
        InputEvent,
        StimulusPort,
    )
    from fly.dynamics.lif import LIFParams  # noqa: E402

    report: Dict[str, Any] = {
        "api_version": API_VERSION,
        "schema_version": SCHEMA_VERSION,
        "required_members_present": {},
        "required_members_absent": {},
    }

    # Build the real substrate on the real frozen snapshot if available.
    sub = None
    snap = ICARUS_ROOT / "data/processed/neuprint_snapshots/run-007"
    if (snap / "connectivity_matrix_signed.npz").exists():
        t0 = time.time()
        try:
            sub = FlySubstrate.from_snapshot(snap)
            report["snapshot"] = {
                "path": str(snap),
                "nodes": len(sub.node_ids),
                "matrix_shape": list(sub.matrix.shape),
                "matrix_nnz": int(sub.matrix.nnz),
                "load_seconds": round(time.time() - t0, 3),
            }
        except Exception as exc:  # noqa: BLE001
            report["snapshot"] = {"error": f"{type(exc).__name__}: {exc}"}
    else:
        report["snapshot"] = {"error": "run-007 snapshot not found"}

    # Which contract members does it have?
    probe = sub if sub is not None else object()
    for member in ("icarus_step", "num_neurons", "dt", "parameters", "named_parameters"):
        if hasattr(probe, member):
            report["required_members_present"][member] = True
        else:
            report["required_members_absent"][member] = True

    # What CAN it do? Drive it with the documented event schema.
    if sub is not None:
        sub.initialize()
        sub.resume()
        n = len(sub.node_ids)
        # a small, cheap trial on a few neurons
        ev = InputEvent(
            seed=1,
            duration_ms=5.0,
            ports=[StimulusPort(name="probe", slot=1, role="drive",
                                body_ids=[sub.node_ids[0]], rate_hz=100.0)],
        )
        t0 = time.time()
        obs = sub.step(ev)
        report["real_step"] = {
            "seconds": round(time.time() - t0, 3),
            "n_spikes": obs.n_spikes,
            "spike_count_entries": len(obs.spike_counts),
            "observation_keys": sorted(obs.to_dict().keys()),
            "per_neuron_spike_tensor": False,
            "note": ("Observation reports spike COUNTS per body_id. It is a "
                     "trial-level summary, not a per-timestep spike tensor."),
        }
        report["lif_params"] = {
            "dt_ms": LIFParams().dt_ms,
            "tau_mbr_ms": LIFParams().tau_mbr_ms,
            "tau_syn_ms": LIFParams().tau_syn_ms,
            "t_delay_ms": LIFParams().t_delay_ms,
            "t_refractory_ms": LIFParams().t_refractory_ms,
        }
    return report


def icarus_state_carry_experiment() -> Dict[str, Any]:
    """THE decisive Icarus test.

    The integration's mechanism is that Icarus's long memory horizon helps
    the ALS. That requires the substrate's state to carry ACROSS adapter
    steps. If the real substrate can only be driven as a whole trial, then
    driving it in bins - which is what the adapter's timing contract
    does - resets its memory at every bin boundary, and the mechanism
    cannot exist.

    Test: run a trial of duration T in one call, then run the same trial
    as two calls of duration T/2. If state carried, the concatenated
    spike count should match the single-call count.
    """
    sys.path.insert(0, str(ICARUS_ROOT))
    from fly.api import FlySubstrate, InputEvent, StimulusPort  # noqa: E402

    out: Dict[str, Any] = {}
    snap = ICARUS_ROOT / "data/processed/neuprint_snapshots/run-007"
    if not (snap / "connectivity_matrix_signed.npz").exists():
        out["error"] = "snapshot not found"
        return out

    # Use a small sub-network so the test is cheap and deterministic.
    import numpy as np
    from scipy import sparse

    full = FlySubstrate.from_snapshot(snap)
    ids = full.node_ids[:120]
    idx = {n: i for i, n in enumerate(ids)}
    sub = full.matrix.tocsr()[list(idx.values()), :][:, list(idx.values())]
    small = FlySubstrate(sub, ids)
    small.initialize()
    small.resume()

    stim = [StimulusPort(name="cue", slot=1, role="drive",
                          body_ids=[ids[0]], rate_hz=150.0)]

    # (a) one call, 10 ms
    small.reset(); small.resume()
    a = small.step(InputEvent(seed=7, duration_ms=10.0, ports=stim))
    # (b) two calls, 5 ms each, same seed
    small.reset(); small.resume()
    b1 = small.step(InputEvent(seed=7, duration_ms=5.0, ports=stim))
    b2 = small.step(InputEvent(seed=7, duration_ms=5.0, ports=stim))
    two = b1.n_spikes + b2.n_spikes

    out["single_call_10ms"] = a.n_spikes
    out["two_calls_5ms_each"] = two
    out["identical"] = bool(a.n_spikes == two)
    out["difference"] = int(a.n_spikes) - int(two)
    out["interpretation"] = (
        "IDENTICAL: the substrate's state survives being driven in bins."
        if a.n_spikes == two else
        "DIFFERENT: driving the substrate in bins does NOT reproduce the "
        "single-trial trajectory, so state (at minimum the synaptic "
        "conductance g and the pending-kick ring buffer) is lost at a bin "
        "boundary. The memory horizon cannot cross an adapter step."
    )

    # Does the substrate expose ANY way to carry state across calls?
    out["state_in_state_out_api"] = {
        "simulate_lif_has_initial_state_arg": "init_v_mV" in
            _simulate_lif_signature(),
        "simulate_lif_args": _simulate_lif_signature(),
        "note": ("Only the membrane potential v can be seeded. The synaptic "
                 "conductance g, the refractory history and the pending-kick "
                 "ring buffer are internal to one call and cannot be "
                 "carried."),
    }
    return out


def _simulate_lif_signature():
    import inspect
    sys.path.insert(0, str(ICARUS_ROOT))
    from fly.dynamics.lif import simulate_lif
    return list(inspect.signature(simulate_lif).parameters)


# ===========================================================================
# The adapter, driving the real ALS shim + the toy Icarus.
# ===========================================================================

def als_only_integration_test() -> Dict[str, Any]:
    """Can the EXISTING adapter drive the REAL ALS?

    The Icarus side uses the reference substrate because the real Icarus
    does not implement the protocol. This isolates the ALS question: with
    a protocol-conforming ALS shim in front of the real model, does the
    whole adapter work end to end, and do gradients reach the real ALS's
    parameters?
    """
    sys.path.insert(0, str(ALS_SRC))
    from artificial_system.models.gnn_ssm import build_model  # noqa: E402

    from src.integration.als_icarus_adapter import ALSICarusAdapter  # noqa: E402
    from src.integration.protocols import AdapterConfig  # noqa: E402
    from src.integration.reference_substrates import ToyALS, ToyIcarus  # noqa: E402

    out: Dict[str, Any] = {}
    N, F, M = 10, 8, 10
    cfg = {
        "gnn": {"hidden_dim": 16, "layers": 2},
        "ssm": {"state_dim": 16, "output_dim": 16},
        "readout": {"pooling": "mean"},
    }
    model = build_model(cfg, node_feature_dim=F, num_actions=2)
    shim = RealALSShim(model, dt=1.0)

    # The validator, on the real ALS behind the shim.
    try:
        out["validator"] = validate_als_substrate(shim, num_nodes=N)
        out["validator_passed"] = True
    except ContractViolation as exc:
        out["validator_passed"] = False
        out["validator_error"] = str(exc)
        return out

    # End-to-end through the real adapter.
    toy_icarus = ToyIcarus(num_neurons=M)
    adapter = ALSICarusAdapter(
        als=shim, icarus=toy_icarus,
        config=AdapterConfig(als_feature_dim=16, icarus_feature_dim=8,
                             num_nodes=N),
        num_nodes=N,
    )
    torch.manual_seed(0)
    edge = torch.tensor([[0, 1, 2, 3, 4, 5, 6, 7, 8, 0], [1, 2, 3, 4, 5, 6, 7, 8, 9, 3]])
    graph = SIRGraphData(node_features=torch.randn(N, F), edge_index=edge)

    adapter.reset(batch_size=1)
    targets = torch.tensor([1])
    step = adapter.step(graph, targets=targets)
    out["adapter_step_ok"] = True
    out["adapter_supervision"] = (
        int(step.supervision.item()) if step.supervision is not None else None
    )
    out["drive_shape"] = list(step.drive.shape)
    out["activity_per_node_shape"] = (
        list(step.activity_per_node.shape)
        if step.activity_per_node is not None else None
    )
    out["shared_signals"] = sorted(step.shared.keys())

    # Gradient flow INTO THE REAL ALS PARAMETERS.
    #
    # The adapter does not compute a loss - the ALS's OWN head does. The
    # ablation harness computes `criterion(out, targets)` where `out` is
    # the ALS's logits. So the loss here is cross-entropy on the real
    # ALS's logits, taken AFTER the adapter has run, which is what makes
    # the adapter's reverse channel (Icarus activity -> ALS features) part
    # of the gradient path.
    adapter.reset(batch_size=1)
    total = None
    for _ in range(3):
        g = SIRGraphData(node_features=torch.randn(N, F), edge_index=edge)
        s = adapter.step(g, targets=torch.tensor([1]))
        logits = shim.last_logits
        loss = torch.nn.functional.cross_entropy(logits, torch.tensor([1]))
        total = loss if total is None else total + loss
    total.backward()
    named = list(shim.named_parameters())
    with_grad = [n for n, p in named if p.grad is not None and float(p.grad.abs().sum()) > 0]
    out["real_als_params_total"] = len(named)
    out["real_als_params_with_nonzero_grad"] = len(with_grad)
    out["gradient_reaches_real_als"] = len(with_grad) > 0
    out["sample_grad_params"] = with_grad[:6]

    # And into the adapter's own codecs (the learnable correspondence).
    codec_with_grad = [
        n for n, p in adapter.named_parameters()
        if p.grad is not None and float(p.grad.abs().sum()) > 0
    ]
    out["adapter_params_with_nonzero_grad"] = len(codec_with_grad)
    out["adapter_sample_grad_params"] = codec_with_grad[:6]
    out["loss_value"] = float(total.item())
    return out


def cross_boundary_gradient_test() -> Dict[str, Any]:
    """Can a gradient cross ALS -> Icarus?

    ALS is torch. Icarus is numpy/scipy. The adapter's reverse channel
    (Icarus activity -> ALS features) therefore cannot carry a gradient
    back through Icarus into the ALS, unless Icarus is re-implemented in
    torch. This test measures what actually happens.
    """
    out: Dict[str, Any] = {}
    try:
        sys.path.insert(0, str(ICARUS_ROOT))
        import numpy as np
        from fly.api import FlySubstrate, InputEvent, StimulusPort
        from scipy import sparse

        sub = FlySubstrate(sparse.csr_matrix(np.eye(4) * 0.5), list(range(4)))
        sub.initialize(); sub.resume()
        ev = InputEvent(seed=1, duration_ms=2.0,
                        ports=[StimulusPort(name="p", slot=1, role="drive",
                                            body_ids=[0], rate_hz=100.0)])
        obs = sub.step(ev)
        out["icarus_output_is_torch"] = isinstance(obs.spike_counts, torch.Tensor)
        out["icarus_output_type"] = type(obs.spike_counts).__name__
        out["verdict"] = (
            "The real Icarus returns Python ints in a dict. There is no "
            "autograd edge from Icarus activity into the ALS. Any gradient "
            "flowing through the reverse channel must come from a torch "
            "re-implementation of the substrate, or from the adapter's own "
            "learned projections rather than from Icarus itself."
        )
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def icarus_drive_channel_limit() -> Dict[str, Any]:
    """Can the adapter's PER-NEURON DRIVE reach the real Icarus?

    The adapter's DriveEncoder produces a current tensor of shape
    `[B, M]` - one value per Icarus neuron. The real Icarus's input
    schema is `StimulusPort(name, body_ids, rate_hz, slot, role)`: a
    POPULATION RATE, and only three slots exist. Read `_run` in
    fly/api.py: it does `by_slot[p.slot].extend(p.body_ids)` and then
    `rate[p.slot] = p.rate_hz` - so every body id in a slot shares ONE
    rate, and a later port OVERWRITES an earlier one for the same slot.

    Test that last part empirically: two ports in the same slot with
    different rates - only the last can survive.
    """
    sys.path.insert(0, str(ICARUS_ROOT))
    from fly.api import FlySubstrate, InputEvent, StimulusPort  # noqa: E402

    out: Dict[str, Any] = {}
    snap = ICARUS_ROOT / "data/processed/neuprint_snapshots/run-007"
    try:
        import numpy as np
        from scipy import sparse

        sub = FlySubstrate(sparse.csr_matrix(np.zeros((6, 6))), list(range(6)))
        sub.initialize(); sub.resume()

        # Two ports, SAME slot, different rates.
        ev = InputEvent(
            seed=3, duration_ms=5.0,
            ports=[
                StimulusPort(name="a", slot=1, role="drive", body_ids=[0], rate_hz=10.0),
                StimulusPort(name="b", slot=1, role="drive", body_ids=[1], rate_hz=1000.0),
            ],
        )
        obs = sub.step(ev)
        out["same_slot_two_rates"] = {
            "n_spikes": obs.n_spikes,
            "spike_count_entries": len(obs.spike_counts),
            "note": ("Both ports target slot 1. fly/api.py `_run` assigns "
                     "rate[p.slot] = p.rate_hz, so the LAST port's rate wins "
                     "for the whole slot - a per-neuron drive cannot be "
                     "expressed."),
        }

        # Different slots -> independent rates.
        sub2 = FlySubstrate(sparse.csr_matrix(np.zeros((6, 6))), list(range(6)))
        sub2.initialize(); sub2.resume()
        ev2 = InputEvent(
            seed=3, duration_ms=5.0,
            ports=[
                StimulusPort(name="a", slot=1, role="drive", body_ids=[0], rate_hz=10.0),
                StimulusPort(name="b", slot=2, role="drive", body_ids=[1], rate_hz=1000.0),
            ],
        )
        obs2 = sub2.step(ev2)
        out["two_slots"] = {"n_spikes": obs2.n_spikes}

        out["max_independent_rate_channels"] = 3
        out["verdict"] = (
            "The real Icarus accepts at most THREE independent population "
            "RATES (slots 1/2/3), each shared by every body id in that "
            "slot. The adapter's per-neuron current tensor `[B, M]` cannot "
            "be delivered without either (a) an extension to the Icarus "
            "input schema, or (b) a lossy quantisation in the adapter."
        )
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


# ===========================================================================

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "prototypes/results/real_substrate_readiness.json"))
    args = ap.parse_args()

    report: Dict[str, Any] = {
        "probe": "real_substrate_readiness_probe",
        "als_repo": str(ALS_SRC.parent),
        "icarus_repo": str(ICARUS_ROOT),
        "note": ("Read-only reconnaissance. Neither external repository was "
                 "modified."),
    }

    for name, fn in (
        ("als_integration", als_only_integration_test),
        ("icarus_inspection", inspect_icarus),
        ("icarus_state_carry", icarus_state_carry_experiment),
        ("icarus_drive_channel_limit", icarus_drive_channel_limit),
        ("cross_boundary_gradient", cross_boundary_gradient_test),
    ):
        t0 = time.time()
        try:
            report[name] = fn()
        except Exception as exc:  # noqa: BLE001
            report[name] = {
                "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()[-1500:],
            }
        report[name]["_seconds"] = round(time.time() - t0, 2)

    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(json.dumps(report, indent=2, default=str)[:12000])
    print(f"\nwritten: {outp}")


if __name__ == "__main__":
    main()
