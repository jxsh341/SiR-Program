"""
XOR baseline tests: pure MLP (no graph) + GCU variants.
Quick tests to find if anything solves multi-cue XOR.

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


class GCU(nn.Module):
    def forward(self, x):
        return x * torch.cos(x)


class MLPPure(nn.Module):
    """Pure MLP on cue features - no graph at all."""

    def __init__(self, input_dim=8, hidden_dim=128, num_classes=2, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x):
        return type('Output', (), {'predictions': self.net(x)})()


class GCUMLP(nn.Module):
    """MLP with GCU activation."""

    def __init__(self, input_dim=8, hidden_dim=128, num_classes=2, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            GCU(),
            nn.Linear(hidden_dim, hidden_dim),
            GCU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x):
        return type('Output', (), {'predictions': self.net(x)})()


def generate_xor_features(num_nodes, num_samples, delay_steps, seed=42):
    """Extract cue features as a flat vector instead of graph sequences."""
    torch.manual_seed(seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_a_active = torch.randint(0, 2, (1,)).item()
        cue_b_active = torch.randint(0, 2, (1,)).item()
        label = int(cue_a_active != cue_b_active)

        cue_node_a = torch.randint(0, num_nodes, (1,)).item()
        cue_node_b = torch.randint(0, num_nodes, (1,)).item()

        # Feature vector: [cue_a_active, cue_a_node_onehot..., cue_b_active, cue_b_node_onehot...]
        feat = torch.zeros(2 + num_nodes * 2)
        feat[0] = float(cue_a_active)
        feat[1 + cue_node_a] = 1.0
        feat[1 + num_nodes + 0] = float(cue_b_active)
        feat[1 + num_nodes + 1 + cue_node_b] = 1.0

        features.append(feat)
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long)


def train_eval_mlp(model, features, targets, epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True):
    criterion = nn.CrossEntropyLoss()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]

    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_acc = 0.0
    history = []

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]

            output = model(x_batch)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()

        model.eval()
        with torch.no_grad():
            output = model(test_x)
            preds = output.predictions.argmax(dim=1)
            acc = (preds == test_y).float().mean().item()

        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history[-1], history


def run_experiments():
    results = []

    num_nodes = 30
    num_samples = 100
    delay_steps = 5

    for hidden_dim in [64, 128, 256]:
        for model_cls, model_name in [(MLPPure, 'MLP'), (GCUMLP, 'GCU-MLP')]:
            print(f"\n  {model_name}, hidden={hidden_dim}")
            torch.manual_seed(42)
            features, targets = generate_xor_features(num_nodes, num_samples, delay_steps, seed=42)

            model = model_cls(input_dim=2 + num_nodes * 2, hidden_dim=hidden_dim, num_classes=2, seed=42)
            best_acc, final_acc, history = train_eval_mlp(
                model, features, targets, epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True,
            )
            results.append({
                'task': 'xor', 'model': model_name, 'hidden_dim': hidden_dim,
                'best_acc': best_acc, 'final_acc': final_acc,
            })
            print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'xor_baseline.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("XOR BASELINE SUMMARY")
    print("="*70)
    print(f"{'Model':<10} {'Hidden':<8} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['model']:<10} {r['hidden_dim']:<8} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_experiments()
    print("\nXOR baseline experiments complete.")