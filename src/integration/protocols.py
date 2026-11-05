"""
Contracts for the ALS <-> Icarus adapter.

DESIGN RULE (the reason this module exists)
--------------------------------------------
Neither Project Icarus nor the Artificial Learning System may be modified.
So the adapter cannot *depend* on either one; it can only *describe* what it
needs from them. That is what these Protocols are.

They are `typing.Protocol` (structural typing), so any object with the
right methods satisfies them - no inheritance, no imports from the external
repositories, no patches to either architecture's core.

THE FIVE QUESTIONS THE ADAPTER MUST ANSWER
-------------------------------------------
1. How does ALS send information to Icarus?
   -> `ALSFrame.node_features` [B, N, F] is encoded by a `DriveEncoder` into
      a PER-NEURON drive current [B, N_neurons]. Never pooled: pooling
      destroys node identity, and Stage 15 showed a mean-pooled readout is
      STRUCTURALLY DEAD on node-identity tasks (no amount of training can
      fix it).

2. How does Icarus return neural activity and state?
   -> `IcarusFrame` carries spikes [B, N_neurons] and membrane potentials
      [B, N_neurons], plus the substrate's OWN opaque spiking state. The
      adapter never inspects or mutates that state.

3. How is information represented across both architectures?
   -> Two distinct representations, bridged by explicit codecs:
        ALS side : continuous dense vectors (graph-level and node-level)
        Icarus   : binary spikes + continuous membrane potential
      The bridge is a learned projection in each direction. Neither side's
      representation is forced into the other's.

4. How does each subsystem handle timing?
   -> `TimingContract`: ALS advances in continuous steps of `als_dt`,
      Icarus advances in discrete spike bins of `icarus_dt`. They are
      reconciled by an explicit integer ratio plus a reduction policy for
      collapsing multiple ALS frames into one drive. The adapter NEVER
      assumes the two run at the same rate.

5. How are learning updates coordinated?
   -> `src.integration.state`: `OwnershipRegistry` gives every parameter
      exactly one owner (ALS global BPTT, or Icarus local plasticity) and
      RAISES on a double claim; `UpdateArbiter` sequences the two update
      kinds so they cannot fight over the same tensor.

THE SHARED-STATE QUESTIONS
--------------------------
- Should Icarus provide neural activity patterns to ALS?
    YES by default (`als_activity_channel=True`), as an extra node-feature
    channel; independently switchable.
- Should ALS provide contextual information to Icarus?
    YES by default (`icarus_context_channel=True`); independently switchable.
- Should both maintain independent memories?
    YES. The adapter owns NO substrate memory. ALS state and Icarus state
    are separate, opaque, and never written by the adapter. The only
    cross-system channel is the explicitly opt-in `SharedStateBus`.
- How do we prevent conflicting updates?
    Ownership registry (construction-time) + update arbiter (step-time).
- How do we distinguish temporary activation from persistent knowledge?
    `ConsolidationPolicy`. A shared signal starts as `transient` (activation:
    read this bin, then it is gone). It only becomes `persistent`
    (knowledge) when the policy fires, and only then is it written to the
    `MemoryLedger`. The two are never conflated.
"""

from dataclasses import dataclass, field
from typing import (Any, Dict, List, Literal, Optional, Protocol, Tuple,
                    runtime_checkable)

import torch
from torch import Tensor

from ..core import GraphData

Lifetime = Literal['transient', 'persistent']
Origin = Literal['als', 'icarus', 'adapter']


# ============================================================
# Timing
# ============================================================
@dataclass(frozen=True)
class TemporalSpec:
    """One substrate's native time step."""
    dt: float                       # seconds per native step
    name: str

    def __post_init__(self):
        if self.dt <= 0:
            raise ValueError(f"{self.name}: dt must be positive, got {self.dt}")


