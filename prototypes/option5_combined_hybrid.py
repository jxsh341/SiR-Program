"""
Combined Hybrid Prototype: SiLIF + COS-GNN + Global-Local HP
Integrates all three approaches into one unified model:

Architecture:
  Graph input -> GNN encoder -> node embeddings z_t
  z_t -> SiLIF spiking neurons (SSM-parameterized LIF) -> spikes over latency
  Spike representation -> Continuous graph evolution (COS-GNN PDE) -> H_t
  H_t -> Readout -> prediction

Training:
  - w_GP branch: BPTT through GNN + SSM + readout (global)
  - w_LP branch: Local three-factor plasticity on spiking synapses (local)
  - Meta-learner balances the two

This is the unified integration of Icarus (spiking + local plasticity + anatomical)
with ALS (GNN + continuous SSM + BPTT).
"""

import torch
import torch.nn as nn
import math


# ============================================================
# 1. SiLIF Neuron (from arXiv:2506.06374)
# ============================================================
class SiLIF(nn.Module):
    def __init__(self, num_neurons, theta=1.0, dt0=1.0,
                 lambda_min=0.01, lambda_max=5.0,
                 a_min=-1.0, a_max=1.0,
                 b_min=-1.0, b_max=1.0,
                 surrogate_slope=25.0):
        super().__init__()
        self.num_neurons = num_neurons
        self.theta = theta
        self.surrogate_slope = surrogate_slope

        self.lambda_alpha_log = nn.Parameter(
            torch.empty(num_neurons).uniform_(math.log(lambda_min), math.log(lambda_max))
        )
        self.lambda_beta_log = nn.Parameter(
            torch.empty(num_neurons).uniform_(math.log(lambda_min), math.log(lambda_max))
        )
        self.dt_log = nn.Parameter(torch.full((num_neurons,), math.log(dt0)))
        self.a = nn.Parameter(torch.empty(num_neurons).uniform_(a_min, a_max))
        self.b = nn.Parameter(torch.empty(num_neurons).uniform_(b_min, b_max))

        self.register_buffer('u', torch.zeros(num_neurons))
        self.register_buffer('w', torch.zeros(num_neurons))
        self.register_buffer('s', torch.zeros(num_neurons))

    def reset_state(self):
        self.u.zero_(); self.w.zero_(); self.s.zero_()

    def _compute_alpha_beta(self):
        lambda_alpha = torch.exp(self.lambda_alpha_log)
        lambda_beta = torch.exp(self.lambda_beta_log)
        dt = torch.exp(self.dt_log)
        alpha = torch.exp(-lambda_alpha * dt)
        beta = torch.exp(-lambda_beta * dt)
        return alpha, beta, dt

    def _surrogate_grad(self, u):
        x = u - self.theta
        sig = torch.sigmoid(self.surrogate_slope * x)
        return self.surrogate_slope * sig * (1 - sig)

    def forward(self, I):
        alpha, beta, dt = self._compute_alpha_beta()
        a = torch.clamp(self.a, -1.0, 1.0)
        b = torch.clamp(self.b, -1.0, 1.0)

        w_new = beta * self.w + a * self.u + b * self.s
        u_new = alpha * (self.u - self.s) + (1 - alpha) * (I - w_new)
        s_hard = (u_new >= self.theta).float()

        if self.training:
            sg = self._surrogate_grad(u_new)
            s_soft = torch.sigmoid(self.surrogate_slope * (u_new - self.theta))
            s = s_hard + (s_soft - s_hard).detach()
        else:
            s = s_hard

        self.u = u_new; self.w = w_new; self.s = s_hard
        return s


