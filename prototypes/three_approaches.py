"""
Three new approaches to solve the stability-plasticity dilemma in reversal learning:

1. Separate Context-Gated Networks: Two independent sub-networks (one per mapping),
   with a context gate selecting which network to use. Each network trains on its own
   mapping and is frozen when the other is active.

2. Dendritic Computation: Different branches of the same neuron handle different mappings.
   Context input modulates which dendritic branch is active.

3. Neuromodulatory Gating: A learned gate that completely freezes slow weights during
   phase B and only updates fast weights (LP). Prevents catastrophic forgetting.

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
# Channel-based reversal data WITH task context
# ============================================================
def generate_reversal_data_with_context(num_nodes, num_samples, delay_steps,
                                         mapping='A', seed=42):
    """
    Mapping A: channel 0 -> class 0, channel 1 -> class 1
    Mapping B: channel 0 -> class 1, channel 1 -> class 0
    
    Input features: [batch, nodes, 4]
      channel 0: cue activation on channel 0
      channel 1: cue activation on channel 1
      channel 2: task context (1.0 if mapping A, 0.0 if mapping B)
      channel 3: response query (1.0 at all nodes on final timestep)
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    context_val = 1.0 if mapping == 'A' else 0.0
    
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        label = cue_channel if mapping == 'A' else 1 - cue_channel
        
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        seq = []
        
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, cue_channel] = 2.0
        x_cue[:, 2] = context_val
        seq.append(x_cue)
        
        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = context_val
            seq.append(x_blank)
        
        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 2] = context_val
        seq.append(x_resp)
        
        features.append(torch.stack(seq))
        targets.append(label)
    
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_reversal_pair(num_nodes, num_samples_per_mapping, delay_steps, seed=42):
    features_A, targets_A, _ = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='A', seed=seed)
    features_B, targets_B, adjacency = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='B', seed=seed + 100)
    return (features_A, targets_A), (features_B, targets_B), adjacency