@dataclass(frozen=True)
class TimingContract:
    """How the two substrates' clocks relate.

    ALS advances in continuous steps of `als.dt`; Icarus advances in
    discrete spike bins of `icarus.dt`. They are NOT assumed to match.

    Two ratios matter, and they are inverses:
      - `als_steps_per_bin`  - how many ALS steps fit inside ONE Icarus
        bin. > 1 means ALS is the fast substrate and its frames must be
        REDUCED to one drive per bin. < 1 means ALS is the slow substrate
        and one drive is held across several bins.
      - `icarus_bins_per_als_step` - the inverse: how many Icarus bins fit
        inside one ALS step.

    `drive_reduction` says how multiple ALS frames inside one bin are
    collapsed into the single drive handed to Icarus:
        'mean'  - average (default; smoothest drive)
        'last'  - the most recent frame
        'sum'   - total drive over the bin

    THE THREE SEMANTIC RULES (reviewer qualification)
    --------------------------------------------------
    A protocol that only says "advance by the right number of steps" can
    be satisfied by two implementations that disagree about what the
    numbers MEAN. These three rules remove that freedom:

    1. INPUT SAMPLING. The drive handed to Icarus is sampled ONCE per ALS
       step, at the ALS step boundary, from the ALS frame produced by
       that step. It is not re-sampled per Icarus bin and not
       interpolated.

    2. DRIVE VALIDITY. A drive remains VALID for exactly `als.dt`
       seconds. In the ALS-slower regime it is therefore held across
       `bins_per_als_step` consecutive Icarus bins, unchanged. A drive
       is never carried past its ALS step.

    3. BOUNDARY ACCUMULATION. At a synchronisation boundary (an Icarus
       bin closing), the ALS frames accumulated since the previous
       boundary are reduced by `drive_reduction` into the drive for the
       next bin. The RESIDUAL TIME - the part of an ALS step that does
       not divide evenly into Icarus bins - is CARRIED FORWARD into the
       next boundary, not discarded and not silently absorbed by changing
       either substrate's clock.
    """
    als: TemporalSpec
    icarus: TemporalSpec
    als_steps_per_bin: Optional[float] = None
    drive_reduction: Literal['mean', 'last', 'sum'] = 'mean'

    def __post_init__(self):
        if self.drive_reduction not in ('mean', 'last', 'sum'):
            raise ValueError(
                f"drive_reduction must be mean/last/sum, got "
                f"{self.drive_reduction!r}")
        if self.als_steps_per_bin is not None and self.als_steps_per_bin <= 0:
            raise ValueError(
                f"als_steps_per_bin must be positive, got "
                f"{self.als_steps_per_bin}")

    @property
    def steps_per_bin(self) -> float:
        """How many ALS steps fit in one Icarus bin (may be < 1)."""
        if self.als_steps_per_bin is not None:
            return float(self.als_steps_per_bin)
        return self.icarus.dt / self.als.dt

    @property
    def bins_per_als_step(self) -> float:
        """How many Icarus bins fit in one ALS step (may be < 1)."""
        return 1.0 / self.steps_per_bin

    @property
    def als_is_faster(self) -> bool:
        """True when several ALS steps happen inside one Icarus bin."""
        return self.steps_per_bin > 1.0

    @property
    def time_ratio(self) -> float:
        return self.icarus.dt / self.als.dt

    def semantics(self) -> Dict[str, str]:
        """The three rules, as machine-readable strings.

        A substrate that wants to verify it agrees with the adapter can
        compare these; they are also included in `describe()` so a run
        log records exactly which interpretation was used.
        """
        return {
            'input_sampling': 'sampled once per ALS step at the step '
                              'boundary; not re-sampled per Icarus bin',
            'drive_validity': f'valid for exactly {self.als.dt} s '
                              f'({self.bins_per_als_step:g} Icarus bins)',
            'boundary_accumulation': 'ALS frames since the previous '
                                     'boundary are reduced by '
                                     f'{self.drive_reduction}; residual '
                                     'time is carried forward',
        }