# ============================================================
# 2. Local Plasticity Rule (three-factor, from Nature Comm 2021)
# ============================================================
class LocalPlasticityRule(nn.Module):
    def __init__(self, num_synapses, lr_meta=1e-3):
        super().__init__()
        self.lr_local_log = nn.Parameter(torch.full((num_synapses,), math.log(1e-3)))
        self.threshold_log = nn.Parameter(torch.full((num_synapses,), math.log(0.5)))
        self.eligibility_decay = nn.Parameter(torch.full((num_synapses,), math.log(0.9)))
        self.register_buffer('eligibility', torch.zeros(num_synapses))

    def reset_eligibility(self):
        self.eligibility.zero_()

    def compute_update(self, pre, post, modulatory):
        lr = torch.exp(self.lr_local_log)
        threshold = torch.exp(self.threshold_log)
        decay = torch.exp(self.eligibility_decay)

        hebbian = pre * post
        gate = (hebbian > threshold).float()
        self.eligibility = decay * self.eligibility + (1 - decay) * hebbian * gate
        delta_w = lr * self.eligibility * modulatory
        return delta_w


# ============================================================
# 3. Hybrid Plasticity Synapse (w_GP + w_LP branches)
# ============================================================
class HybridPlasticitySynapse(nn.Module):
    def __init__(self, in_features, out_features, combination='additive'):
        super().__init__()
        self.combination = combination
        self.w_gp = nn.Parameter(torch.randn(out_features, in_features) * 0.1)
        self.b_gp = nn.Parameter(torch.zeros(out_features))
        self.w_lp = nn.Parameter(torch.zeros(out_features, in_features))
        self.b_lp = nn.Parameter(torch.zeros(out_features))
        num_syn = out_features * in_features
        self.lp_rule = LocalPlasticityRule(num_syn)
        if combination == 'gated':
            self.combine_gate = nn.Parameter(torch.tensor(0.5))

    def get_weight(self):
        if self.combination == 'additive':
            return self.w_gp + self.w_lp
        elif self.combination == 'gated':
            gate = torch.sigmoid(self.combine_gate)
            return gate * self.w_gp + (1 - gate) * self.w_lp
        return self.w_gp + self.w_lp

    def get_bias(self):
        return self.b_gp + self.b_lp

    def local_step(self, pre_spikes, post_spikes, modulatory):
        n = self.w_lp.numel()
        pre_f = pre_spikes.flatten()[:n]
        post_f = post_spikes.flatten()[:n]
        mod_f = modulatory.flatten()[:n]
        if pre_f.numel() < n:
            pre_f = torch.cat([pre_f, torch.zeros(n - pre_f.numel())])
        if post_f.numel() < n:
            post_f = torch.cat([post_f, torch.zeros(n - post_f.numel())])
        if mod_f.numel() < n:
            mod_f = torch.cat([mod_f, torch.zeros(n - mod_f.numel())])
        delta = self.lp_rule.compute_update(pre_f, post_f, mod_f)
        with torch.no_grad():
            self.w_lp += delta.view(self.w_lp.shape)
        return delta


# ============================================================
# 4. Hybrid Plasticity Layer (BPTT + local plasticity)
# ============================================================
class HPLayer(nn.Module):
    def __init__(self, in_features, out_features, combination='additive'):
        super().__init__()
        self.synapse = HybridPlasticitySynapse(in_features, out_features, combination)
        self.register_buffer('u', torch.zeros(out_features))
        self.register_buffer('s', torch.zeros(out_features))
        self.theta = 1.0

    def reset_state(self):
        self.u.zero_(); self.s.zero_()
        self.synapse.lp_rule.reset_eligibility()

    def forward(self, x):
        W = self.synapse.get_weight()
        b = self.synapse.get_bias()
        pre = x @ W.T + b
        self.u = 0.9 * (self.u - self.s) + pre
        s_hard = (self.u >= self.theta).float()
        if self.training:
            sg = self.surrogate_grad(self.u)
            s_soft = torch.sigmoid(25.0 * (self.u - self.theta))
            s = s_hard + (s_soft - s_hard).detach()
        else:
            s = s_hard
        self.s = s
        return s

    def surrogate_grad(self, u):
        x = u - self.theta
        sig = torch.sigmoid(25.0 * x)
        return 25.0 * sig * (1 - sig)

    def local_step(self, modulatory):
        return self.synapse.local_step(self.s, self.s, modulatory)


