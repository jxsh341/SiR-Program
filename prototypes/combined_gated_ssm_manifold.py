"""
Combined: Gated SSM Memory + Manifold DvM Differentiation
Hypothesis: gated SSM cell provides working memory; manifold differentiable
path provides gradient flow through long temporal chains.

Tested on: multi-cue XOR, long delay (50 steps), reversal learning.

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
# Lorentz Manifold (numerically stabilized)
# ============================================================
class LorentzManifold:
    @staticmethod
    def inner(x, y):
        return -x[..., 0] * y[..., 0] + torch.sum(x[..., 1:] * y[..., 1:], dim=-1)

    @staticmethod
    def project(z):
        """Project onto Lorentz manifold with clipping for stability."""
        spatial_sq = torch.sum(z[..., 1:] ** 2, dim=-1, keepdim=True).clamp(max=1e6)
        z_0 = torch.sqrt(1.0 + spatial_sq).clamp(min=1.0, max=1e3)
        return torch.cat([z_0, z[..., 1:]], dim=-1)

    @staticmethod
    def exp_map(z, v, max_step=5.0):
        inner_zv = LorentzManifold.inner(z, v)
        v_tangent = v + inner_zv.unsqueeze(-1) * z
        v_norm_sq = LorentzManifold.inner(v_tangent, v_tangent)
        v_norm = torch.sqrt(torch.clamp(v_norm_sq, min=1e-8, max=1e6))
        v_norm = torch.clamp(v_norm, max=max_step)
        z_new = torch.cosh(v_norm).unsqueeze(-1) * z + \
                torch.sinh(v_norm).unsqueeze(-1) * (v_tangent / v_norm.unsqueeze(-1).clamp(min=1e-8))
        return LorentzManifold.project(z_new)

    @staticmethod
    def distance(z, y):
        inner_zy = LorentzManifold.inner(z, y)
        return torch.arccosh(torch.clamp(-inner_zy, min=1.0 + 1e-6, max=1e6))

    @staticmethod
    def project_to_tangent(z, v):
        inner_zv = LorentzManifold.inner(z, v)
        return v + inner_zv.unsqueeze(-1) * z


# ============================================================
# Gated SSM Cell on Manifold
# ============================================================
class GatedSSMManifoldCell(nn.Module):
    """
    Gated SSM cell where continuous state lives on Lorentz manifold.
    - LSTM-style gates on cell state (working memory)
    - Manifold exponential map for state evolution (DvM gradient flow)
    - All operations differentiable
    """

    def __init__(self, state_dim, input_dim, manifold_dim=8,
                 threshold=0.5, seed=42):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.manifold_dim = manifold_dim
        self.threshold = threshold

        torch.manual_seed(seed)

        # Gating networks (all trainable)
        self.W_f = nn.Linear(input_dim + state_dim, state_dim)
        self.W_i = nn.Linear(input_dim + state_dim, state_dim)
        self.W_o = nn.Linear(input_dim + state_dim, state_dim)
        self.W_c = nn.Linear(input_dim + state_dim, state_dim)

        # Project state to/from manifold (full Lorentz dimension = manifold_dim + 1)
        self.W_to_manifold = nn.Linear(state_dim, manifold_dim + 1)
        self.W_from_manifold = nn.Linear(manifold_dim + 1, state_dim)

        # Manifold decay parameter
        self.register_buffer('manifold_decay', torch.full((manifold_dim,), 0.95))

        # SSM base decay
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, input_dim) * 0.1)

        self.input_gain = nn.Parameter(torch.tensor(1.0))

    def reset_state(self, batch_size=1, device=None):
        device = device or self.A_base.device
        c = torch.zeros(batch_size, self.state_dim, device=device)
        h = torch.zeros(batch_size, self.state_dim, device=device)
        z = torch.zeros(batch_size, self.manifold_dim + 1, device=device)
        z[:, 0] = 1.0  # origin on Lorentz manifold
        return c, h, z

    def forward(self, input_current, state):
        c, h, z_manifold = state
        I = input_current * self.input_gain
        combined = torch.cat([I, h], dim=-1)

        f = torch.sigmoid(self.W_f(combined))
        i = torch.sigmoid(self.W_i(combined))
        o = torch.sigmoid(self.W_o(combined))
        g = torch.tanh(self.W_c(combined))

        # Gated cell update
        new_c = f * c + i * g
        new_c = self.A_base.unsqueeze(0) * new_c + torch.matmul(I, self.B.t())
        new_h = o * torch.tanh(new_c)

        # Manifold evolution: map cell state to manifold, evolve, map back
        m_input = self.W_to_manifold(new_h)  # [batch, manifold_dim]
        m_input = torch.clamp(m_input, min=-10, max=10)  # stability

        # Project to tangent at current manifold point
        tangent = LorentzManifold.project_to_tangent(z_manifold, m_input)

        # Exponential map step on manifold
        z_new = LorentzManifold.exp_map(z_manifold, tangent, max_step=2.0)

        # Map back from manifold (full Lorentz vector)
        m_back = self.W_from_manifold(z_new)
        m_back = torch.clamp(m_back, min=-10, max=10)

        # Combine manifold output with gated state
        new_h = new_h + 0.1 * m_back

        # Spiking output
        s_hard = (new_h >= self.threshold).float()
        if self.training:
            s_soft = torch.sigmoid(25.0 * (new_h - self.threshold))
            spikes = s_soft + (s_hard - s_soft).detach()
        else:
            spikes = s_hard

        new_h = new_h - spikes * (self.threshold - 0.1)

        return spikes, (new_c, new_h, z_new)


# ============================================================
# Full Model: GNN Encoder -> Gated SSM Manifold Cell -> Readout
# ============================================================
class GatedSSMManifoldModel(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, state_dim, manifold_dim,
                 num_classes, threshold=0.5, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.manifold_dim = manifold_dim
        self.num_classes = num_classes

        torch.manual_seed(seed)

        # GNN encoder
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)

        # Gated SSM manifold cell
        self.cell = GatedSSMManifoldCell(
            state_dim=state_dim, input_dim=hidden_dim,
            manifold_dim=manifold_dim, threshold=threshold, seed=seed,
        )

        # Readout
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        return self.cell.reset_state(batch_size, device)

    def forward(self, graph_list, state=None):
        batch_size = graph_list[0].node_features.size(0)
        num_nodes = graph_list[0].node_features.size(1)
        device = graph_list[0].node_features.device

        if state is None:
            state = self.init_state(batch_size)

        for t, graph in enumerate(graph_list):
            x = graph.node_features
            if not x.is_contiguous():
                x = x.contiguous()
            edge_index = graph.edge_index

            h = torch.relu(self.W_in(x))

            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))

            agg = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
            for b in range(batch_size):
                agg[b].index_add_(0, dst, messages[b])
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg

            h = h + agg
            graph_repr = h.mean(dim=1)

            cell_input = self.W_to_input(graph_repr)
            spikes, state = self.cell(cell_input, state)

        c, h_out, z_manifold = state
        predictions = self.readout(c)

        output = type('Output', (), {
            'predictions': predictions,
            'spiking_state': state,
        })()
        return output, state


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


def generate_reversal_pair(num_nodes, num_samples, delay_steps, seed=42):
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
               epochs=100, lr=5e-4, batch_size=16, seed=42, verbose=True):
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]

    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', factor=0.5, patience=10
    )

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
            state = model.init_state(bs)

            output, _ = model(graph_list, state)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            # Gradient clipping for stability
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step(sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0)

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state = model.init_state(bs)
                output, _ = model(graph_list, state)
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
                        adjacency, num_nodes, epochs=80, lr=5e-4,
                        batch_size=16, seed=42, verbose=True):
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
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', factor=0.5, patience=10
    )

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
            state = model.init_state(bs)

            output, _ = model(graph_list, state)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step(sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0)

        model.eval()
        acc_A = 0.0
        acc_B = 0.0
        with torch.no_grad():
            for b in range(0, len(test_x_A), batch_size):
                x_batch = test_x_A[b:b + batch_size]
                y_batch = test_y_A[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state = model.init_state(bs)
                output, _ = model(graph_list, state)
                preds = output.predictions.argmax(dim=1)
                acc_A += (preds == y_batch).sum().item()

            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b + batch_size]
                y_batch = test_y_B[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state = model.init_state(bs)
                output, _ = model(graph_list, state)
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
def run_combined_experiments():
    results = []

    # --- Multi-cue XOR ---
    print("\n" + "="*70)
    print("Combined Gated SSM + Manifold: Multi-cue XOR")
    print("="*70)

    for num_nodes, hidden_dim, state_dim, manifold_dim, delay_steps, num_samples, epochs in [
        (30, 128, 128, 8, 5, 120, 100),
        (30, 256, 256, 16, 5, 120, 100),
        (30, 256, 256, 16, 10, 120, 100),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, state={state_dim}, manifold={manifold_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = GatedSSMManifoldModel(
            node_feat_dim=3, hidden_dim=hidden_dim, state_dim=state_dim,
            manifold_dim=manifold_dim, num_classes=2, threshold=0.5, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=5e-4, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'xor', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'state_dim': state_dim, 'manifold_dim': manifold_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # --- Long Delay ---
    print("\n" + "="*70)
    print("Combined Gated SSM + Manifold: Long Delay (50 steps)")
    print("="*70)

    for num_nodes, hidden_dim, state_dim, manifold_dim, delay_steps, num_samples, epochs in [
        (30, 128, 128, 8, 50, 120, 100),
        (30, 256, 256, 16, 50, 120, 100),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, state={state_dim}, manifold={manifold_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_long_delay_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = GatedSSMManifoldModel(
            node_feat_dim=3, hidden_dim=hidden_dim, state_dim=state_dim,
            manifold_dim=manifold_dim, num_classes=2, threshold=0.5, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=5e-4, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'long_delay', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'state_dim': state_dim, 'manifold_dim': manifold_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # --- Reversal ---
    print("\n" + "="*70)
    print("Combined Gated SSM + Manifold: Reversal Learning")
    print("="*70)

    for num_nodes, hidden_dim, state_dim, manifold_dim, delay_steps, num_samples, epochs in [
        (30, 128, 128, 8, 5, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, state={state_dim}, manifold={manifold_dim}, delay={delay_steps}")
        features_A, targets_A, features_B, targets_B, adjacency = generate_reversal_pair(
            num_nodes, num_samples, delay_steps, seed=42)

        model = GatedSSMManifoldModel(
            node_feat_dim=3, hidden_dim=hidden_dim, state_dim=state_dim,
            manifold_dim=manifold_dim, num_classes=2, threshold=0.5, seed=42,
        )

        acc_A, acc_B, retention = train_eval_reversal(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, epochs=epochs, lr=5e-4,
            batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'reversal', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'state_dim': state_dim, 'manifold_dim': manifold_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'acc_A': acc_A, 'acc_B': acc_B, 'retention': retention,
        })
        print(f"  RESULT: acc_A={acc_A:.4f}, acc_B={acc_B:.4f}, retention={retention:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'combined_gated_ssm_manifold.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Summary
    print("\n" + "="*70)
    print("COMBINED GATED SSM + MANIFOLD SUMMARY")
    print("="*70)
    print(f"{'Task':<12} {'Nodes':<8} {'Hidden':<8} {'State':<7} {'Manifold':<9} {'Delay':<7} {'Acc A':<8} {'Acc B':<8} {'Retain':<8} {'Best':<8}")
    print("-" * 70)
    for r in results:
        if r['task'] == 'reversal':
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['state_dim']:<7} {r['manifold_dim']:<9} {r['delay_steps']:<7} "
                  f"{r['acc_A']:<8.4f} {r['acc_B']:<8.4f} {r['retention']:<8.4f} {'N/A':<8}")
        else:
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['state_dim']:<7} {r['manifold_dim']:<9} {r['delay_steps']:<7} "
                  f"{'N/A':<8} {'N/A':<8} {'N/A':<8} {r['best_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_combined_experiments()
    print("\nCombined Gated SSM + Manifold experiments complete.")