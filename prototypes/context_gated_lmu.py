"""
Context-Gated Hybrid + LMU Memory Cell
Combines:
- Context-gated networks: two independent sub-networks per mapping + context gate (solved reversal learning)
- LMU memory cell: Legendre Memory Unit for working memory across long delays

Tested on: multi-cue XOR, long delay (50 steps), reversal learning.

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys
from scipy.linalg import expm

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# LMU Cell: Legendre Memory Unit
# ============================================================
class LMUCell(nn.Module):
    """
    Legendre Memory Unit cell.
    
    Maintains a memory vector M of dimension d (order) that represents
    a sliding window of the input history using Legendre polynomials.
    
    Continuous-time: dM/dt = A*M + B*u(t)
    Discretized: M[t] = Ad * M[t-1] + Bd * u[t]
    
    A and B are fixed (derived from Legendre polynomials), not learned.
    """

    def __init__(self, order, input_dim, theta=1.0, dt=0.1, seed=42):
        super().__init__()
        self.order = order
        self.input_dim = input_dim
        self.theta = theta
        self.dt = dt

        torch.manual_seed(seed)

        # Build continuous-time LMU matrices
        A_cont = self._make_A(order, theta)  # [order, order]
        B_cont = self._make_B(order, theta)  # [order, 1]

        # Discretize using matrix exponential (zero-order hold)
        # Ad = expm(A * dt)
        # Bd = A^{-1} @ (Ad - I) @ B  (if A invertible)
        A_np = A_cont.numpy()
        Ad_np = expm(A_np * dt)
        Ad = torch.tensor(Ad_np, dtype=torch.float32)

        # Compute Bd using the integral form
        # Bd = integral_0^dt expm(A*s) ds @ B
        # Approximate: Bd ≈ dt * expm(A * dt/2) @ B  (midpoint rule)
        A_half_np = expm(A_np * dt / 2)
        Bd_np = dt * A_half_np @ B_cont.numpy()
        Bd = torch.tensor(Bd_np, dtype=torch.float32).squeeze(-1)  # [order]

        self.register_buffer('A', Ad)      # [order, order]
        self.register_buffer('B', Bd)      # [order]

        # Input projection: input_dim -> order
        self.W_input = nn.Linear(input_dim, order)

        # Output projection: order -> input_dim
        self.W_out = nn.Linear(order, input_dim)

    def _make_A(self, order, theta):
        """Build the A matrix for LMU (continuous-time)."""
        A = torch.zeros(order, order)
        for i in range(order):
            for j in range(order):
                if i == j:
                    A[i, j] = -(2 * i + 1) / (2 * theta)
                elif i > j:
                    A[i, j] = (2 * i + 1) / theta
                else:
                    A[i, j] = 0.0
        return A

    def _make_B(self, order, theta):
        """Build the B matrix for LMU (continuous-time)."""
        B = torch.zeros(order, 1)
        for i in range(order):
            B[i, 0] = ((-1) ** i) * (2 * i + 1) / theta
        return B

    def forward(self, u, memory):
        """
        u: [batch, input_dim] — input at current timestep
        memory: [batch, order] — memory state M[t-1]
        
        Returns: (output, new_memory)
        """
        # Project input to order dimension
        u_proj = self.W_input(u)  # [batch, order]

        # LMU update: M[t] = Ad * M[t-1] + Bd * u[t]
        # memory: [batch, order], A: [order, order]
        # memory @ A.T: [batch, order]
        # u_proj * B: [batch, order] (B broadcasted)
        new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)

        # Readout from memory
        output = self.W_out(new_memory)  # [batch, input_dim]

        return output, new_memory

    def init_state(self, batch_size=1, device=None):
        device = device or self.A.device
        return torch.zeros(batch_size, self.order, device=device)


# ============================================================
# Context-Gated LMU Sub-Network
# ============================================================
class ContextGatedLMUSubNetwork(nn.Module):
    """Single sub-network: GNN encoder -> LMU cell -> readout."""

    def __init__(self, node_feat_dim, hidden_dim, lmu_order, lmu_theta,
                 num_classes, threshold=0.5, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order
        self.num_classes = num_classes

        torch.manual_seed(seed)

        # GNN encoder
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # Project graph repr -> LMU input
        self.W_to_lmu = nn.Linear(hidden_dim, hidden_dim)

        # LMU cell (state dimension = hidden_dim)
        self.lmu = LMUCell(
            order=lmu_order, input_dim=hidden_dim,
            theta=lmu_theta, dt=0.1, seed=seed,
        )

        # Readout from LMU memory
        self.readout = nn.Sequential(
            nn.Linear(lmu_order, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        return self.lmu.init_state(batch_size, device)

    def forward(self, graph, memory=None):
        """
        graph: GraphData for one timestep
        memory: [batch, lmu_order] — LMU memory state
        
        Returns: (output, new_memory)
        """
        batch_size = graph.node_features.size(0)
        num_nodes = graph.node_features.size(1)
        device = graph.node_features.device

        if memory is None:
            memory = self.init_state(batch_size)

        x = graph.node_features
        if not x.is_contiguous():
            x = x.contiguous()
        edge_index = graph.edge_index

        # Node-level encoding
        h = torch.relu(self.W_in(x))  # [batch, num_nodes, hidden_dim]

        # Message passing (vectorized over batch)
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))  # [batch, num_edges, hidden_dim]

        # Vectorized aggregation: agg[b, i] = sum of messages[b, e] for all edges where dst[e] == i
        num_edges = dst.size(0)
        batch_idx = torch.arange(batch_size, device=device).unsqueeze(1).expand(-1, num_edges)  # [batch, num_edges]
        flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)  # [batch*num_edges]
        flat_messages = messages.reshape(-1, self.hidden_dim)  # [batch*num_edges, hidden_dim]
        agg_flat = torch.zeros(batch_size * num_nodes, self.hidden_dim, device=device)
        agg_flat.index_add_(0, flat_dst, flat_messages)
        agg = agg_flat.reshape(batch_size, num_nodes, self.hidden_dim)

        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg

        h = h + agg
        graph_repr = h.mean(dim=1)  # [batch, hidden_dim]

        # Project to LMU input
        lmu_input = self.W_to_lmu(graph_repr)  # [batch, hidden_dim]

        # LMU update
        lmu_output, new_memory = self.lmu(lmu_input, memory)

        # Readout from LMU memory
        predictions = self.readout(new_memory)  # [batch, num_classes]

        output = type('Output', (), {
            'predictions': predictions,
            'memory': new_memory,
            'lmu_output': lmu_output,
        })()
        return output, new_memory


# ============================================================
# Context-Gated LMU Hybrid Model
# ============================================================
class ContextGatedLMUHybrid(nn.Module):
    """
    Two independent ContextGatedLMUSubNetworks (one per mapping) + context gate.
    
    Network A: trained on mapping A (context=1.0), frozen during phase B
    Network B: trained on mapping B (context=0.0), frozen during phase A
    Context gate: learns to select network based on context channel value
    
    Each sub-network has an LMU cell for working memory.
    """

    def __init__(self, node_feat_dim=4, hidden_dim=128, lmu_order=16,
                 lmu_theta=1.0, num_classes=2, threshold=0.5, seed=42):
        super().__init__()

        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order
        self.num_classes = num_classes

        # Two independent sub-networks
        self.net_A = ContextGatedLMUSubNetwork(
            node_feat_dim, hidden_dim, lmu_order, lmu_theta,
            num_classes, threshold=threshold, seed=seed,
        )
        self.net_B = ContextGatedLMUSubNetwork(
            node_feat_dim, hidden_dim, lmu_order, lmu_theta,
            num_classes, threshold=threshold, seed=seed + 1,
        )

        # Context gate: learns to select network based on context channel
        self.context_gate = nn.Sequential(
            nn.Linear(1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
            nn.Softmax(dim=-1),
        )

    def freeze_net_A(self):
        for p in self.net_A.parameters():
            p.requires_grad = False

    def unfreeze_net_A(self):
        for p in self.net_A.parameters():
            p.requires_grad = True

    def freeze_net_B(self):
        for p in self.net_B.parameters():
            p.requires_grad = False

    def unfreeze_net_B(self):
        for p in self.net_B.parameters():
            p.requires_grad = True

    def init_state(self, batch_size=1):
        """Initialize LMU memory states for both sub-networks."""
        device = next(self.parameters()).device
        memory_A = self.net_A.init_state(batch_size)
        memory_B = self.net_B.init_state(batch_size)
        return (memory_A, memory_B)

    def forward(self, graph_list, context_val=1.0, active_network=None,
                memory_A=None, memory_B=None):
        """
        graph_list: list of GraphData per timestep
        context_val: 1.0 for mapping A, 0.0 for mapping B
        active_network: 'A', 'B', or None (use learned context gate)
        Returns: predictions, new_memories
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if memory_A is None:
            memory_A = self.net_A.init_state(batch_size)
        if memory_B is None:
            memory_B = self.net_B.init_state(batch_size)

        # Process ALL timesteps, carrying LMU memory through time
        last_out_A = None
        last_out_B = None
        for t, graph in enumerate(graph_list):
            out_A, memory_A = self.net_A(graph, memory_A)
            out_B, memory_B = self.net_B(graph, memory_B)
            last_out_A = out_A
            last_out_B = out_B

        pred_A = last_out_A.predictions
        pred_B = last_out_B.predictions

        # Context gate selection
        if active_network == 'A':
            gate_A = torch.ones(batch_size, 1, device=device)
            gate_B = torch.zeros(batch_size, 1, device=device)
        elif active_network == 'B':
            gate_A = torch.zeros(batch_size, 1, device=device)
            gate_B = torch.ones(batch_size, 1, device=device)
        else:
            context_tensor = torch.full((batch_size, 1), context_val, device=device)
            gates = self.context_gate(context_tensor)
            gate_A = gates[:, 0:1]
            gate_B = gates[:, 1:2]

        predictions = gate_A * pred_A + gate_B * pred_B

        output = type('Output', (), {
            'predictions': predictions,
            'gate_A': gate_A,
            'gate_B': gate_B,
            'pred_A': pred_A,
            'pred_B': pred_B,
            'memory_A': memory_A,
            'memory_B': memory_B,
        })()
        return output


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

        x_a = torch.zeros(num_nodes, 4)
        if cue_a_active:
            x_a[cue_node_a, 0] = 5.0
        x_a[:, 1] = 1.0  # context
        seq.append(x_a)

        x_b = torch.zeros(num_nodes, 4)
        if cue_b_active:
            x_b[cue_node_b, 0] = 5.0
        x_b[:, 1] = 1.0
        seq.append(x_b)

        for _ in range(max(0, delay_steps - 2)):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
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
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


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
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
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