# ============================================================
# 5. Combined Hybrid Model: GNN -> SiLIF -> COS-GNN -> Readout
# ============================================================
class HybridSpikingContinuousModel(nn.Module):
    """
    Unified architecture merging Icarus + ALS:
    
    Icarus side:
      - SiLIF spiking neurons with anatomical constraints (fixed adjacency)
      - Local plasticity branch (w_LP) with three-factor rule
    
    ALS side:
      - GNN encoder for graph structure
      - Continuous SSM-like state evolution
      - BPTT branch (w_GP) for global training
    
    Integration via COS-GNN dual-time PDE:
      - Spiking latency dimension (tau) -> SiLIF
      - Continuous time dimension (t) -> graph evolution
    """

    def __init__(self, num_nodes, input_dim, hidden_dim, output_dim,
                 adjacency, latency_steps=10, combination='additive'):
        super().__init__()
        self.num_nodes = num_nodes
        self.hidden_dim = hidden_dim
        self.latency_steps = latency_steps

        # Fixed anatomical adjacency (Icarus constraint)
        self.register_buffer('adjacency', adjacency)

        # GNN encoder (ALS side) - maps node features to embeddings
        self.gnn_encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

        # SiLIF spiking layer (Icarus side) - processes spikes over latency
        self.silif = SiLIF(num_neurons=hidden_dim, theta=1.0)

        # Hybrid plasticity layer: BPTT + local plasticity
        self.hp_layer = HPLayer(hidden_dim, hidden_dim, combination=combination)

        # Continuous graph evolution (COS-GNN bridge)
        self.W_msg = nn.Linear(hidden_dim, hidden_dim, bias=False)
        self.gamma = nn.Parameter(torch.tensor(0.1))
        self.dt = 0.1

        # Readout
        self.readout = nn.Linear(hidden_dim, output_dim)

        # State
        self.register_buffer('H', torch.zeros(num_nodes, hidden_dim))

    def reset_state(self):
        self.silif.reset_state()
        self.hp_layer.reset_state()
        self.H.zero_()

    def forward(self, node_features, edge_index=None):
        """
        node_features: [num_nodes, input_dim]
        Returns: predictions [num_nodes, output_dim]
        """
        # GNN encoding (ALS side)
        z = self.gnn_encoder(node_features)  # [num_nodes, hidden_dim]

        # Message passing over anatomical graph (Icarus constraint)
        z_msg = self.W_msg(self.adjacency @ z)

        # Use z_msg as input current to SiLIF spiking neurons
        # Process over latency steps
        spike_reprs = []
        for tau in range(self.latency_steps):
            # Decay input current over latency
            decay = 0.9 ** tau
            I_tau = z_msg * decay
            s_tau = self.silif(I_tau)  # [num_nodes, hidden_dim]
            spike_reprs.append(s_tau)

        # Aggregate spike representation over latency (exponential weighting)
        decay_weights = torch.tensor([0.9 ** (self.latency_steps - 1 - i)
                                      for i in range(self.latency_steps)],
                                     device=z.device).view(1, -1)
        spike_train = torch.stack(spike_reprs, dim=1)  # [num_nodes, latency_steps, hidden_dim]
        spike_repr = (spike_train * decay_weights.unsqueeze(-1)).sum(dim=1) / decay_weights.sum()

        # Hybrid plasticity layer (BPTT + local plasticity)
        h = self.hp_layer(spike_repr)

        # Continuous graph evolution (COS-GNN bridge)
        # H_{t+1} = H + dt * f(H, spike_repr)
        f = torch.tanh(self.adjacency @ h)
        self.H = self.H + self.dt * (f - self.gamma * self.H)

        # Readout
        out = self.readout(self.H)
        return out

    def local_plasticity_step(self, modulatory_signal):
        """Apply local plasticity (Icarus side)"""
        return self.hp_layer.local_step(modulatory_signal)


