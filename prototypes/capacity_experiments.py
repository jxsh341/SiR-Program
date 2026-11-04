"""
High-Capacity Architecture: Deeper GNN + More Neuron Models + More Training Options

Tests:
1. Larger hidden dims (128, 256) + deeper GNN (3-4 layers)
2. Different neuron models (Adaptive LIF, Resonate & Fire, SiLIF)
3. Test on hard tasks: Reversal, MultiCue, LongDelay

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
from src.strategies.silif_integration import SiLIFIntegration, SiLIFNeuron

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# Deep GNN with multiple message passing layers
# ============================================================
class DeepGNN(nn.Module):
    """Multi-layer GNN with residual connections and LayerNorm."""
    
    def __init__(self, in_dim, hidden_dim, num_layers=3, aggr='mean'):
        super().__init__()
        self.num_layers = num_layers
        self.layers = nn.ModuleList()
        self.norms = nn.ModuleList()
        
        # Input projection
        self.input_proj = nn.Linear(in_dim, hidden_dim)
        
        for i in range(num_layers):
            self.layers.append(GNNLayer(hidden_dim, hidden_dim, aggr=aggr))
            self.norms.append(nn.LayerNorm(hidden_dim))
        
        self.output_proj = nn.Linear(hidden_dim, hidden_dim)
    
    def forward(self, x, edge_index, edge_attr=None):
        x = self.input_proj(x)
        x = torch.relu(x)
        
        for i in range(self.num_layers):
            residual = x
            x = self.layers[i](x, edge_index, edge_attr)
            x = self.norms[i](x)
            x = torch.relu(x + residual)  # residual connection
        
        x = self.output_proj(x)
        return x


class GNNLayer(nn.Module):
    """Simple message passing GNN layer."""
    
    def __init__(self, in_dim, out_dim, aggr='mean'):
        super().__init__()
        self.in_dim = in_dim
        self.out_dim = out_dim
        self.aggr = aggr
        self.msg_fn = nn.Sequential(
            nn.Linear(in_dim * 2, out_dim),
            nn.LayerNorm(out_dim),
            nn.GELU(),
        )
        self.update_fn = nn.Sequential(
            nn.Linear(in_dim + out_dim, out_dim),
            nn.LayerNorm(out_dim),
            nn.GELU(),
        )
        self.residual = nn.Linear(in_dim, out_dim) if in_dim != out_dim else nn.Identity()
    
    def forward(self, x, edge_index, edge_attr=None):
        batched = x.dim() == 3
        if batched:
            B, N, F = x.shape
            x_flat = x.reshape(-1, F)
            
            if edge_index.dim() == 3:
                edge_index_flat = edge_index.transpose(0, 1).reshape(2, -1)
                offsets = torch.arange(B, device=x.device).view(B, 1, 1).expand(-1, 2, edge_index.shape[-1])
                edge_index_flat = (edge_index + offsets).reshape(2, -1)
            elif edge_index.dim() == 2:
                offsets = torch.arange(B, device=x.device) * N
                edge_index_flat = edge_index.unsqueeze(0) + offsets.view(B, 1, 1)
                edge_index_flat = edge_index_flat.reshape(2, -1)
            else:
                edge_index_flat = edge_index
            
            out_flat = self._message_pass(x_flat, edge_index_flat, edge_attr)
            return out_flat.view(B, N, -1)
        else:
            return self._message_pass(x, edge_index, edge_attr)
    
    def _message_pass(self, x, edge_index, edge_attr):
        src, dst = edge_index[0], edge_index[1]
        x_src, x_dst = x[src], x[dst]
        msg_input = torch.cat([x_src, x_dst], dim=-1)
        messages = self.msg_fn(msg_input)
        
        aggr_msg = torch.zeros(x.size(0), self.out_dim, device=x.device)
        aggr_msg.index_add_(0, dst, messages)
        deg = torch.bincount(dst, minlength=x.size(0)).float().clamp(min=1)
        aggr_msg = aggr_msg / deg.unsqueeze(1)
        
        update_input = torch.cat([x, aggr_msg], dim=-1)
        out = self.update_fn(update_input)
        return out + self.residual(x)


# ============================================================
# Different Neuron Models
# ============================================================
class AdaptiveLIFNeuron(nn.Module):
    """Adaptive LIF with spike-frequency adaptation."""
    
    def __init__(self, state_dim, input_dim, threshold=1.0, dt=0.01,
                 tau_mem=20.0, tau_w=200.0, a=0.01, b=0.0,
                 surrogate_slope=25.0, learnable_params=True):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold
        self.dt = dt
        self.surrogate_slope = surrogate_slope
        
        # Decay factors
        alpha = torch.exp(torch.tensor(-dt / tau_mem))
        beta = torch.exp(torch.tensor(-dt / tau_w))
        
        if learnable_params:
            self.alpha = nn.Parameter(torch.full((state_dim,), alpha.item()))
            self.beta = nn.Parameter(torch.full((state_dim,), beta.item()))
            self.a = nn.Parameter(torch.full((state_dim,), a))
            self.b = nn.Parameter(torch.full((state_dim,), b))
        else:
            self.register_buffer('alpha', torch.full((state_dim,), alpha.item()))
            self.register_buffer('beta', torch.full((state_dim,), beta.item()))
            self.register_buffer('a', torch.full((state_dim,), a))
            self.register_buffer('b', torch.full((state_dim,), b))
        
        # Input projection
        self.W_in = nn.Linear(input_dim, state_dim)
        self.W_rec = nn.Linear(state_dim, state_dim, bias=False)
    
    def reset_state(self, batch_size=1, device=None):
        device = device or next(self.parameters()).device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),  # u
            torch.zeros(batch_size, self.state_dim, device=device),  # w
        )
    
    def forward(self, input_current, state):
        u, w = state
        I = self.W_in(input_current)
        rec = self.W_rec(u)
        
        # Adaptive LIF dynamics
        w_new = self.beta * w + self.a * u + self.b * (u >= self.threshold).float()
        u_new = self.alpha * u + I + rec - (u >= self.threshold).float() * self.threshold
        
        # Surrogate gradient
        s_hard = (u_new >= self.threshold).float()
        if self.training:
            x_sig = torch.sigmoid(self.surrogate_slope * (u_new - self.threshold))
            s_soft = x_sig
            s_out = s_soft + (s_hard - s_soft).detach()
        else:
            s_out = s_hard
        
        return s_out, (u_new, w_new)


class ResonateFireNeuron(nn.Module):
    """Resonate & Fire neuron with complex-valued dynamics (oscillatory)."""
    
    def __init__(self, state_dim, input_dim, threshold=1.0, dt=0.01,
                 alpha_real=0.95, alpha_img=0.3, surrogate_slope=25.0,
                 learnable_params=True):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold
        self.dt = dt
        self.surrogate_slope = surrogate_slope
        
        # Complex transition: alpha = exp((-lambda_real + i*lambda_img) * dt)
        if learnable_params:
            self.lambda_real = nn.Parameter(torch.full((state_dim,), -torch.log(torch.tensor(1.0/alpha_real)).item() / dt))
            self.lambda_img = nn.Parameter(torch.full((state_dim,), alpha_img / dt))
        else:
            self.register_buffer('lambda_real', torch.full((state_dim,), -torch.log(torch.tensor(1.0/alpha_real)).item() / dt))
            self.register_buffer('lambda_img', torch.full((state_dim,), alpha_img / dt))
        
        self.W_in = nn.Linear(input_dim, state_dim * 2)  # real + imag
        self.W_rec = nn.Linear(state_dim * 2, state_dim * 2, bias=False)
    
    def reset_state(self, batch_size=1, device=None):
        device = device or next(self.parameters()).device
        return torch.zeros(batch_size, self.state_dim * 2, device=device)  # [real, imag]
    
    def forward(self, input_current, state):
        # state is [real, imag] concatenated
        B = state.size(0)
        state_c = state.view(B, self.state_dim, 2)  # [B, state_dim, 2]
        z_real = state_c[..., 0]
        z_imag = state_c[..., 1]
        
        # Complex multiplication: z * alpha where alpha = exp((-lambda_real + i*lambda_img) * dt)
        lambda_real = torch.exp(-self.lambda_real * self.dt)
        lambda_img = self.lambda_img * self.dt
        
        # z * exp((-lambda_real + i*lambda_img)*dt)
        # = exp(-lambda_real*dt) * (cos(lambda_img*dt) + i*sin(lambda_img*dt)) * z
        cos_t = torch.cos(lambda_img)
        sin_t = torch.sin(lambda_img)
        
        decay = torch.exp(-self.lambda_real * self.dt)
        
        new_real = decay * (cos_t * z_real - sin_t * z_imag)
        new_imag = decay * (sin_t * z_real + cos_t * z_imag)
        
        # Add input
        I = self.W_in(input_current).view(B, self.state_dim, 2)
        new_real = new_real + I[..., 0]
        new_imag = new_imag + I[..., 1]
        
        # Recurrent
        rec = self.W_rec(state).view(B, self.state_dim, 2)
        new_real = new_real + rec[..., 0]
        new_imag = new_imag + rec[..., 1]
        
        # Magnitude-based spiking
        magnitude = torch.sqrt(new_real**2 + new_imag**2 + 1e-8)
        s_hard = (magnitude >= self.threshold).float()
        
        if self.training:
            x_sig = torch.sigmoid(self.surrogate_slope * (magnitude - self.threshold))
            s_soft = x_sig
            s_out = s_soft + (s_hard - s_soft).detach()
        else:
            s_out = s_hard
        
        # Reset on spike
        new_real = new_real - s_out * self.threshold
        new_imag = new_imag - s_out * self.threshold
        
        new_state = torch.stack([new_real, new_imag], dim=-1).view(B, -1)
        return s_out, new_state


# ============================================================
# High-Capacity Integration Model
# ============================================================
class HighCapacityIntegration(nn.Module):
    """
    Deep GNN + choice of neuron model + readout.
    
    Neuron models: 'silif', 'adaptive_lif', 'resonate_fire'
    """
    
    def __init__(self, node_feat_dim, hidden_dim, ssm_state_dim, num_classes,
                 neuron_model='silif', num_gnn_layers=3, threshold=0.5,
                 surrogate_slope=25.0, enable_local_plasticity=False):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.ssm_state_dim = ssm_state_dim
        self.num_classes = num_classes
        self.neuron_model = neuron_model
        
        # Deep GNN encoder
        self.gnn = DeepGNN(node_feat_dim, hidden_dim, num_layers=num_gnn_layers)
        
        # Projection to neuron input
        self.to_neuron_input = nn.Linear(hidden_dim, ssm_state_dim)
        
        # Neuron model
        if neuron_model == 'silif':
            self.neuron = SiLIFNeuron(
                state_dim=ssm_state_dim, input_dim=ssm_state_dim,
                threshold=threshold, surrogate_slope=surrogate_slope,
                ssm_type='diagonal'
            )
        elif neuron_model == 'adaptive_lif':
            self.neuron = AdaptiveLIFNeuron(
                state_dim=ssm_state_dim, input_dim=ssm_state_dim,
                threshold=threshold, surrogate_slope=surrogate_slope
            )
        elif neuron_model == 'resonate_fire':
            self.neuron = ResonateFireNeuron(
                state_dim=ssm_state_dim, input_dim=ssm_state_dim,
                threshold=threshold, surrogate_slope=surrogate_slope
            )
        else:
            raise ValueError(f"Unknown neuron model: {neuron_model}")
        
        # Readout
        self.readout = nn.Sequential(
            nn.Linear(ssm_state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )
        
        # Local plasticity (only for SiLIF currently)
        self.enable_local_plasticity = enable_local_plasticity and neuron_model == 'silif'
        if self.enable_local_plasticity:
            self.plasticity_lr = nn.Parameter(torch.tensor(1e-3))
            self.register_buffer('eligibility_trace', torch.zeros(ssm_state_dim, ssm_state_dim))
    
    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        if self.neuron_model == 'resonate_fire':
            return torch.zeros(batch_size, self.ssm_state_dim * 2, device=device)
        elif self.neuron_model == 'adaptive_lif':
            return (
                torch.zeros(batch_size, self.ssm_state_dim, device=device),
                torch.zeros(batch_size, self.ssm_state_dim, device=device),
            )
        else:  # silif
            return (
                torch.zeros(batch_size, self.ssm_state_dim, device=device),
                torch.zeros(batch_size, self.ssm_state_dim, device=device),
                torch.zeros(batch_size, self.ssm_state_dim, device=device),
            )
    
    def forward(self, graph, state=None):
        batch_size = graph.node_features.size(0) if graph.node_features.dim() == 3 else 1
        device = graph.node_features.device
        
        if state is None:
            state = self.init_state(batch_size)
        
        # GNN encoding (deep)
        x = graph.node_features
        if not x.is_contiguous():
            x = x.contiguous()
        edge_index = graph.edge_index
        
        h = self.gnn(x, edge_index)
        
        # Pool to graph-level
        if h.dim() == 3:
            pooled = h.mean(dim=1)  # [batch, hidden_dim]
        else:
            pooled = h
        
        # Project to neuron input
        ssm_input = self.to_neuron_input(pooled)  # [batch, ssm_state_dim]
        
        # Neuron forward
        spikes, new_state = self.neuron(ssm_input, state)
        
        # Readout from neuron state
        if self.neuron_model == 'resonate_fire':
            # Use magnitude as state representation
            B = new_state.size(0)
            state_c = new_state.view(B, self.ssm_state_dim, 2)
            magnitude = torch.sqrt(state_c[..., 0]**2 + state_c[..., 1]**2 + 1e-8)
            readout_input = magnitude
        elif self.neuron_model == 'adaptive_lif':
            readout_input = new_state[0]  # u
        else:  # silif
            readout_input = new_state[0]  # u
        
        predictions = self.readout(readout_input)
        
        # Surrogate gradients
        surrogate_grads = {
            'neuron_surrogate': self.neuron.surrogate_gradient(new_state[0]) if hasattr(self.neuron, 'surrogate_gradient') else None
        }
        
        # Local plasticity
        local_updates = {}
        if self.enable_local_plasticity and self.training:
            if hasattr(self.neuron, 'compute_local_plasticity'):
                local_updates = self.neuron.compute_local_plasticity(
                    ssm_input, spikes, self.eligibility_trace
                )
        
        output = type('IntegrationOutput', (), {
            'predictions': predictions,
            'spiking_state': new_state,
            'continuous_state': pooled,
            'surrogate_gradients': surrogate_grads,
            'local_plasticity_updates': local_updates,
        })()
        
        if state is not None:
            return output, new_state
        return output


def train_high_capacity(generate_fn, task_name, neuron_model, lp, delay_steps,
                        hidden_dim=128, ssm_dim=128, num_gnn_layers=3,
                        n_epochs=30, lr=5e-4, threshold=0.5,
                        num_samples=100, num_nodes=30, batch_size=16, seed=42):
    """Train high-capacity model on a task."""
    features, targets, adjacency = generate_fn(num_nodes, num_samples, delay_steps, seed=seed)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    model = HighCapacityIntegration(
        node_feat_dim=3, hidden_dim=hidden_dim, ssm_state_dim=ssm_dim,
        num_classes=2, neuron_model=neuron_model,
        num_gnn_layers=num_gnn_layers, threshold=threshold,
        enable_local_plasticity=lp,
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

            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index.unsqueeze(0).expand(x_t.shape[0], -1, -1),
                )
                if t < seq_len - 1:
                    # Detach state for truncated BPTT
                    if isinstance(state, tuple):
                        state = tuple(s.detach() for s in state)
                    else:
                        state = state.detach()
                
                output, state = model(gd, state=state)
                
                if t == seq_len - 1:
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
                output = None
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(
                        node_features=x_t,
                        edge_index=edge_index.unsqueeze(0).expand(x_t.shape[0], -1, -1),
                    )
                    output, state = model(gd, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  {task_name} {neuron_model} LP={lp} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'task': task_name,
        'neuron_model': neuron_model,
        'local_plasticity': lp,
        'delay_steps': delay_steps,
        'hidden_dim': hidden_dim,
        'ssm_dim': ssm_dim,
        'num_gnn_layers': num_gnn_layers,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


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
        if i >= num_samples // 2:
            label = 1 - base_label
        else:
            label = base_label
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
# Run High-Capacity Experiments
# ============================================================
def run_capacity_experiments():
    results = []

    configs = [
        # (neuron_model, lp, delay, hidden, ssm, gnn_layers)
        ('silif', False, 5, 128, 128, 3),
        ('silif', True, 5, 128, 128, 3),
        ('silif', False, 10, 256, 256, 4),
        ('silif', True, 10, 256, 256, 4),
        ('adaptive_lif', False, 5, 128, 128, 3),
        ('adaptive_lif', True, 5, 128, 128, 3),
        ('resonate_fire', False, 5, 128, 128, 3),
        ('resonate_fire', True, 5, 128, 128, 3),
    ]

    # Task 1: Reversal
    print("\n" + "=" * 70)
    print("TASK 1: Reversal Learning (High Capacity)")
    print("=" * 70)
    for nm, lp, delay, hd, sd, nl in configs:
        if delay != 5:
            continue
        print(f"\n--- {nm} LP={lp} hidden={hd} gnn_layers={nl} ---")
        result = train_high_capacity(
            generate_reversal_data, "Reversal", neuron_model=nm, lp=lp,
            delay_steps=delay, hidden_dim=hd, ssm_dim=sd,
            num_gnn_layers=nl, n_epochs=25, lr=5e-4, threshold=0.5,
            num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 2: MultiCue
    print("\n" + "=" * 70)
    print("TASK 2: Multiple Interleaved Cues (High Capacity)")
    print("=" * 70)
    for nm, lp, delay, hd, sd, nl in configs:
        if delay != 8:
            continue
        print(f"\n--- {nm} LP={lp} hidden={hd} gnn_layers={nl} ---")
        result = train_high_capacity(
            generate_multi_cue_data, "MultiCue", neuron_model=nm, lp=lp,
            delay_steps=delay, hidden_dim=hd, ssm_dim=sd,
            num_gnn_layers=nl, n_epochs=25, lr=5e-4, threshold=0.5,
            num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 3: Long Delay
    print("\n" + "=" * 70)
    print("TASK 3: Long Delay 50 (High Capacity)")
    print("=" * 70)
    for nm, lp, delay, hd, sd, nl in configs:
        if delay != 10:
            continue
        print(f"\n--- {nm} LP={lp} hidden={hd} gnn_layers={nl} ---")
        result = train_high_capacity(
            generate_long_delay_data, "LongDelay", neuron_model=nm, lp=lp,
            delay_steps=delay, hidden_dim=hd, ssm_dim=sd,
            num_gnn_layers=nl, n_epochs=25, lr=5e-4, threshold=0.5,
            num_samples=60, num_nodes=30, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'capacity_experiments.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("CAPACITY EXPERIMENTS SUMMARY")
    print("=" * 70)
    print(f"{'Neuron':<16} {'LP':<6} {'Delay':<8} {'Hidden':<8} {'GNN':<6} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['neuron_model']:<16} {str(r['local_plasticity']):<6} "
              f"{r['delay_steps']:<8} {r['hidden_dim']:<8} {r['num_gnn_layers']:<6} "
              f"{r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_capacity_experiments()
    print("\nCapacity experiments complete.")