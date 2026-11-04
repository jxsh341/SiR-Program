"""
Base classes and interfaces for hybrid spiking-continuous architectures.
Defines the common interface that all integration strategies must implement.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any, Tuple, List
import torch
import torch.nn as nn
from torch import Tensor


@dataclass
class GraphData:
    """Unified graph data structure compatible with both ALS and Icarus."""
    node_features: Tensor          # [N, F] or [B, N, F]
    edge_index: Tensor             # [2, E] or batched
    edge_features: Optional[Tensor] = None
    node_mask: Optional[Tensor] = None
    batch: Optional[Tensor] = None
    metadata: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class IntegrationOutput:
    """Standardized output from any integration strategy."""
    predictions: Tensor                    # [B, C] or [B, T, C]
    spiking_state: Optional[Tensor] = None # Spiking neuron states
    continuous_state: Optional[Tensor] = None # SSM/GNN states
    surrogate_gradients: Optional[Dict[str, Tensor]] = None
    local_plasticity_updates: Optional[Dict[str, Tensor]] = None
    aux_losses: Optional[Dict[str, Tensor]] = None   # Auxiliary losses (local errors, etc.)

    def __post_init__(self):
        if self.aux_losses is None:
            self.aux_losses = {}


class SpikingNeuronBase(nn.Module, ABC):
    """Base class for spiking neuron models with surrogate gradient support."""
    
    def __init__(self, 
                 threshold: float = 1.0,
                 reset_value: float = 0.0,
                 surrogate_slope: float = 10.0):
        super().__init__()
        self.threshold = threshold
        self.reset_value = reset_value
        self.surrogate_slope = surrogate_slope
    
    @abstractmethod
    def forward(self, input_current: Tensor, state: Tensor) -> Tuple[Tensor, Tensor]:
        """Returns (spikes, new_state)"""
        pass
    
    @abstractmethod
    def surrogate_gradient(self, membrane_potential: Tensor) -> Tensor:
        """Surrogate gradient for backward pass."""
        pass


class SSMBase(nn.Module, ABC):
    """Base class for State Space Models (continuous)."""
    
    @abstractmethod
    def forward(self, input: Tensor, state: Optional[Tensor] = None) -> Tuple[Tensor, Tensor]:
        """Returns (output, new_state)"""
        pass
    
    @abstractmethod
    def initial_state(self, batch_size: int, device: torch.device) -> Tensor:
        pass


class IntegrationStrategy(ABC, nn.Module):
    """Abstract base class for all integration strategies."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__()
        self.config = config
    
    @abstractmethod
    def forward(self, 
                graph: GraphData, 
                spiking_state: Optional[Tensor] = None,
                continuous_state: Optional[Tensor] = None) -> IntegrationOutput:
        """Main forward pass integrating spiking and continuous components."""
        pass
    
    @abstractmethod
    def get_spiking_parameters(self) -> List[nn.Parameter]:
        """Parameters updated by local plasticity / surrogate gradients."""
        pass
    
    @abstractmethod
    def get_continuous_parameters(self) -> List[nn.Parameter]:
        """Parameters updated by BPTT / global gradients."""
        pass
    
    def compute_local_plasticity(self, 
                                  pre_spikes: Tensor, 
                                  post_spikes: Tensor,
                                  eligibility: Optional[Tensor] = None) -> Dict[str, Tensor]:
        """Compute local plasticity updates (STDP, 3-factor, etc.). Override in subclasses."""
        return {}
    
    def compute_global_loss(self, output: IntegrationOutput, targets: Tensor) -> Tensor:
        """Compute global loss for BPTT. Override in subclasses."""
        return torch.tensor(0.0, device=targets.device)


# Surrogate gradient functions
class SurrogateGradients:
    """Collection of surrogate gradient functions from literature."""
    
    @staticmethod
    def fast_sigmoid(mem: Tensor, slope: float = 10.0) -> Tensor:
        """Fast sigmoid: σ'(x) = 1/(slope*|x| + 1)^2"""
        return 1.0 / (slope * mem.abs() + 1.0) ** 2
    
    @staticmethod
    def piecewise_linear(mem: Tensor, width: float = 1.0) -> Tensor:
        """Piecewise linear/boxcar: 1/width if |mem| < width/2 else 0"""
        return (mem.abs() < width / 2).float() / width
    
    @staticmethod
    def exponential(mem: Tensor, beta: float = 5.0) -> Tensor:
        """Exponential: β * exp(-β * |mem|)"""
        return beta * torch.exp(-beta * mem.abs())
    
    @staticmethod
    def arctangent(mem: Tensor, alpha: float = 2.0) -> Tensor:
        """Shifted arctangent: α/(π*(1+(α*mem)^2))"""
        return alpha / (torch.pi * (1 + (alpha * mem) ** 2))
    
    @staticmethod
    def atan_derivative(mem: Tensor, scale: float = 10.0) -> Tensor:
        """Derivative of atan(scale * mem)"""
        return scale / (1 + (scale * mem) ** 2)


def get_surrogate_fn(name: str, **kwargs):
    """Factory for surrogate gradient functions."""
    surrogates = {
        'fast_sigmoid': SurrogateGradients.fast_sigmoid,
        'piecewise_linear': SurrogateGradients.piecewise_linear,
        'exponential': SurrogateGradients.exponential,
        'arctangent': SurrogateGradients.arctangent,
        'atan': SurrogateGradients.atan_derivative,
    }
    if name not in surrogates:
        raise ValueError(f"Unknown surrogate: {name}. Available: {list(surrogates.keys())}")
    return lambda mem: surrogates[name](mem, **kwargs)