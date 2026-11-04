"""
Third-Factor Gating + Task Context + Experience Replay

Three mechanisms combined to solve the stability-plasticity dilemma in
reversal learning:

1. Third-factor gating: Local plasticity updates fast weights only when
   there's a prediction error (surprise). When the model is confident and
   correct, fast weights stay stable. When wrong, fast weights adapt.

2. Task context input: A context channel tells the model which mapping
   (A or B) is active, so it doesn't need to unlearn — it can condition
   its response on the context.

3. Experience replay: During phase B training, interleaved mapping A
   examples from a replay buffer prevent catastrophic forgetting.

All work confined to SIR program directory.
"""

import os
import json
import random
from collections import deque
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
# Channel-based reversal data WITH task context
# ============================================================
def generate_reversal_data_with_context(num_nodes, num_samples, delay_steps,
                                         mapping='A', seed=42,
                                         context_channel_idx=3):
    """
    Mapping A: channel 0 -> class 0, channel 1 -> class 1
    Mapping B: channel 0 -> class 1, channel 1 -> class 0
    
    Input features: [batch, nodes, node_feat_dim] where node_feat_dim = 4
      channel 0: cue activation (2.0 at cue node)
      channel 1: cue activation (2.0 at cue node, for the other channel)
      channel 2: task context (1.0 if mapping A, 0.0 if mapping B) - same for all nodes
      channel 3: response query (1.0 at all nodes on final timestep)
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    context_val = 1.0 if mapping == 'A' else 0.0
    
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        if mapping == 'A':
            label = cue_channel
        else:
            label = 1 - cue_channel
        
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        seq = []
        
        # Step 0: cue
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, cue_channel] = 2.0
        x_cue[:, 2] = context_val  # task context on all nodes
        seq.append(x_cue)
        
        # Blank steps
        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = context_val  # maintain context through delay
            seq.append(x_blank)
        
        # Response query
        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0  # response channel
        x_resp[:, 2] = context_val
        seq.append(x_resp)
        
        features.append(torch.stack(seq))
        targets.append(label)
    
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_reversal_pair(num_nodes, num_samples_per_mapping, delay_steps, seed=42):
    """Generate both mapping A and mapping B datasets."""
    features_A, targets_A, _ = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='A', seed=seed)
    features_B, targets_B, adjacency = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='B', seed=seed + 100)
    return (features_A, targets_A), (features_B, targets_B), adjacency


# ============================================================
# Experience Replay Buffer
# ============================================================
class ReplayBuffer:
    """Stores individual (features, targets, mapping_label) examples for experience replay."""
    
    def __init__(self, capacity=1000):
        self.capacity = capacity
        self.features = []  # list of [seq_len, nodes, feat_dim] tensors
        self.targets = []   # list of scalar tensors
        self.mapping_labels = []  # list of 'A' or 'B'
    
    def push(self, features, targets, mapping_label):
        """features: [N, seq_len, nodes, feat_dim], targets: [N], mapping_label: 'A' or 'B'"""
        N = features.shape[0]
        for i in range(N):
            self.features.append(features[i])  # [seq_len, nodes, feat_dim]
            self.targets.append(targets[i])    # scalar
            self.mapping_labels.append(mapping_label)
        # Enforce capacity
        while len(self.features) > self.capacity:
            self.features.pop(0)
            self.targets.pop(0)
            self.mapping_labels.pop(0)
    
    def sample(self, batch_size):
        """Sample individual examples from the buffer."""
        if len(self.features) == 0:
            return None, None, None
        
        n_sample = min(batch_size, len(self.features))
        indices = random.sample(range(len(self.features)), n_sample)
        features = torch.stack([self.features[i] for i in indices], dim=0)  # [n, seq_len, nodes, feat]
        targets = torch.stack([self.targets[i] for i in indices], dim=0)    # [n]
        mapping_labels = [self.mapping_labels[i] for i in indices]
        return features, targets, mapping_labels
    
    def __len__(self):
        return len(self.features)


# ============================================================
# Third-Factor Gated Fast/Slow Model
# ============================================================
class ThirdFactorFastSlowModel(nn.Module):
    """
    Two-timescale weight system with third-factor gating:
    
    SLOW weights (BPTT):
    - GNN encoder
    - Readout head
    
    FAST weights (local plasticity with third-factor gating):
    - Recurrent gating weights (W_f, W_i, W_o, W_c)
    
    LP update rule: delta_W = -lp_lr * third_factor * pre_outer_post
    where third_factor = prediction error (surprise signal)
    """
    
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42, lp_lr=1e-3):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        self.threshold = threshold
        self.lp_lr = lp_lr
        
        torch.manual_seed(seed)
        
        # SLOW weights - BPTT trained
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.hidden_dim = hidden_dim
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B', torch.randn(state_dim, hidden_dim) * 0.1)
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )
        
        # FAST weights - local plasticity only (no BPTT gradients)
        self.W_f = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_i = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_o = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_c = nn.Linear(hidden_dim + state_dim, state_dim)
        self.input_gain = nn.Parameter(torch.tensor(1.0), requires_grad=False)
        
        self._fast_weight_names = ['W_f', 'W_i', 'W_o', 'W_c']
    
    def init_state(self, batch_size=1):
        device = self.W_in.weight.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),
            torch.zeros(batch_size, self.state_dim, device=device),
        )
    
    def get_slow_params(self):
        fast_param_ids = set()
        for name in self._fast_weight_names:
            module = getattr(self, name)
            for p in module.parameters():
                fast_param_ids.add(id(p))
        return [p for p in self.parameters() if id(p) not in fast_param_ids]
    
    def forward(self, graph_list, state=None):
        """
        Forward pass. Returns (output, state, activity_traces).
        activity_traces: list of dicts with pre/post activity for LP.
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if state is None:
            state = self.init_state(batch_size)
        c, h_state = state
        
        activity_traces = []
        
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            edge_index = gd.edge_index
            
            # GNN encoding (SLOW weights)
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
            
            # Gated cell (FAST weights)
            combined = torch.cat([cell_input, h_state], dim=-1)
            f = torch.sigmoid(self.W_f(combined))
            i = torch.sigmoid(self.W_i(combined))
            o = torch.sigmoid(self.W_o(combined))
            g = torch.tanh(self.W_c(combined))
            
            # Capture activity traces for LP (detached copies)
            activity_traces.append({
                'pre': combined.detach(),
                'post_f': f.detach(),
                'post_i': i.detach(),
                'post_o': o.detach(),
                'post_c': g.detach(),
            })
            
            new_c = f * c + i * g
            new_c = self.A_base.unsqueeze(0) * new_c + torch.matmul(cell_input, self.B.t())
            new_h = o * torch.tanh(new_c)
            
            # Spike generation
            s_hard = (new_h >= self.threshold).float()
            if self.training:
                x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
                s_soft = x_sig
                spikes = s_soft + (s_hard - s_soft).detach()
            else:
                spikes = s_hard
            new_h = new_h - spikes * (self.threshold - 0.1)
            
            c, h_state = new_c, new_h
        
        predictions = self.readout(c)
        output = type('Output', (), {'predictions': predictions})()
        return output, (c, h_state), activity_traces
    
    def apply_local_plasticity(self, activity_traces, third_factor, lp_lr=1e-3):
        """
        Third-factor gated Hebbian plasticity.
        
        third_factor: scalar or tensor [batch] - prediction error / surprise signal.
        When third_factor is high (surprise/wrong), fast weights change.
        When third_factor is low (correct/expected), fast weights stay stable.
        
        delta_W = -lp_lr * third_factor * E[pre_outer_post]
        """
        with torch.no_grad():
            for trace in activity_traces:
                pre = trace['pre']  # [batch, pre_dim]
                
                gates = {
                    'W_f': trace['post_f'],
                    'W_i': trace['post_i'],
                    'W_o': trace['post_o'],
                    'W_c': trace['post_c'],
                }
                
                for weight_name, post in gates.items():
                    W = getattr(self, weight_name)
                    pre_outer_post = torch.matmul(
                        pre.unsqueeze(-1),    # [batch, pre_dim, 1]
                        post.unsqueeze(-2),   # [batch, 1, post_dim]
                    )  # [batch, pre_dim, post_dim]
                    
                    # Apply third factor: weight each timestep's update by surprise
                    if third_factor.dim() > 0:
                        # third_factor is per-sample: [batch]
                        weighted_outer = pre_outer_post * third_factor.view(-1, 1, 1)
                    else:
                        weighted_outer = pre_outer_post * third_factor
                    
                    delta_W = lp_lr * weighted_outer.mean(dim=0).t()
                    W.weight.add_(-delta_W)


