"""
Strategy 1: SiLIF - SSM-Parameterized Spiking Neurons
Based on: "SiLIF: Structured State Space Model Dynamics and Parametrization for SNNs" (arXiv:2506.06374)
Key idea: Reparameterize LIF/AdLIF state transition matrices using S4/SSM structured matrices (HiPPO, diagonal, etc.)
This directly bridges Icarus's spiking neurons with ALS's SSM.
"""

import torch
import torch.nn as nn
from torch import Tensor
from typing import Optional, Dict, List, Tuple, Any
import math

from src.core import (IntegrationStrategy, GraphData, IntegrationOutput, 
                   SpikingNeuronBase, SSMBase, SurrogateGradients, get_surrogate_fn)


class SiLIFNeuron(SpikingNeuronBase):
    """
    SiLIF neuron: LIF dynamics with SSM-structured state transition.
    
    Standard LIF: u[t+1] = β*u[t] + I[t] - spike[t]*reset
    SiLIF: u[t+1] = A @ u[t] + B @ I[t] - spike[t]*reset
    
    Where A, B are derived from structured SSM (S4, S4D, diagonal, etc.)
    """
    
    def __init__(self, 
                 state_dim: int,
                 input_dim: int,
                 ssm_type: str = 'diagonal',  # 'diagonal', 'hippo', 's4d', 's4'
                 dt: float = 0.01,
                 threshold: float = 1.0,
                 reset_value: float = 0.0,
                 surrogate_fn: str = 'fast_sigmoid',
                 surrogate_slope: float = 10.0,
                 learnable_A: bool = True,
                 learnable_B: bool = True):
        super().__init__(threshold, reset_value, surrogate_slope)
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.ssm_type = ssm_type
        self.dt = dt
        self.learnable_A = learnable_A
        self.learnable_B = learnable_B
        self.surrogate_fn = get_surrogate_fn(surrogate_fn, slope=surrogate_slope)
        self.input_gain = nn.Parameter(torch.tensor(1.0))  # learnable input gain for spike activity
        
        # SSM matrices
        if learnable_A:
            self.A = nn.Parameter(torch.empty(state_dim, state_dim))
        else:
            self.register_buffer('A', torch.empty(state_dim, state_dim))
            
        if learnable_B:
            self.B = nn.Parameter(torch.empty(state_dim, input_dim))
        else:
            self.register_buffer('B', torch.empty(state_dim, input_dim))
        
        self._init_ssm_matrices()
    
    def _init_ssm_matrices(self):
        """Initialize A, B using SSM parametrization."""
        if self.ssm_type == 'diagonal':
            # Diagonal S4D-style: A = diag(Λ), B = random
            with torch.no_grad():
                # Stable diagonal: real parts negative
                real_part = -torch.rand(self.state_dim) * 0.5 - 0.1  # [-0.6, -0.1]
                imag_part = torch.rand(self.state_dim) * 2 * math.pi
                Lambda = real_part + 1j * imag_part
                
                if self.learnable_A:
                    self.A.data = torch.diag(Lambda.real)
                else:
                    self.A.data = torch.diag(Lambda.real)
                
                if self.learnable_B:
                    self.B.data = torch.randn(self.state_dim, self.input_dim) * 0.1
                else:
                    self.B.data = torch.randn(self.state_dim, self.input_dim) * 0.1
                    
        elif self.ssm_type == 'hippo':
            # HiPPO-LegS matrix for long-range memory
            with torch.no_grad():
                n = self.state_dim
                A = torch.zeros(n, n)
                for i in range(n):
                    for j in range(n):
                        if i > j:
                            A[i, j] = -(2*i + 1) * math.sqrt((2*j + 1) / (2*i + 1))
                        elif i == j:
                            A[i, j] = -(2*i + 1) / 2
                A = A * (1.0 / self.dt)  # Scale by dt
                
                if self.learnable_A:
                    self.A.data = A
                else:
                    self.A.data = A
                    
                if self.learnable_B:
                    self.B.data = torch.randn(self.state_dim, self.input_dim) * math.sqrt(2.0 / self.state_dim)
                else:
                    self.B.data = torch.randn(self.state_dim, self.input_dim) * math.sqrt(2.0 / self.state_dim)
                    
        elif self.ssm_type == 's4d':
            # S4D: diagonal plus low-rank correction
            with torch.no_grad():
                # Diagonal part
                Lambda_real = -torch.rand(self.state_dim) * 0.5 - 0.1
                if self.learnable_A:
                    self.A.data = torch.diag(Lambda_real)
                else:
                    self.A.data = torch.diag(Lambda_real)
                    
                # B with structured initialization
                if self.learnable_B:
                    self.B.data = torch.randn(self.state_dim, self.input_dim) * 0.1
                else:
                    self.B.data = torch.randn(self.state_dim, self.input_dim) * 0.1
                    
        else:
            # Default: simple leaky integration (standard LIF)
            with torch.no_grad():
                beta = math.exp(-self.dt / 20.0)  # τ_mem = 20ms
                if self.learnable_A:
                    self.A.data = beta * torch.eye(self.state_dim)
                else:
                    self.A.data = beta * torch.eye(self.state_dim)
                    
                if self.learnable_B:
                    self.B.data = torch.eye(self.state_dim, self.input_dim) * (1 - beta)
                else:
                    self.B.data = torch.eye(self.state_dim, self.input_dim) * (1 - beta)
    
    def forward(self, input_current: Tensor, state) -> Tuple[Tensor, Tuple]:
        """
        input_current: [..., input_dim] or [..., state_dim] if already projected
        state: [..., state_dim] tensor OR tuple of (u, w, s) tensors
        Returns: (spikes, new_state) where new_state is (u, w, s) tuple
        """
        # Unpack state if it's a tuple (u, w, s), otherwise treat as single u tensor
        if isinstance(state, tuple):
            u, w, s = state
        else:
            u = state
            w = torch.zeros_like(u)
            s = torch.zeros_like(u)
        
        # SSM state transition: x_{t+1} = A x_t + B u_t
        # input_current is the synaptic current I_t (with learnable gain)
        I = input_current * self.input_gain
        new_u = torch.matmul(u, self.A.t()) + torch.matmul(I, self.B.t())
        
        # Spike generation
        spikes = (new_u >= self.threshold).float()
        
        # Reset
        new_u = new_u - spikes * (self.threshold - self.reset_value)
        
        new_w = w
        new_s = spikes
        
        return spikes, (new_u, new_w, new_s)
    
    def surrogate_gradient(self, membrane_potential: Tensor) -> Tensor:
        """Surrogate gradient for backward pass."""
        # Distance from threshold
        dist = membrane_potential - self.threshold
        return self.surrogate_fn(dist)


