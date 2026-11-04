"""
Option 2: COS-GNN Bridge (arXiv:2404.01897) — Trainable Implementation
Continuous Spiking Graph Neural Networks — PDE with dual time dimensions.

Dual-time formulation:
- SNN latency dimension τ (spike time steps within each graph timestep)
- CGNN continuous time dimension t (ODE evolution across graph sequence)

Key insight for hard temporal tasks:
- Continuous state H_t carries information across delay timesteps (working memory)
- Spiking dynamics at each timestep provide non-linear gating
- The continuous ODE evolution can retain information across long delays

Tested on: reversal learning, multi-cue XOR, long delay.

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
# COS-GNN Bridge: Dual-time spiking-continuous cell
# ============================================================
class COSGNNCell(nn.Module):
    """
    At each graph timestep t:
    1. GNN message passing on anatomical adjacency -> node embeddings
    2. Project to spiking input current
    3. Simulate N latency steps of spiking dynamics (surrogate gradient)
    4. Aggregate spikes -> spike representation
    5. Continuous state evolution: H_{t+1} = H_t + dt * f(H_t, spike_repr)
    6. Readout from continuous state + spike representation
    """

    def __init__(self, node_feat_dim, hidden_dim, num_classes,
                 latency_steps=8, dt=0.1, threshold=1.0,
                 surrogate_scale=25.0, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes
        self.latency_steps = latency_steps
        self.dt = dt
        self.threshold = threshold
        self.surrogate_scale = surrogate_scale

        torch.manual_seed(seed)

        # GNN encoder: input projection + message passing
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # Spiking dynamics: LIF over latency steps
        self.spike_decay = nn.Parameter(torch.tensor(0.9))
        self.spike_input_proj = nn.Linear(hidden_dim, hidden_dim)

        # Continuous state evolution: H_{t+1} = decay * H_t + dt * f(spike_repr)
        self.register_buffer('cont_decay', torch.full((hidden_dim,), 0.95))
        self.W_cont = nn.Linear(hidden_dim * 2, hidden_dim)  # [H_t, spike_repr] -> f

        # Readout from continuous state
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x_t, edge_index, cont_state=None):
        """
        x_t: [batch, num_nodes, node_feat_dim] — input at graph timestep t
        edge_index: [2, num_edges] — anatomical adjacency
        cont_state: [batch, num_nodes, hidden_dim] — continuous state H_t
        
        Returns: (predictions, new_cont_state, spike_repr)
        """
        batch_size, num_nodes, _ = x_t.shape
        device = x_t.device

        if cont_state is None:
            cont_state = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)

        # --- Step 1: GNN message passing ---
        h = torch.relu(self.W_in(x_t))  # [batch, num_nodes, hidden_dim]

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

        h = h + agg  # [batch, num_nodes, hidden_dim]

        # --- Step 2: Project to spiking input current ---
        spike_current = self.spike_input_proj(h)  # [batch, num_nodes, hidden_dim]

        # --- Step 3: Simulate latency steps of spiking ---
        u = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
        spike_train = []

        for tau in range(self.latency_steps):
            u = self.spike_decay * u + spike_current
            s_hard = (u >= self.threshold).float()
            if self.training:
                s_soft = torch.sigmoid(self.surrogate_scale * (u - self.threshold))
                spikes = s_soft + (s_hard - s_soft).detach()
            else:
                spikes = s_hard
            spike_train.append(spikes)
            # Soft reset
            u = u - spikes * (self.threshold - 0.1)

        spike_train = torch.stack(spike_train, dim=0)  # [latency_steps, batch, num_nodes, hidden_dim]

        # Aggregate spikes over latency (exponentially weighted)
        tau_indices = torch.arange(self.latency_steps, device=device, dtype=torch.float32)
        decay_weights = torch.pow(self.spike_decay, self.latency_steps - 1 - tau_indices)
        decay_weights = decay_weights / decay_weights.sum()  # normalize
        # decay_weights: [latency_steps]
        spike_repr = (spike_train * decay_weights.view(-1, 1, 1, 1)).sum(dim=0)
        # spike_repr: [batch, num_nodes, hidden_dim]

        # --- Step 4: Continuous state evolution ---
        # f = W_cont([cont_state, spike_repr])
        combined = torch.cat([cont_state, spike_repr], dim=-1)
        f_val = torch.tanh(self.W_cont(combined))
        new_cont_state = self.cont_decay.unsqueeze(0).unsqueeze(0) * cont_state + self.dt * f_val

        # --- Step 5: Readout ---
        node_repr = new_cont_state.mean(dim=1)  # [batch, hidden_dim]
        predictions = self.readout(node_repr)

        output = type('Output', (), {
            'predictions': predictions,
            'spike_repr': spike_repr,
            'cont_state': new_cont_state,
        })()
        return output, new_cont_state


class COSGNNModel(nn.Module):
    """Full COS-GNN model: processes graph sequence with dual-time dynamics."""

    def __init__(self, node_feat_dim, hidden_dim, num_classes,
                 latency_steps=8, dt=0.1, threshold=1.0,
                 surrogate_scale=25.0, seed=42):
        super().__init__()
        self.cell = COSGNNCell(
            node_feat_dim, hidden_dim, num_classes,
            latency_steps=latency_steps, dt=dt, threshold=threshold,
            surrogate_scale=surrogate_scale, seed=seed,
        )
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes

    def init_state(self, batch_size=1, num_nodes=30):
        device = next(self.parameters()).device
        return torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)

    def forward(self, graph_list, cont_state=None):
        """
        graph_list: list of GraphData per timestep
        Returns: predictions, final_cont_state
        """
        batch_size = graph_list[0].node_features.size(0)
        num_nodes = graph_list[0].node_features.size(1)
        device = graph_list[0].node_features.device

        if cont_state is None:
            cont_state = self.init_state(batch_size, num_nodes)

        for t, graph in enumerate(graph_list):
            x = graph.node_features
            if not x.is_contiguous():
                x = x.contiguous()
            edge_index = graph.edge_index

            output, cont_state = self.cell(x, edge_index, cont_state)

        predictions = output.predictions
        output = type('Output', (), {
            'predictions': predictions,
            'cont_state': cont_state,
        })()
        return output, cont_state


# ============================================================
# Data generators (same tasks as other experiments)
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

        # Phase B: reversed mapping, same input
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
# Training / evaluation
# ============================================================
def train_eval(model, features, targets, adjacency, num_nodes,
               epochs=60, lr=1e-3, batch_size=16, seed=42, verbose=True):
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
            cont_state = model.init_state(bs, num_nodes)

            output, _ = model(graph_list, cont_state)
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
                cont_state = model.init_state(bs, num_nodes)
                output, _ = model(graph_list, cont_state)
                preds = output.predictions.argmax(dim=1)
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
            cont_state = model.init_state(bs, num_nodes)

            output, _ = model(graph_list, cont_state)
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
                cont_state = model.init_state(bs, num_nodes)
                output, _ = model(graph_list, cont_state)
                preds = output.predictions.argmax(dim=1)
                acc_A += (preds == y_batch).sum().item()

            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b + batch_size]
                y_batch = test_y_B[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                cont_state = model.init_state(bs, num_nodes)
                output, _ = model(graph_list, cont_state)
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
            print(f"    Epoch {epoch:2d} [{phase}]: loss={avg_loss:.4f}, acc_A={acc_A:.4f}, acc_B={acc_B:.4f}")

    return best_acc_A, best_acc_B, retention_after_B


# ============================================================
# Run experiments
# ============================================================
def run_cos_gnn_experiments():
    results = []

    # --- Reversal Learning ---
    print("\n" + "="*70)
    print("COS-GNN Bridge: Reversal Learning")
    print("="*70)

    for num_nodes, hidden_dim, delay_steps, num_samples, epochs in [
        (30, 128, 5, 120, 60),
        (30, 256, 5, 120, 60),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, delay={delay_steps}")
        features_A, targets_A, features_B, targets_B, adjacency = generate_reversal_pair(
            num_nodes, num_samples, delay_steps, seed=42)

        model = COSGNNModel(
            node_feat_dim=3, hidden_dim=hidden_dim, num_classes=2,
            latency_steps=8, dt=0.1, threshold=1.0, seed=42,
        )

        acc_A, acc_B, retention = train_eval_reversal(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, epochs=epochs, lr=1e-3,
            batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'reversal', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'acc_A': acc_A, 'acc_B': acc_B, 'retention': retention,
        })
        print(f"  RESULT: acc_A={acc_A:.4f}, acc_B={acc_B:.4f}, retention={retention:.4f}")

    # --- Multi-cue XOR ---
    print("\n" + "="*70)
    print("COS-GNN Bridge: Multi-cue XOR")
    print("="*70)

    for num_nodes, hidden_dim, delay_steps, num_samples, epochs in [
        (30, 128, 5, 120, 80),
        (30, 256, 5, 120, 80),
        (30, 256, 10, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = COSGNNModel(
            node_feat_dim=3, hidden_dim=hidden_dim, num_classes=2,
            latency_steps=8, dt=0.1, threshold=1.0, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'xor', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # --- Long Delay ---
    print("\n" + "="*70)
    print("COS-GNN Bridge: Long Delay (50 steps)")
    print("="*70)

    for num_nodes, hidden_dim, delay_steps, num_samples, epochs in [
        (30, 128, 50, 120, 80),
        (30, 256, 50, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_long_delay_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = COSGNNModel(
            node_feat_dim=3, hidden_dim=hidden_dim, num_classes=2,
            latency_steps=8, dt=0.1, threshold=1.0, seed=42,
        )

        best_acc, final_acc, history = train_eval(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
        )

        results.append({
            'task': 'long_delay', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'cos_gnn_bridge.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Summary
    print("\n" + "="*70)
    print("COS-GNN BRIDGE SUMMARY")
    print("="*70)
    print(f"{'Task':<12} {'Nodes':<8} {'Hidden':<8} {'Delay':<7} {'Acc A':<8} {'Acc B':<8} {'Retain':<8} {'Best':<8}")
    print("-" * 70)
    for r in results:
        if r['task'] == 'reversal':
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['delay_steps']:<7} {r['acc_A']:<8.4f} {r['acc_B']:<8.4f} "
                  f"{r['retention']:<8.4f} {'N/A':<8}")
        else:
            print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
                  f"{r['delay_steps']:<7} {'N/A':<8} {'N/A':<8} {'N/A':<8} {r['best_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_cos_gnn_experiments()
    print("\nCOS-GNN Bridge experiments complete.")