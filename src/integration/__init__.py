"""
ALS <-> Icarus integration.

A SEPARATE integration module. Neither Project Icarus nor the Artificial
Learning System is modified: the adapter reaches them only through the
structural Protocols in `protocols`, so any object with the right method
signatures can be plugged in.

See `ALS_ICARUS_ADAPTER.md` at the repository root for the full contract
description.
"""

from .protocols import (AdapterConfig, ALSSubstrate, ALSFrame, IcarusFrame,
                        IcarusSubstrate, Lifetime, Origin, SharedSignal,
                        TemporalSpec, TimingContract)
from .state import (ConsolidationError, ConsolidationPolicy,
                    LearningConflictError, MemoryLedger, OwnershipRegistry,
                    ParameterOwner, SharedStateBus, UpdateArbiter)
from .als_icarus_adapter import (ActivityEncoder, AdapterStep, DriveEncoder,
                                 ALSICarusAdapter)
from .reference_substrates import ToyALS, ToyIcarus

__all__ = [
    # contracts
    'AdapterConfig', 'ALSSubstrate', 'ALSFrame', 'IcarusFrame',
    'IcarusSubstrate', 'Lifetime', 'Origin', 'SharedSignal',
    'TemporalSpec', 'TimingContract',
    # shared state + learning coordination
    'ConsolidationError', 'ConsolidationPolicy', 'LearningConflictError',
    'MemoryLedger', 'OwnershipRegistry', 'ParameterOwner', 'SharedStateBus',
    'UpdateArbiter',
    # the adapter
    'ActivityEncoder', 'AdapterStep', 'DriveEncoder', 'ALSICarusAdapter',
    # reference substrates (test doubles, not the real ALS/Icarus)
    'ToyALS', 'ToyIcarus',
]
