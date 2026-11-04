"""
Combined Hybrid Prototype v2: SiLIF + COS-GNN + Global-Local HP
Fixed version: functional state passing for proper BPTT through recurrent spiking dynamics.

Architecture:
  Graph input -> GNN encoder -> node embeddings z_t
  z_t -> SiLIF spiking neurons (SSM-parameterized LIF) -> spikes over latency
  Spike representation -> Continuous graph evolution (COS-GNN PDE) -> H_t
  H_t -> Readout -> prediction

Training:
  - w_GP branch: BPTT through GNN + SSM + readout (global)
  - w_LP branch: Local three-factor plasticity on spiking synapses (local)
"""

import torch
import torch.nn as nn
import math


# ============================================================
# 1. SiLIF Neuron (functional state, from arXiv:2506.06374)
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

    def reset_state(self, batch_size=1, device=None):
        device = device or next(self.parameters()).device
        return (
            torch.zeros(batch_size, self.num_neurons, device=device),
            torch.zeros(batch_size, self.num_neurons, device=device),
            torch.zeros(batch_size, self.num_neurons, device=device),
        )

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

    def forward(self, I, state):
        """
        Functional forward.
        I: [batch, num_neurons] input current
        state: tuple (u, w, s) each [batch, num_neurons]
        Returns: (s_out, new_state) where new_state = (u_new, w_new, s_hard)
        """
        u, w, s = state
        alpha, beta, dt = self._compute_alpha_beta()
        a = torch.clamp(self.a, -1.0, 1.0)
        b = torch.clamp(self.b, -1.0, 1.0)

        w_new = beta * w + a * u + b * s
        u_new = alpha * (u - s) + (1 - alpha) * (I - w_new)
        s_hard = (u_new >= self.theta).float()

        if self.training:
            s_soft = torch.sigmoid(self.surrogate_slope * (u_new - self.theta))
            s_out = s_hard + (s_soft - s_hard).detach()
        else:
            s_out = s_hard

        new_state = (u_new, w_new, s_hard)
        return s_out, new_state


# ============================================================
# 2. Local Plasticity Rule (three-factor, from Nature Comm 2021)
# ============================================================
class LocalPlasticityRule(nn.Module):
    def __init__(self, num_synapses, lr_meta=1e-3):
        super().__init__()
        self.lr_local_log = nn.Parameter(torch.full((num_synapses,), math.log(1e-3)))
        self.threshold_log = nn.Parameter(torch.full((num_synapses,), math.log(0.5)))
        self.eligibility_decay = nn.Parameter(torch.full((num_synapses,), math.log(0.9)))

    def reset_eligibility(self, batch_size=1, device=None):
        device = device or next(self.parameters()).device
        n = self.lr_local_log.numel()
        return torch.zeros(batch_size, n, device=device)

    def compute_update(self, pre, post, modulatory, eligibility):
        """
        pre, post, modulatory: [batch, num_synapses]
        eligibility: [batch, num_synapses]
        Returns: (delta_w, new_eligibility)
        """
        lr = torch.exp(self.lr_local_log)
        threshold = torch.exp(self.threshold_log)
        decay = torch.exp(self.eligibility_decay)

        hebbian = pre * post
        gate = (hebbian > threshold).float()
        new_eligibility = decay * eligibility + (1 - decay) * hebbian * gate
        delta_w = lr * new_eligibility * modulatory
        return delta_w, new_eligibility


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

    def local_step(self, pre_spikes, post_spikes, modulatory, eligibility):
        """
        Apply local plasticity update.
        Returns: (delta_w, new_eligibility)
        """
        n = self.w_lp.numel()
        pre_f = pre_spikes.flatten(start_dim=1)[:, :n]
        post_f = post_spikes.flatten(start_dim=1)[:, :n]
        mod_f = modulatory.flatten(start_dim=1)[:, :n]

        if pre_f.shape[1] < n:
            pre_f = torch.cat([pre_f, torch.zeros(pre_f.shape[0], n - pre_f.shape[1])], dim=1)
        if post_f.shape[1] < n:
            post_f = torch.cat([post_f, torch.zeros(post_f.shape[0], n - post_f.shape[1])], dim=1)
        if mod_f.shape[1] < n:
            mod_f = torch.cat([mod_f, torch.zeros(mod_f.shape[0], n - mod_f.shape[1])], dim=1)

        delta, new_elig = self.lp_rule.compute_update(pre_f, post_f, mod_f, eligibility)
        # Aggregate delta across batch dimension (mean) before applying to shared w_lp
        delta_mean = delta.mean(dim=0)
        with torch.no_grad():
            self.w_lp += delta_mean.view(self.w_lp.shape)
        return delta_mean, new_elig


