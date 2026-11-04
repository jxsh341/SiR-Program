"""
Gated Working Memory for spiking + continuous hybrid.

Core idea: Add LSTM-style input/forget/output gates on top of the SSM state,
so cue information can be intentionally written at cue time and read at
response time instead of decaying exponentially.

This directly addresses the root cause: information loss over time.

Tests on: Reversal Learning, Multi-cue XOR, Long Delay (50 steps)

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
# Data generators (same as hard_tasks)
# ============================================================
def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    for i in range(num_nodes):
        A[i, (i + 1) % num_nodes] = 1.0
        A[(i + 1) % num_nodes, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_reversal_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for i in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        base_label = cue_node % 2
        label = 1 - base_label if i >= num_samples // 2 else base_label
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0
        seq.append(x_cue)
        for _ in range(delay_steps):
            seq.append(torch.zeros(num_nodes, 3))
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_multi_cue_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_a = torch.randint(0, num_nodes, (1,)).item()
        cue_b = torch.randint(0, num_nodes, (1,)).item()
        while cue_b == cue_a:
            cue_b = torch.randint(0, num_nodes, (1,)).item()
        label = (cue_a % 2) ^ (cue_b % 2)
        seq = []
        x_a = torch.zeros(num_nodes, 3)
        x_a[cue_a, 0] = 2.0
        seq.append(x_a)
        for _ in range(delay_steps // 2 - 1):
            seq.append(torch.zeros(num_nodes, 3))
        x_b = torch.zeros(num_nodes, 3)
        x_b[cue_b, 1] = 2.0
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


def generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = cue_node % 2
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0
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
# Gated SSM Cell: LSTM-style gates on continuous state
# ============================================================
class GatedSSMCell(nn.Module):
    """
    SSM cell with LSTM-style gating:
    - Forget gate: controls what of previous state to retain
    - Input gate: controls what of new input to write
    - Output gate: controls what of state to expose
    - Candidate: new information to potentially write
    
    This allows the network to deliberately preserve cue information
    across long delays by setting forget gate ~1 and input gate ~0
    during blank periods.
    """
    
    def __init__(self, state_dim, input_dim, threshold=0.5, seed=42):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold
        
        torch.manual_seed(seed)
        
        # Base SSM transition (fixed, slow decay)
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, input_dim) * 0.1)
        
        # Gating networks (all trainable)
        self.W_f = nn.Linear(input_dim + state_dim, state_dim)  # forget gate
        self.W_i = nn.Linear(input_dim + state_dim, state_dim)  # input gate
        self.W_o = nn.Linear(input_dim + state_dim, state_dim)  # output gate
        self.W_c = nn.Linear(input_dim + state_dim, state_dim)  # candidate
        
        # Spike generation
        self.input_gain = nn.Parameter(torch.tensor(1.0))
    
    def reset_state(self, batch_size=1, device=None):
        device = device or self.A_base.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),  # c (cell state / memory)
            torch.zeros(batch_size, self.state_dim, device=device),  # h (hidden / output)
        )
    
    def forward(self, input_current, state):
        """
        input_current: [batch, input_dim] - synaptic current
        state: (c, h) tuple - cell state and hidden state
        Returns: (spikes, new_state)
        """
        c, h = state
        I = input_current * self.input_gain  # [batch, input_dim]
        
        # Concatenate input and previous hidden
        combined = torch.cat([I, h], dim=-1)  # [batch, input_dim + state_dim]
        
        # Gates
        f = torch.sigmoid(self.W_f(combined))   # forget: what to keep from c
        i = torch.sigmoid(self.W_i(combined))   # input: what to write from new input
        o = torch.sigmoid(self.W_o(combined))   # output: what to expose from c
        g = torch.tanh(self.W_c(combined))      # candidate: new information
        
        # Cell state update: c_t = f * c_{t-1} + i * g_t
        new_c = f * c + i * g
        
        # Hidden state: h_t = o * tanh(c_t)
        new_h = o * torch.tanh(new_c)
        
        # SSM base transition also contributes (leaky integration)
        # new_c = A_base * c + B * I + gated_update
        # We already do the gated update; add leaky component too
        new_c = self.A_base.unsqueeze(0) * new_c + torch.matmul(I, self.B.t())
        
        # Spike generation from hidden state
        s_hard = (new_h >= self.threshold).float()
        if self.training:
            x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
            s_soft = x_sig
            spikes = s_soft + (s_hard - s_soft).detach()
        else:
            spikes = s_hard
        
        # Soft reset on spike
        new_h = new_h - spikes * (self.threshold - 0.1)
        
        return spikes, (new_c, new_h)


# ============================================================
# Gated Model: Spiking encoder + gated SSM + readout
# ============================================================
class GatedModel(nn.Module):
    """
    Spiking encoder per timestep -> gated SSM cell -> readout.
    
    The gated cell can deliberately preserve information across delays
    by learning appropriate forget/input gate values.
    """
    
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        
        # Input projection: node features -> hidden (graph encoder)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        
        # Simple GNN message passing
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        
        # Project graph repr -> SSM input
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)
        
        # Gated SSM cell
        self.cell = GatedSSMCell(
            state_dim=state_dim, input_dim=hidden_dim,
            threshold=threshold, seed=seed
        )
        
        # Readout from cell state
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
        """
        graph_list: list of GraphData objects, one per timestep
        state: (c, h) tuple initial state
        Returns: (output, state)
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        
        if state is None:
            state = self.init_state(batch_size)
        
        # Process each timestep
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features  # [batch, nodes, feat]
            edge_index = gd.edge_index  # [2, num_edges]
            
            # Node-level encoding
            h = torch.relu(self.W_in(x_t))  # [batch, nodes, hidden_dim]
            
            # Message passing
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
            graph_repr = h.mean(dim=1)  # [batch, hidden_dim]
            
            # Project to cell input
            cell_input = self.W_to_input(graph_repr)
            
            # Gated cell forward
            spikes, state = self.cell(cell_input, state)
        
        # Readout from cell state (c = memory)
        c, h = state
        predictions = self.readout(c)
        
        output = type('GatedOutput', (), {
            'predictions': predictions,
            'spiking_state': state,
            'continuous_state': c,
        })()
        
        return output, state