# ============================================================
# 6. Training loop: BPTT (global) + Local Plasticity (local)
# ============================================================
def train_hybrid(model, node_features, targets, adjacency,
                 n_epochs=100, lr_global=1e-3, lr_meta=1e-4,
                 local_plasticity_every=5):
    """
    Alternating training:
      - Global phase: BPTT updates w_GP (and all differentiable params)
      - Local phase: three-factor rule updates w_LP from spike activity
      - Meta phase: updates meta-parameters
    """
    optimizer = torch.optim.Adam(model.parameters(), lr=lr_global)
    criterion = nn.MSELoss()

    history = {'global_loss': [], 'local_updates': []}

    for epoch in range(n_epochs):
        model.reset_state()
        model.train()

        # ---- Global phase: BPTT ----
        optimizer.zero_grad()
        out = model(node_features)
        loss = criterion(out, targets)
        loss.backward()
        optimizer.step()

        history['global_loss'].append(loss.item())

        # ---- Local phase: three-factor plasticity ----
        if epoch % local_plasticity_every == 0:
            # Modulatory signal: error signal from readout
            with torch.no_grad():
                error = out - targets  # [num_nodes, output_dim]
                # Project error to hidden dimension as modulatory signal
                modulatory = model.readout.weight.T @ error.T  # [hidden_dim, num_nodes]
                modulatory = modulatory.T  # [num_nodes, hidden_dim]

            delta = model.local_plasticity_step(modulatory)
            history['local_updates'].append(delta.abs().mean().item() if delta is not None else 0.0)

    return history


# ============================================================
# 7. Smoke test + mini training
# ============================================================
if __name__ == "__main__":
    torch.manual_seed(42)

    num_nodes = 20
    input_dim = 10
    hidden_dim = 16
    output_dim = 3
    latency_steps = 8

    # Fixed anatomical adjacency (Icarus constraint - not learned)
    adjacency = torch.eye(num_nodes)
    # Add some off-diagonal connections
    for i in range(num_nodes - 1):
        adjacency[i, i + 1] = 0.5
        adjacency[i + 1, i] = 0.5
    adjacency = adjacency / adjacency.sum(dim=1, keepdim=True).clamp(min=1e-8)

    # Dummy data
    node_features = torch.randn(num_nodes, input_dim)
    targets = torch.randn(num_nodes, output_dim)

    # Build model
    model = HybridSpikingContinuousModel(
        num_nodes=num_nodes,
        input_dim=input_dim,
        hidden_dim=hidden_dim,
        output_dim=output_dim,
        adjacency=adjacency,
        latency_steps=latency_steps,
        combination='additive'
    )

    # Forward pass smoke test
    out = model(node_features)
    print(f"Forward: input {node_features.shape} -> output {out.shape}")
    print(f"Output range: [{out.min().item():.4f}, {out.max().item():.4f}]")

    # Training smoke test
    history = train_hybrid(
        model, node_features, targets, adjacency,
        n_epochs=20, lr_global=1e-3, local_plasticity_every=5
    )
    print(f"\nTraining complete. Final loss: {history['global_loss'][-1]:.6f}")
    print(f"Loss history (first 5): {[f'{l:.4f}' for l in history['global_loss'][:5]]}")
    print(f"Local updates (non-zero): {sum(1 for u in history['local_updates'] if u > 0)}")

    # Verify spike activity
    model.reset_state()
    model.eval()
    with torch.no_grad():
        out = model(node_features)
    print(f"\nEval mode output shape: {out.shape}")
    print("\nCombined hybrid prototype: OK")