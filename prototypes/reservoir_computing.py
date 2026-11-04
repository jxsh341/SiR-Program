"""
Reservoir Computing (Echo State Network) for spiking + continuous hybrid.

Core idea: Fix random recurrent weights (SSM + spiking recurrent), only train
the readout. Avoids vanishing gradients through time entirely.

Two variants tested:
1. Pure reservoir: recurrent weights frozen, only readout trained via SGD
2. Reservoir + local plasticity: recurrent updated by LP only (no BPTT through time)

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
# Reservoir: Fixed random recurrent spiking + continuous state
# ============================================================
class ReservoirLayer(nn.Module):
    """
    Fixed random recurrent layer: spiking neurons + continuous SSM-like state.
    Recurrent weights are frozen (not trainable).
    
    If enable_local_plasticity=True, local three-factor Hebbian updates
    modify the recurrent weights online (no BPTT through time).
    """
    
    def __init__(self, state_dim, input_dim, threshold=0.5, spectral_radius=0.9,
                 dt=0.01, enable_local_plasticity=False, plasticity_lr=1e-3,
                 seed=42):
        super().__init__()
        self.state_dim = state_dim
        self.input_dim = input_dim
        self.threshold = threshold
        self.dt = dt
        self.enable_local_plasticity = enable_local_plasticity
        self.plasticity_lr = plasticity_lr
        
        torch.manual_seed(seed)
        
        # Fixed random recurrent weights (spectral radius bounded)
        W_rec = torch.randn(state_dim, state_dim)
        # Scale to target spectral radius
        eigvals = torch.linalg.eigvals(W_rec)
        current_radius = torch.abs(eigvals).max().item()
        W_rec = W_rec * (spectral_radius / current_radius)
        self.register_buffer('W_rec', W_rec)
        
        # Fixed random input weights
        self.register_buffer('W_in', torch.randn(state_dim, input_dim))
        
        # Fixed random SSM-like transition (diagonal A with learnable-ish decay)
        # A is fixed but can be modified by local plasticity
        self.register_buffer('A_diag', torch.full((state_dim,), 0.9))
        self.register_buffer('B', torch.randn(state_dim, input_dim) * 0.1)
        
        # Input gain (trainable - lets network self-regulate activity)
        self.input_gain = nn.Parameter(torch.tensor(1.0))
    
    def reset_state(self, batch_size=1, device=None):
        device = device or self.W_rec.device
        return (
            torch.zeros(batch_size, self.state_dim, device=device),  # u (membrane / SSM state)
            torch.zeros(batch_size, self.state_dim, device=device),  # w (adaptation / eligibility)
        )
    
    def forward(self, input_current, state):
        """
        input_current: [batch, input_dim] - synaptic current
        state: (u, w) tuple
        Returns: (spikes, new_state)
        """
        u, w = state
        I = input_current * self.input_gain
        
        # Recurrent input from spikes
        rec_input = torch.matmul(u, self.W_rec.t())  # u acts as recurrent signal
        
        # SSM state transition: u_{t+1} = A * u_t + B * I_t + recurrent
        new_u = self.A_diag.unsqueeze(0) * u + torch.matmul(I, self.B.t()) + rec_input * 0.1
        
        # Spike generation
        spikes = (new_u >= self.threshold).float()
        
        # Soft reset
        new_u = new_u - spikes * (self.threshold - 0.1)
        
        # Local plasticity eligibility trace (Hebbian: pre * post)
        if self.enable_local_plasticity and self.training:
            # Hebbian update on recurrent weights: delta_W = lr * pre * post
            # pre = u (pre-synaptic), post = spikes (post-synaptic)
            pre = u.unsqueeze(2)  # [batch, state_dim, 1]
            post = spikes.unsqueeze(1)  # [batch, 1, state_dim]
            hebbian = torch.matmul(pre, post)  # [batch, state_dim, state_dim]
            hebbian_mean = hebbian.mean(dim=0)  # [state_dim, state_dim]
            
            # Apply local update to W_rec (in-place, no autograd)
            with torch.no_grad():
                self.W_rec += self.plasticity_lr * hebbian_mean
                # Renormalize to maintain spectral radius
                eigvals = torch.linalg.eigvals(self.W_rec)
                current_radius = torch.abs(eigvals).max().item()
                if current_radius > 0:
                    self.W_rec *= (0.9 / current_radius)
        
        new_w = w  # adaptation not used in this simple version
        
        return spikes, (new_u, new_w)


# ============================================================
# Reservoir Model: Fixed reservoir + trainable readout
# ============================================================
class ReservoirModel(nn.Module):
    """
    Reservoir computing model.
    
    - ReservoirLayer: fixed random recurrent weights (optionally updated by LP)
    - Readout: trainable linear layer from reservoir state to output
    
    Training: Only readout parameters get gradients. Reservoir is either
    frozen or updated by local plasticity (no BPTT through time).
    """
    
    def __init__(self, node_feat_dim, reservoir_dim, num_classes,
                 enable_local_plasticity=False, plasticity_lr=1e-3,
                 spectral_radius=0.9, seed=42):
        super().__init__()
        self.node_feat_dim = node_feat_dim
        self.reservoir_dim = reservoir_dim
        
        # Fixed random input projection (node features -> reservoir input)
        self.register_buffer('W_input_proj', torch.randn(reservoir_dim, node_feat_dim))
        
        # Reservoir (fixed recurrent, optional LP updates)
        self.reservoir = ReservoirLayer(
            state_dim=reservoir_dim, input_dim=reservoir_dim,
            threshold=0.5, spectral_radius=spectral_radius,
            enable_local_plasticity=enable_local_plasticity,
            plasticity_lr=plasticity_lr, seed=seed
        )
        
        # Trainable readout
        self.readout = nn.Linear(reservoir_dim, num_classes)
    
    def init_state(self, batch_size=1):
        device = self.readout.weight.device
        return self.reservoir.reset_state(batch_size, device)
    
    def forward(self, graph, state=None):
        batch_size = graph.node_features.size(0) if graph.node_features.dim() == 3 else 1
        device = graph.node_features.device
        
        if state is None:
            state = self.init_state(batch_size)
        
        # Project node features to reservoir input dimension
        x = graph.node_features
        if x.dim() == 3:
            # [batch, nodes, feat] -> pool over nodes -> [batch, feat]
            x_pooled = x.mean(dim=1)
        else:
            x_pooled = x
        
        reservoir_input = torch.matmul(x_pooled, self.W_input_proj.t())  # [batch, reservoir_dim]
        
        # Reservoir forward (detach from autograd - reservoir is not trained via BPTT)
        with torch.no_grad():
            spikes, new_state = self.reservoir(reservoir_input, state)
        
        # Readout from reservoir state (u) - only readout gets gradients
        predictions = self.readout(new_state[0].detach())
        
        output = type('ReservoirOutput', (), {
            'predictions': predictions,
            'spiking_state': new_state,
            'continuous_state': new_state[0],
        })()
        
        return output, new_state


# ============================================================
# Training: Only readout gets gradients (pure reservoir)
# ============================================================
def train_reservoir(generate_fn, task_name, lp, delay_steps,
                    reservoir_dim=128, n_epochs=50, lr=1e-2,
                    threshold=0.5, spectral_radius=0.9,
                    num_samples=100, num_nodes=30, batch_size=16, seed=42,
                    plasticity_lr=1e-3):
    """
    Train reservoir model. Only readout parameters get gradients.
    If lp=True, recurrent weights updated by local plasticity only.
    """
    features, targets, adjacency = generate_fn(num_nodes, num_samples, delay_steps, seed=seed)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    model = ReservoirModel(
        node_feat_dim=3, reservoir_dim=reservoir_dim, num_classes=2,
        enable_local_plasticity=lp, plasticity_lr=plasticity_lr,
        spectral_radius=spectral_radius, seed=seed,
    )
    
    # Only readout parameters are trainable via gradient descent
    trainable_params = [p for p in model.readout.parameters()] + \
                       ([model.reservoir.input_gain] if hasattr(model.reservoir, 'input_gain') else [])
    optimizer = torch.optim.Adam(trainable_params, lr=lr)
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
                    edge_index=adjacency.nonzero().t().contiguous().unsqueeze(0).expand(x_t.shape[0], -1, -1),
                )
                
                output, state = model(gd, state=state)
                
                if t == seq_len - 1:
                    loss = criterion(output.predictions, y_batch)
                    optimizer.zero_grad()
                    loss.backward()
                    optimizer.step()
                    epoch_losses.append(loss.item())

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
                        edge_index=adjacency.nonzero().t().contiguous().unsqueeze(0).expand(x_t.shape[0], -1, -1),
                    )
                    output, state = model(gd, state=state)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  {task_name} LP={lp} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'task': task_name,
        'method': 'reservoir',
        'local_plasticity': lp,
        'delay_steps': delay_steps,
        'reservoir_dim': reservoir_dim,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


# ============================================================
# Run Reservoir Experiments
# ============================================================
def run_reservoir_experiments():
    results = []

    configs = [
        # (lp, delay, reservoir_dim, spectral_radius)
        (False, 5, 128, 0.9),
        (True, 5, 128, 0.9),
        (False, 8, 128, 0.9),
        (True, 8, 128, 0.9),
        (False, 50, 128, 0.9),
        (True, 50, 128, 0.9),
        # Larger reservoir
        (False, 50, 256, 0.9),
        (True, 50, 256, 0.9),
        # Different spectral radius
        (False, 50, 128, 0.99),
        (True, 50, 128, 0.99),
    ]

    # Task 1: Reversal
    print("\n" + "=" * 70)
    print("TASK 1: Reversal Learning (Reservoir Computing)")
    print("=" * 70)
    for lp, delay, hd, sr in configs:
        if delay != 5:
            continue
        print(f"\n--- LP={lp} reservoir={hd} spectral_radius={sr} ---")
        result = train_reservoir(
            generate_reversal_data, "Reversal", lp=lp, delay_steps=delay,
            reservoir_dim=hd, n_epochs=40, lr=1e-2, threshold=0.5,
            spectral_radius=sr, num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 2: MultiCue
    print("\n" + "=" * 70)
    print("TASK 2: Multiple Interleaved Cues (Reservoir Computing)")
    print("=" * 70)
    for lp, delay, hd, sr in configs:
        if delay != 8:
            continue
        print(f"\n--- LP={lp} reservoir={hd} spectral_radius={sr} ---")
        result = train_reservoir(
            generate_multi_cue_data, "MultiCue", lp=lp, delay_steps=delay,
            reservoir_dim=hd, n_epochs=40, lr=1e-2, threshold=0.5,
            spectral_radius=sr, num_samples=80, num_nodes=30, batch_size=16,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 3: Long Delay
    print("\n" + "=" * 70)
    print("TASK 3: Long Delay 50 (Reservoir Computing)")
    print("=" * 70)
    for lp, delay, hd, sr in configs:
        if delay != 50:
            continue
        print(f"\n--- LP={lp} reservoir={hd} spectral_radius={sr} ---")
        result = train_reservoir(
            generate_long_delay_data, "LongDelay", lp=lp, delay_steps=delay,
            reservoir_dim=hd, n_epochs=40, lr=1e-2, threshold=0.5,
            spectral_radius=sr, num_samples=60, num_nodes=30, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'reservoir_computing.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("RESERVOIR COMPUTING SUMMARY")
    print("=" * 70)
    print(f"{'LP':<6} {'Delay':<8} {'Reservoir':<10} {'SpecRad':<9} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{str(r['local_plasticity']):<6} {r['delay_steps']:<8} "
              f"{r['reservoir_dim']:<10} {r.get('spectral_radius', 'N/A'):<9} "
              f"{r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_reservoir_experiments()
    print("\nReservoir computing experiments complete.")