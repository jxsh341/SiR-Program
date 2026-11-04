"""
Redesigned hard tasks with channel-based cues (no absolute position needed).

Task 1: Reversal Learning - channel→class mapping flips after half training
Task 2: Multi-cue XOR - two channels, XOR of their values
Task 3: Long Delay - single channel cue retained across 50 blank steps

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


def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    for i in range(num_nodes):
        A[i, (i + 1) % num_nodes] = 1.0
        A[(i + 1) % num_nodes, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


# ============================================================
# Channel-based data generators
# ============================================================
def generate_reversal_channel_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Channel-based reversal: first half channel 0 → class 0, channel 1 → class 1.
    Second half: mapping flipped.
    Cue placed at random node on the active channel.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for i in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        base_label = cue_channel
        label = 1 - base_label if i >= num_samples // 2 else base_label
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, cue_channel] = 2.0
        seq.append(x_cue)
        for _ in range(delay_steps):
            seq.append(torch.zeros(num_nodes, 3))
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_multi_cue_channel_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Two cues on different channels at different times.
    Label = XOR of the two channel values (0 or 1).
    Cue A on channel 0 at step 0, Cue B on channel 1 at step delay_steps//2.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_a_channel = torch.randint(0, 2, (1,)).item()
        cue_b_channel = torch.randint(0, 2, (1,)).item()
        label = cue_a_channel ^ cue_b_channel
        seq = []
        # Step 0: Cue A on channel 0
        x_a = torch.zeros(num_nodes, 3)
        node_a = torch.randint(0, num_nodes, (1,)).item()
        x_a[node_a, 0] = 2.0  # Always channel 0 for cue A
        # Encode which channel was active by putting value on that channel
        # Actually, let's use: cue A always on channel 0, value indicates class bit
        x_a[node_a, 0] = 2.0 if cue_a_channel == 0 else 0.0
        x_a[node_a, 1] = 2.0 if cue_a_channel == 1 else 0.0
        seq.append(x_a)
        for _ in range(delay_steps // 2 - 1):
            seq.append(torch.zeros(num_nodes, 3))
        # Step delay_steps//2: Cue B on channel 1
        x_b = torch.zeros(num_nodes, 3)
        node_b = torch.randint(0, num_nodes, (1,)).item()
        while node_b == node_a:
            node_b = torch.randint(0, num_nodes, (1,)).item()
        x_b[node_b, 0] = 2.0 if cue_b_channel == 0 else 0.0
        x_b[node_b, 1] = 2.0 if cue_b_channel == 1 else 0.0
        seq.append(x_b)
        remaining = delay_steps - delay_steps // 2
        for _ in range(remaining):
            seq.append(torch.zeros(num_nodes, 3))
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_long_delay_channel_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Single channel cue, long delay. Label = which channel had the cue.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        label = cue_channel
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        x_cue[cue_node, cue_channel] = 2.0
        seq.append(x_cue)
        for _ in range(delay_steps):
            seq.append(torch.zeros(num_nodes, 3))
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


# ============================================================
# Gated SSM Cell (same as before)
# ============================================================
class GatedSSMCell(nn.Module):
    def __init__(self, state_dim, input_dim, threshold=0.5, seed=42):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold
        torch.manual_seed(seed)
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, input_dim) * 0.1)
        self.W_f = nn.Linear(input_dim + state_dim, state_dim)
        self.W_i = nn.Linear(input_dim + state_dim, state_dim)
        self.W_o = nn.Linear(input_dim + state_dim, state_dim)
        self.W_c = nn.Linear(input_dim + state_dim, state_dim)
        self.input_gain = nn.Parameter(torch.tensor(1.0))
    
    def reset_state(self, batch_size=1, device=None):
        device = device or self.A_base.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),
            torch.zeros(batch_size, self.state_dim, device=device),
        )
    
    def forward(self, input_current, state):
        c, h = state
        I = input_current * self.input_gain
        combined = torch.cat([I, h], dim=-1)
        f = torch.sigmoid(self.W_f(combined))
        i = torch.sigmoid(self.W_i(combined))
        o = torch.sigmoid(self.W_o(combined))
        g = torch.tanh(self.W_c(combined))
        new_c = f * c + i * g
        new_c = self.A_base.unsqueeze(0) * new_c + torch.matmul(I, self.B.t())
        new_h = o * torch.tanh(new_c)
        s_hard = (new_h >= self.threshold).float()
        if self.training:
            x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
            s_soft = x_sig
            spikes = s_soft + (s_hard - s_soft).detach()
        else:
            spikes = s_hard
        new_h = new_h - spikes * (self.threshold - 0.1)
        return spikes, (new_c, new_h)


# ============================================================
# Gated Model
# ============================================================
class GatedModel(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)
        self.cell = GatedSSMCell(
            state_dim=state_dim, input_dim=hidden_dim,
            threshold=threshold, seed=seed
        )
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def init_state(self, batch_size=1):
        device = self.W_in.weight.device
        return self.cell.reset_state(batch_size, device)
    
    def forward(self, graph_list, state=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if state is None:
            state = self.init_state(batch_size)
        c, h_state = state
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            edge_index = gd.edge_index
            h = torch.relu(self.W_in(x_t))
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))
            num_nodes = x_t.size(1)
            agg = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
            for b in range(batch_size):
                agg[b].index_add_(0, dst, messages[b])
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            h = h + agg
            graph_repr = h.mean(dim=1)
            cell_input = self.W_to_input(graph_repr)
            spikes, (c, h_state) = self.cell(cell_input, (c, h_state))
        predictions = self.readout(c)
        output = type('Output', (), {'predictions': predictions})()
        return output, (c, h_state)


# ============================================================
# Training
# ============================================================
def train(generate_fn, task_name, delay_steps,
          hidden_dim=128, state_dim=128,
          n_epochs=50, lr=1e-3, threshold=0.5,
          num_samples=100, num_nodes=30, batch_size=16, seed=42):
    features, targets, adjacency = generate_fn(num_nodes, num_samples, delay_steps, seed=seed)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    model = GatedModel(
        node_feat_dim=3, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=threshold, seed=seed,
    )
    
    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=n_epochs)
    criterion = nn.CrossEntropyLoss()

    history = {'train_loss': [], 'test_acc': []}
    num_batches = (split + batch_size - 1) // batch_size

    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]
            state = model.init_state(bs)

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state = model(graph_list, state=state)
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()
        avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
        history['train_loss'].append(avg_loss)

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                state = model.init_state(bs)
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output, state = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  {task_name} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'task': task_name,
        'method': 'gated_memory_channel',
        'delay_steps': delay_steps,
        'hidden_dim': hidden_dim,
        'state_dim': state_dim,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


# ============================================================
# Run Redesigned Experiments
# ============================================================
def run_channel_experiments():
    results = []

    configs = [
        (5, 128, 128),
        (8, 128, 128),
        (50, 128, 128),
        (50, 256, 256),
    ]

    # Task 1: Reversal (channel-based)
    print("\n" + "=" * 70)
    print("TASK 1: Reversal Learning (Channel-based)")
    print("=" * 70)
    for delay, hd, sd in configs:
        if delay != 5:
            continue
        print(f"\n--- delay={delay} hidden={hd} state={sd} ---")
        result = train(
            generate_reversal_channel_data, "Reversal", delay_steps=delay,
            hidden_dim=hd, state_dim=sd, n_epochs=40, lr=1e-3,
            threshold=0.5, num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 2: MultiCue (channel-based)
    print("\n" + "=" * 70)
    print("TASK 2: Multiple Interleaved Cues (Channel-based)")
    print("=" * 70)
    for delay, hd, sd in configs:
        if delay != 8:
            continue
        print(f"\n--- delay={delay} hidden={hd} state={sd} ---")
        result = train(
            generate_multi_cue_channel_data, "MultiCue", delay_steps=delay,
            hidden_dim=hd, state_dim=sd, n_epochs=40, lr=1e-3,
            threshold=0.5, num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 3: Long Delay (channel-based)
    print("\n" + "=" * 70)
    print("TASK 3: Long Delay 50 (Channel-based)")
    print("=" * 70)
    for delay, hd, sd in configs:
        if delay != 50:
            continue
        print(f"\n--- delay={delay} hidden={hd} state={sd} ---")
        result = train(
            generate_long_delay_channel_data, "LongDelay", delay_steps=delay,
            hidden_dim=hd, state_dim=sd, n_epochs=40, lr=1e-3,
            threshold=0.5, num_samples=60, num_nodes=30, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'channel_tasks.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("CHANNEL TASKS SUMMARY")
    print("=" * 70)
    print(f"{'Delay':<8} {'Hidden':<8} {'State':<7} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['delay_steps']:<8} {r['hidden_dim']:<8} {r['state_dim']:<7} "
              f"{r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_channel_experiments()
    print("\nChannel task experiments complete.")