# ============================================================
# Representations exchanged across the boundary
# ============================================================
@dataclass
class ALSFrame:
    """One ALS timestep: continuous, graph-structured information."""
    node_features: Tensor                # [B, N, F_als] continuous
    graph_features: Optional[Tensor] = None   # [B, F_graph] pooled context
    continuous_state: Optional[Any] = None    # ALS-owned state, opaque
    step_index: int = 0

    def __post_init__(self):
        if self.node_features.dim() != 3:
            raise ValueError(
                f"ALSFrame.node_features must be [B, N, F], got "
                f"{tuple(self.node_features.shape)}")


@dataclass
class IcarusFrame:
    """One Icarus timestep: spiking activity and the substrate's own state.

    `trace` is an OPTIONAL accumulated activity signal - the substrate's
    running integration of what it has been driven with. It is separate
    from `membrane`, which is the instantaneous potential.

    The distinction matters and was measured. A spiking substrate's value
    as a memory substrate is precisely that it ACCUMULATES: the cue
    present at t=0 is still legible in the trace at the response step,
    while the instantaneous membrane has moved on. Reporting only the
    instantaneous membrane buries the cue in the recent drive: measured on
    the ablation task, the class separation of the cue in the membrane
    was 2.67 against a within-class standard deviation of 24.3 - a
    signal-to-noise ratio of about 0.1. The accumulated trace is what
    carries it.

    `trace` is optional so a substrate that has no such accumulator is
    still a valid substrate.
    """
    spikes: Tensor                      # [B, N_neurons] binary
    membrane: Optional[Tensor] = None   # [B, N_neurons] continuous
    spiking_state: Optional[Any] = None  # Icarus-owned state, opaque
    step_index: int = 0
    trace: Optional[Tensor] = None      # [B, N_neurons] accumulated

    def __post_init__(self):
        if self.spikes.dim() != 2:
            raise ValueError(
                f"IcarusFrame.spikes must be [B, N_neurons], got "
                f"{tuple(self.spikes.shape)}")
        if self.trace is not None and self.trace.dim() != 2:
            raise ValueError(
                f"IcarusFrame.trace must be [B, N_neurons], got "
                f"{tuple(self.trace.shape)}")


@dataclass
class SharedSignal:
    """A value crossing the boundary through the shared bus.

    `lifetime` is the whole point of this class:
        'transient'  - ACTIVATION. Available now, not remembered.
        'persistent' - KNOWLEDGE. Survives the bin; recorded in the ledger.

    `provenance` records WHERE the signal came from and HOW it was
    produced, and `confidence` how much the producer trusts it.
    Consensus is not correctness: a signal can be consistently wrong, and
    repeated agreement can reinforce an error. Provenance and confidence
    are what let a later policy tell "reliably true" from "consistently
    observed", and the ledger records them so a consolidation can be
    audited after the fact.
    """
    name: str
    value: Tensor
    lifetime: Lifetime = 'transient'
    origin: Origin = 'adapter'
    step_index: int = 0
    provenance: str = ''
    confidence: float = 1.0
    contradicted_by: Optional[str] = None

    def __post_init__(self):
        if self.lifetime not in ('transient', 'persistent'):
            raise ValueError(
                f"lifetime must be transient/persistent, got "
                f"{self.lifetime!r}")
        if not (0.0 <= float(self.confidence) <= 1.0):
            raise ValueError(
                f"confidence must be in [0, 1], got {self.confidence}")


# ============================================================
# Substrate protocols
# ============================================================
@runtime_checkable
class ALSSubstrate(Protocol):
    """What the adapter needs from an ALS-style system.

    An ALS-style system is: continuous, graph-structured, trained by BPTT.
    It is expected to be an `nn.Module` (or expose the same parameter
    accessors), because the adapter registers its parameters with the
    ownership registry so that learning updates cannot conflict.
    """
    dt: float

    def als_step(self, graph: GraphData,
                 state: Optional[Any] = None) -> Tuple[ALSFrame, Any]:
        """Consume a graph, return (frame, new ALS-owned state).

        The adapter passes back exactly the state it received, so ALS
        remains the sole owner of its memory.
        """
        ...

    def parameters(self):
        ...

    def named_parameters(self):
        ...