# ============================================================
# 4. Hybrid Plasticity Layer (BPTT + local plasticity)
# ============================================================
class HPLayer(nn.Module):
    def __init__(self, in_features, out_features, combination='additive'):
        super().__init__()
        self.synapse = HybridPlasticitySynapse(in_features, out_features, combination)
        self.theta = 1.0

    def reset_state(self, batch_size=1, device=None):
        device = device or next(self.parameters()).device
        out_features = self.synapse.w_gp.shape[0]
        return (
            torch.zeros(batch_size, out_features, device=device),
            torch.zeros(batch_size, out_features, device=device),
        )

    def surrogate_grad(self, u):
        x = u - self.theta
        sig = torch.sigmoid(25.0 * x)
        return 25.0 * sig * (1 - sig)

    def forward(self, x, state):
        """
        Functional forward.
        x: [batch, in_features]
        state: (u, s) each [batch, out_features]
        Returns: (s_out, new_state)
        """
        u, s = state
        W = self.synapse.get_weight()
        b = self.synapse.get_bias()
        pre = x @ W.T + b
        u_new = 0.9 * (u - s) + pre
        s_hard = (u_new >= self.theta).float()

        if self.training:
            s_soft = torch.sigmoid(25.0 * (u_new - self.theta))
            # Correct straight-through estimator: hard forward, soft backward
            s_out = s_soft + (s_hard - s_soft).detach()
        else:
            s_out = s_hard

        new_state = (u_new, s_hard)
        return s_out, new_state

    def local_step(self, pre_spikes, post_spikes, modulatory, eligibility):
        return self.synapse.local_step(pre_spikes, post_spikes, modulatory, eligibility)


# ============================================================
# 5. Combined Hybrid Model (functional state)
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

        self.register_buffer('adjacency', adjacency)

        # GNN encoder (ALS side)
        self.gnn_encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

        # SiLIF spiking layer (Icarus side)
        self.silif = SiLIF(num_neurons=hidden_dim, theta=1.0)

        # Hybrid plasticity layer
        self.hp_layer = HPLayer(hidden_dim, hidden_dim, combination=combination)

        # Continuous graph evolution (COS-GNN bridge)
        self.W_msg = nn.Linear(hidden_dim, hidden_dim, bias=False)
        self.gamma = nn.Parameter(torch.tensor(0.1))
        self.spike_coupling = nn.Parameter(torch.tensor(0.5))
        self.dt = 0.1

        # Readout
        self.readout = nn.Linear(hidden_dim, output_dim)

    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        # SiLIF and HPLayer process batch_size * num_nodes independent neuron groups
        silif_batch = batch_size * self.num_nodes
        silif_state = self.silif.reset_state(silif_batch, device)
        hp_state = self.hp_layer.reset_state(silif_batch, device)
        H = torch.zeros(batch_size, self.num_nodes, self.hidden_dim, device=device)
        elig = self.hp_layer.synapse.lp_rule.reset_eligibility(silif_batch, device)
        return silif_state, hp_state, H, elig

    def forward(self, node_features, state=None):
        """
        node_features: [batch, num_nodes, input_dim]
        state: optional tuple (silif_state, hp_state, H, elig)
        Returns: (out, new_state)
        """
        batch_size = node_features.shape[0]

        if state is None:
            silif_state, hp_state, H, elig = self.init_state(batch_size)
        else:
            silif_state, hp_state, H, elig = state

        # GNN encoding (ALS side)
        z = self.gnn_encoder(node_features)  # [batch, num_nodes, hidden_dim]

        # Message passing over anatomical graph (Icarus constraint)
        # z: [batch, num_nodes, hidden_dim], adjacency: [num_nodes, num_nodes]
        # z_msg[b] = adjacency @ z[b] for each batch element
        z_msg = torch.einsum('ij,bjh->bih', self.adjacency, z)
        z_msg = self.W_msg(z_msg)

        # Process over latency steps with SiLIF
        # z_msg: [batch, num_nodes, hidden_dim]
        # Reshape to [batch * num_nodes, hidden_dim] for SiLIF (16 neurons per node)
        b, n, d = z_msg.shape
        z_msg_flat = z_msg.reshape(b * n, d)

        spike_reprs = []
        for tau in range(self.latency_steps):
            decay = 0.9 ** tau
            I_tau = z_msg_flat * decay
            s_tau, silif_state = self.silif(I_tau, silif_state)
            spike_reprs.append(s_tau)

        # Aggregate spike representation over latency
        decay_weights = torch.tensor(
            [0.9 ** (self.latency_steps - 1 - i) for i in range(self.latency_steps)],
            device=z.device
        ).view(1, 1, -1)
        spike_train = torch.stack(spike_reprs, dim=1)  # [batch*num_nodes, latency_steps, hidden_dim]
        spike_train_t = spike_train.transpose(1, 2)  # [batch*num_nodes, hidden_dim, latency_steps]
        spike_repr_flat = (spike_train_t * decay_weights).sum(dim=-1) / decay_weights.sum()

        # Reshape back to [batch, num_nodes, hidden_dim]
        spike_repr = spike_repr_flat.reshape(b, n, d)

        # Hybrid plasticity layer (process each node independently)
        # Flatten to [batch * num_nodes, hidden_dim] for HPLayer
        spike_repr_flat2 = spike_repr.reshape(b * n, d)
        h_flat, hp_state = self.hp_layer(spike_repr_flat2, hp_state)
        h = h_flat.reshape(b, n, d)

        # Continuous graph evolution (COS-GNN bridge)
        # f = tanh(adjacency @ H) for each batch element
        f_graph = torch.einsum('ij,bjh->bih', self.adjacency, H)
        f = torch.tanh(f_graph)
        # Couple spiking output h into continuous evolution
        H_new = H + self.dt * (f + self.spike_coupling * h - self.gamma * H)

        # Readout
        out = self.readout(H_new)  # [batch, num_nodes, output_dim]

        new_state = (silif_state, hp_state, H_new, elig)
        return out, new_state

    def local_plasticity_step(self, modulatory_signal, state):
        """Apply local plasticity (Icarus side)"""
        silif_state, hp_state, H, elig = state
        u, s = hp_state
        # modulatory_signal: [batch, num_nodes, hidden_dim]
        # Flatten to [batch * num_nodes, hidden_dim] to match eligibility
        b, n, d = modulatory_signal.shape
        modulatory_flat = modulatory_signal.reshape(b * n, d)
        delta, new_elig = self.hp_layer.local_step(s, s, modulatory_flat, elig)
        new_state = (silif_state, hp_state, H, new_elig)
        return delta, new_state


