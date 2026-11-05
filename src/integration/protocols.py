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
from typing import (Any, Dict, Literal, Optional, Protocol, Tuple,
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
    """One Icarus timestep: spiking activity and the substrate's own state."""
    spikes: Tensor                      # [B, N_neurons] binary
    membrane: Optional[Tensor] = None   # [B, N_neurons] continuous
    spiking_state: Optional[Any] = None  # Icarus-owned state, opaque
    step_index: int = 0

    def __post_init__(self):
        if self.spikes.dim() != 2:
            raise ValueError(
                f"IcarusFrame.spikes must be [B, N_neurons], got "
                f"{tuple(self.spikes.shape)}")


@dataclass
class SharedSignal:
    """A value crossing the boundary through the shared bus.

    `lifetime` is the whole point of this class:
        'transient'  - ACTIVATION. Available now, not remembered.
        'persistent' - KNOWLEDGE. Survives the bin; recorded in the ledger.
    """
    name: str
    value: Tensor
    lifetime: Lifetime = 'transient'
    origin: Origin = 'adapter'
    step_index: int = 0

    def __post_init__(self):
        if self.lifetime not in ('transient', 'persistent'):
            raise ValueError(
                f"lifetime must be transient/persistent, got "
                f"{self.lifetime!r}")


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

    # --- learning ---
    enable_local_plasticity: bool = False
    local_plasticity_lr: float = 1e-3

    # --- misc ---
    drive_scale: float = 1.0
    seed: int = 42

    def __post_init__(self):
        if self.min_consecutive < 1:
            raise ValueError(
                f"min_consecutive must be >= 1, got {self.min_consecutive}")