@runtime_checkable
class IcarusSubstrate(Protocol):
    """What the adapter needs from an Icarus-style system.

    An Icarus-style system is: neuron-indexed, discrete spiking, with
    local plasticity on its own weights.
    """
    dt: float
    num_neurons: int

    def icarus_step(self, drive: Tensor,
                    state: Optional[Any] = None) -> Tuple[IcarusFrame, Any]:
        """Consume a per-neuron drive current, return (frame, new state).

        `drive` is [B, N_neurons]. The adapter never touches the returned
        spiking state.
        """
        ...

    def parameters(self):
        ...

    def named_parameters(self):
        ...


# ============================================================
# Adapter configuration
# ============================================================
@dataclass
class AdapterConfig:
    """Every policy decision the adapter makes, in one place."""
    # --- representation ---
    als_feature_dim: int = 64
    icarus_feature_dim: int = 32
    num_classes: int = 2
    num_nodes: int = 1

    # --- the five shared-state answers, individually switchable ---
    icarus_context_channel: bool = True    # ALS -> Icarus context
    als_activity_channel: bool = True      # Icarus -> ALS activity
    share_activations: bool = True          # publish transient signals
    share_knowledge: bool = True            # allow consolidation

    # --- timing ---
    drive_reduction: Literal['mean', 'last', 'sum'] = 'mean'

    # --- consolidation ---
    min_consecutive: int = 3
    require_supervision: bool = False
    min_confidence: float = 0.0
    contradiction_threshold: float = 0.5

    # --- learning ---
    enable_local_plasticity: bool = False
    local_plasticity_lr: float = 1e-3

    # --- misc ---
    drive_scale: float = 1.0
    seed: int = 42

    # --- correspondence (rectangular populations) ---
    # What to do with ALS nodes that have no Icarus neuron, and Icarus
    # neurons that have no ALS node. See `CorrespondenceContract`.
    unmatched_node_policy: str = 'zero'      # 'zero' | 'redistribute'
    unmatched_neuron_policy: str = 'zero'    # 'zero' | 'redistribute'

    def __post_init__(self):
        if self.min_consecutive < 1:
            raise ValueError(
                f"min_consecutive must be >= 1, got {self.min_consecutive}")
        for name, policy in (('unmatched_node_policy',
                              self.unmatched_node_policy),
                             ('unmatched_neuron_policy',
                              self.unmatched_neuron_policy)):
            if policy not in ('zero', 'redistribute'):
                raise ValueError(
                    f"{name} must be 'zero' or 'redistribute', got "
                    f"{policy!r}")


