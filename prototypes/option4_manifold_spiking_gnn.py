"""
Option 4: MSG / GSG Manifold Spiking GNN
NeurIPS 2024 - Spiking Graph Neural Network on Riemannian Manifolds (MSG)
arXiv:2508.06793 - Geometry-Aware Spiking GNN (GSG)

Key ideas:
- Graph structure encoded in Riemannian manifold (hyperbolic, hyperspherical)
- Spiking neuron on manifold with diffeomorphism
- Differentiation via Manifold (DvM): replaces BPTT/surrogate gradients
- Recurrence-free backward pass via manifold differentiation
- Spike trains + manifold representations forwarded in parallel

Integration for Icarus + ALS:
- Icarus anatomical constraints -> manifold geometry (fixed connectome = manifold structure)
- ALS GNN -> manifold-valued GNN encoder
- Spiking neurons live on manifold; gradients flow via DvM not BPTT
- Local plasticity can operate in tangent space of manifold

This is a sketch/prototype of the manifold spiking concept.
"""

import torch
import torch.nn as nn
import math


class LorentzManifold:
    """
    Hyperbolic Lorentz model: points satisfy <x, x>_L = -1, x_0 > 0
    Lorentz inner product: <x, y>_L = -x_0*y_0 + sum_{i>=1} x_i*y_i
    """
    
    @staticmethod
    def inner(x, y):
        """Lorentz inner product."""
        return -x[..., 0] * y[..., 0] + torch.sum(x[..., 1:] * y[..., 1:], dim=-1)
    
    @staticmethod
    def exp_map(z, v):
        """Exponential map: move from z in direction v (tangent vector)."""
        # v must be tangent: <z, v>_L = 0
        v_norm_sq = LorentzManifold.inner(v, v)
        v_norm = torch.sqrt(torch.clamp(v_norm_sq, min=1e-8))
        
        # Project v to tangent space at z
        inner_zv = LorentzManifold.inner(z, v)
        v_tangent = v + inner_zv.unsqueeze(-1) * z
        
        v_norm = torch.sqrt(torch.clamp(LorentzManifold.inner(v_tangent, v_tangent), min=1e-8))
        
        # exp_z(v) = cosh(||v||) * z + sinh(||v||) * v / ||v||
        return torch.cosh(v_norm).unsqueeze(-1) * z + torch.sinh(v_norm).unsqueeze(-1) * (v_tangent / v_norm.unsqueeze(-1))
    
    @staticmethod
    def log_map(z, y):
        """Logarithmic map: tangent vector at z pointing to y."""
        inner_zy = LorentzManifold.inner(z, y)
        # d_L(z, y) = arcosh(-<z,y>_L)
        dist = torch.arccosh(torch.clamp(-inner_zy, min=1.0 + 1e-8))
        # log_z(y) = d * (y + <z,y>_L * z) / ||y + <z,y>_L * z||
        numerator = y + inner_zy.unsqueeze(-1) * z
        denom = torch.sqrt(torch.clamp(LorentzManifold.inner(numerator, numerator), min=1e-8))
        return dist.unsqueeze(-1) * numerator / denom.unsqueeze(-1)
    
    @staticmethod
    def project_to_tangent(z, v):
        """Project v to tangent space at z."""
        inner_zv = LorentzManifold.inner(z, v)
        return v + inner_zv.unsqueeze(-1) * z