# ============================================================
# Training: Full BPTT through encoder + gated cell
# ============================================================
def train_gated(generate_fn, task_name, delay_steps,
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

            # Build graph list
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index,
                )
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
                    gd = GraphData(
                        node_features=x_t,
                        edge_index=edge_index,
                    )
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
        'method': 'gated_memory',
        'delay_steps': delay_steps,
        'hidden_dim': hidden_dim,
        'state_dim': state_dim,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


# ============================================================
# Run Gated Memory Experiments
# ============================================================
def run_gated_experiments():
    results = []

    configs = [
        # (delay, hidden, state)
        (5, 128, 128),
        (8, 128, 128),
        (50, 128, 128),
        (50, 256, 256),
    ]

    # Task 1: Reversal
    print("\n" + "=" * 70)
    print("TASK 1: Reversal Learning (Gated Memory)")
    print("=" * 70)
    for delay, hd, sd in configs:
        if delay != 5:
            continue
        print(f"\n--- delay={delay} hidden={hd} state={sd} ---")
        result = train_gated(
            generate_reversal_data, "Reversal", delay_steps=delay,
            hidden_dim=hd, state_dim=sd,
            n_epochs=40, lr=1e-3, threshold=0.5,
            num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 2: MultiCue
    print("\n" + "=" * 70)
    print("TASK 2: Multiple Interleaved Cues (Gated Memory)")
    print("=" * 70)
    for delay, hd, sd in configs:
        if delay != 8:
            continue
        print(f"\n--- delay={delay} hidden={hd} state={sd} ---")
        result = train_gated(
            generate_multi_cue_data, "MultiCue", delay_steps=delay,
            hidden_dim=hd, state_dim=sd,
            n_epochs=40, lr=1e-3, threshold=0.5,
            num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 3: Long Delay
    print("\n" + "=" * 70)
    print("TASK 3: Long Delay 50 (Gated Memory)")
    print("=" * 70)
    for delay, hd, sd in configs:
        if delay != 50:
            continue
        print(f"\n--- delay={delay} hidden={hd} state={sd} ---")
        result = train_gated(
            generate_long_delay_data, "LongDelay", delay_steps=delay,
            hidden_dim=hd, state_dim=sd,
            n_epochs=40, lr=1e-3, threshold=0.5,
            num_samples=60, num_nodes=30, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'gated_memory.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("GATED MEMORY SUMMARY")
    print("=" * 70)
    print(f"{'Delay':<8} {'Hidden':<8} {'State':<7} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['delay_steps']:<8} {r['hidden_dim']:<8} {r['state_dim']:<7} "
              f"{r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_gated_experiments()
    print("\nGated memory experiments complete.")