# ============================================================
# Rectangular correspondence
# ============================================================
@dataclass(frozen=True)
class CorrespondenceContract:
    """What happens when the two populations have different sizes.

    The reviewer's qualification: "when the two populations have
    different sizes, a rectangular matrix cannot be a bijection between
    both complete populations. It can provide a one-to-one mapping over
    the smaller population, but unmatched nodes or neurons require defined
    handling. That should be part of the codec's contract."

    So it is. Given N ALS nodes and M Icarus neurons:

      matched pairs     = min(N, M), one-to-one
      unmatched nodes   = N - min(N, M)  (ALS nodes with no neuron)
      unmatched neurons = M - min(N, M)  (Icarus neurons with no node)

    `unmatched_node_policy`:
      'zero'         - an unmatched ALS node contributes NOTHING to any
                       neuron. It is silent. (Default: predictable, and
                       it cannot invent drive for a neuron that has no
                       representational partner.)
      'redistribute' - an unmatched ALS node's contribution is spread
                       evenly over the matched neurons, so it is not
                       lost entirely.

    `unmatched_neuron_policy`:
      'zero'         - an unmatched Icarus neuron receives NO drive and
                       reports NO activity to any ALS node. (Default.)
      'redistribute' - an unmatched neuron's activity is spread evenly
                       over the matched ALS nodes.

    The policies are independent: you can be silent about unmatched
    nodes while redistributing unmatched neurons, or vice versa.
    """
    num_nodes: int
    num_neurons: int
    unmatched_node_policy: str = 'zero'
    unmatched_neuron_policy: str = 'zero'

    def __post_init__(self):
        if self.num_nodes < 1 or self.num_neurons < 1:
            raise ValueError(
                f"population sizes must be positive, got "
                f"{self.num_nodes} nodes / {self.num_neurons} neurons")
        for name, policy in (('unmatched_node_policy',
                              self.unmatched_node_policy),
                             ('unmatched_neuron_policy',
                              self.unmatched_neuron_policy)):
            if policy not in ('zero', 'redistribute'):
                raise ValueError(
                    f"{name} must be 'zero' or 'redistribute', got "
                    f"{policy!r}")

    @property
    def matched(self) -> int:
        return min(self.num_nodes, self.num_neurons)

    @property
    def unmatched_nodes(self) -> List[int]:
        """ALS node indices with no Icarus neuron."""
        if self.num_nodes <= self.num_neurons:
            return []
        return list(range(self.matched, self.num_nodes))

    @property
    def unmatched_neurons(self) -> List[int]:
        """Icarus neuron indices with no ALS node."""
        if self.num_neurons <= self.num_nodes:
            return []
        return list(range(self.matched, self.num_neurons))

    def describe(self) -> Dict[str, Any]:
        return {
            'num_nodes': self.num_nodes,
            'num_neurons': self.num_neurons,
            'matched_pairs': self.matched,
            'unmatched_nodes': self.unmatched_nodes,
            'unmatched_neurons': self.unmatched_neurons,
            'unmatched_node_policy': self.unmatched_node_policy,
            'unmatched_neuron_policy': self.unmatched_neuron_policy,
            'is_bijection': self.num_nodes == self.num_neurons,
        }


# ============================================================
# Runtime semantic validation
# ============================================================
class ContractViolation(RuntimeError):
    """Raised when a substrate satisfies the Protocol structurally but
    violates it semantically.

    Structural typing verifies INTERFACE compatibility, not SEMANTIC
    compatibility: a substrate can have every required member and still
    return frames with the wrong shapes, a non-positive dt, or a neuron
    count that disagrees with its own output. This validator checks the
    things a type checker cannot.
    """


def _infer_input_width(substrate) -> Optional[int]:
    """Best-effort guess at a substrate's expected input feature width.

    Structural typing cannot tell us this, and the validator must not
    probe with a WRONG width and then report the resulting crash as a
    contract violation - that would be the validator's bug, not the
    substrate's. So: look for the first nn.Linear and use its in_features;
    if there is none, skip the shape probe entirely.
    """
    import torch.nn as nn
    for module in substrate.modules():
        if isinstance(module, nn.Linear):
            return int(module.in_features)
    return None


def _probe_copy(substrate):
    """A deep copy of a substrate, for validation probes.

    Validation must NOT perturb the substrate it is validating. The probe
    calls the substrate's step method, and a stateful substrate (one with
    eligibility traces, membrane state, or any internal buffer) would be
    left altered by it. That was caught by a recording substrate: the
    adapter advanced Icarus TEN times in one ALS step, but the recorder
    had ELEVEN entries - the extra one came from the validator's own
    probe.

    If the substrate cannot be deep-copied, the probe is skipped rather
    than run against the live object.
    """
    import copy
    try:
        return copy.deepcopy(substrate)
    except Exception:                                   # noqa: BLE001
        return None


