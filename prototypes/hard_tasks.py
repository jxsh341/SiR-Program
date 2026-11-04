"""
Hard tasks that stress-test the hybrid spiking-continuous architecture:

1. Reversal Learning: cue→action mapping flips after half the training
   - Tests: can local plasticity help adapt when BPTT gradients fight old weights?

2. Multiple Interleaved Cues: two cues presented, response depends on combination
   - Tests: can state disambiguate overlapping information?

3. Long Delay (50+ steps): cue must be retained across long blank period
   - Tests: can SSM state persist information; do gradients vanish?

Each task runs with LP=ON and LP=OFF for ablation comparison.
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


# ============================================================
# Task 1: Reversal Learning
# ============================================================
def generate_reversal_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    First half: cue_node % 2 == 0 → class 0, else class 1
    Second half: mapping flipped (cue_node % 2 == 0 → class 1, else class 0)
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for i in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        base_label = cue_node % 2
        # Flip after half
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


# ============================================================
# Task 2: Multiple Interleaved Cues
# ============================================================
def generate_multi_cue_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Two cues presented at different times. Response = XOR of their parity.
    Cue A at step 0, Cue B at step delay_steps//2.
    Response = (cueA_node % 2) XOR (cueB_node % 2)
    """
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
        # Step 0: Cue A
        x_a = torch.zeros(num_nodes, 3)
        x_a[cue_a, 0] = 2.0
        seq.append(x_a)
        # Steps 1..delay_steps//2 - 1: blank
        for _ in range(delay_steps // 2 - 1):
            seq.append(torch.zeros(num_nodes, 3))
        # Step delay_steps//2: Cue B (different channel)
        x_b = torch.zeros(num_nodes, 3)
        x_b[cue_b, 1] = 2.0  # channel 1 for cue B
        seq.append(x_b)
        # Remaining blank steps
        remaining = delay_steps - delay_steps // 2
        for _ in range(remaining):
            seq.append(torch.zeros(num_nodes, 3))
        # Final: response query
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


# ============================================================
# Task 3: Long Delay (50+ steps)
# ============================================================
def generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    """
    Simple cue → parity classification with very long delay.
    Tests state retention and gradient vanishing.
    """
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
# Training Loop (truncated BPTT)
# ============================================================
def train_task(generate_fn, task_name, lp, delay_steps, hidden_dim=32, ssm_dim=32,
               n_epochs=25, lr=1e-3, threshold=0.3, num_samples=80, num_nodes=20,
               batch_size=8, seed=42):
    features, targets, adjacency = generate_fn(num_nodes, num_samples, delay_steps, seed=seed)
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
            spiking_state, continuous_state = model.init_state(bs)

            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index.unsqueeze(0).expand(x_t.shape[0], -1, -1),
                )
                if t < seq_len - 1:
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
            print(f"  {task_name} LP={lp} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'task': task_name,
        'local_plasticity': lp,
        'delay_steps': delay_steps,
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'initial_loss': history['train_loss'][0] if history['train_loss'] else 0,
        'final_test_acc': history['test_acc'][-1],
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


# ============================================================
# Run All Hard Tasks
# ============================================================
def run_all_hard_tasks():
    results = []

    # Task 1: Reversal Learning
    print("\n" + "=" * 70)
    print("TASK 1: Reversal Learning (mapping flips after half training)")
    print("=" * 70)
    for lp in [True, False]:
        print(f"\n--- LP={lp} ---")
        result = train_task(
            generate_reversal_data, "Reversal", lp, delay_steps=5,
            hidden_dim=32, ssm_dim=32, n_epochs=25, lr=1e-3,
            threshold=0.3, num_samples=80, num_nodes=20, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 2: Multiple Interleaved Cues
    print("\n" + "=" * 70)
    print("TASK 2: Multiple Interleaved Cues (XOR of two cue parities)")
    print("=" * 70)
    for lp in [True, False]:
        print(f"\n--- LP={lp} ---")
        result = train_task(
            generate_multi_cue_data, "MultiCue", lp, delay_steps=8,
            hidden_dim=32, ssm_dim=32, n_epochs=25, lr=1e-3,
            threshold=0.3, num_samples=80, num_nodes=20, batch_size=8,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Task 3: Long Delay (50 steps)
    print("\n" + "=" * 70)
    print("TASK 3: Long Delay (50 blank steps between cue and response)")
    print("=" * 70)
    for lp in [True, False]:
        print(f"\n--- LP={lp} ---")
        result = train_task(
            generate_long_delay_data, "LongDelay", lp, delay_steps=50,
            hidden_dim=32, ssm_dim=32, n_epochs=25, lr=1e-3,
            threshold=0.3, num_samples=60, num_nodes=20, batch_size=4,
        )
        results.append(result)
        print(f"  RESULT: loss={result['final_loss']:.4f}, best_acc={result['best_test_acc']:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'hard_tasks.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Summary
    print("\n" + "=" * 70)
    print("HARD TASKS SUMMARY")
    print("=" * 70)
    print(f"{'Task':<18} {'LP':<6} {'Delay':<8} {'Final Loss':<12} {'Best Acc':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['task']:<18} {str(r['local_plasticity']):<6} "
              f"{r['delay_steps']:<8} {r['final_loss']:<12.4f} {r['best_test_acc']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_all_hard_tasks()
    print("\nHard tasks complete.")