"""
XOR with small-world topology - shorter path lengths for cue integration.
Quick test to see if topology matters for graph-based XOR.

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


def make_small_world_adjacency(num_nodes, k=4, p=0.3, seed=42):
    """Watts-Strogatz small-world graph."""
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)

    # Start with ring lattice
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            A[i, (i + j) % num_nodes] = 1.0
            A[i, (i - j) % num_nodes] = 1.0

    # Rewire edges with probability p
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            if torch.rand(1).item() < p:
                A[i, (i + j) % num_nodes] = 0.0
                new_target = torch.randint(0, num_nodes, (1,)).item()
                while new_target == i or A[i, new_target] == 1.0:
                    new_target = torch.randint(0, num_nodes, (1,)).item()
                A[i, new_target] = 1.0

    # Symmetrize
    A = torch.clamp(A + A.T, 0, 1)
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


class GNNModel(nn.Module):
    """Simple GNN encoder -> readout, no LMU."""

    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes

        torch.manual_seed(seed)

        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        self.readout = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, graph_list):
        batch_size = graph_list[0].node_features.size(0)
        num_nodes = graph_list[0].node_features.size(1)
        device = graph_list[0].node_features.device

        h = None
        for t, graph in enumerate(graph_list):
            x = graph.node_features
            if not x.is_contiguous():
                x = x.contiguous()
            edge_index = graph.edge_index

            h_t = torch.relu(self.W_in(x))

            src = edge_index[0]
            dst = edge_index[1]
            h_src = h_t[:, src, :]
            h_dst = h_t[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))

            num_edges = dst.size(0)
            batch_idx = torch.arange(batch_size, device=device).unsqueeze(1).expand(-1, num_edges)
            flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)
            flat_messages = messages.reshape(-1, self.hidden_dim)
            agg_flat = torch.zeros(batch_size * num_nodes, self.hidden_dim, device=device)
            agg_flat.index_add_(0, flat_dst, flat_messages)
            agg = agg_flat.reshape(batch_size, num_nodes, self.hidden_dim)

            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg

            h_t = h_t + agg

            if h is None:
                h = h_t
            else:
                h = h + h_t

        graph_repr = h.mean(dim=1)
        predictions = self.readout(graph_repr)

        output = type('Output', (), {
            'predictions': predictions,
        })()
        return output


def generate_xor_data(num_nodes, num_samples, delay_steps, seed=42, topology='ring'):
    if topology == 'ring':
        A = torch.zeros(num_nodes, num_nodes)
        k = 4
        torch.manual_seed(seed)
        for i in range(num_nodes):
            for j in range(1, k // 2 + 1):
                A[i, (i + j) % num_nodes] = 1.0
                A[i, (i - j) % num_nodes] = 1.0
        A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    elif topology == 'small_world':
        A = make_small_world_adjacency(num_nodes, k=4, p=0.3, seed=seed)
    elif topology == 'fully_connected':
        A = torch.ones(num_nodes, num_nodes) - torch.eye(num_nodes)
        A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    else:
        raise ValueError(f"Unknown topology: {topology}")

    torch.manual_seed(seed + 1000)
    features, targets = [], []

    for _ in range(num_samples):
        cue_a_active = torch.randint(0, 2, (1,)).item()
        cue_b_active = torch.randint(0, 2, (1,)).item()
        label = int(cue_a_active != cue_b_active)

        cue_node_a = torch.randint(0, num_nodes, (1,)).item()
        cue_node_b = torch.randint(0, num_nodes, (1,)).item()
        seq = []

        x_a = torch.zeros(num_nodes, 4)
        if cue_a_active:
            x_a[cue_node_a, 0] = 5.0
        x_a[:, 1] = 1.0
        seq.append(x_a)

        x_b = torch.zeros(num_nodes, 4)
        if cue_b_active:
            x_b[cue_node_b, 0] = 5.0
        x_b[:, 1] = 1.0
        seq.append(x_b)

        for _ in range(max(0, delay_steps - 2)):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def build_graph_list(x_batch, edge_index):
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


def train_eval(model, features, targets, adjacency, num_nodes,
               epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True):
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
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
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            output = model(graph_list)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        scheduler.step()

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                output = model(graph_list)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return best_acc, history[-1], history


def run_experiments():
    results = []

    num_nodes = 30
    num_samples = 80
    delay_steps = 5

    for topology in ['ring', 'small_world', 'fully_connected']:
        for hidden_dim in [64, 128]:
            print(f"\n  topology={topology}, hidden={hidden_dim}")
            features, targets, adjacency = generate_xor_data(
                num_nodes, num_samples, delay_steps, seed=42, topology=topology)

            model = GNNModel(
                node_feat_dim=4, hidden_dim=hidden_dim, num_classes=2, seed=42,
            )

            best_acc, final_acc, history = train_eval(
                model, features, targets, adjacency, num_nodes,
                epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True,
            )

            results.append({
                'task': 'xor', 'topology': topology, 'hidden_dim': hidden_dim,
                'best_acc': best_acc, 'final_acc': final_acc,
            })
            print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    results_path = os.path.join(RESULTS_DIR, 'xor_topology.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "="*70)
    print("XOR TOPOLOGY SUMMARY")
    print("="*70)
    print(f"{'Topology':<16} {'Hidden':<8} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['topology']:<16} {r['hidden_dim']:<8} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_experiments()
    print("\nXOR topology experiments complete.")