def build_graph_list(x_batch, edge_index):
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


# ============================================================
# Training / evaluation
# ============================================================
def train_eval(model, features, targets, adjacency, num_nodes,
               epochs=100, lr=1e-3, batch_size=16, seed=42, verbose=True):
    """Standard single-task training (XOR or long delay)."""
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]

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
            memory_A = model.net_A.init_state(bs)
            memory_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=1.0, active_network=None,
                          memory_A=memory_A, memory_B=memory_B)
            loss = criterion(output.predictions, y_batch)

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
                memory_A = model.net_A.init_state(bs)
                memory_B = model.net_B.init_state(bs)

                output = model(graph_list, context_val=1.0, active_network=None,
                              memory_A=memory_A, memory_B=memory_B)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history[-1], history


def train_eval_reversal(model, features_A, targets_A, features_B, targets_B,
                        adjacency, num_nodes, epochs=60, lr=1e-3,
                        batch_size=16, seed=42, verbose=True):
    """Reversal learning: train on A then B, measure retention of A."""
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()

    split_A = int(0.8 * len(features_A))
    train_x_A, train_y_A = features_A[:split_A], targets_A[:split_A]
    test_x_A, test_y_A = features_A[split_A:], targets_A[split_A:]

    split_B = int(0.8 * len(features_B))
    train_x_B, train_y_B = features_B[:split_B], targets_B[:split_B]
    test_x_B, test_y_B = features_B[split_B:], targets_B[split_B:]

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
            model.freeze_net_B()
            model.unfreeze_net_A()
            num_batches = num_batches_A
            train_x, train_y = train_x_A, train_y_A
        else:
            phase = 'B'
            model.freeze_net_A()
            model.unfreeze_net_B()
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
            memory_A = model.net_A.init_state(bs)
            memory_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=1.0 if phase == 'A' else 0.0,
                          active_network=phase, memory_A=memory_A, memory_B=memory_B)
            loss = criterion(output.predictions, y_batch)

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
                memory_A = model.net_A.init_state(bs)
                memory_B = model.net_B.init_state(bs)
                output = model(graph_list, context_val=1.0, active_network='A',
                              memory_A=memory_A, memory_B=memory_B)
                preds = output.predictions.argmax(dim=1)
                acc_A += (preds == y_batch).sum().item()

            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b + batch_size]
                y_batch = test_y_B[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                memory_A = model.net_A.init_state(bs)
                memory_B = model.net_B.init_state(bs)
                output = model(graph_list, context_val=0.0, active_network='B',
                              memory_A=memory_A, memory_B=memory_B)
                preds = output.predictions.argmax(dim=1)
                acc_B += (preds == y_batch).sum().item()

        acc_A = acc_A / len(test_x_A)
        acc_B = acc_B / len(test_x_B)

        best_acc_A = max(best_acc_A, acc_A)
        best_acc_B = max(best_acc_B, acc_B)

        if epoch >= epochs:
            retention_after_B = acc_A

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d} [{phase}]: loss={avg_loss:.4f}, acc_A={acc_A:.4f}, acc_B={acc_B:.4f}")

    return best_acc_A, best_acc_B, retention_after_B


