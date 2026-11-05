"""
The ALS <-> Icarus adapter.

This is the integration module the reviewer asked for: a SEPARATE module
that translates between the two architectures, without modifying either
one's core.

    ALS  --(ALSFrame)-->  [DriveEncoder]  --> per-neuron drive
                                                 |
                                                 v
                                        [IcarusSubstrate]
                                                 |
    ALS  <--(activity channel)--  [ActivityEncoder]  <--(IcarusFrame)

The two substrates are reached only through the Protocols in
`src.integration.protocols`, so nothing here imports from - or requires
changes to - either external repository.

WHAT THE ADAPTER DOES NOT DO
----------------------------
- It does not merge the two architectures into one parameter space. That is
  the unified approach, and Stage 15 showed it is structurally blind to
  node-identity tasks.
- It does not own a memory. ALS's continuous state and Icarus's spiking
  state stay separate and opaque; the adapter only carries them.
- It does not update any parameter. It routes updates to the owner
  (see `src.integration.state`).

NODE IDENTITY IS THE POINT
--------------------------
Stage 15 measured that a mean-pooled readout is STRUCTURALLY DEAD on
node-identity tasks: rotating the cue by N/2 changed the representation by
1.19e-07 while flipping the label on 100% of samples. So:

  - `DriveEncoder` produces a PER-NEURON drive [B, N_neurons], never a
    single pooled scalar;
  - `ActivityEncoder` produces PER-NODE ALS features [B, N, F_act], never a
    single pooled number;
  - when ALS's node count differs from Icarus's neuron count, an explicit
    learned correspondence matrix aligns them - a correspondence is a
    statement about which neuron is which, and it is preserved rather
    than averaged away.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
from torch import Tensor

from ..core import GraphData
from .protocols import (AdapterConfig, ALSSubstrate, ALSFrame,
                        CorrespondenceContract, ContractViolation,
                        IcarusFrame, IcarusSubstrate, SharedSignal,
                        TemporalSpec, TimingContract, validate_als_substrate,
                        validate_icarus_substrate)
from .state import (ConsolidationPolicy, MemoryLedger, OwnershipRegistry,
                    ParameterOwner, SharedStateBus, UpdateArbiter,
                    _cosine_similarity)


# ============================================================
# Codecs: the two translation directions
# ============================================================
def _row_normalise(c: Tensor) -> Tensor:
    """Non-negative matrix whose COLUMNS sum to 1.

    Used for ALS-node -> Icarus-neuron weights: each column says how one
    Icarus neuron's drive is composed from ALS nodes.
    """
    w = c.clamp(min=0.0)
    return w / w.sum(dim=0, keepdim=True).clamp(min=1e-8)


def _col_normalise(c: Tensor) -> Tensor:
    """Non-negative matrix whose ROWS sum to 1.

    Used for Icarus-neuron -> ALS-node weights: each row says how one ALS
    node's activity is composed from Icarus neurons.
    """
    w = c.clamp(min=0.0)
    return w / w.sum(dim=1, keepdim=True).clamp(min=1e-8)


def _identity_correspondence(num_nodes: int, num_neurons: int,
                             unmatched_node_policy: str = 'zero',
                             unmatched_neuron_policy: str = 'zero') -> Tensor:
    """An explicit correspondence between ALS nodes and Icarus neurons.

    A rectangular matrix cannot be a bijection over both complete
    populations, so the contract has to say what happens to the
    leftovers:

      matched pairs     = min(N, M), one-to-one
      unmatched nodes   = N - min(N, M)
      unmatched neurons = M - min(N, M)

    'zero' (default) leaves the unmatched side silent. 'redistribute'
    spreads its contribution evenly over the matched pairs, so it is not
    lost entirely.

    A uniform mixture would leak every neuron's activity into every node
    - which is exactly the pooling failure Stage 15 measured. The
    correspondence is a PARAMETER, so it can be learned or replaced with
    an anatomical map, but it starts as a clean, explicit mapping.
    """
    c = torch.zeros(num_nodes, num_neurons)
    k = min(num_nodes, num_neurons)
    if k > 0:
        idx = torch.arange(k)
        c[idx, idx] = 1.0

    if unmatched_node_policy == 'redistribute' and num_nodes > k:
        # unmatched ALS nodes share their weight evenly over the matched
        # neurons, so each matched neuron receives the same total
        unmatched = c[k:, :k]
        c[k:, :k] = unmatched + (1.0 / k)
    if unmatched_neuron_policy == 'redistribute' and num_neurons > k:
        # unmatched Icarus neurons have no ALS node; their row is empty,
        # and redistribution means the MATCHED ALS nodes each give a
        # little to them
        c[:k, k:] = 1.0 / k
    return c


class DriveEncoder(nn.Module):
    """ALS continuous representation -> per-neuron drive current.

    NEVER pools. A pooled drive would erase exactly the node identity the
    adapter exists to preserve.

    If the ALS graph has N nodes and Icarus has M neurons, the encoder
    carries an explicit learned correspondence C of shape [N, M]: the
    drive to neuron m is a learned weighted combination of the ALS node
    features that correspond to it. C starts as a one-to-one bijection
    (so no leakage) and is a parameter, so it can be learned or replaced
    with an anatomical map.
    """
    def __init__(self, als_feature_dim: int, num_neurons: int,
                 num_nodes: int, drive_scale: float = 1.0,
                 unmatched_node_policy: str = 'zero',
                 unmatched_neuron_policy: str = 'zero'):
        super().__init__()
        self.num_neurons = num_neurons
        self.num_nodes = num_nodes
        self.drive_scale = drive_scale

        self.project = nn.Sequential(
            nn.Linear(als_feature_dim, als_feature_dim),
            nn.GELU(),
            nn.Linear(als_feature_dim, 1),
        )
        self.correspondence = nn.Parameter(
            _identity_correspondence(num_nodes, num_neurons,
                                     unmatched_node_policy,
                                     unmatched_neuron_policy))

    def forward(self, node_features: Tensor) -> Tensor:
        """node_features [B, N, F_als] -> drive [B, M]."""
        per_node = self.project(node_features)            # [B, N, 1]
        w = _row_normalise(self.correspondence)            # [N, M]
        drive = torch.einsum('bnf,nm->bm', per_node, w)   # [B, M]
        return drive * self.drive_scale


class ActivityEncoder(nn.Module):
    """Icarus spiking activity -> per-node ALS features.

    Produces [B, N, F_act] - one feature vector per ALS node - plus a
    graph-level pooled summary that ALS may use as global context. The
    per-node part is what lets ALS consume node-local evidence; the
    pooled part is offered separately so ALS can choose.

    The correspondence starts as a one-to-one bijection, so activity at
    one neuron does NOT leak into every node.
    """
    def __init__(self, num_neurons: int, num_nodes: int, out_dim: int,
                 unmatched_node_policy: str = 'zero',
                 unmatched_neuron_policy: str = 'zero'):
        super().__init__()
        self.num_neurons = num_neurons
        self.num_nodes = num_nodes
        # three input channels per neuron: the spike, the instantaneous
        # membrane, and the substrate's ACCUMULATED trace. The trace is
        # what carries a cue across a delay; without it the activity
        # channel carries only the recent drive.
        self.per_neuron = nn.Sequential(
            nn.Linear(3, out_dim),
            nn.GELU(),
            nn.Linear(out_dim, out_dim),
            nn.Tanh(),          # BOUNDED - see below
        )
        self.correspondence = nn.Parameter(
            _identity_correspondence(num_nodes, num_neurons,
                                     unmatched_node_policy,
                                     unmatched_neuron_policy))

    def forward(self, frame: IcarusFrame) -> Tuple[Tensor, Tensor]:
        """Returns (per-node features [B, N, F], pooled [B, F]).

        THE OUTPUT IS BOUNDED ON PURPOSE. The two substrates form a
        feedback loop: ALS -> drive -> Icarus trace -> activity -> ALS
        memory -> ALS features -> drive. With the trace accumulating over
        a delay, that loop has positive gain, and over a long run it
        diverges: the 2000-step long-duration test reached NaN.

        A `tanh` on the encoder's output bounds what the reverse channel
        can inject, so the loop gain is bounded regardless of what the
        substrate does. The information is preserved (the trace is
        still legible through a bounded, monotone map); the unbounded
        growth is not.
        """
        spikes = frame.spikes.float()
        if frame.membrane is not None:
            membrane = frame.membrane.float()
        else:
            membrane = torch.zeros_like(spikes)
        if frame.trace is not None:
            trace = frame.trace.float()
        else:
            trace = torch.zeros_like(spikes)
        per_neuron = torch.stack([spikes, membrane, trace], dim=-1)  # [B,M,3]
        feats = self.per_neuron(per_neuron)                    # [B, M, F]
        w = _col_normalise(self.correspondence)                # [N, M]
        per_node = torch.einsum('bmf,nm->bnf', feats, w)       # [B, N, F]
        pooled = per_node.mean(dim=1)                          # [B, F]
        return per_node, pooled


# ============================================================
# Adapter output
# ============================================================
@dataclass
class AdapterStep:
    """Everything one adapter step produced."""
    als_frame: ALSFrame
    icarus_frame: IcarusFrame
    drive: Tensor                        # [B, M] per-neuron drive
    activity_per_node: Optional[Tensor]  # [B, N, F_act]
    activity_pooled: Optional[Tensor]    # [B, F_act]
    shared: Dict[str, SharedSignal] = field(default_factory=dict)
    consolidated: List[str] = field(default_factory=list)
    supervision: Optional[Tensor] = None


# ============================================================
# The adapter
# ============================================================
class ALSICarusAdapter(nn.Module):
    """Translates between an ALS-style substrate and an Icarus-style one.

    Usage:
        adapter = ALSICarusAdapter(als, icarus, AdapterConfig(...))
        adapter.reset(batch_size)
        for step in range(n_steps):
            out = adapter.step(graph, targets=optional_targets)
    """
    def __init__(self,
                 als: ALSSubstrate,
                 icarus: IcarusSubstrate,
                 config: Optional[AdapterConfig] = None,
                 num_nodes: Optional[int] = None):
        super().__init__()
        self.als = als
        self.icarus = icarus
        self.config = config or AdapterConfig()

        torch.manual_seed(self.config.seed)

        n_nodes = num_nodes if num_nodes is not None else self.config.num_nodes
        self.num_nodes = n_nodes
        self.num_neurons = int(getattr(icarus, 'num_neurons', 1))

        # --- runtime SEMANTIC validation (structural typing only checks
        #     the interface; this checks the meaning) ---
        self.validation = {
            'als': validate_als_substrate(als, num_nodes=n_nodes),
            'icarus': validate_icarus_substrate(icarus),
        }

        # --- the correspondence contract for rectangular populations ---
        self.correspondence_contract = CorrespondenceContract(
            num_nodes=n_nodes, num_neurons=self.num_neurons,
            unmatched_node_policy=self.config.unmatched_node_policy,
            unmatched_neuron_policy=self.config.unmatched_neuron_policy)

        # --- codecs ---
        self.drive_encoder = DriveEncoder(
            self.config.als_feature_dim, self.num_neurons, n_nodes,
            drive_scale=self.config.drive_scale,
            unmatched_node_policy=self.config.unmatched_node_policy,
            unmatched_neuron_policy=self.config.unmatched_neuron_policy)
        self.activity_encoder = ActivityEncoder(
            self.num_neurons, n_nodes, self.config.icarus_feature_dim,
            unmatched_node_policy=self.config.unmatched_node_policy,
            unmatched_neuron_policy=self.config.unmatched_neuron_policy)

        # --- timing ---
        self.timing = TimingContract(
            als=TemporalSpec(dt=float(getattr(als, 'dt', 0.01)), name='als'),
            icarus=TemporalSpec(dt=float(getattr(icarus, 'dt', 0.001)),
                                 name='icarus'),
            drive_reduction=self.config.drive_reduction)

        # --- shared state ---
        self.bus = SharedStateBus()
        self.policy = ConsolidationPolicy(
            min_consecutive=self.config.min_consecutive,
            require_supervision=self.config.require_supervision,
            min_confidence=self.config.min_confidence,
            contradiction_threshold=self.config.contradiction_threshold)
        self.ledger = MemoryLedger()

        # --- learning coordination ---
        self.registry = OwnershipRegistry()
        self.registry.register_module(self.drive_encoder,
                                       ParameterOwner.ALS_GLOBAL,
                                       prefix='drive_encoder.')
        self.registry.register_module(self.activity_encoder,
                                       ParameterOwner.ALS_GLOBAL,
                                       prefix='activity_encoder.')
        self.arbiter = UpdateArbiter(registry=self.registry)

        # --- runtime state ---
        self._als_state: Optional[Any] = None
        self._icarus_state: Optional[Any] = None
        self._bin_buffer: List[Tensor] = []
        self._time = 0.0
        self._step_index = 0
        self._last_activity: Optional[Tensor] = None
        self.contradictions: List[Dict[str, Any]] = []
        # provenance / confidence for the two standard shared signals
        self.context_confidence = 1.0
        self.activity_confidence = 1.0
        self.context_provenance = 'als.als_step(graph_features)'
        self.activity_provenance = 'icarus.icarus_step(spikes)'

    # ------------------------------------------------------------------
    # State management
    # ------------------------------------------------------------------
    def reset(self, batch_size: int = 1) -> None:
        """Reset the adapter's own state.

        Substrate states are reset by asking the substrates to start fresh:
        their state is set to None, which each substrate interprets as
        "initialise". The adapter never touches the internals.
        """
        self._als_state = None
        self._icarus_state = None
        self._bin_buffer = []
        self._time = 0.0
        self._step_index = 0
        self._last_activity = None
        self.bus.clear()
        self.policy.reset()
        self.ledger.entries.clear()
        self.arbiter.reset()

    # ------------------------------------------------------------------
    # The step
    # ------------------------------------------------------------------
    def step(self, graph: GraphData,
             targets: Optional[Tensor] = None) -> AdapterStep:
        """Advance ALS by one of its own steps, and Icarus by however many
        of its bins that elapsed.

        A general time accumulator handles both clock relationships:
          - ALS FASTER than Icarus (als.dt < icarus.dt): several ALS steps
            accumulate inside one Icarus bin; their drives are REDUCED to
            one drive and Icarus advances once.
          - ALS SLOWER than Icarus (als.dt > icarus.dt): one ALS step spans
            several Icarus bins; the single drive is held and Icarus
            advances several times.

        Neither case silently changes either substrate's clock.
        """
        # 1. feed ALS the previous Icarus activity (if enabled)
        als_graph = self._augment_graph(graph)
        als_frame, new_als_state = self.als.als_step(als_graph,
                                                     self._als_state)
        self._als_state = new_als_state

        # LIVE contract check. The construction-time validator probes the
        # substrate with a well-formed graph, so it cannot catch a
        # substrate that returns 2-D features for a 2-D input - a real
        # bug, found by the ablation harness, where the mismatch only
        # surfaced as a mis-shaped drive much later.
        if (not isinstance(als_frame, ALSFrame)
                or als_frame.node_features.dim() != 3):
            shape = (tuple(als_frame.node_features.shape)
                     if isinstance(als_frame, ALSFrame) else 'not an ALSFrame')
            raise ContractViolation(
                f"ALS substrate returned {shape}; the adapter's contract is "
                f"[B, N, F]")

        # 2. collect this ALS frame's drive for the bin(s) it covers
        self._bin_buffer.append(self._drive_from_frame(als_frame))

        # 3. advance the clock and let Icarus advance the right number of
        #    times.
        #
        #    FLOATING POINT MATTERS HERE. 0.01 / 0.001 is 9.999999999999998,
        #    so a naive int() truncation makes a 10 ms ALS step advance
        #    Icarus NINE times, not ten - the drive-validity window would
        #    be off by a bin from the very first step. When the ratio is
        #    within a relative epsilon of an integer, it IS that integer;
        #    otherwise truncate and carry the residual time forward.
        self._time += self.timing.als.dt
        raw_bins = self._time / self.timing.icarus.dt
        nearest = round(raw_bins)
        if abs(raw_bins - nearest) <= 1e-9 * max(1.0, abs(raw_bins)):
            bins_elapsed = int(nearest)
        else:
            bins_elapsed = int(raw_bins)
        icarus_frame = None
        drive = None
        if bins_elapsed > 0:
            self._time -= bins_elapsed * self.timing.icarus.dt
            # Floating-point subtraction can leave the residual a hair
            # NEGATIVE (measured: -4.3e-18). A negative residual is
            # meaningless and would let the clock drift backwards, so it
            # is clamped rather than allowed to propagate.
            if self._time < 0.0:
                self._time = 0.0
            drive = self._reduce_buffer()
            self._bin_buffer = []
            for _ in range(bins_elapsed):
                icarus_frame, new_icarus_state = self.icarus.icarus_step(
                    drive, self._icarus_state)
                self._icarus_state = new_icarus_state
        else:
            # no Icarus bin has elapsed yet: Icarus does not advance
            icarus_frame = IcarusFrame(
                spikes=torch.zeros(graph.node_features.size(0),
                                   self.num_neurons,
                                   device=graph.node_features.device),
                membrane=None, spiking_state=self._icarus_state,
                step_index=self._step_index)

        # 4. Icarus -> ALS activity channel
        per_node = None
        pooled = None
        if self.config.als_activity_channel and icarus_frame is not None:
            per_node, pooled = self.activity_encoder(icarus_frame)
            self._last_activity = per_node

        # 5. shared signals: activation now, knowledge only on consolidation
        shared: Dict[str, SharedSignal] = {}
        consolidated: List[str] = []
        supervised = targets is not None
        if self.config.icarus_context_channel:
            ctx = als_frame.graph_features
            if ctx is None:
                ctx = als_frame.node_features.mean(dim=1)
            sig = SharedSignal(name='als_context', value=ctx,
                               lifetime='transient', origin='als',
                               step_index=self._step_index,
                               provenance=self.context_provenance,
                               confidence=self.context_confidence)
            self.bus.publish(sig)
            shared['als_context'] = sig
            if self.config.share_knowledge and self._should_consolidate(
                    'als_context', ctx, supervised,
                    confidence=self.context_confidence,
                    provenance=self.context_provenance):
                consolidated.append('als_context')
        if self.config.share_activations and per_node is not None:
            sig = SharedSignal(name='icarus_activity', value=pooled,
                               lifetime='transient', origin='icarus',
                               step_index=self._step_index,
                               provenance=self.activity_provenance,
                               confidence=self.activity_confidence)
            self.bus.publish(sig)
            shared['icarus_activity'] = sig
            if self.config.share_knowledge and self._should_consolidate(
                    'icarus_activity', pooled, supervised,
                    confidence=self.activity_confidence,
                    provenance=self.activity_provenance):
                consolidated.append('icarus_activity')

        # 6. end of bin: drop transient activations, keep knowledge
        if bins_elapsed > 0:
            self.bus.end_bin(bins_elapsed)

        self._step_index += 1
        return AdapterStep(
            als_frame=als_frame,
            icarus_frame=icarus_frame,
            drive=drive if drive is not None else torch.zeros(
                graph.node_features.size(0), self.num_neurons,
                device=graph.node_features.device),
            activity_per_node=per_node,
            activity_pooled=pooled,
            shared=shared,
            consolidated=consolidated,
            supervision=targets)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _drive_from_frame(self, frame: ALSFrame) -> Tensor:
        return self.drive_encoder(frame.node_features)

    def _reduce_buffer(self) -> Tensor:
        stacked = torch.stack(self._bin_buffer, dim=0)
        if self.timing.drive_reduction == 'mean':
            return stacked.mean(dim=0)
        if self.timing.drive_reduction == 'last':
            return stacked[-1]
        return stacked.sum(dim=0)

    def _augment_graph(self, graph: GraphData) -> GraphData:
        """Attach the previous Icarus activity to the ALS graph.

        ALS's own node features are LITERALLY untouched - the activity is
        handed over as a SEPARATE input port, carried in
        `graph.metadata['icarus_activity']`. ALS chooses whether (and how)
        to use it. This is what keeps the two internal representations
        separate: the activity is an ADDITIONAL input, not a replacement
        for, or a concatenation onto, ALS's own features.

        Concatenating would have forced ALS's input encoder to grow by
        `icarus_feature_dim` dimensions, which would break any ALS with a
        fixed input width - i.e. it would have required modifying ALS.
        """
        metadata = dict(graph.metadata or {})
        if self.config.als_activity_channel and self._last_activity is not None:
            metadata['icarus_activity'] = self._last_activity
        return GraphData(node_features=graph.node_features,
                         edge_index=graph.edge_index,
                         edge_features=graph.edge_features,
                         node_mask=graph.node_mask,
                         batch=graph.batch,
                         metadata=metadata)

    def _should_consolidate(self, name: str, value: Tensor,
                             supervised: bool,
                             confidence: float = 1.0,
                             provenance: str = '') -> bool:
        """Decide whether this activation becomes persistent knowledge.

        Also checks the incoming value against ALREADY-CONSOLIDATED
        knowledge: a value that disagrees with what we believe is a
        CONTRADICTION, and is recorded rather than silently overwriting
        the belief.
        """
        if value is None or value.numel() == 0:
            return False

        # --- contradiction check against existing knowledge ---
        existing = self.bus._persistent.get(name)
        if existing is not None:
            similarity = _cosine_similarity(existing.value, value)
            if self.policy.note_contradiction(name, value, existing.value,
                                              self._step_index, provenance):
                self.ledger.note_contradiction(name, similarity,
                                               self._step_index, provenance)
                self.contradictions.append({
                    'name': name, 'step_index': self._step_index,
                    'similarity': similarity, 'provenance': provenance})

        if not self.policy.observe(name, value, supervised=supervised,
                                   confidence=confidence,
                                   provenance=provenance):
            return False
        persistent = SharedSignal(name=name, value=value,
                                   lifetime='persistent',
                                   origin='adapter',
                                   step_index=self._step_index,
                                   provenance=provenance,
                                   confidence=confidence)
        self.bus.publish(persistent)
        self.ledger.record(name, value, origin='adapter',
                            step_index=self._step_index,
                            streak=self.policy.streak(name),
                            agreement=self.policy.min_agreement,
                            supervised=supervised,
                            confidence=confidence,
                            provenance=provenance)
        return True

    # ------------------------------------------------------------------
    # Learning coordination
    # ------------------------------------------------------------------
    def register_substrate_parameters(self) -> Dict[str, int]:
        """Register both substrates' parameters with the ownership registry.

        Call this once, after constructing the substrates. ALS parameters
        are owned by ALS_GLOBAL (BPTT); Icarus parameters are owned by
        ICARUS_LOCAL (local plasticity) so a local update can never be
        aimed at them.
        """
        counts = {}
        counts['als_global'] = self.registry.register_module(
            self.als, ParameterOwner.ALS_GLOBAL, prefix='als.')
        counts['icarus_local'] = self.registry.register_module(
            self.icarus, ParameterOwner.ICARUS_LOCAL, prefix='icarus.')
        # the two parameter sets must not overlap
        self.registry.assert_disjoint(self.als.parameters(),
                                      self.icarus.parameters())
        return counts

    def submit_local_update(self, name: str, param: Tensor,
                            delta: Tensor) -> None:
        """Route a local plasticity update to the arbiter."""
        self.arbiter.submit_local_update(name, param, delta)

    def apply_updates(self) -> Dict[str, List[str]]:
        """Apply the global step and then the queued local updates."""
        self.arbiter.apply_global(self.als.named_parameters())
        changed = self.arbiter.apply_local(self.icarus.named_parameters())
        return {'global': list(self.arbiter.applied_global or []),
                'local': list(changed)}

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def describe(self) -> Dict[str, Any]:
        """A summary of the adapter's policies - useful for reports."""
        return {
            'timing': {
                'als_dt': self.timing.als.dt,
                'icarus_dt': self.timing.icarus.dt,
                'als_steps_per_bin': self.timing.steps_per_bin,
                'icarus_bins_per_als_step': self.timing.bins_per_als_step,
                'als_is_faster': self.timing.als_is_faster,
                'drive_reduction': self.timing.drive_reduction,
            },
            'channels': {
                'als_to_icarus_context': self.config.icarus_context_channel,
                'icarus_to_als_activity': self.config.als_activity_channel,
                'share_activations': self.config.share_activations,
                'share_knowledge': self.config.share_knowledge,
            },
            'consolidation': {
                'min_consecutive': self.config.min_consecutive,
                'require_supervision': self.config.require_supervision,
                'ledger_entries': len(self.ledger),
                'contradictions': len(self.contradictions),
                'reasons': self.ledger.reasons(),
            },
            'correspondence': self.correspondence_contract.describe(),
            'timing_semantics': self.timing.semantics(),
            'validation': self.validation,
            'ownership': self.registry.counts(),
            'num_nodes': self.num_nodes,
            'num_neurons': self.num_neurons,
        }
