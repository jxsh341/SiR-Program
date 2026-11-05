"""
Reference substrates that satisfy the adapter's Protocols.

These are NOT reimplementations of Project Icarus or the Artificial
Learning System. They are minimal, honest test doubles whose only job is
to make the adapter executable and testable end-to-end without touching
either external repository.

When the real substrates are plugged in, they only need to provide the
same method signatures - nothing in `src/integration` changes.

  ToyALS    - a small GNN + continuous SSM (LMU-style) substrate
  ToyIcarus - a small LIF spiking substrate with local plasticity on its
               recurrent weights
"""

from typing import Any, Optional, Tuple

import torch
import torch.nn as nn
from torch import Tensor

from ..core import GraphData
from .protocols import ALSFrame, IcarusFrame


class ToyALS(nn.Module):
    """Minimal ALS-style substrate: GNN encoder + continuous SSM memory.

    Continuous, graph-structured, BPTT-trainable.

    It exposes a SEPARATE activity input port: the adapter hands over the
    previous Icarus activity in `graph.metadata['icarus_activity']`, and
    ALS decides whether to use it. The activity is NOT concatenated onto
    `node_features`, so ALS's own input width never has to change.
    """
    def __init__(self, node_feat_dim: int = 64, hidden_dim: int = 64,
                 out_dim: int = 64, num_classes: int = 2,
                 activity_dim: int = 0, dt: float = 0.01, seed: int = 42):
        super().__init__()
        torch.manual_seed(seed)
        self.dt = dt
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes
        self.activity_dim = activity_dim

        self.enc1 = nn.Linear(node_feat_dim, hidden_dim)
        self.enc2 = nn.Linear(hidden_dim, hidden_dim)
        # continuous SSM: a simple leaky integrator (Euler discretisation)
        self.ssm_decay = nn.Parameter(torch.tensor(0.9))
        self.ssm_in = nn.Linear(hidden_dim, hidden_dim)
        self.to_out = nn.Linear(hidden_dim, out_dim)
        self.head = nn.Linear(hidden_dim, num_classes)
        # separate port for the Icarus activity channel (optional)
        if activity_dim > 0:
            self.activity_enc = nn.Linear(activity_dim, hidden_dim)
        else:
            self.activity_enc = None

    def als_step(self, graph: GraphData,
                 state: Optional[Any] = None) -> Tuple[ALSFrame, Any]:
        x = graph.node_features
        if x.dim() == 2:
            x = x.unsqueeze(0)
        h = torch.relu(self.enc1(x))
        h = torch.relu(self.enc2(h))

        # optional activity port - ALS's own features are untouched
        if self.activity_enc is not None:
            act = (graph.metadata or {}).get('icarus_activity')
            if act is not None:
                if act.dim() == 2:
                    act = act.unsqueeze(0)
                if act.size(1) != h.size(1):
                    n = h.size(1)
                    act = act[:, :n, :] if act.size(1) > n else torch.cat(
                        [act, torch.zeros(act.size(0), n - act.size(1),
                                          act.size(2), device=act.device,
                                          dtype=act.dtype)], dim=1)
                h = h + torch.relu(self.activity_enc(act))

        b = h.size(0)
        if state is None:
            state = torch.zeros(b, self.hidden_dim, device=h.device)
        decay = torch.sigmoid(self.ssm_decay)
        new_state = decay * state + (1.0 - decay) * torch.tanh(
            self.ssm_in(h).mean(dim=1))

        frame = ALSFrame(node_features=self.to_out(h),
                         graph_features=h.mean(dim=1),
                         continuous_state=new_state,
                         step_index=0)
        return frame, new_state

    def predictions(self, frame: ALSFrame) -> Tensor:
        return self.head(frame.continuous_state)


class ToyIcarus(nn.Module):
    """Minimal Icarus-style substrate: LIF spiking neurons.

    Discrete, neuron-indexed, with a local-plasticity rule on the
    recurrent weights (a three-factor eligibility-style update).

    It maintains a SLOW ACCUMULATOR (`trace`) alongside the fast
    membrane. The trace is the substrate's memory horizon: it is what
    makes the cue from t=0 still legible at the response step. It is
    reported on the frame as `trace`, so the adapter can carry it across
    the boundary.
    """
    def __init__(self, num_neurons: int = 30, dt: float = 0.001,
                 threshold: float = 1.0, decay: float = 0.9,
                 tau: float = 0.05, trace_decay: float = 0.995,
                 seed: int = 42):
        super().__init__()
        torch.manual_seed(seed)
        self.dt = dt
        self.num_neurons = num_neurons
        self.threshold = threshold
        self.decay = decay
        self.tau = tau
        self.trace_decay = trace_decay
        # local weights: input gain and leak are what local plasticity
        # acts on, exactly as in a spiking substrate with STDP-ish rules
        self.input_gain = nn.Parameter(torch.ones(num_neurons) * 1.5)
        self.leak = nn.Parameter(torch.full((num_neurons,), 0.8))
        self.register_buffer('eligibility',
                             torch.zeros(num_neurons, num_neurons))

    def icarus_step(self, drive: Tensor,
                    state: Optional[Any] = None) -> Tuple[IcarusFrame, Any]:
        if drive.dim() == 1:
            drive = drive.unsqueeze(0)
        b = drive.size(0)
        if state is None:
            state = {
                'v': torch.zeros(b, self.num_neurons, device=drive.device),
                's': torch.zeros(b, self.num_neurons, device=drive.device),
                'last_spike': torch.zeros(b, self.num_neurons,
                                          device=drive.device),
                'trace': torch.zeros(b, self.num_neurons,
                                     device=drive.device),
            }
        v = state['v']
        s = state['s']
        last = state['last_spike']
        trace = state.get('trace')
        if trace is None:
            trace = torch.zeros_like(v)

        current = drive * torch.relu(self.input_gain).unsqueeze(0)
        v_new = self.decay * v + (current / self.tau) * self.dt * 1000.0
        spikes = (v_new >= self.threshold).float()
        v_new = v_new - spikes * self.threshold

        # the slow accumulator: this is the memory horizon
        trace = self.trace_decay * trace + drive + spikes

        # local plasticity: eligibility accumulates pre-post correlation
        pre = drive
        self.eligibility.mul_(0.9).add_(
            torch.einsum('bm,bn->mn', spikes, pre), alpha=0.1)

        new_state = {'v': v_new, 's': spikes, 'last_spike': last,
                     'trace': trace}
        frame = IcarusFrame(spikes=spikes, membrane=v_new,
                            spiking_state=new_state, trace=trace,
                            step_index=0)
        return frame, new_state

    def local_plasticity_update(self, lr: float = 1e-3) -> Tensor:
        """The delta local plasticity would apply to `input_gain`."""
        return lr * self.eligibility.mean(dim=1)