# ============================================================
# Run experiments
# ============================================================
def run_lmu_experiments():
    results = []

    # --- Reversal Learning (verify LMU preserves this) ---
    print("\n" + "="*70)
    print("Context-Gated LMU: Reversal Learning")
    print("="*70)

    for num_nodes, hidden_dim, lmu_order, delay_steps, num_samples, epochs in [
        (30, 128, 16, 5, 120, 60),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, lmu_order={lmu_order}, delay={delay_steps}")
        features_A, targets_A, features_B, targets_B, adjacency = generate_reversal_pair(
            num_nodes, num_samples, delay_steps, seed=42)

        model = ContextGatedLMUHybrid(
            node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
            lmu_theta=1.0, num_classes=2, seed=42,
        )

        acc_A, acc_B, retention = train_eval_reversal(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, epochs=epochs, lr=1e-3,
            batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'reversal', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'lmu_order': lmu_order, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'acc_A': acc_A, 'acc_B': acc_B, 'retention': retention,
        })
        print(f"  RESULT: acc_A={acc_A:.4f}, acc_B={acc_B:.4f}, retention={retention:.4f}")

    # --- Multi-cue XOR ---
    print("\n" + "="*70)
    print("Context-Gated LMU: Multi-cue XOR")
    print("="*70)

    for num_nodes, hidden_dim, lmu_order, delay_steps, num_samples, epochs in [
        (30, 128, 16, 5, 120, 100),
        (30, 256, 32, 5, 120, 100),
        (30, 256, 32, 10, 120, 100),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, lmu_order={lmu_order}, delay={delay_steps}")
        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = ContextGatedLMUHybrid(
            node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
            lmu_theta=1.0, num_classes=2, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'xor', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'lmu_order': lmu_order, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # --- Long Delay ---
    print("\n" + "="*70)
    print("Context-Gated LMU: Long Delay (50 steps)")
    print("="*70)

    for num_nodes, hidden_dim, lmu_order, delay_steps, num_samples, epochs in [
        (30, 128, 16, 50, 120, 100),
        (30, 256, 32, 50, 120, 100),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, lmu_order={lmu_order}, delay={delay_steps}")
        features, targets, adjacency = generate_long_delay_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = ContextGatedLMUHybrid(
            node_feat_dim=4, hidden_dim=hidden_dim, lmu_order=lmu_order,
            lmu_theta=1.0, num_classes=2, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'long_delay', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'lmu_order': lmu_order, 'delay_steps': delay_steps,
            'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'context_gated_lmu.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Summary
    print("\n" + "="*70)
    print("CONTEXT-GATED LMU SUMMARY")
    print("="*70)
    print(f"{'Task':<12} {'Nodes':<8} {'Hidden':<8} {'LMU':<6} {'Delay':<7} {'Acc A':<8} {'Acc B':<8} {'Retain':<8} {'Best':<8}")
    print("-" * 70)
    for r in results:
        if r['task'] == 'reversal':
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['lmu_order']:<6} {r['delay_steps']:<7} {r['acc_A']:<8.4f} "
                  f"{r['acc_B']:<8.4f} {r['retention']:<8.4f} {'N/A':<8}")
        else:
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['lmu_order']:<6} {r['delay_steps']:<7} {'N/A':<8} {'N/A':<8} "
                  f"{'N/A':<8} {r['best_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_lmu_experiments()
    print("\nContext-Gated LMU experiments complete.")