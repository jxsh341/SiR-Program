"""
Option 1: SiLIF Neuron (SSM-parameterized LIF)
arXiv:2506.06374 - SiLIF: Structured State Space Model Dynamics and Parametrization for SNNs

This bridges spiking dynamics with continuous SSM state.
The SiLIF neuron reparametrizes AdLIF using S4-style:
- Continuous-domain decay lambdas trained in log domain
- Learnable discretization timestep (log domain)
- Logarithmic reparametrization for gradient stability

Integration path for Icarus + ALS:
- Replace Icarus LIF neurons with SiLIF neurons
- SiLIF state (u, w) maps directly to ALS SSM state s_t
- Graph convolution feeds into I_t (input current)
- Surrogate gradient through spike nonlinearity for BPTT
"""

import torch
import torch.nn as nn
import math


class SiLIF(nn.Module):
    """
    SSM-inspired Leaky Integrate-and-Fire neuron (SiLIF).
    
    AdLIF dynamics reparametrized with SSM-style continuous parameters:
      u_t = alpha * (u_{t-1} - s_{t-1}) + (1-alpha) * (I_t - w_{t-1})
      w_t = beta * w_{t-1} + a * u_{t-1} + b * s_{t-1}
      s_t = H(u_t - theta)
    
    alpha, beta trained via lambda_alpha, lambda_beta in log domain:
      alpha = exp(-exp(lambda_alpha_log) * exp(dt_log))
      beta  = exp(-exp(lambda_beta_log)  * exp(dt_log))
    
    dt (discretization timestep) is learnable via dt_log.
    
    Surrogate gradient: fast sigmoid derivative at spike threshold.
    """
    
    def __init__(self, num_neurons, theta=1.0, dt0=1.0,
                 lambda_min=0.01, lambda_max=5.0,
                 a_min=-1.0, a_max=1.0,
                 b_min=-1.0, b_max=1.0,
                 surrogate_slope=25.0):
        super().__init__()
        self.num_neurons = num_neurons
        self.theta = theta
        self.surrogate_slope = surrogate_slope
        
        # Continuous-domain decay parameters (log domain)
        # lambda > 0, train log(lambda) for stability
        self.lambda_alpha_log = nn.Parameter(
            torch.empty(num_neurons).uniform_(math.log(lambda_min), math.log(lambda_max))
        )
        self.lambda_beta_log = nn.Parameter(
            torch.empty(num_neurons).uniform_(math.log(lambda_min), math.log(lambda_max))
        )
        
        # Learnable discretization timestep (log domain)
        self.dt_log = nn.Parameter(torch.full((num_neurons,), math.log(dt0)))
        
        # Adaptation parameters
        self.a = nn.Parameter(torch.empty(num_neurons).uniform_(a_min, a_max))
        self.b = nn.Parameter(torch.empty(num_neurons).uniform_(b_min, b_max))
        
        # State
        self.register_buffer('u', torch.zeros(num_neurons))
        self.register_buffer('w', torch.zeros(num_neurons))
        self.register_buffer('s', torch.zeros(num_neurons))
        
    def reset_state(self):
        self.u.zero_()
        self.w.zero_()
        self.s.zero_()
        
    def _compute_alpha_beta(self):
        """Compute discrete decay factors from continuous parameters."""
        lambda_alpha = torch.exp(self.lambda_alpha_log)
        lambda_beta = torch.exp(self.lambda_beta_log)
        dt = torch.exp(self.dt_log)
        alpha = torch.exp(-lambda_alpha * dt)
        beta = torch.exp(-lambda_beta * dt)
        return alpha, beta, dt
        
    def _surrogate_gradient(self, u):
        """Fast sigmoid surrogate derivative: d/dx sigmoid(slope * (x - theta))"""
        x = u - self.theta
        sig = torch.sigmoid(self.surrogate_slope * x)
        grad = self.surrogate_slope * sig * (1 - sig)
        return grad
        
    def forward(self, I):
        """
        Forward pass for one timestep.
        I: input current [batch, num_neurons] or [num_neurons]
        Returns: spikes s [batch, num_neurons]
        """
        alpha, beta, dt = self._compute_alpha_beta()
        
        # Clamp a, b to stable range
        a = torch.clamp(self.a, -1.0, 1.0)
        b = torch.clamp(self.b, -1.0, 1.0)
        
        # SiLIF dynamics (Algorithm 1 from paper)
        w_new = beta * self.w + a * self.u + b * self.s
        u_new = alpha * (self.u - self.s) + (1 - alpha) * (I - w_new)
        s_new = (u_new >= self.theta).float()
        
        # Update state
        self.u = u_new
        self.w = w_new
        self.s = s_new
        
        return s_new
        
    def forward_with_surrogate(self, I):
        """
        Forward pass with surrogate gradient for BPTT.
        Uses straight-through estimator: forward uses hard threshold,
        backward uses surrogate gradient.
        """
        alpha, beta, dt = self._compute_alpha_beta()
        
        a = torch.clamp(self.a, -1.0, 1.0)
        b = torch.clamp(self.b, -1.0, 1.0)
        
        w_new = beta * self.w + a * self.u + b * self.s
        u_pre = alpha * (self.u - self.s) + (1 - alpha) * (I - w_new)
        
        # Hard spike for forward
        s_hard = (u_pre >= self.theta).float()
        
        # Surrogate gradient: straight-through estimator
        # Forward: hard threshold; Backward: fast sigmoid derivative
        sg = self._surrogate_gradient(u_pre)
        s_soft = torch.sigmoid(self.surrogate_slope * (u_pre - self.theta))
        # Correct straight-through estimator: hard forward, soft backward
        s = s_soft + (s_hard - s_soft).detach()
        
        # Update state (use hard spike for state, soft for gradient flow)
        self.u = u_pre
        self.w = w_new
        self.s = s_hard
        
        return s


class SiLIFSpikeLayer(nn.Module):
    """
    Wrap SiLIF neuron with graph convolution input.
    This is the integration point between Icarus (spiking) and ALS (GNN).
    
    GraphData -> GNN encoder -> node embeddings z_t -> SiLIF input current I_t
    """
    
    def __init__(self, gnn_encoder, num_neurons, theta=1.0, surrogate_slope=25.0):
        super().__init__()
        self.gnn = gnn_encoder
        self.silif = SiLIF(num_neurons, theta=theta, surrogate_slope=surrogate_slope)
        # Project GNN output to input current dimension
        self.input_proj = nn.Linear(num_neurons, num_neurons)
        
    def reset_state(self):
        self.silif.reset_state()
        
    def forward(self, graph_data):
        """
        graph_data: GraphData with node_features, edge_index, etc.
        Returns: spikes from SiLIF layer
        """
        # GNN encoding: graph -> node embeddings
        z = self.gnn(graph_data)  # [num_nodes, hidden_dim]
        
        # Project to input current
        I = self.input_proj(z)  # [num_nodes, num_neurons]
        
        # SiLIF spiking dynamics
        s = self.silif.forward_with_surrogate(I)
        
        return s


if __name__ == "__main__":
    # Quick smoke test
    import torch
    model = SiLIF(num_neurons=10)
    x = torch.randn(5, 10)
    out = model(x)
    print(f"SiLIF smoke test: input {x.shape} -> output {out.shape}")
    print(f"Spike ratio: {out.mean().item():.4f}")