# ============================================================
# Training with Third-Factor LP, Task Context, Experience Replay
# ============================================================
def compute_prediction_error(predictions, targets):
    """Compute per-sample prediction error (1 if wrong, 0 if correct)."""
    preds = predictions.argmax(dim=1)
    error = (preds != targets).float()  # [batch]
    return error


def train_phase_with_replay(model, features_A, targets_A, features_B, targets_B,
                            adjacency, phase, n_epochs, lr,
                            num_nodes=30, batch_size=16, replay_buffer=None,
                            replay_ratio=0.3, use_lp=False, lp_lr=1e-3,
                            phase_name="train", verbose=True):
    """
    Train with optional experience replay and third-factor LP.
    
    phase: 'A' or 'B' - which mapping is the primary focus
    replay_ratio: fraction of batch that comes from replay buffer (0 = no replay)
    use_lp: whether to apply third-factor gated LP to fast weights
    """
    # Determine primary data
    if phase == 'A':
        primary_x, primary_y = features_A, targets_A
        primary_mapping = 'A'
    else:
        primary_x, primary_y = features_B, targets_B
        primary_mapping = 'B'
    
    split = int(0.8 * len(primary_x))
    train_x, train_y = primary_x[:split], primary_y[:split]
    test_x, test_y = primary_x[split:], primary_y[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.get_slow_params(), lr=lr)
    criterion = nn.CrossEntropyLoss()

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

            # Optionally mix in replay data
            if replay_buffer is not None and len(replay_buffer) > 0 and replay_ratio > 0:
                n_replay = max(1, int(bs * replay_ratio))
                replay_x, replay_y, _ = replay_buffer.sample(n_replay)
                if replay_x is not None:
                    # Combine primary + replay
                    x_combined = torch.cat([x_batch, replay_x], dim=0)
                    y_combined = torch.cat([y_batch, replay_y], dim=0)
                    bs_combined = x_combined.shape[0]
                    state = model.init_state(bs_combined)
                else:
                    x_combined, y_combined = x_batch, y_batch
                    bs_combined = bs
            else:
                x_combined, y_combined = x_batch, y_batch
                bs_combined = bs

            # Build graph list
            graph_list = []
            for t in range(seq_len):
                x_t = x_combined[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state, activity_traces = model(graph_list, state=state)
            loss = criterion(output.predictions, y_combined)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            # Apply third-factor gated LP to fast weights
            if use_lp:
                third_factor = compute_prediction_error(output.predictions, y_combined)
                model.apply_local_plasticity(activity_traces, third_factor, lp_lr=lp_lr)
            epoch_losses.append(loss.item())

        # Evaluate on primary test set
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
                output, state, _ = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        if verbose and (epoch % 10 == 0 or epoch == n_epochs - 1):
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    {phase_name} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return acc


def run_third_factor_reversal(hidden_dim=128, state_dim=128, num_nodes=30,
                              delay_steps=5, num_samples_per_mapping=80,
                              phase_a_epochs=40, phase_b_epochs=40,
                              lr_a=1e-3, lr_b=1e-3, lp_lr=1e-3,
                              use_lp=False, use_replay=False, replay_ratio=0.3,
                              seed=42):
    """
    Reversal learning with third-factor gating, task context, and experience replay.
    
    Phase A: Train on mapping A (BPTT on slow weights, optional LP on fast)
    Phase B: Switch to mapping B with task context and optional replay
    """
    (features_A, targets_A), (features_B, targets_B), adjacency = generate_reversal_pair(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed)
    
    model = ThirdFactorFastSlowModel(
        node_feat_dim=4, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=0.5, seed=seed, lp_lr=lp_lr,
    )
    
    results = {}
    replay_buffer = ReplayBuffer(capacity=500) if use_replay else None
    
    print(f"  Phase A: Mapping A ({phase_a_epochs} epochs, lr={lr_a}, LP={use_lp})")
    acc_a = train_phase_with_replay(
        model, features_A, targets_A, features_B, targets_B, adjacency,
        phase='A', n_epochs=phase_a_epochs, lr=lr_a,
        num_nodes=num_nodes, batch_size=16,
        replay_buffer=None,  # no replay during phase A
        replay_ratio=0.0,
        use_lp=use_lp, lp_lr=lp_lr,
        phase_name="Phase A", verbose=True)
    results['phase_a_final_acc'] = acc_a
    
    # Save mapping A examples to replay buffer before phase B
    if use_replay:
        split_A = int(0.8 * len(features_A))
        replay_buffer.push(features_A[:split_A], targets_A[:split_A], 'A')
        print(f"  Replay buffer: {len(replay_buffer)} mapping A examples stored")
    
    # Phase B: Switch to mapping B
    print(f"  Phase B: Mapping B ({phase_b_epochs} epochs, lr={lr_b}, LP={use_lp}, Replay={use_replay})")
    
    phase_b_accs = []
    split_B = int(0.8 * len(features_B))
    test_x_B = features_B[split_B:]
    test_y_B = targets_B[split_B:]
    seq_len = features_B.shape[1]
    edge_index = adjacency.nonzero().t().contiguous()
    
    for epoch in range(phase_b_epochs):
        model.train()
        num_batches = (split_B + 15) // 16
        for b in range(num_batches):
            start = b * 16
            end = min(start + 16, split_B)
            x_batch = features_B[start:end]
            y_batch = targets_B[start:end]
            bs = x_batch.shape[0]
            state = model.init_state(bs)

            # Mix in replay data
            if replay_buffer is not None and len(replay_buffer) > 0 and replay_ratio > 0:
                n_replay = max(1, int(bs * replay_ratio))
                replay_x, replay_y, _ = replay_buffer.sample(n_replay)
                if replay_x is not None:
                    x_combined = torch.cat([x_batch, replay_x], dim=0)
                    y_combined = torch.cat([y_batch, replay_y], dim=0)
                    bs_combined = x_combined.shape[0]
                    state = model.init_state(bs_combined)
                else:
                    x_combined, y_combined = x_batch, y_batch
                    bs_combined = bs
            else:
                x_combined, y_combined = x_batch, y_batch
                bs_combined = bs

            graph_list = []
            for t in range(seq_len):
                x_t = x_combined[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state, activity_traces = model(graph_list, state=state)
            loss = nn.CrossEntropyLoss()(output.predictions, y_combined)
            
            optimizer = torch.optim.Adam(model.get_slow_params(), lr=lr_b)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            
            if use_lp:
                third_factor = compute_prediction_error(output.predictions, y_combined)
                model.apply_local_plasticity(activity_traces, third_factor, lp_lr=lp_lr)
        
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), 16):
                x_batch = test_x_B[b:b+16]
                y_batch = test_y_B[b:b+16]
                bs = x_batch.shape[0]
                state = model.init_state(bs)
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output, state, _ = model(graph_list, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        phase_b_accs.append(acc)
        
        if epoch % 10 == 0 or epoch == phase_b_epochs - 1:
            print(f"    Epoch {epoch:2d}: acc={acc:.4f}")
    
    results['phase_b_accs'] = phase_b_accs
    results['phase_b_final_acc'] = phase_b_accs[-1]
    results['phase_b_best_acc'] = max(phase_b_accs)
    results['phase_b_epochs_to_50pct'] = None
    for i, a in enumerate(phase_b_accs):
        if a >= 0.5:
            results['phase_b_epochs_to_50pct'] = i
            break
    
    # Retention of mapping A after phase B
    print(f"  Phase A retention: Testing on mapping A after phase B")
    split_A = int(0.8 * len(features_A))
    test_x_A = features_A[split_A:]
    test_y_A = targets_A[split_A:]
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), 16):
            x_batch = test_x_A[b:b+16]
            y_batch = test_y_A[b:b+16]
            bs = x_batch.shape[0]
            state = model.init_state(bs)
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output, state, _ = model(graph_list, state=state)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention_acc'] = acc_a_retention
    print(f"  Phase A retention acc: {acc_a_retention:.4f}")
    
    return results


