"""
Fast ablation: truncated BPTT (detach state between time steps).
Tests LP=ON vs LP=OFF on delay=2 cue task.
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
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    for i in range(num_nodes):
        A[i, (i + 1) % num_nodes] = 1.0
        A[(i + 1) % num_nodes, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_cue_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        target = cue_node % 2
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
        targets.append(target)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def run_one(lp, delay_steps, hidden_dim=32, ssm_dim=32, n_epochs=20, lr=1e-3,
            threshold=0.3, num_samples=60, num_nodes=20, batch_size=8, seed=42):
    features, targets, adjacency = generate_cue_delay_data(
        num_nodes, num_samples, delay_steps, seed=seed
    )
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    config = {
        'node_feat_dim': 3, 'hidden_dim': hidden_dim, 'ssm_state_dim': ssm_dim,
        'num_classes': 2, 'ssm_type': 'diagonal',
        'threshold': threshold,
        'surrogate_fn': 'fast_sigmoid', 'surrogate_slope': 25.0,
        'enable_local_plasticity': lp,
        'plasticity_lr': 1e-3,
    }
    model = SiLIFIntegration(config)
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

            # Truncated BPTT: detach state at each step except last
            spiking_state, continuous_state = model.init_state(bs)

            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index.unsqueeze(0).expand(x_t.shape[0], -1, -1),
                )

                # Detach state from graph (truncated BPTT) except at final step
                if t < seq_len - 1:
                    if isinstance(spiking_state, tuple):
                        spiking_state = tuple(s.detach() for s in spiking_state)
                    else:
                        spiking_state = spiking_state.detach()
                    continuous_state = continuous_state.detach()

                output, (spiking_state, continuous_state) = model(
                    gd, spiking_state=spiking_state, continuous_state=continuous_state
                )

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

        if epoch % 5 == 0 or epoch == n_epochs - 1:
            print(f"  LP={lp}, delay={delay_steps}, Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'local_plasticity': lp,
        'delay_steps': delay_steps,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'initial_loss': history['train_loss'][0] if history['train_loss'] else 0,
        'final_test_acc': history['test_acc'][-1],
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


def run_ablation():
    results = []
    for lp, delay in [(True, 2), (False, 2), (True, 10), (False, 10)]:
        print(f"\n{'='*50}")
        print(f"LP={lp}, delay={delay}")
        print(f"{'='*50}")
        result = run_one(lp=lp, delay_steps=delay, hidden_dim=32, ssm_dim=32,
                         n_epochs=20, lr=1e-3, threshold=0.3,
                         num_samples=60, num_nodes=20, batch_size=8)
        results.append(result)
        print(f"  Result: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'ablation_truncated.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 50)
    print("ABLATION SUMMARY (truncated BPTT)")
    print("=" * 50)
    print(f"{'Config':<20} {'Final Loss':<12} {'Best Acc':<10}")
    print("-" * 50)
    for r in results:
        label = f"LP={r['local_plasticity']}, delay={r['delay_steps']}"
        print(f"{label:<20} {r['final_loss']:<12.4f} {r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_ablation()
    print("\nAblation complete.")