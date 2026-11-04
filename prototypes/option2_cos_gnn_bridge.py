"""
Option 2: COS-GNN Bridge (Continuous Spiking Graph Neural Networks)
arXiv:2404.01897 - COS-GNN: Continuous Spiking Graph Neural Networks

Unifies SNNs + CGNNs via PDE framework:
- SNNs propagate in latency dimension tau (spike time steps)
- CGNNs propagate in continuous time dimension t (ODE)
- Dual-time propagation: u_{t}^{tau} depends on both

First-order COS-GNN (Proposition 4.1):
  u_T^N = 2 * integral_0^{T-1} f( integral_0^N g(u_y^x, x) dx ) dy
          + integral_{T-1}^T f( integral_0^N g(u_y^x, x) dx ) dy

Where:
  g = SNN dynamics (spike generation over latency)
  f = CGNN dynamics (continuous graph evolution)

Implementation approach for Icarus + ALS:
- Icarus spiking neurons = g (latency dimension tau)
- ALS SSM/GNN = f (continuous time dimension t)
- GNN encoder produces z_t at each continuous time step
- SiLIF/LIF neurons process spikes over latency N at each t
- Output = integrated spike representation fed to CGNN ODE

This directly addresses: "how to combine spiking dynamics with continuous SSM state"
"""

import torch
import torch.nn as nn
import math


class SpikingLatencyEncoder(nn.Module):
    """
    SNN component: processes spikes over latency dimension tau.
    Produces spike representation at each continuous time step t.
    
    First-order spike representation (from COS-GNN paper):
      H(t) = sum_{tau=1}^{N} lambda^{N-tau} * s_tau^t / sum_{tau=1}^{N} lambda^{N-tau}
    
    Where s_tau^t is the binary spike at latency tau and time t.
    """
    
    def __init__(self, num_neurons, latency_steps=10, lambda_decay=0.9, theta=1.0):
        super().__init__()
        self.num_neurons = num_neurons
        self.latency_steps = latency_steps
        self.lambda_decay = lambda_decay
        self.theta = theta
        
        # Exponential decay weights for spike representation
        self.register_buffer('decay_weights', 
            torch.tensor([lambda_decay ** (latency_steps - 1 - i) 
                         for i in range(latency_steps)]))
        
        # Simple LIF dynamics for spiking
        self.register_buffer('u', torch.zeros(num_neurons))
        self.register_buffer('s', torch.zeros(num_neurons))
        
    def reset_state(self):
        self.u.zero_()
        self.s.zero_()
        
    def forward(self, input_current):
        """
        input_current: [num_neurons, latency_steps] or [batch, num_neurons, latency_steps]
        Returns: spike representation [num_neurons] (aggregated over latency)
        """
        # Expand decay weights
        dw = self.decay_weights.view(1, -1)  # [1, latency_steps]
        
        # Generate spikes over latency steps
        # input_current: [..., latency_steps]
        spikes = []
        u = self.u.clone()
        s = self.s.clone()
        
        for tau in range(self.latency_steps):
            I_tau = input_current[..., tau] if input_current.dim() > 1 else input_current
            u = 0.9 * (u - s) + I_tau  # Simple LIF decay
            s_tau = (u >= self.theta).float()
            spikes.append(s_tau)
            s = s_tau
            
        # Stack spikes: [..., latency_steps, num_neurons]
        spike_train = torch.stack(spikes, dim=-1)  # [..., latency_steps]
        
        # Compute weighted spike representation
        # H(t) = sum_{tau} lambda^{N-tau} * s_tau / sum_{tau} lambda^{N-tau}
        weighted_sum = (spike_train * dw).sum(dim=-1)  # [...]
        norm = dw.sum()
        spike_repr = weighted_sum / norm  # [...]
        
        # Update state
        self.u = u
        self.s = s
        
        return spike_repr