class ManifoldSpikingNeuron(nn.Module):
    """
    Spiking neuron on Riemannian manifold (Lorentz/hyperbolic).
    
    Instead of Heaviside step + surrogate gradient, uses:
    - Membrane potential on manifold (point z on Lorentz model)
    - Spike generated when geodesic distance from origin exceeds threshold
    - Differentiation via Manifold (DvM): gradients flow through manifold operations
    
    This avoids surrogate gradients entirely - the manifold path is differentiable.
    """
    
    def __init__(self, num_neurons, manifold_dim=3, theta=1.0):
        super().__init__()
        self.num_neurons = num_neurons
        self.manifold_dim = manifold_dim  # dimension of tangent space
        self.theta = theta
        
        # Manifold state: point on Lorentz model (dim = manifold_dim + 1)
        # Initialize at origin: [1, 0, 0, ...]
        self.register_buffer('z', torch.zeros(num_neurons, manifold_dim + 1))
        self.z[:, 0] = 1.0  # time component = 1 at origin
        
        # Momentum (tangent vector) - accumulates input current
        self.register_buffer('momentum', torch.zeros(num_neurons, manifold_dim + 1))
        
        # Trainable: how input current maps to tangent momentum
        self.current_to_momentum = nn.Linear(manifold_dim, manifold_dim + 1, bias=False)
        
    def reset_state(self):
        self.z.zero_()
        self.z[:, 0] = 1.0
        self.momentum.zero_()
        
    def _geodesic_distance_from_origin(self, z):
        """Lorentz distance from origin [1, 0, ..., 0]."""
        origin = torch.zeros_like(z)
        origin[:, 0] = 1.0
        inner_zo = LorentzManifold.inner(z, origin)
        return torch.arccosh(torch.clamp(-inner_zo, min=1.0 + 1e-8))
        
    def forward(self, input_current):
        """
        input_current: [num_neurons, manifold_dim] - graph-conv encoded current
        
        1. Map input current to tangent momentum
        2. Update manifold state via exponential map
        3. Spike if geodesic distance > theta
        4. Reset on spike (half-reset)
        
        Returns: spikes [num_neurons]
        """
        # Map input to tangent space momentum
        # Project input to tangent space at current z
        tangent_input = LorentzManifold.project_to_tangent(
            self.z, 
            self.current_to_momentum(input_current)
        )
        
        # Accumulate momentum
        self.momentum = 0.9 * self.momentum + tangent_input
        
        # Exponential map: move along momentum
        z_new = LorentzManifold.exp_map(self.z, self.momentum)
        
        # Compute geodesic distance from origin
        dist = self._geodesic_distance_from_origin(z_new)
        
        # Spike if distance exceeds threshold
        s = (dist >= self.theta).float()
        
        # Half-reset on spike (like C-SiLIF)
        # z_reset = exp_z(-0.5 * s * momentum)  -- move back halfway
        reset_dir = -0.5 * s.unsqueeze(-1) * self.momentum
        z_reset = LorentzManifold.exp_map(z_new, reset_dir)
        
        # Update state
        self.z = z_reset
        self.momentum = self.momentum * (1 - s.unsqueeze(-1))  # decay momentum on spike
        
        return s


class ManifoldSpikingGNN(nn.Module):
    """
    Manifold-valued Spiking GNN (MSG-style).
    
    Graph structure -> Riemannian manifold embedding
    Node features live on manifold; spiking dynamics on manifold
    
    Integration for Icarus + ALS:
    - Fixed anatomical graph -> fixed manifold structure (hyperbolic for hierarchical)
    - GNN message passing in tangent space
    - Spiking neurons on manifold
    - DvM replaces BPTT (gradients via manifold differentiation)
    """
    
    def __init__(self, num_nodes, input_dim, hidden_dim, manifold_dim=3, 
                 adjacency=None, theta=1.0):
        super().__init__()
        self.num_nodes = num_nodes
        self.hidden_dim = hidden_dim
        self.manifold_dim = manifold_dim
        
        # Input encoder: project node features to manifold tangent space
        self.input_encoder = nn.Linear(input_dim, manifold_dim)
        
        # Graph convolution in tangent space
        self.W_msg = nn.Linear(manifold_dim, manifold_dim, bias=False)
        
        # Manifold spiking neurons (one per node)
        self.spiking_neuron = ManifoldSpikingNeuron(
            num_neurons=num_nodes,
            manifold_dim=manifold_dim,
            theta=theta
        )
        
        # Readout from manifold to prediction
        self.readout = nn.Linear(manifold_dim + 1, 1)
        
        # Fixed adjacency (anatomical constraint from Icarus)
        if adjacency is not None:
            self.register_buffer('adjacency', adjacency)
        else:
            self.register_buffer('adjacency', torch.eye(num_nodes))
            
    def reset_state(self):
        self.spiking_neuron.reset_state()
        
    def forward(self, node_features):
        """
        node_features: [num_nodes, input_dim]
        Returns: spikes [num_nodes], manifold states [num_nodes, manifold_dim+1]
        """
        # Encode input to tangent space
        h = self.input_encoder(node_features)  # [num_nodes, manifold_dim]
        
        # Graph convolution (message passing in tangent space)
        h_msg = self.W_msg(self.adjacency @ h)
        
        # Manifold spiking dynamics
        spikes = self.spiking_neuron(h_msg)
        
        # Readout from manifold state
        out = self.readout(self.spiking_neuron.z)  # [num_nodes, 1]
        
        return spikes, out, self.spiking_neuron.z


if __name__ == "__main__":
    # Smoke test
    num_nodes = 20
    input_dim = 10
    hidden_dim = 8
    
    # Dummy adjacency (anatomical constraint)
    A = torch.eye(num_nodes)
    
    model = ManifoldSpikingGNN(
        num_nodes=num_nodes,
        input_dim=input_dim,
        hidden_dim=hidden_dim,
        manifold_dim=3,
        adjacency=A,
        theta=1.0
    )
    
    x = torch.randn(num_nodes, input_dim)
    spikes, out, z = model(x)
    print(f"Manifold Spiking GNN smoke test:")
    print(f"  Input: {x.shape}")
    print(f"  Spikes: {spikes.shape}, spike ratio: {spikes.mean().item():.4f}")
    print(f"  Output: {out.shape}")
    print(f"  Manifold state: {z.shape}")