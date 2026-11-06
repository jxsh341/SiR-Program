"""
ALS <-> Icarus integration.

A SEPARATE integration module. Neither Project Icarus nor the Artificial
Learning System is modified: the adapter reaches them only through the
structural Protocols in `protocols`, so any object with the right method
signatures can be plugged in.

See `ALS_ICARUS_ADAPTER.md` at the repository root for the full contract
description.
"""

from .protocols import (AdapterConfig, ALSSubstrate, ALSFrame,
                        CorrespondenceContract, ContractViolation,
                        IcarusFrame, IcarusSubstrate, Lifetime, Origin,
                        SharedSignal, TemporalSpec, TimingContract,
                        validate_als_substrate, validate_icarus_substrate)
from .state import (ConsolidationError, ConsolidationPolicy,
                    LearningConflictError, MemoryLedger, OwnershipRegistry,
                    ParameterOwner, SharedStateBus, UpdateArbiter)
from .als_icarus_adapter import (ActivityEncoder, AdapterStep, DriveEncoder,
                                 ALSICarusAdapter)
from .reference_substrates import ToyALS, ToyIcarus
from .als_real import RealALSShim, load_real_als
from .icarus_real import (RealIcarusSubstrate, PopulationRateQuantiser,
                           QuantisationReport, anatomical_correspondence,
                           load_real_icarus)

__all__ = [
    # contracts
    'AdapterConfig', 'ALSSubstrate', 'ALSFrame', 'CorrespondenceContract',
    'ContractViolation', 'IcarusFrame', 'IcarusSubstrate', 'Lifetime',
    'Origin', 'SharedSignal', 'TemporalSpec', 'TimingContract',
    'validate_als_substrate', 'validate_icarus_substrate',
    # shared state + learning coordination
    'ConsolidationError', 'ConsolidationPolicy', 'LearningConflictError',
    'MemoryLedger', 'OwnershipRegistry', 'ParameterOwner', 'SharedStateBus',
    'UpdateArbiter',
    # the adapter
    'ActivityEncoder', 'AdapterStep', 'DriveEncoder', 'ALSICarusAdapter',
    # reference substrates (test doubles, not the real ALS/Icarus)
    'ToyALS', 'ToyIcarus',
    # the REAL ALS, behind the adapter's protocol
    'RealALSShim', 'load_real_als',
    # the REAL Project Icarus, as a trial-granular substrate (Option A)
    'RealIcarusSubstrate', 'PopulationRateQuantiser', 'QuantisationReport',
    'anatomical_correspondence', 'load_real_icarus',
]
