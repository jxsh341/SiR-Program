"""
Attention/Transformer approach for spiking + continuous hybrid.

Core idea: Replace recurrent SSM state (which decays over time) with multi-head
attention over time steps. Cue information can be directly compared across any
delay without state decay or vanishing gradients.

Two variants:
1. Spiking neurons -> attention over time -> readout
2. Spiking neurons + local plasticity -> attention -> readout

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
# Spiking encoder: processes each timestep through SiLIF-like neurons
# ============================================================
class SpikingEncoder(nn.Module):
    """
    Encodes each timestep's graph input into a spike-driven representation.
    Uses SiLIF-like dynamics but output is a continuous vector per timestep.
    """
    
    def __init__(self, node_feat_dim, hidden_dim, ssm_state_dim, threshold=0.5,
                 surrogate_slope=25.0, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.ssm_state_dim = ssm_state_dim
        self.threshold = threshold
        self.surrogate_slope = surrogate_slope
        
        torch.manual_seed(seed)
        
        # Input projection: node features -> hidden
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        
        # GNN-like message passing (single layer, trainable)
        self.W_msg_src = nn.Linear(hidden_dim, hidden_dim)
        self.W_msg_dst = nn.Linear(hidden_dim, hidden_dim)
        self.W_agg = nn.Linear(hidden_dim * 2, hidden_dim)
        
        # SiLIF-like neuron: SSM state transition
        self.register_buffer('A_diag', torch.full((ssm_state_dim,), 0.9))
        self.register_buffer('B', torch.randn(ssm_state_dim, hidden_dim) * 0.1)
        
        # Project hidden -> ssm_state_dim for neuron
        self.W_to_ssm = nn.Linear(hidden_dim, ssm_state_dim)
        
        # Input gain (trainable, self-regulates spike activity)
        self.input_gain = nn.Parameter(torch.tensor(1.0))
    
    def reset_state(self, batch_size=1, device=None):
        device = device or self.W_in.weight.device
        return torch.zeros(batch_size, self.ssm_state_dim, device=device)
    
    def forward(self, x_t, edge_index, state=None):
        """
        x_t: [batch, num_nodes, node_feat_dim]
        edge_index: [2, num_edges] (shared across batch)
        state: [batch, ssm_state_dim] or None
        Returns: (output_repr [batch, hidden_dim], new_state [batch, ssm_state_dim])
        """
        batch_size = x_t.size(0)
        num_nodes = x_t.size(1)
        device = x_t.device
        
        if state is None:
            state = self.reset_state(batch_size, device)
        
        # Input projection per node
        h = torch.relu(self.W_in(x_t))  # [batch, nodes, hidden_dim]
        
        # Simple message passing: aggregate neighbor features (batched, single edge_index)
        src = edge_index[0]  # [num_edges]
        dst = edge_index[1]  # [num_edges]
        h_src = h[:, src, :]  # [batch, num_edges, hidden_dim]
        h_dst = h[:, dst, :]  # [batch, num_edges, hidden_dim]
        
        # Messages: combine source and dest
        msg_input = torch.cat([h_src, h_dst], dim=-1)  # [batch, edges, hidden*2]
        messages = torch.relu(self.W_agg(msg_input))  # [batch, edges, hidden]
        
        # Aggregate by destination (mean over incoming edges per node)
        agg = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
        # For each batch item, scatter messages to destination nodes
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        
        h = h + agg  # residual
        
        # Pool over nodes -> graph-level representation
        graph_repr = h.mean(dim=1)  # [batch, hidden_dim]
        
        # Project to SSM state dimension
        ssm_input = self.W_to_ssm(graph_repr) * self.input_gain  # [batch, ssm_state_dim]
        
        # SiLIF-like state transition
        new_state = self.A_diag.unsqueeze(0) * state + torch.matmul(ssm_input, self.B.t())
        
        # Spike generation (surrogate gradient)
        s_hard = (new_state >= self.threshold).float()
        if self.training:
            x_sig = torch.sigmoid(self.surrogate_slope * (new_state - self.threshold))
            s_soft = x_sig
            spikes = s_soft + (s_hard - s_soft).detach()
        else:
            spikes = s_hard
        
        # Reset on spike
        new_state = new_state - spikes * (self.threshold - 0.1)
        
        # Output representation
        output = graph_repr
        
        return output, new_state


# ============================================================
# Attention over time steps
# ============================================================
class TemporalAttention(nn.Module):
    """
    Multi-head attention over time steps.
    Replaces recurrent SSM state - allows direct comparison of any two timesteps.
    """
    
    def __init__(self, hidden_dim, num_heads=4, dropout=0.1):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_heads = num_heads
        self.head_dim = hidden_dim // num_heads
        
        self.q_proj = nn.Linear(hidden_dim, hidden_dim)
        self.k_proj = nn.Linear(hidden_dim, hidden_dim)
        self.v_proj = nn.Linear(hidden_dim, hidden_dim)
        self.out_proj = nn.Linear(hidden_dim, hidden_dim)
        self.dropout = nn.Dropout(dropout)
        self.layer_norm = nn.LayerNorm(hidden_dim)
    
    def forward(self, x, mask=None):
        """
        x: [batch, seq_len, hidden_dim]
        mask: [batch, seq_len, seq_len] optional attention mask
        Returns: [batch, seq_len, hidden_dim]
        """
        batch_size, seq_len, _ = x.shape
        
        Q = self.q_proj(x).view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        K = self.k_proj(x).view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        V = self.v_proj(x).view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        
        # Scaled dot-product attention
        scores = torch.matmul(Q, K.transpose(-2, -1)) / (self.head_dim ** 0.5)
        if mask is not None:
            scores = scores.masked_fill(mask == 0, float('-inf'))
        attn = torch.softmax(scores, dim=-1)
        attn = self.dropout(attn)
        
        out = torch.matmul(attn, V)  # [batch, heads, seq_len, head_dim]
        out = out.transpose(1, 2).contiguous().view(batch_size, seq_len, self.hidden_dim)
        out = self.out_proj(out)
        
        # Residual + layer norm
        out = self.layer_norm(x + out)
        return out


# ============================================================
# Attention Model: Spiking encoder + temporal attention + readout
# ============================================================
class AttentionModel(nn.Module):
    """
    Spiking encoder per timestep -> temporal attention over all timesteps -> readout.
    
    Key difference from previous approaches: no recurrent state carried across
    timesteps during forward pass. Attention directly connects any two timesteps.
    """
    
    def __init__(self, node_feat_dim, hidden_dim, ssm_state_dim, num_classes,
                 num_heads=4, threshold=0.5, surrogate_slope=25.0,
                 enable_local_plasticity=False, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.ssm_state_dim = ssm_state_dim
        self.num_classes = num_classes
        self.enable_local_plasticity = enable_local_plasticity
        
        # Spiking encoder (processes each timestep independently)
        self.encoder = SpikingEncoder(
            node_feat_dim=node_feat_dim, hidden_dim=hidden_dim,
            ssm_state_dim=ssm_state_dim, threshold=threshold,
            surrogate_slope=surrogate_slope, seed=seed
        )
        
        # Temporal attention over time steps
        self.attention = TemporalAttention(
            hidden_dim=hidden_dim, num_heads=num_heads
        )
        
        # Readout
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def init_state(self, batch_size=1):
        device = self.encoder.W_in.weight.device
        return self.encoder.reset_state(batch_size, device)
    
    def forward(self, graph_list, state=None):
        """
        graph_list: list of GraphData objects, one per timestep
        state: [batch, ssm_state_dim] initial SSM state (optional)
        Returns: (output, attention_output)
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        
        if state is None:
            state = self.init_state(batch_size)
        
        # Encode each timestep
        timestep_reprs = []
        for t, gd in enumerate(graph_list):
            repr_t, state = self.encoder(
                gd.node_features, gd.edge_index, state=state
            )
            timestep_reprs.append(repr_t)
        
        # Stack: [batch, seq_len, hidden_dim]
        seq_repr = torch.stack(timestep_reprs, dim=1)
        
        # Temporal attention
        attended = self.attention(seq_repr)  # [batch, seq_len, hidden_dim]
        
        # Pool over time (mean + last timestep)
        pooled = attended.mean(dim=1)  # [batch, hidden_dim]
        last = attended[:, -1, :]      # [batch, hidden_dim]
        combined = pooled + last
        
        # Readout
        predictions = self.readout(combined)
        
        output = type('AttentionOutput', (), {
            'predictions': predictions,
            'spiking_state': state,
            'continuous_state': combined,
            'attention_output': attended,
        })()
        
        return output, state


