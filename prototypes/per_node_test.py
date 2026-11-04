"""
Priority 1c: Per-node readout test.

Key insight: pooling over nodes destroys positional information needed for
cue_node % 2. Instead, apply readout per node, then aggregate predictions.

Tests:
1. Per-node linear readout + max over nodes
2. Per-node MLP readout + max over nodes
3. Same but with GNN message passing first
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


class PerNodeReadout(nn.Module):
    """Apply readout to each node, then max pool predictions."""
    
    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.node_mlp = nn.Sequential(
            nn.Linear(node_feat_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
    
    def forward(self, graph_list):
        x = graph_list[0].node_features  # [batch, nodes, feat]
        batch_size, num_nodes, _ = x.shape
        
        # Per-node readout
        node_preds = self.node_mlp(x)  # [batch, nodes, num_classes]
        
        # Max pool predictions over nodes
        pooled, _ = node_preds.max(dim=1)  # [batch, num_classes]
        
        output = type('Output', (), {'predictions': pooled})()
        return output


class PerNodeReadoutWithGNN(nn.Module):
    """GNN message passing, then per-node readout + max pool predictions."""
    
    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.node_mlp = nn.Sequential(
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
        
        # One round of message passing
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))
        
        agg = torch.zeros(batch_size, num_nodes, h.size(-1), device=device)
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        
        h = torch.relu(h + agg)
        
        # Per-node readout
        node_preds = self.node_mlp(h)  # [batch, nodes, num_classes]
        
        # Max pool predictions over nodes
        pooled, _ = node_preds.max(dim=1)
        
        output = type('Output', (), {'predictions': pooled})()
        return output


class PerNodeReadoutWithSpiking(nn.Module):
    """Spiking encoder + per-node readout + max pool predictions."""
    
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_state = nn.Linear(hidden_dim, state_dim)
        self.A_diag = nn.Parameter(torch.full((state_dim,), 0.9))
        self.B = nn.Parameter(torch.randn(state_dim, hidden_dim) * 0.1)
        self.threshold = threshold
        self.input_gain = nn.Parameter(torch.tensor(1.0))
        
        # Per-node readout from spiking state
        self.node_readout = nn.Linear(state_dim, num_classes)
    
    def forward(self, graph_list):
        x = graph_list[0].node_features
        edge_index = graph_list[0].edge_index
        batch_size, num_nodes, _ = x.shape
        device = x.device
        
        h = torch.relu(self.W_in(x))
        
        # Message passing
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))
        
        agg = torch.zeros(batch_size, num_nodes, h.size(-1), device=device)
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        
        h = torch.relu(h + agg)
        
        # Per-node graph repr -> spiking state per node
        graph_repr_per_node = h  # [batch, nodes, hidden_dim]
        ssm_input = self.W_to_state(graph_repr_per_node) * self.input_gain  # [batch, nodes, state_dim]
        
        # Spiking state per node
        state = torch.zeros(batch_size, num_nodes, self.A_diag.size(0), device=device)
        new_state = self.A_diag * state + torch.matmul(ssm_input, self.B.t())
        
        # Spike
        spikes = (new_state >= self.threshold).float()
        new_state = new_state - spikes * (self.threshold - 0.1)
        
        # Per-node readout
        node_preds = self.node_readout(new_state)  # [batch, nodes, num_classes]
        
        # Max pool predictions over nodes
        pooled, _ = node_preds.max(dim=1)
        
        output = type('Output', (), {'predictions': pooled})()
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


def run_per_node_tests():
    results = {}

    print("=" * 70)
    print("TEST 1: Per-node readout (no GNN)")
    print("=" * 70)
    model = PerNodeReadout(node_feat_dim=3, hidden_dim=64, num_classes=2)
    r = train(model, generate_zero_delay_data, "PerNode", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16)
    results['per_node'] = r
    print(f"  RESULT: best_acc={r['best_test_acc']:.4f}")

    print("\n" + "=" * 70)
    print("TEST 2: Per-node readout + GNN")
    print("=" * 70)
    model = PerNodeReadoutWithGNN(node_feat_dim=3, hidden_dim=64, num_classes=2)
    r = train(model, generate_zero_delay_data, "PerNodeGNN", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16)
    results['per_node_gnn'] = r
    print(f"  RESULT: best_acc={r['best_test_acc']:.4f}")

    print("\n" + "=" * 70)
    print("TEST 3: Per-node readout + Spiking")
    print("=" * 70)
    model = PerNodeReadoutWithSpiking(node_feat_dim=3, hidden_dim=64, state_dim=64,
                                       num_classes=2)
    r = train(model, generate_zero_delay_data, "PerNodeSpiking", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16)
    results['per_node_spiking'] = r
    print(f"  RESULT: best_acc={r['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'per_node_test.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("PER-NODE READOUT SUMMARY")
    print("=" * 70)
    for name, r in results.items():
        print(f"  {name:<25} best_acc={r['best_test_acc']:.4f}")

    return results


if __name__ == "__main__":
    results = run_per_node_tests()
    print("\nPer-node readout tests complete.")