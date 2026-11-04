"""
Cue-Learning with Delays — ALS-style benchmark (synthetic, built in SIR program dir only)

Task: A cue is written into a graph feature channel at t=0. The model must retain
the cue information across a delay period (blank observations), then produce the
correct response. This tests whether the continuous SSM state can carry computed
answers across delays while spiking dynamics handle the input/output transitions.
"""

import os
import json
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData
from src.strategies.silif_integration import SiLIFIntegration

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


def make_ring_adjacency(num_nodes, seed=42):
    """Ring graph — anatomical constraint (fixed, not learned)."""
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    for i in range(num_nodes):
        A[i, (i + 1) % num_nodes] = 1.0
        A[(i + 1) % num_nodes, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_cue_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Cue-learning with delay.
    
    Input: [num_nodes, 3] features
      - Channel 0: cue marker (2.0 at cue node, -2.0 at target node)
      - Channel 1: blank during delay (0.0)
      - Channel 2: response query (1.0 at response time)
    
    Target: class = cue_node % 2 (binary classification of cue location parity)
    
    The model receives the cue at t=0, then (delay_steps) blank steps,
    then a response query. It must maintain the cue info in state.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    
    features = []  # [num_samples, delay_steps + 2, num_nodes, 3]
    targets = []   # [num_samples]
    
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        target = cue_node % 2
        
        # Build sequence: cue step + delay steps + response step
        seq = []
        
        # Step 0: cue
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0  # cue marker
        seq.append(x_cue)
        
        # Steps 1..delay_steps: blank (no input)
        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 3)
            seq.append(x_blank)
        
        # Final step: response query
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0  # response query channel
        seq.append(x_resp)
        
        features.append(torch.stack(seq))  # [delay_steps + 2, num_nodes, 3]
        targets.append(target)
    
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def run_cue_delay_experiment(hidden_dim=64, ssm_dim=64, n_epochs=60, lr=1e-3,
                             threshold=0.3, num_samples=200, num_nodes=30,
                             delay_steps=10, batch_size=16):
    """Train on cue-learning with delays."""
    features, targets, adjacency = generate_cue_delay_data(
        num_nodes, num_samples, delay_steps, seed=42
    )
    split = int(0.8 * num_samples)
    
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    
    seq_len = train_x.shape[1]  # delay_steps + 2
    
    config = {
        'node_feat_dim': 3, 'hidden_dim': hidden_dim, 'ssm_state_dim': ssm_dim,
        'num_classes': 2, 'ssm_type': 'diagonal',
        'threshold': threshold,
        'surrogate_fn': 'fast_sigmoid', 'surrogate_slope': 25.0,
        'enable_local_plasticity': True, 'plasticity_lr': 1e-3,
    }
    model = SiLIFIntegration(config)
    
    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=n_epochs)
    criterion = nn.CrossEntropyLoss()
    
    history = {'train_loss': [], 'test_acc': [], 'spike_ratio': []}
    num_batches = (split + batch_size - 1) // batch_size
    
    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []
        epoch_spike = []
        
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]  # [batch, seq_len, num_nodes, 3]
            y_batch = train_y[start:end]
            batch_size_actual = x_batch.shape[0]

            # Initialize state once per batch, carry across time steps
            spiking_state, continuous_state = model.init_state(batch_size_actual)

            for t in range(seq_len):
                x_t = x_batch[:, t]  # [batch, num_nodes, 3]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index.unsqueeze(0).expand(x_t.shape[0], -1, -1),
                )
                output, (spiking_state, continuous_state) = model(
                    gd, spiking_state=spiking_state, continuous_state=continuous_state
                )

                # Only compute loss on the final (response) step
                if t == seq_len - 1:
                    loss = criterion(output.predictions, y_batch)
                    optimizer.zero_grad()
                    loss.backward()
                    optimizer.step()
                    epoch_losses.append(loss.item())
                    if output.spiking_state is not None:
                        epoch_spike.append(output.spiking_state.abs().mean().item())

            if epoch_losses:
                pass
        
        scheduler.step()
        
        avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
        avg_spike = sum(epoch_spike) / len(epoch_spike) if epoch_spike else 0
        history['train_loss'].append(avg_loss)
        history['spike_ratio'].append(avg_spike)
        
        # Evaluate
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                spiking_state, continuous_state = model.init_state(bs)
                output = None
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(
                        node_features=x_t,
                        edge_index=edge_index.unsqueeze(0).expand(x_t.shape[0], -1, -1),
                    )
                    output, (spiking_state, continuous_state) = model(
                        gd, spiking_state=spiking_state, continuous_state=continuous_state
                    )

                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        
        acc = correct / total
        history['test_acc'].append(acc)
        
        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}, "
                  f"spike={avg_spike:.4f}, lr={scheduler.get_last_lr()[0]:.6f}")
    
    return {
        'delay_steps': delay_steps,
        'hidden_dim': hidden_dim, 'ssm_dim': ssm_dim, 'n_epochs': n_epochs,
        'threshold': threshold,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'initial_loss': history['train_loss'][0] if history['train_loss'] else 0,
        'final_test_acc': history['test_acc'][-1],
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'final_spike_ratio': history['spike_ratio'][-1] if history['spike_ratio'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
        'spike_history': history['spike_ratio'],
    }


def run_delay_sweep():
    """Test different delay lengths — the core question: can state retain info?"""
    results = []
    
    for delay in [0, 5, 10]:
        print(f"\n{'='*60}")
        print(f"Cue-Learning: delay={delay} steps")
        print(f"{'='*60}")
        result = run_cue_delay_experiment(
            hidden_dim=32, ssm_dim=32, n_epochs=15, lr=1e-3,
            threshold=0.3, num_samples=40, num_nodes=20,
            delay_steps=delay, batch_size=8,
        )
        results.append(result)
        print(f"Result: final_loss={result['final_loss']:.4f}, "
              f"best_acc={result['best_test_acc']:.4f}, "
              f"final_spike={result['final_spike_ratio']:.4f}")
    
    results_path = os.path.join(RESULTS_DIR, 'cue_delay_sweep.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "=" * 70)
    print("SUMMARY: Delay Sweep (can state retain info across delays?)")
    print("=" * 70)
    print(f"{'Delay':<8} {'Final Loss':<12} {'Best Acc':<10} {'Spike Ratio':<12}")
    print("-" * 70)
    for r in results:
        print(f"{r['delay_steps']:<8} {r['final_loss']:<12.4f} "
              f"{r['best_test_acc']:<10.4f} {r['final_spike_ratio']:<12.4f}")
    
    return results


if __name__ == "__main__":
    results = run_delay_sweep()
    print("\nCue-delay sweep complete.")