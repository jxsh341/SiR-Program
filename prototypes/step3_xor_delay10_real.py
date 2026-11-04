"""
Step 3 Test 3: Hierarchical XOR on real connectome (delay=10).
All work confined to SIR program directory.
"""

import os
import json
import numpy as np
import torch
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')

CONNECTOME_DIR = os.path.join(PROJECT_ROOT, 'ds007739-main', 'sub-02', 'dwi')
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'prototypes'))
from xor_hierarchical import HierarchicalXORModel, build_graph_list as xor_build_graph_list


def load_real_connectome():
    adjacency = np.load(os.path.join(CONNECTOME_DIR, 'connectome.npy'))
    A = torch.tensor(adjacency, dtype=torch.float32)
    A = torch.clamp(A + A.T, 0, 1)
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_xor_on_connectome(adjacency, num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    features, targets = [], []
    half = num_nodes // 2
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
    return torch.stack(features), torch.tensor(targets, dtype=torch.long)


def train_eval(model, features, targets, adjacency, num_nodes, epochs=40, lr=1e-3,
               batch_size=16, seed=42, verbose=True):
    import torch.nn as nn
    criterion = nn.CrossEntropyLoss()
    edge_index = adjacency.nonzero().t().contiguous()
    split = int(0.8 * len(features))
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    num_batches = (split + batch_size - 1) // batch_size
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)
    best_acc = 0.0
    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(x_batch.shape[1]):
                graph_list.append(GraphData(node_features=x_batch[:, t], edge_index=edge_index))
            memory = model.init_state(bs)
            output = model(graph_list, memory)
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
                graph_list = []
                for t in range(x_batch.shape[1]):
                    graph_list.append(GraphData(node_features=x_batch[:, t], edge_index=edge_index))
                memory = model.init_state(bs)
                output = model(graph_list, memory)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        best_acc = max(best_acc, acc)
        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={acc:.4f}")
    return best_acc, acc


if __name__ == "__main__":
    adjacency = load_real_connectome()
    num_nodes = adjacency.shape[0]
    print(f"Real connectome: {num_nodes} regions")

    num_samples = 60

    # delay=10, lmu_order=16
    features, targets = generate_xor_on_connectome(adjacency, num_nodes, num_samples, delay_steps=10, seed=42)
    model = HierarchicalXORModel(node_feat_dim=4, hidden_dim=64, lmu_order=16, lmu_theta=1.0, num_classes=2, seed=42)
    best_acc, final_acc = train_eval(model, features, targets, adjacency, num_nodes, epochs=40, lr=1e-3, batch_size=16, seed=42, verbose=True)
    print(f"\nRESULT: delay=10, order=16: best={best_acc:.4f}, final={final_acc:.4f}")

    results = [{
        'task': 'xor', 'data': 'real_connectome', 'delay_steps': 10,
        'hidden_dim': 64, 'lmu_order': 16, 'best_acc': best_acc, 'final_acc': final_acc
    }]

    results_path = os.path.join(RESULTS_DIR, 'step3_xor_delay10_real_connectome.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Saved to {results_path}")