class ContinuousGraphEvolution(nn.Module):
    """
    CGNN component: continuous-time graph evolution (ODE-like).
    
    Simple discretization: H_{t+1} = H_t + dt * f(H_t, t)
    where f = graph convolution + nonlinear coupling.
    
    This replaces ALS's SSM with a continuous ODE-style update
    that can receive input from the spiking latency encoder.
    """
    
    def __init__(self, num_nodes, hidden_dim, adjacency, dt=0.1):
        super().__init__()
        self.num_nodes = num_nodes
        self.hidden_dim = hidden_dim
        self.dt = dt
        
        # Graph convolution weights
        self.W_gcn = nn.Linear(hidden_dim, hidden_dim, bias=False)
        
        # Coupling function f (learnable)
        self.coupling = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, hidden_dim)
        )
        
        # Damping terms (from GraphCON paper)
        self.gamma = nn.Parameter(torch.tensor(0.1))
        self.alpha = nn.Parameter(torch.tensor(0.05))
        
        # Fixed adjacency (normalized)
        self.register_buffer('adj_norm', self._normalize_adjacency(adjacency))
        
    def _normalize_adjacency(self, A):
        """Symmetric normalization: D^{-1/2} A D^{-1/2}"""
        deg = A.sum(dim=1)
        deg_inv_sqrt = torch.pow(deg, -0.5)
        deg_inv_sqrt[torch.isinf(deg_inv_sqrt)] = 0
        D = torch.diag(deg_inv_sqrt)
        return D @ A @ D
        
    def forward(self, H, spike_input, t):
        """
        H: [num_nodes, hidden_dim] current node states
        spike_input: [num_nodes, hidden_dim] from spiking latency encoder
        t: continuous time scalar
        Returns: H_next [num_nodes, hidden_dim]
        """
        # Graph convolution
        H_gcn = self.W_gcn(self.adj_norm @ H)
        
        # Coupling: combine graph state with spike input
        coupled = torch.cat([H_gcn, spike_input], dim=-1)
        f = self.coupling(coupled)
        
        # Continuous evolution: H_{t+1} = H_t + dt * (f - gamma*H - alpha*Y)
        # Simplified: H_next = H + dt * f
        H_next = H + self.dt * f
        
        return H_next


class COS_GNN_Bridge(nn.Module):
    """
    Full COS-GNN bridge: dual-time SNN + CGNN.
    
    Architecture:
      graph_input -> GNN encoder -> z_t (continuous time embedding)
      z_t -> SpikingLatencyEncoder (latency dimension tau) -> spike_repr
      spike_repr + H_t -> ContinuousGraphEvolution -> H_{t+1}
      H_T -> readout head -> prediction
    
    This is the direct integration of Icarus spiking + ALS continuous SSM.
    """
    
    def __init__(self, gnn_encoder, num_nodes, hidden_dim, adjacency,
                 latency_steps=10, dt=0.1, theta=1.0):
        super().__init__()
        self.gnn = gnn_encoder
        self.spiking_encoder = SpikingLatencyEncoder(
            num_neurons=hidden_dim, 
            latency_steps=latency_steps,
            theta=theta
        )
        self.graph_evolution = ContinuousGraphEvolution(
            num_nodes=num_nodes,
            hidden_dim=hidden_dim,
            adjacency=adjacency,
            dt=dt
        )
        self.readout = nn.Linear(hidden_dim, 1)
        
    def reset_state(self):
        self.spiking_encoder.reset_state()
        
    def forward(self, graph_sequence):
        """
        graph_sequence: list of GraphData, one per continuous time step t
        Returns: final prediction
        """
        H = None
        
        for t, graph_data in enumerate(graph_sequence):
            # GNN encoding at time t
            z_t = self.gnn(graph_data)  # [num_nodes, hidden_dim]
            
            # Project to spiking encoder input dimension
            # Create input current for each latency step from z_t
            # (Simple approach: repeat z_t across latency with decay)
            latency_input = z_t.unsqueeze(-1).repeat(1, 1, self.spiking_encoder.latency_steps)
            
            # Spiking latency encoding
            spike_repr = self.spiking_encoder(latency_input)  # [num_nodes, hidden_dim]
            
            # Continuous graph evolution
            if H is None:
                H = z_t.clone()
            H = self.graph_evolution(H, spike_repr, t)
            
        # Readout
        out = self.readout(H)  # [num_nodes, 1]
        return out


if __name__ == "__main__":
    # Smoke test with dummy graph
    num_nodes = 20
    hidden_dim = 16
    
    # Dummy GNN encoder (takes node features, returns embeddings)
    gnn = nn.Linear(hidden_dim, hidden_dim)
    
    # Dummy adjacency
    A = torch.eye(num_nodes)
    
    model = COS_GNN_Bridge(
        gnn_encoder=gnn,
        num_nodes=num_nodes,
        hidden_dim=hidden_dim,
        adjacency=A,
        latency_steps=5,
        dt=0.1
    )
    
    # Dummy graph sequence (3 time steps) - just tensors
    graph_seq = [torch.randn(num_nodes, hidden_dim) for _ in range(3)]
    
    out = model(graph_seq)
    print(f"COS-GNN smoke test: output shape {out.shape}")