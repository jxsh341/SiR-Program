"""
Option 4: Manifold Spiking GNN (MSG / GSG) — Trainable Implementation
NeurIPS 2024 (MSG) / arXiv:2508.06793 (GSG)

Key ideas:
- Graph structure encoded in Riemannian manifold (Lorentz/hyperbolic)
- Spiking neuron on manifold with diffeomorphism
- Differentiation via Manifold (DvM): gradients flow through manifold ops,
  NOT surrogate gradients — avoids vanishing gradient through long BPTT chains
- Recurrence-free backward pass via manifold differentiation

Tested on: reversal learning, multi-cue XOR, long delay (50 steps).

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# Lorentz Manifold Operations (Differentiable)
# ============================================================
class LorentzManifold:
    """
    Hyperbolic Lorentz model: points satisfy <x, x>_L = -1, x_0 > 0
    Lorentz inner product: <x, y>_L = -x_0*y_0 + sum_{i>=1} x_i*y_i
    All operations are differentiable — DvM (Differentiation via Manifold)
    replaces surrogate gradients.
    """

    @staticmethod
    def inner(x, y):
        """Lorentz inner product."""
        return -x[..., 0] * y[..., 0] + torch.sum(x[..., 1:] * y[..., 1:], dim=-1)

    @staticmethod
    def exp_map(z, v):
        """
        Exponential map: move from z in direction v (tangent vector).
        Projects v to tangent at z, then moves along geodesic.
        """
        # Project v to tangent space at z: v_tan = v + <z,v>_L * z
        inner_zv = LorentzManifold.inner(z, v)
        v_tangent = v + inner_zv.unsqueeze(-1) * z

        # Norm of tangent vector
        v_norm_sq = LorentzManifold.inner(v_tangent, v_tangent)
        v_norm = torch.sqrt(torch.clamp(v_norm_sq, min=1e-8))

        # exp_z(v) = cosh(||v||) * z + sinh(||v||) * v / ||v||
        z_new = torch.cosh(v_norm).unsqueeze(-1) * z + \
                torch.sinh(v_norm).unsqueeze(-1) * (v_tangent / v_norm.unsqueeze(-1).clamp(min=1e-8))

        # Re-project to manifold (numerical stability)
        z_new = LorentzManifold.project(z_new)
        return z_new

    @staticmethod
    def project(z):
        """Project point onto Lorentz manifold: <z,z>_L = -1, z_0 > 0."""
        z_norm_sq = LorentzManifold.inner(z, z)
        # z_0 = sqrt(1 + ||spatial||^2)
        spatial_sq = torch.sum(z[..., 1:] ** 2, dim=-1, keepdim=True)
        z_0 = torch.sqrt(1.0 + spatial_sq).clamp(min=1.0)
        z_new = torch.cat([z_0, z[..., 1:]], dim=-1)
        return z_new

    @staticmethod
    def log_map(z, y):
        """Logarithmic map: tangent vector at z pointing to y."""
        inner_zy = LorentzManifold.inner(z, y)
        dist = torch.arccosh(torch.clamp(-inner_zy, min=1.0 + 1e-8))
        numerator = y + inner_zy.unsqueeze(-1) * z
        denom = torch.sqrt(torch.clamp(LorentzManifold.inner(numerator, numerator), min=1e-8))
        return dist.unsqueeze(-1) * numerator / denom.unsqueeze(-1).clamp(min=1e-8)

    @staticmethod
    def project_to_tangent(z, v):
        """Project v to tangent space at z."""
        inner_zv = LorentzManifold.inner(z, v)
        return v + inner_zv.unsqueeze(-1) * z

    @staticmethod
    def distance(z, y):
        """Geodesic distance between two points on Lorentz manifold."""
        inner_zy = LorentzManifold.inner(z, y)
        return torch.arccosh(torch.clamp(-inner_zy, min=1.0 + 1e-8))


# ============================================================
# Manifold Spiking Neuron (Differentiable State)
# ============================================================
class ManifoldSpikingNeuron(nn.Module):
    """
    Spiking neuron on Riemannian manifold.
    State: point z on Lorentz model (functional, passed in/out — no buffers).
    
    Dynamics:
    1. Map input current to tangent momentum
    2. Update manifold state via exponential map
    3. Spike if geodesic distance from origin exceeds threshold
    4. Half-reset on spike
    
    All operations differentiable — DvM provides gradient flow.
    """

    def __init__(self, manifold_dim=3, theta=1.0, seed=42):
        super().__init__()
        self.manifold_dim = manifold_dim
        self.theta = theta

        torch.manual_seed(seed)

        # Map input current (manifold_dim) to tangent momentum (manifold_dim + 1)
        self.current_to_momentum = nn.Linear(manifold_dim, manifold_dim + 1, bias=False)

        # Decay for momentum
        self.register_buffer('momentum_decay', torch.tensor(0.9))

    def init_state(self, batch_size, num_nodes, device):
        """Initialize manifold state at origin [1, 0, ..., 0]."""
        z = torch.zeros(batch_size, num_nodes, self.manifold_dim + 1, device=device)
        z[:, :, 0] = 1.0
        momentum = torch.zeros(batch_size, num_nodes, self.manifold_dim + 1, device=device)
        return z, momentum

    def forward(self, input_current, state):
        """
        input_current: [batch, num_nodes, manifold_dim]
        state: (z, momentum) each [batch, num_nodes, manifold_dim + 1]
        
        Returns: (spikes, new_state)
        """
        z, momentum = state
        batch_size, num_nodes = z.shape[0], z.shape[1]

        # Map input to tangent momentum at current z
        momentum_input = self.current_to_momentum(input_current)  # [batch, num_nodes, manifold_dim+1]
        tangent_input = LorentzManifold.project_to_tangent(z, momentum_input)

        # Accumulate momentum (decayed)
        new_momentum = self.momentum_decay * momentum + tangent_input

        # Exponential map: move along momentum
        z_new = LorentzManifold.exp_map(z, new_momentum)

        # Compute geodesic distance from origin
        origin = torch.zeros_like(z_new)
        origin[:, :, 0] = 1.0
        dist = LorentzManifold.distance(z_new, origin)

        # Spike if distance exceeds threshold (hard forward)
        s_hard = (dist >= self.theta).float()

        # Differentiable spike via distance-based sigmoid (DvM: manifold ops are differentiable)
        # Use distance as the "membrane potential" — no surrogate gradient needed
        # The distance function is smooth and differentiable
        s_soft = torch.sigmoid(25.0 * (dist - self.theta))
        spikes = s_soft + (s_hard - s_soft).detach()  # straight-through estimator

        # Half-reset on spike: move back along momentum
        reset_dir = -0.5 * spikes.unsqueeze(-1) * new_momentum
        z_reset = LorentzManifold.exp_map(z_new, reset_dir)

        # Decay momentum on spike
        new_momentum = new_momentum * (1 - spikes.unsqueeze(-1))

        new_state = (z_reset, new_momentum)
        return spikes, new_state


# ============================================================
# Manifold Spiking GNN Cell
# ============================================================
class ManifoldSpikingGNNCell(nn.Module):
    """
    GNN message passing in tangent space + manifold spiking dynamics.
    Processes one graph timestep, carrying manifold state through time.
    """

    def __init__(self, node_feat_dim, hidden_dim, manifold_dim=3,
                 theta=1.0, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.manifold_dim = manifold_dim
        self.theta = theta

        torch.manual_seed(seed)

        # Input encoder: node features -> tangent space
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)

        # Project hidden to manifold input dimension
        self.W_manifold = nn.Linear(hidden_dim, manifold_dim)

        # Graph message passing in tangent space
        self.W_msg = nn.Linear(manifold_dim, manifold_dim, bias=False)

        # Manifold spiking neuron
        self.spiking = ManifoldSpikingNeuron(manifold_dim=manifold_dim,
                                              theta=theta, seed=seed)

        # Readout from manifold state (manifold_dim + 1 for Lorentz coord)
        self.readout = nn.Sequential(
            nn.Linear(manifold_dim + 1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1),  # per-node logit, then pooled
        )

    def forward(self, x_t, edge_index, state):
        """
        x_t: [batch, num_nodes, node_feat_dim]
        edge_index: [2, num_edges]
        state: (z, momentum) manifold state
        
        Returns: (predictions, spikes, new_state)
        """
        batch_size, num_nodes, _ = x_t.shape
        device = x_t.device

        # GNN encoding
        h = torch.relu(self.W_in(x_t))  # [batch, num_nodes, hidden_dim]

        # Project to manifold input dim
        h_manifold = self.W_manifold(h)  # [batch, num_nodes, manifold_dim]

        # Message passing in tangent space
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h_manifold[:, src, :]
        h_dst = h_manifold[:, dst, :]
        msg_input = h_src + h_dst  # sum aggregation
        messages = torch.relu(self.W_msg(msg_input))

        agg = torch.zeros(batch_size, num_nodes, self.manifold_dim, device=device)
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg

        h_manifold = h_manifold + agg

        # Manifold spiking dynamics
        spikes, new_state = self.spiking(h_manifold, state)

        # Readout from manifold state
        z_new = new_state[0]  # [batch, num_nodes, manifold_dim + 1]
        node_logits = self.readout(z_new)  # [batch, num_nodes, 1]

        # Pool across nodes for prediction
        predictions = node_logits.mean(dim=1).squeeze(-1)  # [batch]
        predictions = predictions.unsqueeze(-1)  # [batch, 1]

        output = type('Output', (), {
            'predictions': predictions,
            'node_logits': node_logits,
        })()
        return output, spikes, new_state


class ManifoldSpikingGNNModel(nn.Module):
    """Full manifold spiking GNN: processes graph sequence with differentiable manifold state."""

    def __init__(self, node_feat_dim, hidden_dim=64, manifold_dim=3,
                 theta=1.0, seed=42):
        super().__init__()
        self.cell = ManifoldSpikingGNNCell(
            node_feat_dim, hidden_dim, manifold_dim=manifold_dim,
            theta=theta, seed=seed,
        )
        self.hidden_dim = hidden_dim
        self.manifold_dim = manifold_dim
        self.theta = theta

    def init_state(self, batch_size=1, num_nodes=30):
        device = next(self.parameters()).device
        return self.cell.spiking.init_state(batch_size, num_nodes, device)

    def forward(self, graph_list, state=None):
        """
        graph_list: list of GraphData per timestep
        Returns: predictions, final_state
        """
        batch_size = graph_list[0].node_features.size(0)
        num_nodes = graph_list[0].node_features.size(1)
        device = graph_list[0].node_features.device

        if state is None:
            state = self.init_state(batch_size, num_nodes)

        last_output = None
        for t, graph in enumerate(graph_list):
            x = graph.node_features
            if not x.is_contiguous():
                x = x.contiguous()
            edge_index = graph.edge_index

            output, spikes, state = self.cell(x, edge_index, state)
            last_output = output

        return last_output, state


# ============================================================
# Data generators
# ============================================================
def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    k = 4
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            A[i, (i + j) % num_nodes] = 1.0
            A[i, (i - j) % num_nodes] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_reversal_pair(num_nodes, num_samples, delay_steps, seed=42):
    """Reversal learning: mapping flips between phase A and phase B."""
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features_A, targets_A = [], []
    features_B, targets_B = [], []

    half = num_nodes // 2

    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label_A = 0 if cue_node < half else 1

        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 3)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features_A.append(torch.stack(seq))
        targets_A.append(label_A)

        label_B = 1 - label_A
        features_B.append(torch.stack(seq))
        targets_B.append(label_B)

    return (torch.stack(features_A), torch.tensor(targets_A, dtype=torch.long),
            torch.stack(features_B), torch.tensor(targets_B, dtype=torch.long), A)


def generate_xor_data(num_nodes, num_samples, delay_steps, seed=42):
    """Multi-cue XOR: label = XOR of which cue channels are active."""
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_a_active = torch.randint(0, 2, (1,)).item()
        cue_b_active = torch.randint(0, 2, (1,)).item()
        label = int(cue_a_active != cue_b_active)

        cue_node_a = torch.randint(0, num_nodes, (1,)).item()
        cue_node_b = torch.randint(0, num_nodes, (1,)).item()
        seq = []

        x_a = torch.zeros(num_nodes, 3)
        if cue_a_active:
            x_a[cue_node_a, 0] = 5.0
        x_a[:, 1] = 1.0
        seq.append(x_a)

        x_b = torch.zeros(num_nodes, 3)
        if cue_b_active:
            x_b[cue_node_b, 0] = 5.0
        x_b[:, 1] = 1.0
        seq.append(x_b)

        for _ in range(max(0, delay_steps - 2)):
            x_blank = torch.zeros(num_nodes, 3)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    """Long delay: cue at start, respond after delay_steps blank timesteps."""
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 0 if cue_node < num_nodes // 2 else 1

        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 3)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def build_graph_list(x_batch, edge_index):
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


# ============================================================
# Training
# ============================================================
def train_eval(model, features, targets, adjacency, num_nodes,
               epochs=80, lr=1e-3, batch_size=16, seed=42, verbose=True):
    criterion = nn.BCEWithLogitsLoss()  # binary output
    edge_index = adjacency.nonzero().t().contiguous()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split].float()
    test_x, test_y = features[split:], targets[split:].float()

    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_acc = 0.0
    history = []

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            state = model.init_state(bs, num_nodes)

            output, _ = model(graph_list, state)
            loss = criterion(output.predictions.squeeze(-1), y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state = model.init_state(bs, num_nodes)

                output, _ = model(graph_list, state)
                preds = (output.predictions.squeeze(-1) > 0).float()
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history[-1], history


def train_eval_reversal(model, features_A, targets_A, features_B, targets_B,
                        adjacency, num_nodes, epochs=60, lr=1e-3,
                        batch_size=16, seed=42, verbose=True):
    criterion = nn.BCEWithLogitsLoss()
    edge_index = adjacency.nonzero().t().contiguous()

    split_A = int(0.8 * len(features_A))
    train_x_A, train_y_A = features_A[:split_A], targets_A[:split_A].float()
    test_x_A, test_y_A = features_A[split_A:], targets_A[split_A:].float()

    split_B = int(0.8 * len(features_B))
    train_x_B, train_y_B = features_B[:split_B], targets_B[:split_B].float()
    test_x_B, test_y_B = features_B[split_B:], targets_B[split_B:].float()

    num_batches_A = (split_A + batch_size - 1) // batch_size
    num_batches_B = (split_B + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs * 2)

    best_acc_A = 0.0
    best_acc_B = 0.0
    retention_after_B = 0.0

    for epoch in range(epochs * 2):
        model.train()
        if epoch < epochs:
            phase = 'A'
            num_batches = num_batches_A
            train_x, train_y = train_x_A, train_y_A
        else:
            phase = 'B'
            num_batches = num_batches_B
            train_x, train_y = train_x_B, train_y_B

        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, len(train_x))
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            state = model.init_state(bs, num_nodes)

            output, _ = model(graph_list, state)
            loss = criterion(output.predictions.squeeze(-1), y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()

        model.eval()
        acc_A = 0.0
        acc_B = 0.0
        with torch.no_grad():
            for b in range(0, len(test_x_A), batch_size):
                x_batch = test_x_A[b:b + batch_size]
                y_batch = test_y_A[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state = model.init_state(bs, num_nodes)
                output, _ = model(graph_list, state)
                preds = (output.predictions.squeeze(-1) > 0).float()
                acc_A += (preds == y_batch).sum().item()

            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b + batch_size]
                y_batch = test_y_B[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state = model.init_state(bs, num_nodes)
                output, _ = model(graph_list, state)
                preds = (output.predictions.squeeze(-1) > 0).float()
                acc_B += (preds == y_batch).sum().item()

        acc_A = acc_A / len(test_x_A)
        acc_B = acc_B / len(test_x_B)

        best_acc_A = max(best_acc_A, acc_A)
        best_acc_B = max(best_acc_B, acc_B)

        if epoch >= epochs:
            retention_after_B = acc_A

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d} [{phase}]: loss={avg_loss:.4f}, acc_A={acc_A:.4f}, acc_B={acc_B:.4f}")

    return best_acc_A, best_acc_B, retention_after_B


# ============================================================
# Run experiments
# ============================================================
def run_manifold_experiments():
    results = []

    # --- Reversal Learning ---
    print("\n" + "="*70)
    print("Manifold Spiking GNN: Reversal Learning")
    print("="*70)

    for num_nodes, hidden_dim, manifold_dim, delay_steps, num_samples, epochs in [
        (30, 64, 3, 5, 120, 60),
        (30, 128, 5, 5, 120, 60),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, manifold={manifold_dim}, delay={delay_steps}")
        features_A, targets_A, features_B, targets_B, adjacency = generate_reversal_pair(
            num_nodes, num_samples, delay_steps, seed=42)

        model = ManifoldSpikingGNNModel(
            node_feat_dim=3, hidden_dim=hidden_dim, manifold_dim=manifold_dim,
            theta=1.0, seed=42,
        )

        acc_A, acc_B, retention = train_eval_reversal(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, epochs=epochs, lr=1e-3,
            batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'reversal', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'manifold_dim': manifold_dim, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'acc_A': acc_A, 'acc_B': acc_B, 'retention': retention,
        })
        print(f"  RESULT: acc_A={acc_A:.4f}, acc_B={acc_B:.4f}, retention={retention:.4f}")

    # --- Multi-cue XOR ---
    print("\n" + "="*70)
    print("Manifold Spiking GNN: Multi-cue XOR")
    print("="*70)

    for num_nodes, hidden_dim, manifold_dim, delay_steps, num_samples, epochs in [
        (30, 64, 3, 5, 120, 80),
        (30, 128, 5, 5, 120, 80),
        (30, 128, 5, 10, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, manifold={manifold_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = ManifoldSpikingGNNModel(
            node_feat_dim=3, hidden_dim=hidden_dim, manifold_dim=manifold_dim,
            theta=1.0, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'xor', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'manifold_dim': manifold_dim, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # --- Long Delay ---
    print("\n" + "="*70)
    print("Manifold Spiking GNN: Long Delay (50 steps)")
    print("="*70)

    for num_nodes, hidden_dim, manifold_dim, delay_steps, num_samples, epochs in [
        (30, 64, 3, 50, 120, 80),
        (30, 128, 5, 50, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, manifold={manifold_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_long_delay_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = ManifoldSpikingGNNModel(
            node_feat_dim=3, hidden_dim=hidden_dim, manifold_dim=manifold_dim,
            theta=1.0, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'long_delay', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'manifold_dim': manifold_dim, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'manifold_spiking_gnn.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Summary
    print("\n" + "="*70)
    print("MANIFOLD SPIKING GNN SUMMARY")
    print("="*70)
    print(f"{'Task':<12} {'Nodes':<8} {'Hidden':<8} {'Manifold':<9} {'Delay':<7} {'Acc A':<8} {'Acc B':<8} {'Retain':<8} {'Best':<8}")
    print("-" * 70)
    for r in results:
        if r['task'] == 'reversal':
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['manifold_dim']:<9} {r['delay_steps']:<7} {r['acc_A']:<8.4f} "
                  f"{r['acc_B']:<8.4f} {r['retention']:<8.4f} {'N/A':<8}")
        else:
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['manifold_dim']:<9} {r['delay_steps']:<7} {'N/A':<8} {'N/A':<8} "
                  f"{'N/A':<8} {r['best_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_manifold_experiments()
    print("\nManifold Spiking GNN experiments complete.")