"""
Priority 1b: Stronger encoder test.

Can a simple max-pooled MLP solve zero-delay single-cue classification?
If even this can't reach ~100%, there's a data/setup problem.

Tests:
1. Raw node features + max pooling + MLP (no GNN)
2. Raw node features + attention pooling + MLP (no GNN)
3. 2-layer GNN + max pooling + MLP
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


def generate_zero_delay_data(num_nodes, num_samples, seed=42):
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
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


class MaxPoolMLP(nn.Module):
    """Raw features + max pooling + MLP. No GNN dilution."""
    
    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.mlp = nn.Sequential(
            nn.Linear(node_feat_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def forward(self, graph_list):
        x = graph_list[0].node_features  # [batch, nodes, feat]
        pooled = x.max(dim=1)[0]  # [batch, feat] - max over nodes
        predictions = self.mlp(pooled)
        output = type('Output', (), {'predictions': predictions})()
        return output


class AttentionPoolMLP(nn.Module):
    """Raw features + attention pooling + MLP."""
    
    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.attn = nn.Linear(node_feat_dim, 1)
        self.mlp = nn.Sequential(
            nn.Linear(node_feat_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def forward(self, graph_list):
        x = graph_list[0].node_features  # [batch, nodes, feat]
        attn_weights = torch.softmax(self.attn(x), dim=1)  # [batch, nodes, 1]
        pooled = (attn_weights * x).sum(dim=1)  # [batch, feat]
        predictions = self.mlp(pooled)
        output = type('Output', (), {'predictions': predictions})()
        return output


class GNN2LayerMaxPool(nn.Module):
    """2-layer GNN + max pooling + MLP."""
    
    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg1 = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_msg2 = nn.Linear(hidden_dim * 2, hidden_dim)
        self.mlp = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def forward(self, graph_list):
        x = graph_list[0].node_features
        edge_index = graph_list[0].edge_index
        batch_size, num_nodes, _ = x.shape
        device = x.device
        
        h = torch.relu(self.W_in(x))
        
        # Two rounds of message passing
        for W_msg in [self.W_msg1, self.W_msg2]:
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(W_msg(msg_input))
            
            agg = torch.zeros(batch_size, num_nodes, h.size(-1), device=device)
            for b in range(batch_size):
                agg[b].index_add_(0, dst, messages[b])
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            
            h = torch.relu(h + agg)
        
        pooled = h.max(dim=1)[0]  # max over nodes
        predictions = self.mlp(pooled)
        output = type('Output', (), {'predictions': predictions})()
        return output


def train(model, generate_fn, task_name, n_epochs=50, lr=1e-3,
          num_samples=100, num_nodes=30, batch_size=16, seed=42):
    features, targets, adjacency = generate_fn(num_nodes, num_samples, seed=seed)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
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

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index,
                )
                graph_list.append(gd)
            
            output = model(graph_list)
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
                
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(
                        node_features=x_t,
                        edge_index=edge_index,
                    )
                    graph_list.append(gd)
                
                output = model(graph_list)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  {task_name} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
    }


def run_encoder_tests():
    results = {}

    print("=" * 70)
    print("ENCODER TEST 1: MaxPool MLP (no GNN, raw features)")
    print("=" * 70)
    model = MaxPoolMLP(node_feat_dim=3, hidden_dim=128, num_classes=2)
    r = train(model, generate_zero_delay_data, "MaxPoolMLP", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16)
    results['maxpool_mlp'] = r
    print(f"  RESULT: best_acc={r['best_test_acc']:.4f}")

    print("\n" + "=" * 70)
    print("ENCODER TEST 2: AttentionPool MLP (no GNN)")
    print("=" * 70)
    model = AttentionPoolMLP(node_feat_dim=3, hidden_dim=128, num_classes=2)
    r = train(model, generate_zero_delay_data, "AttnPoolMLP", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16)
    results['attnpool_mlp'] = r
    print(f"  RESULT: best_acc={r['best_test_acc']:.4f}")

    print("\n" + "=" * 70)
    print("ENCODER TEST 3: 2-layer GNN + MaxPool MLP")
    print("=" * 70)
    model = GNN2LayerMaxPool(node_feat_dim=3, hidden_dim=128, num_classes=2)
    r = train(model, generate_zero_delay_data, "GNN2MaxPool", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16)
    results['gnn2_maxpool'] = r
    print(f"  RESULT: best_acc={r['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'encoder_test.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("ENCODER TEST SUMMARY")
    print("=" * 70)
    for name, r in results.items():
        print(f"  {name:<20} best_acc={r['best_test_acc']:.4f}")

    return results


if __name__ == "__main__":
    results = run_encoder_tests()
    print("\nEncoder tests complete.")