def validate_als_substrate(substrate, num_nodes: Optional[int] = None
                            ) -> Dict[str, Any]:
    """Runtime semantic checks on an ALS-side substrate.

    Checks what typing cannot: that the step method actually returns a
    frame and a state, that the frame's node features have the expected
    rank and node count, and that the dt is usable.

    The probe runs on a COPY, so validating does not perturb the
    substrate.
    """
    problems: List[str] = []
    dt = float(getattr(substrate, 'dt', 0.0) or 0.0)
    if dt <= 0:
        problems.append(f"ALS dt must be positive, got {dt}")

    if not hasattr(substrate, 'als_step'):
        problems.append("ALS substrate has no als_step method")
        raise ContractViolation('; '.join(problems))

    # Probe with a minimal graph, but only if we can infer the substrate's
    # expected input width. Probing with a wrong width would turn the
    # substrate's correct behaviour into a false violation.
    width = _infer_input_width(substrate)
    probe_target = _probe_copy(substrate)
    if num_nodes is not None and width is not None and probe_target is not None:
        try:
            x = torch.zeros(1, num_nodes, width)
            edge = torch.zeros(2, 0, dtype=torch.long)
            probe = GraphData(node_features=x, edge_index=edge)
            frame, state = probe_target.als_step(probe)
            if not isinstance(frame, ALSFrame):
                problems.append(
                    f"als_step must return an ALSFrame, got "
                    f"{type(frame).__name__}")
            elif frame.node_features.dim() != 3:
                problems.append(
                    f"ALSFrame.node_features must be 3-D [B,N,F], got "
                    f"{tuple(frame.node_features.shape)}")
            elif frame.node_features.size(1) != num_nodes:
                problems.append(
                    f"ALSFrame.node_features has {frame.node_features.size(1)}"
                    f" nodes, expected {num_nodes}")
            if state is None:
                problems.append("als_step returned a None state")
        except ContractViolation:
            raise
        except Exception as exc:                       # noqa: BLE001
            problems.append(f"als_step raised on a minimal probe: {exc}")

    if problems:
        raise ContractViolation('; '.join(problems))
    return {'role': 'als', 'dt': dt, 'inferred_input_width': width,
            'shape_probe_run': (num_nodes is not None and width is not None
                                and probe_target is not None),
            'probed_on_copy': probe_target is not None,
            'valid': True}


def validate_icarus_substrate(substrate) -> Dict[str, Any]:
    """Runtime semantic checks on an Icarus-side substrate.

    Checks the dt, the neuron count, and that the step method returns a
    frame whose spike tensor actually has one column per neuron.
    """
    problems: List[str] = []
    dt = float(getattr(substrate, 'dt', 0.0) or 0.0)
    if dt <= 0:
        problems.append(f"Icarus dt must be positive, got {dt}")

    n = int(getattr(substrate, 'num_neurons', 0) or 0)
    if n < 1:
        problems.append(f"Icarus num_neurons must be >= 1, got {n}")

    if not hasattr(substrate, 'icarus_step'):
        problems.append("Icarus substrate has no icarus_step method")
        raise ContractViolation('; '.join(problems))

    probe_target = _probe_copy(substrate)
    if probe_target is not None:
        try:
            drive = torch.zeros(1, max(n, 1))
            frame, state = probe_target.icarus_step(drive)
            if not isinstance(frame, IcarusFrame):
                problems.append(
                    f"icarus_step must return an IcarusFrame, got "
                    f"{type(frame).__name__}")
            else:
                if frame.spikes.dim() != 2:
                    problems.append(
                        f"IcarusFrame.spikes must be 2-D [B,M], got "
                        f"{tuple(frame.spikes.shape)}")
                elif frame.spikes.size(1) != n:
                    problems.append(
                        f"IcarusFrame.spikes has {frame.spikes.size(1)} columns "
                        f"but num_neurons is {n}")
            if state is None:
                problems.append("icarus_step returned a None state")
        except ContractViolation:
            raise
        except Exception as exc:                           # noqa: BLE001
            problems.append(f"icarus_step raised on a minimal probe: {exc}")

    if problems:
        raise ContractViolation('; '.join(problems))
    return {'role': 'icarus', 'dt': dt, 'num_neurons': n,
            'probed_on_copy': probe_target is not None, 'valid': True}