def run_all_configs():
    results = []
    
    configs = [
        # (hidden, state, lr_a, lr_b, lp_lr, use_lp, use_replay, replay_ratio, label)
        (128, 128, 1e-3, 1e-3, 1e-3, False, False, 0.0,  "Baseline_BPTT_only"),
        (128, 128, 1e-3, 1e-3, 1e-3, True,  False, 0.0,  "LP_only"),
        (128, 128, 1e-3, 1e-3, 1e-3, False, True,  0.3,  "Replay_only"),
        (128, 128, 1e-3, 1e-3, 1e-3, True,  True,  0.3,  "LP+Replay"),
        (128, 128, 1e-3, 5e-3, 1e-3, True,  True,  0.3,  "LP+Replay+FastLR"),
        (256, 256, 1e-3, 1e-3, 1e-3, True,  True,  0.3,  "Large_LP+Replay"),
    ]
    
    for hidden, state, lr_a, lr_b, lp_lr, use_lp, use_replay, replay_ratio, label in configs:
        print(f"\n{'=' * 70}")
        print(f"Third-Factor Reversal: {label}")
        print(f"  hidden={hidden} state={state} lr_A={lr_a} lr_B={lr_b} lp_lr={lp_lr}")
        print(f"  use_LP={use_lp} use_Replay={use_replay} replay_ratio={replay_ratio}")
        print(f"{'=' * 70}")
        
        result = run_third_factor_reversal(
            hidden_dim=hidden, state_dim=state,
            num_nodes=30, delay_steps=5,
            num_samples_per_mapping=80,
            phase_a_epochs=40, phase_b_epochs=40,
            lr_a=lr_a, lr_b=lr_b, lp_lr=lp_lr,
            use_lp=use_lp, use_replay=use_replay,
            replay_ratio=replay_ratio, seed=42,
        )
        
        result.update({
            'hidden_dim': hidden, 'state_dim': state,
            'lr_a': lr_a, 'lr_b': lr_b, 'lp_lr': lp_lr,
            'use_lp': use_lp, 'use_replay': use_replay,
            'replay_ratio': replay_ratio, 'label': label,
        })
        results.append(result)
        
        print(f"\n  SUMMARY ({label}):")
        print(f"    Phase A final: {result['phase_a_final_acc']:.4f}")
        print(f"    Phase B final: {result['phase_b_final_acc']:.4f}")
        print(f"    Phase B best: {result['phase_b_best_acc']:.4f}")
        print(f"    Phase A retention: {result['phase_a_retention_acc']:.4f}")
        print(f"    Epochs to 50%: {result['phase_b_epochs_to_50pct']}")
    
    results_path = os.path.join(RESULTS_DIR, 'third_factor_reversal.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "=" * 70)
    print("THIRD-FACTOR GATING SUMMARY")
    print("=" * 70)
    print(f"{'Label':<25} {'PhaseA':<8} {'PhaseB':<8} {'BestB':<8} {'Retention':<10} {'To50%':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['label']:<25} {r['phase_a_final_acc']:<8.4f} {r['phase_b_final_acc']:<8.4f} "
              f"{r['phase_b_best_acc']:<8.4f} {r['phase_a_retention_acc']:<10.4f} "
              f"{str(r['phase_b_epochs_to_50pct']):<8}")
    
    return results


if __name__ == "__main__":
    results = run_all_configs()
    print("\nThird-factor gating experiments complete.")