# ============================================================
# 6. Training loop: BPTT (global) + Local Plasticity (local)
# ============================================================
def train_hybrid(model, node_features, targets, adjacency,
                 n_epochs=100, lr_global=1e-3, local_plasticity_every=5):
    """
    Alternating training:
      - Global phase: BPTT updates w_GP (and all differentiable params)
      - Local phase: three-factor rule updates w_LP from spike activity
    """
    optimizer = torch.optim.Adam(model.parameters(), lr=lr_global)
    criterion = nn.MSELoss()

    history = {'global_loss': [], 'local_updates': []}

    batch_size = node_features.shape[0]

    for epoch in range(n_epochs):
        model.train()

        # ---- Global phase: BPTT ----
        optimizer.zero_grad()
        state = model.init_state(batch_size)
        out, new_state = model(node_features, state)
        loss = criterion(out, targets)
        loss.backward()
        optimizer.step()

        history['global_loss'].append(loss.item())

        # ---- Local phase: three-factor plasticity ----
        if epoch % local_plasticity_every == 0:
            with torch.no_grad():
                error = out - targets  # [batch, num_nodes, output_dim]
                modulatory = error @ model.readout.weight  # [batch, num_nodes, hidden_dim]

            delta, new_state = model.local_plasticity_step(modulatory, new_state)
            history['local_updates'].append(
                delta.abs().mean().item() if delta is not None else 0.0
            )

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
    batch_size = 4

    # Fixed anatomical adjacency (Icarus constraint)
    adjacency = torch.eye(num_nodes)
    for i in range(num_nodes - 1):
        adjacency[i, i + 1] = 0.5
        adjacency[i + 1, i] = 0.5
    adjacency = adjacency / adjacency.sum(dim=1, keepdim=True).clamp(min=1e-8)

    # Dummy data
    node_features = torch.randn(batch_size, num_nodes, input_dim)
    targets = torch.randn(batch_size, num_nodes, output_dim)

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
    state = model.init_state(batch_size)
    out, new_state = model(node_features, state)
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
    model.eval()
    with torch.no_grad():
        state = model.init_state(batch_size)
        out, _ = model(node_features, state)
    print(f"\nEval mode output shape: {out.shape}")
    print("\nCombined hybrid prototype v2: OK")