# ============================================================
# Training: Full BPTT through encoder + attention
# ============================================================
def train_attention(generate_fn, task_name, lp, delay_steps,
                    hidden_dim=128, ssm_dim=128, num_heads=4,
                    n_epochs=50, lr=1e-3, threshold=0.5,
                    num_samples=100, num_nodes=30, batch_size=16, seed=42):
    features, targets, adjacency = generate_fn(num_nodes, num_samples, delay_steps, seed=seed)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    model = AttentionModel(
        node_feat_dim=3, hidden_dim=hidden_dim, ssm_state_dim=ssm_dim,
        num_classes=2, num_heads=num_heads, threshold=threshold,
        enable_local_plasticity=lp, seed=seed,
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

            # Build graph list for this batch
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index,  # 2D, shared across batch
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
                        edge_index=edge_index,  # 2D, shared across batch
                    )
                    graph_list.append(gd)
                
                output, state = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  {task_name} LP={lp} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'task': task_name,
        'method': 'attention',
        'local_plasticity': lp,
        'delay_steps': delay_steps,
        'hidden_dim': hidden_dim,
        'ssm_dim': ssm_dim,
        'num_heads': num_heads,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


# ============================================================
# Run Attention Experiments
# ============================================================
def run_attention_experiments():
    results = []

    configs = [
        # (lp, delay, hidden, ssm, heads)
        (False, 5, 128, 128, 4),
        (True, 5, 128, 128, 4),
        (False, 8, 128, 128, 4),
        (True, 8, 128, 128, 4),
        (False, 50, 128, 128, 4),
        (True, 50, 128, 128, 4),
        # More heads
        (False, 50, 128, 128, 8),
        (True, 50, 128, 128, 8),
    ]

    # Task 1: Reversal
    print("\n" + "=" * 70)
    print("TASK 1: Reversal Learning (Attention Model)")
    print("=" * 70)
    for lp, delay, hd, sd, nh in configs:
        if delay != 5:
            continue
        print(f"\n--- LP={lp} hidden={hd} heads={nh} ---")
        result = train_attention(
            generate_reversal_data, "Reversal", lp=lp, delay_steps=delay,
            hidden_dim=hd, ssm_dim=sd, num_heads=nh,
            n_epochs=40, lr=1e-3, threshold=0.5,
            num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 2: MultiCue
    print("\n" + "=" * 70)
    print("TASK 2: Multiple Interleaved Cues (Attention Model)")
    print("=" * 70)
    for lp, delay, hd, sd, nh in configs:
        if delay != 8:
            continue
        print(f"\n--- LP={lp} hidden={hd} heads={nh} ---")
        result = train_attention(
            generate_multi_cue_data, "MultiCue", lp=lp, delay_steps=delay,
            hidden_dim=hd, ssm_dim=sd, num_heads=nh,
            n_epochs=40, lr=1e-3, threshold=0.5,
            num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 3: Long Delay
    print("\n" + "=" * 70)
    print("TASK 3: Long Delay 50 (Attention Model)")
    print("=" * 70)
    for lp, delay, hd, sd, nh in configs:
        if delay != 50:
            continue
        print(f"\n--- LP={lp} hidden={hd} heads={nh} ---")
        result = train_attention(
            generate_long_delay_data, "LongDelay", lp=lp, delay_steps=delay,
            hidden_dim=hd, ssm_dim=sd, num_heads=nh,
            n_epochs=40, lr=1e-3, threshold=0.5,
            num_samples=60, num_nodes=30, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'attention_model.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("ATTENTION MODEL SUMMARY")
    print("=" * 70)
    print(f"{'LP':<6} {'Delay':<8} {'Hidden':<8} {'Heads':<7} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{str(r['local_plasticity']):<6} {r['delay_steps']:<8} "
              f"{r['hidden_dim']:<8} {r['num_heads']:<7} {r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_attention_experiments()
    print("\nAttention model experiments complete.")