class SiLIFIntegration(IntegrationStrategy):
    """
    SiLIF Integration Strategy:
    - GNN encoder processes graph → node embeddings
    - SiLIF neurons (SSM-parameterized) replace standard LIF in Icarus
    - SSM state IS the spiking neuron state (unified)
    - Global BPTT through entire system
    - Local plasticity optional on SiLIF recurrent weights
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        
        # Dimensions
        self.node_feat_dim = config.get('node_feat_dim', 64)
        self.hidden_dim = config.get('hidden_dim', 128)
        self.ssm_state_dim = config.get('ssm_state_dim', 128)
        self.num_classes = config.get('num_classes', 10)
        self.num_gnn_layers = config.get('num_gnn_layers', 2)
        self.ssm_type = config.get('ssm_type', 'diagonal')
        
        # Surrogate gradient
        self.surrogate_fn_name = config.get('surrogate_fn', 'fast_sigmoid')
        self.surrogate_slope = config.get('surrogate_slope', 10.0)
        self.surrogate_fn = get_surrogate_fn(self.surrogate_fn_name, slope=self.surrogate_slope)
        
        # GNN Encoder (ALS-style)
        self.gnn_layers = nn.ModuleList([
            GNNLayer(self.node_feat_dim if i == 0 else self.hidden_dim, 
                     self.hidden_dim,
                     aggr=config.get('gnn_aggr', 'mean'))
            for i in range(self.num_gnn_layers)
        ])
        
        # Projection to SSM input dimension
        self.to_ssm_input = nn.Linear(self.hidden_dim, self.ssm_state_dim)
        
        # SiLIF Neurons (replaces Icarus LIF + ALS SSM)
        self.silif = SiLIFNeuron(
            state_dim=self.ssm_state_dim,
            input_dim=self.ssm_state_dim,
            ssm_type=self.ssm_type,
            dt=config.get('dt', 0.01),
            threshold=config.get('threshold', 1.0),
            surrogate_fn=self.surrogate_fn_name,
            surrogate_slope=self.surrogate_slope,
            learnable_A=config.get('learnable_A', True),
            learnable_B=config.get('learnable_B', True),
        )
        
        # Readout
        self.readout = nn.Sequential(
            nn.Linear(self.ssm_state_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
            nn.Linear(self.hidden_dim, self.num_classes)
        )
        
        # Local plasticity on recurrent A matrix (optional)
        self.enable_local_plasticity = config.get('enable_local_plasticity', False)
        if self.enable_local_plasticity:
            self.plasticity_lr = config.get('plasticity_lr', 0.001)
            self.register_buffer('eligibility_trace', torch.zeros(self.ssm_state_dim, self.ssm_state_dim))
    
    def init_state(self, batch_size=1):
        """
        Return the initial state pair (spiking, continuous).

        The spiking state is the (u, w, s) tuple that `SiLIFNeuron.forward`
        consumes and that `forward` returns, so the state variable keeps the
        same type throughout a temporal rollout.
        """
        device = next(self.parameters()).device
        u = torch.zeros(batch_size, self.ssm_state_dim, device=device)
        w = torch.zeros(batch_size, self.ssm_state_dim, device=device)
        s = torch.zeros(batch_size, self.ssm_state_dim, device=device)
        continuous_state = torch.zeros(batch_size, self.hidden_dim, device=device)
        return (u, w, s), continuous_state

    def forward(self,
                graph: GraphData,
                spiking_state: Optional[Tensor] = None,
                continuous_state: Optional[Tensor] = None):
        
        batch_size = graph.node_features.size(0) if graph.node_features.dim() == 3 else 1
        device = graph.node_features.device
        
        # Initialize states
        if spiking_state is None:
            spiking_state = torch.zeros(batch_size, self.ssm_state_dim, device=device)
        if continuous_state is None:
            continuous_state = torch.zeros(batch_size, self.hidden_dim, device=device)
        
        # Ensure node_features is contiguous for view/reshape operations
        x = graph.node_features
        if not x.is_contiguous():
            x = x.contiguous()
        edge_index = graph.edge_index
        edge_attr = graph.edge_features
        
        for gnn_layer in self.gnn_layers:
            x = gnn_layer(x, edge_index, edge_attr)
            continuous_state = x.mean(dim=1) if x.dim() == 3 else x  # Pool to graph-level
        
        # Project to SSM input
        ssm_input = self.to_ssm_input(continuous_state)  # [B, ssm_state_dim]
        
        # SiLIF forward (spiking dynamics with SSM parametrization)
        spikes, new_spiking_state = self.silif(ssm_input, spiking_state)
        
        # Extract membrane potential u from state tuple (u, w, s) for readout.
        # The readout expects a Tensor, not the (u, w, s) tuple.
        if isinstance(new_spiking_state, tuple):
            state_for_readout = new_spiking_state[0]  # u: membrane potential
        else:
            state_for_readout = new_spiking_state
        
        # Readout from membrane potential
        predictions = self.readout(state_for_readout)
        
        # Surrogate gradients for spiking nonlinearity
        surrogate_grads = {
            'silif_surrogate': self.silif.surrogate_gradient(state_for_readout)
        }
        
        # Local plasticity updates (if enabled)
        local_updates = {}
        if self.enable_local_plasticity and self.training:
            local_updates = self.compute_local_plasticity(
                ssm_input, spikes, self.eligibility_trace
            )

        output = IntegrationOutput(
            predictions=predictions,
            spiking_state=state_for_readout,
            continuous_state=continuous_state,
            surrogate_gradients=surrogate_grads,
            local_plasticity_updates=local_updates,
            aux_losses={}
        )

        # Always return (output, state). The previous single-output branch was
        # unreachable: spiking_state/continuous_state are always non-None here
        # because they were defaulted above.
        return output, (new_spiking_state, continuous_state)
    
    def compute_local_plasticity(self, 
                                  pre_activity: Tensor, 
                                  post_spikes: Tensor,
                                  eligibility: Tensor) -> Dict[str, Tensor]:
        """Hebbian-style local plasticity on SiLIF recurrent matrix A."""
        # Simple STDP-like: ΔA ∝ post_spikes @ pre_activity^T
        # Eligibility trace accumulates pre-post correlations
        batch_size = pre_activity.size(0)
        
        # Outer product for each sample, average over batch
        delta_A = torch.bmm(post_spikes.unsqueeze(2), pre_activity.unsqueeze(1)).mean(0)
        
        # Update eligibility trace (exponential decay + new correlation)
        decay = 0.9
        eligibility.mul_(decay).add_(delta_A, alpha=1 - decay)
        
        # Plasticity update (would be applied manually in training loop)
        return {
            'A_plasticity': self.plasticity_lr * eligibility,
            'eligibility': eligibility.clone()
        }
    
    def get_spiking_parameters(self) -> List[nn.Parameter]:
        """SiLIF parameters (A, B matrices + neuron params)"""
        params = list(self.silif.parameters())
        params.extend(self.to_ssm_input.parameters())
        return params
    
    def get_continuous_parameters(self) -> List[nn.Parameter]:
        """GNN + Readout parameters (BPTT)"""
        params = []
        for layer in self.gnn_layers:
            params.extend(layer.parameters())
        params.extend(self.readout.parameters())
        return params


class GNNLayer(nn.Module):
    """Simple message passing GNN layer (ALS-compatible)."""
    
    def __init__(self, in_dim: int, out_dim: int, aggr: str = 'mean', edge_dim: int = 0):
        super().__init__()
        self.in_dim = in_dim
        self.out_dim = out_dim
        self.aggr = aggr
        self.edge_dim = edge_dim
        
        # Message input is [src | dst] (+ [edge] when edge features are used).
        self.msg_fn = nn.Sequential(
            nn.Linear(in_dim * 2 + edge_dim, out_dim),
            nn.LayerNorm(out_dim),
            nn.GELU(),
        )
        self.update_fn = nn.Sequential(
            nn.Linear(in_dim + out_dim, out_dim),
            nn.LayerNorm(out_dim),
            nn.GELU(),
        )
        self.residual = nn.Linear(in_dim, out_dim) if in_dim != out_dim else nn.Identity()
    
    def forward(self, x: Tensor, edge_index: Tensor, edge_attr: Optional[Tensor] = None) -> Tensor:
        # x: [N, F] or [B, N, F]
        batched = x.dim() == 3
        if batched:
            B, N, F = x.shape
            x_flat = x.reshape(-1, F)
            # Adjust edge_index for batching: offset dst/src per batch
            if edge_index.dim() == 3:
                # edge_index: [B, 2, E] - already batched
                edge_index_flat = edge_index.transpose(0, 1).reshape(2, -1)
                # Offset node indices per batch
                offsets = torch.arange(B, device=x.device) * N
                offsets = offsets.view(B, 1, 1).expand(-1, 2, edge_index.shape[-1])
                edge_index_flat = (edge_index + offsets).reshape(2, -1)
            elif edge_index.dim() == 2:
                # edge_index: [2, E] - shared across batch, offset per batch
                offsets = torch.arange(B, device=x.device) * N
                edge_index_flat = edge_index.unsqueeze(0) + offsets.view(B, 1, 1)
                edge_index_flat = edge_index_flat.reshape(2, -1)
            else:
                edge_index_flat = edge_index
            out_flat = self._message_pass(x_flat, edge_index_flat, edge_attr)
            return out_flat.view(B, N, self.out_dim)
        else:
            return self._message_pass(x, edge_index, edge_attr)
    
    def _message_pass(self, x: Tensor, edge_index: Tensor, edge_attr: Optional[Tensor]) -> Tensor:
        src, dst = edge_index[0], edge_index[1]
        x_src, x_dst = x[src], x[dst]
        
        if edge_attr is not None:
            if edge_attr.size(-1) != self.edge_dim:
                raise ValueError(
                    f"GNNLayer was built with edge_dim={self.edge_dim} but received "
                    f"edge features of dim {edge_attr.size(-1)}. "
                    f"Construct the layer with edge_dim={edge_attr.size(-1)}."
                )
            msg_input = torch.cat([x_src, x_dst, edge_attr], dim=-1)
        else:
            msg_input = torch.cat([x_src, x_dst], dim=-1)
        
        messages = self.msg_fn(msg_input)
        
        # Aggregate
        if self.aggr == 'mean':
            aggr_msg = torch.zeros(x.size(0), self.out_dim, device=x.device)
            aggr_msg.index_add_(0, dst, messages)
            deg = torch.bincount(dst, minlength=x.size(0)).float().clamp(min=1)
            aggr_msg = aggr_msg / deg.unsqueeze(1)
        elif self.aggr == 'sum':
            aggr_msg = torch.zeros(x.size(0), self.out_dim, device=x.device)
            aggr_msg.index_add_(0, dst, messages)
        else:  # max
            aggr_msg = torch.full((x.size(0), self.out_dim), float('-inf'), device=x.device)
            aggr_msg.index_reduce_(0, dst, messages, 'amax', include_self=False)
            aggr_msg[aggr_msg == float('-inf')] = 0
        
        # Update
        update_input = torch.cat([x, aggr_msg], dim=-1)
        out = self.update_fn(update_input)
        return out + self.residual(x)