# ============================================================
# Shared GNN Encoder
# ============================================================
class GNNEncoder(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.hidden_dim = hidden_dim
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
    
    def forward(self, x_t, edge_index):
        batch_size, num_nodes, _ = x_t.shape
        device = x_t.device
        
        h = torch.relu(self.W_in(x_t))
        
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
        return graph_repr


# ============================================================
# Approach 1: Separate Context-Gated Networks
# ============================================================
class ContextGatedNetwork(nn.Module):
    """
    Two independent sub-networks (one per mapping) with a context gate.
    
    Network A: trained on mapping A, frozen during phase B
    Network B: trained on mapping B, frozen during phase A
    Context gate: learns to select which network based on context channel
    """
    
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        self.threshold = threshold
        
        torch.manual_seed(seed)
        
        # Two independent GNN encoders
        self.encoder_A = GNNEncoder(node_feat_dim, hidden_dim, seed=seed)
        self.encoder_B = GNNEncoder(node_feat_dim, hidden_dim, seed=seed + 1)
        
        # Two independent readouts
        self.readout_A = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
        self.readout_B = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
        
        # Context gate: learns to select network based on context channel
        self.context_gate = nn.Sequential(
            nn.Linear(1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),  # logits for network A vs B
            nn.Softmax(dim=-1),
        )
    
    def freeze_network(self, network):
        """Freeze all parameters of a network."""
        for p in network.parameters():
            p.requires_grad = False
    
    def unfreeze_network(self, network):
        """Unfreeze all parameters of a network."""
        for p in network.parameters():
            p.requires_grad = True
    
    def forward(self, graph_list, context_val=1.0, active_network=None):
        """
        graph_list: list of GraphData per timestep
        context_val: 1.0 for mapping A, 0.0 for mapping B
        active_network: 'A', 'B', or None (use context gate)
        Returns: predictions
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        edge_index = graph_list[0].edge_index
        
        # Encode with both networks
        repr_A = self.encoder_A(graph_list[0].node_features, edge_index)
        repr_B = self.encoder_B(graph_list[0].node_features, edge_index)
        
        # Readouts
        pred_A = self.readout_A(repr_A)
        pred_B = self.readout_B(repr_B)
        
        # Context gate selection
        if active_network == 'A':
            gate_A = torch.ones(batch_size, 1, device=device)
            gate_B = torch.zeros(batch_size, 1, device=device)
        elif active_network == 'B':
            gate_A = torch.zeros(batch_size, 1, device=device)
            gate_B = torch.ones(batch_size, 1, device=device)
        else:
            # Learn to gate based on context
            context_tensor = torch.full((batch_size, 1), context_val, device=device)
            gates = self.context_gate(context_tensor)  # [batch, 2]
            gate_A = gates[:, 0:1]
            gate_B = gates[:, 1:2]
        
        # Weighted combination
        predictions = gate_A * pred_A + gate_B * pred_B
        
        output = type('Output', (), {'predictions': predictions})()
        return output


# ============================================================
# Approach 2: Dendritic Computation
# ============================================================
class DendriticNeuron(nn.Module):
    """
    Neuron with multiple dendritic branches, each handling a different mapping.
    Context input modulates which branch is active.
    """
    
    def __init__(self, input_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        self.threshold = threshold
        
        torch.manual_seed(seed)
        
        # Two dendritic branches: one for mapping A, one for mapping B
        self.branch_A_in = nn.Linear(input_dim, hidden_dim)
        self.branch_B_in = nn.Linear(input_dim, hidden_dim)
        
        # Shared recurrent dynamics
        self.register_buffer('A_base', torch.full((state_dim,), 0.95))
        self.register_buffer('B_rec', torch.randn(state_dim, hidden_dim) * 0.1)
        
        # Branch-specific gating
        self.branch_A_gate = nn.Linear(hidden_dim, state_dim)
        self.branch_B_gate = nn.Linear(hidden_dim, state_dim)
        
        # Context modulation: learns weight for each branch
        self.context_mod = nn.Sequential(
            nn.Linear(1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
            nn.Softmax(dim=-1),
        )
        
        # Readout
        self.readout = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
        
        self.input_gain = nn.Parameter(torch.tensor(1.0), requires_grad=False)
    
    def reset_state(self, batch_size=1, device=None):
        device = device or self.A_base.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),
            torch.zeros(batch_size, self.state_dim, device=device),
        )
    
    def forward(self, graph_list, context_val=1.0, active_branch=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        edge_index = graph_list[0].edge_index
        
        c = torch.zeros(batch_size, self.state_dim, device=device)
        h = torch.zeros(batch_size, self.state_dim, device=device)
        
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            
            # GNN encoding (simple mean pooling + linear)
            h_nodes = torch.relu(x_t.mean(dim=1, keepdim=True).expand(-1, x_t.size(1), -1))
            # Actually just use mean pooling directly
            graph_repr = x_t.mean(dim=1)  # [batch, feat_dim]
            
            # Two dendritic branches
            branch_A_out = torch.relu(self.branch_A_in(graph_repr))
            branch_B_out = torch.relu(self.branch_B_in(graph_repr))
            
            # Context modulation
            if active_branch == 'A':
                mod_A = torch.ones(batch_size, 1, device=device)
                mod_B = torch.zeros(batch_size, 1, device=device)
            elif active_branch == 'B':
                mod_A = torch.zeros(batch_size, 1, device=device)
                mod_B = torch.ones(batch_size, 1, device=device)
            else:
                context_tensor = torch.full((batch_size, 1), context_val, device=device)
                mods = self.context_mod(context_tensor)
                mod_A = mods[:, 0:1]
                mod_B = mods[:, 1:2]
            
            # Combine branches
            combined_branch = mod_A * branch_A_out + mod_B * branch_B_out
            
            # Recurrent dynamics
            combined_input = torch.matmul(combined_branch, self.B_rec.t())
            new_c = self.A_base.unsqueeze(0) * c + combined_input * self.input_gain
            
            # Branch-specific gating on state
            gate_A = torch.sigmoid(self.branch_A_gate(combined_branch))
            gate_B = torch.sigmoid(self.branch_B_gate(combined_branch))
            gate = mod_A * gate_A + mod_B * gate_B
            
            new_h = gate * torch.tanh(new_c)
            
            # Spike
            s_hard = (new_h >= self.threshold).float()
            if self.training:
                x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
                s_soft = x_sig
                spikes = s_soft + (s_hard - s_soft).detach()
            else:
                spikes = s_hard
            new_h = new_h - spikes * (self.threshold - 0.1)
            
            c, h = new_c, new_h
        
        predictions = self.readout(c)
        output = type('Output', (), {'predictions': predictions})()
        return output


# ============================================================
# Approach 3: Neuromodulatory Gating
# ============================================================
class NeuromodulatoryGatedModel(nn.Module):
    """
    Neuromodulatory gate that freezes slow weights during phase B.
    
    Slow weights (GNN encoder, readout): BPTT trained, but gated by neuromodulator
    Fast weights (recurrent gates): LP updated, always active
    
    Neuromodulator: learned scalar that determines whether slow weights can change.
    During phase A: neuromodulator allows slow weight updates
    During phase B: neuromodulator blocks slow weight updates (frozen)
    """
    
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.state_dim = state_dim
        self.num_classes = num_classes
        self.threshold = threshold
        
        torch.manual_seed(seed)
        
        # Slow weights - BPTT trained (but gated by neuromodulator)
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
        
        # Fast weights - LP only
        self.W_f = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_i = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_o = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_c = nn.Linear(hidden_dim + state_dim, state_dim)
        self.input_gain = nn.Parameter(torch.tensor(1.0), requires_grad=False)
        
        # Neuromodulator: scalar gate for slow weight updates
        self.neuromodulator = nn.Parameter(torch.tensor(1.0))
        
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
    
    def set_neuromodulator(self, value):
        """Set neuromodulator value (1.0 = allow slow updates, 0.0 = freeze)."""
        with torch.no_grad():
            self.neuromodulator.fill_(value)
    
    def forward(self, graph_list, state=None, apply_neuromod=True):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if state is None:
            state = self.init_state(batch_size)
        c, h_state = state
        
        activity_traces = []
        
        neuromod = torch.sigmoid(self.neuromodulator) if apply_neuromod else torch.tensor(1.0)
        
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            edge_index = gd.edge_index
            
            # GNN encoding (slow weights)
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
            
            # Gated cell (fast weights)
            combined = torch.cat([cell_input, h_state], dim=-1)
            f = torch.sigmoid(self.W_f(combined))
            i = torch.sigmoid(self.W_i(combined))
            o = torch.sigmoid(self.W_o(combined))
            g = torch.tanh(self.W_c(combined))
            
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
        return output, (c, h_state), activity_traces, neuromod
    
    def apply_local_plasticity(self, activity_traces, third_factor, lp_lr=1e-3):
        with torch.no_grad():
            for trace in activity_traces:
                pre = trace['pre']
                gates = {
                    'W_f': trace['post_f'],
                    'W_i': trace['post_i'],
                    'W_o': trace['post_o'],
                    'W_c': trace['post_c'],
                }
                for weight_name, post in gates.items():
                    W = getattr(self, weight_name)
                    pre_outer_post = torch.matmul(
                        pre.unsqueeze(-1),
                        post.unsqueeze(-2),
                    )
                    if third_factor.dim() > 0:
                        weighted_outer = pre_outer_post * third_factor.view(-1, 1, 1)
                    else:
                        weighted_outer = pre_outer_post * third_factor
                    delta_W = lp_lr * weighted_outer.mean(dim=0).t()
                    W.weight.add_(-delta_W)


# ============================================================
# Training functions
# ============================================================
def compute_prediction_error(predictions, targets):
    preds = predictions.argmax(dim=1)
    return (preds != targets).float()


def train_context_gated_phase(model, features, targets, adjacency, n_epochs, lr,
                              active_network, num_nodes=30, batch_size=16,
                              mapping_context=1.0, verbose=True):
    """Train context-gated network on one mapping."""
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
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

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output = model(graph_list, context_val=mapping_context,
                          active_network=active_network)
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output = model(graph_list, context_val=mapping_context,
                              active_network=active_network)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        if verbose and (epoch % 10 == 0 or epoch == n_epochs - 1):
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return acc


def train_dendritic_phase(model, features, targets, adjacency, n_epochs, lr,
                          active_branch, num_nodes=30, batch_size=16,
                          mapping_context=1.0, verbose=True):
    """Train dendritic neuron on one mapping branch."""
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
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

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output = model(graph_list, context_val=mapping_context,
                          active_branch=active_branch)
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output = model(graph_list, context_val=mapping_context,
                              active_branch=active_branch)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        if verbose and (epoch % 10 == 0 or epoch == n_epochs - 1):
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return acc


def train_neuromodulatory_phase(model, features, targets, adjacency, n_epochs, lr,
                                freeze_slow, num_nodes=30, batch_size=16,
                                mapping_context=1.0, use_lp=False, lp_lr=1e-3,
                                verbose=True):
    """Train neuromodulatory model with optional slow weight freezing."""
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    
    if freeze_slow:
        # Only train fast weights (LP) during this phase
        optimizer = torch.optim.Adam([], lr=lr)  # dummy optimizer
        # We'll manually handle LP updates
    else:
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

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state, activity_traces, neuromod = model(
                graph_list, state=state, apply_neuromod=not freeze_slow)
            loss = criterion(output.predictions, y_batch)
            
            if not freeze_slow:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
            
            if use_lp:
                third_factor = compute_prediction_error(output.predictions, y_batch)
                model.apply_local_plasticity(activity_traces, third_factor, lp_lr=lp_lr)
            epoch_losses.append(loss.item())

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
                output, state, _, _ = model(graph_list, state=state, apply_neuromod=False)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        if verbose and (epoch % 10 == 0 or epoch == n_epochs - 1):
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return acc


# ============================================================
# Experiment runners
# ============================================================
def run_context_gated_experiment(hidden_dim=128, state_dim=128, num_nodes=30,
                                 delay_steps=5, num_samples_per_mapping=80,
                                 phase_a_epochs=40, phase_b_epochs=40,
                                 lr=1e-3, seed=42):
    """Separate context-gated networks approach."""
    (features_A, targets_A), (features_B, targets_B), adjacency = generate_reversal_pair(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed)
    
    model = ContextGatedNetwork(
        node_feat_dim=4, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=0.5, seed=seed,
    )
    
    results = {}
    
    # Phase A: Train network A, freeze network B
    print(f"  Phase A: Train network A (freeze B), {phase_a_epochs} epochs")
    model.freeze_network(model.encoder_B)
    model.freeze_network(model.readout_B)
    acc_a = train_context_gated_phase(
        model, features_A, targets_A, adjacency, phase_a_epochs, lr,
        active_network='A', num_nodes=num_nodes, batch_size=16,
        mapping_context=1.0, verbose=True)
    results['phase_a_final_acc'] = acc_a
    print(f"  Phase A final acc: {acc_a:.4f}")
    
    # Phase B: Train network B, freeze network A
    print(f"  Phase B: Train network B (freeze A), {phase_b_epochs} epochs")
    model.unfreeze_network(model.encoder_B)
    model.unfreeze_network(model.readout_B)
    model.freeze_network(model.encoder_A)
    model.freeze_network(model.readout_A)
    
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
            
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output = model(graph_list, context_val=0.0,
                          active_network='B')
            loss = nn.CrossEntropyLoss()(output.predictions, y_batch)
            
            optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), 16):
                x_batch = test_x_B[b:b+16]
                y_batch = test_y_B[b:b+16]
                bs = x_batch.shape[0]
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output = model(graph_list, context_val=0.0,
                              active_network='B')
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
    
    # Test both networks separately after phase B
    print(f"  Testing network A on mapping A after phase B")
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
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0,
                          active_network='A')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention_acc'] = acc_a_retention
    print(f"  Phase A retention acc: {acc_a_retention:.4f}")
    
    print(f"  Testing network B on mapping B after phase B")
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_B), 16):
            x_batch = test_x_B[b:b+16]
            y_batch = test_y_B[b:b+16]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=0.0,
                          active_network='B')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_b_final = correct / total
    results['phase_b_network_b_acc'] = acc_b_final
    print(f"  Phase B network B acc: {acc_b_final:.4f}")
    
    return results


def run_dendritic_experiment(hidden_dim=128, state_dim=128, num_nodes=30,
                             delay_steps=5, num_samples_per_mapping=80,
                             phase_a_epochs=40, phase_b_epochs=40,
                             lr=1e-3, seed=42):
    """Dendritic computation approach."""
    (features_A, targets_A), (features_B, targets_B), adjacency = generate_reversal_pair(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed)
    
    model = DendriticNeuron(
        input_dim=4, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=0.5, seed=seed,
    )
    
    results = {}
    
    # Phase A: Train branch A
    print(f"  Phase A: Train dendritic branch A, {phase_a_epochs} epochs")
    acc_a = train_dendritic_phase(
        model, features_A, targets_A, adjacency, phase_a_epochs, lr,
        active_branch='A', num_nodes=num_nodes, batch_size=16,
        mapping_context=1.0, verbose=True)
    results['phase_a_final_acc'] = acc_a
    print(f"  Phase A final acc: {acc_a:.4f}")
    
    # Phase B: Train branch B
    print(f"  Phase B: Train dendritic branch B, {phase_b_epochs} epochs")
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
            
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output = model(graph_list, context_val=0.0,
                          active_branch='B')
            loss = nn.CrossEntropyLoss()(output.predictions, y_batch)
            
            optimizer = torch.optim.Adam(model.parameters(), lr=lr)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), 16):
                x_batch = test_x_B[b:b+16]
                y_batch = test_y_B[b:b+16]
                bs = x_batch.shape[0]
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output = model(graph_list, context_val=0.0,
                              active_branch='B')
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
    
    # Retention of branch A
    print(f"  Testing branch A on mapping A after phase B")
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
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0,
                          active_branch='A')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention_acc'] = acc_a_retention
    print(f"  Branch A retention acc: {acc_a_retention:.4f}")
    
    return results


def run_neuromodulatory_experiment(hidden_dim=128, state_dim=128, num_nodes=30,
                                   delay_steps=5, num_samples_per_mapping=80,
                                   phase_a_epochs=40, phase_b_epochs=40,
                                   lr_a=1e-3, lr_b=1e-3, lp_lr=1e-3,
                                   seed=42):
    """Neuromodulatory gating approach."""
    (features_A, targets_A), (features_B, targets_B), adjacency = generate_reversal_pair(
        num_nodes, num_samples_per_mapping, delay_steps, seed=seed)
    
    model = NeuromodulatoryGatedModel(
        node_feat_dim=4, hidden_dim=hidden_dim, state_dim=state_dim,
        num_classes=2, threshold=0.5, seed=seed,
    )
    
    results = {}
    
    # Phase A: Neuromodulator ON (slow weights can update)
    print(f"  Phase A: Neuromodulator ON, {phase_a_epochs} epochs")
    model.set_neuromodulator(1.0)
    acc_a = train_neuromodulatory_phase(
        model, features_A, targets_A, adjacency, phase_a_epochs, lr_a,
        freeze_slow=False, num_nodes=num_nodes, batch_size=16,
        mapping_context=1.0, use_lp=True, lp_lr=lp_lr, verbose=True)
    results['phase_a_final_acc'] = acc_a
    print(f"  Phase A final acc: {acc_a:.4f}")
    
    # Phase B: Neuromodulator OFF (slow weights frozen)
    print(f"  Phase B: Neuromodulator OFF (slow weights frozen), {phase_b_epochs} epochs")
    model.set_neuromodulator(0.0)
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
            
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            
            output, state, activity_traces, neuromod = model(
                graph_list, state=state, apply_neuromod=False)
            loss = nn.CrossEntropyLoss()(output.predictions, y_batch)
            
            # Fast weights via LP only
            third_factor = compute_prediction_error(output.predictions, y_batch)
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
                output, state, _, _ = model(graph_list, state=state, apply_neuromod=False)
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
    
    # Retention of mapping A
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
            output, state, _, _ = model(graph_list, state=state, apply_neuromod=False)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention_acc'] = acc_a_retention
    print(f"  Phase A retention acc: {acc_a_retention:.4f}")
    
    return results


# ============================================================
# Run all three approaches
# ============================================================
def run_all_three_approaches():
    results = []
    
    print("=" * 70)
    print("APPROACH 1: Separate Context-Gated Networks")
    print("=" * 70)
    r1 = run_context_gated_experiment(
        hidden_dim=128, state_dim=128, num_nodes=30,
        delay_steps=5, num_samples_per_mapping=80,
        phase_a_epochs=40, phase_b_epochs=40,
        lr=1e-3, seed=42,
    )
    r1['approach'] = 'context_gated_networks'
    results.append(r1)
    print(f"\n  RESULT: Phase A={r1['phase_a_final_acc']:.4f}, "
          f"Phase B={r1['phase_b_final_acc']:.4f}, "
          f"Retention A={r1['phase_a_retention_acc']:.4f}")
    
    print("\n" + "=" * 70)
    print("APPROACH 2: Dendritic Computation")
    print("=" * 70)
    r2 = run_dendritic_experiment(
        hidden_dim=128, state_dim=128, num_nodes=30,
        delay_steps=5, num_samples_per_mapping=80,
        phase_a_epochs=40, phase_b_epochs=40,
        lr=1e-3, seed=42,
    )
    r2['approach'] = 'dendritic_computation'
    results.append(r2)
    print(f"\n  RESULT: Phase A={r2['phase_a_final_acc']:.4f}, "
          f"Phase B={r2['phase_b_final_acc']:.4f}, "
          f"Retention A={r2['phase_a_retention_acc']:.4f}")
    
    print("\n" + "=" * 70)
    print("APPROACH 3: Neuromodulatory Gating")
    print("=" * 70)
    r3 = run_neuromodulatory_experiment(
        hidden_dim=128, state_dim=128, num_nodes=30,
        delay_steps=5, num_samples_per_mapping=80,
        phase_a_epochs=40, phase_b_epochs=40,
        lr_a=1e-3, lr_b=1e-3, lp_lr=1e-3, seed=42,
    )
    r3['approach'] = 'neuromodulatory_gating'
    results.append(r3)
    print(f"\n  RESULT: Phase A={r3['phase_a_final_acc']:.4f}, "
          f"Phase B={r3['phase_b_final_acc']:.4f}, "
          f"Retention A={r3['phase_a_retention_acc']:.4f}")
    
    # Save
    results_path = os.path.join(RESULTS_DIR, 'three_approaches.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "=" * 70)
    print("THREE APPROACHES SUMMARY")
    print("=" * 70)
    print(f"{'Approach':<30} {'PhaseA':<8} {'PhaseB':<8} {'BestB':<8} {'Retention':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['approach']:<30} {r['phase_a_final_acc']:<8.4f} "
              f"{r['phase_b_final_acc']:<8.4f} {r['phase_b_best_acc']:<8.4f} "
              f"{r['phase_a_retention_acc']:<10.4f}")
    
    return results


if __name__ == "__main__":
    results = run_all_three_approaches()
    print("\nThree approaches experiments complete.")