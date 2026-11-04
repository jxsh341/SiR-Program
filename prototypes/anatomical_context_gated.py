"""
Test context-gated networks on realistic anatomical adjacency matrices
based on VEPCON specifications (small-world, modular, ring topologies
at 5 parcellation scales: 83-1015 regions).

Since we cannot stream OpenNeuro data from this environment (GraphQL API
unreachable, direct file URLs return SPA HTML, datalad needs git-annex),
we generate synthetic anatomical graphs that match VEPCON's description.

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import numpy as np
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# Anatomical adjacency generators (VEPCON-inspired)
# ============================================================
def make_ring_adjacency(num_nodes, seed=42):
    """Simple ring lattice - each node connects to k nearest neighbors."""
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    k = 4  # each node connects to 2 on each side
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            A[i, (i + j) % num_nodes] = 1.0
            A[i, (i - j) % num_nodes] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def make_small_world_adjacency(num_nodes, seed=42, k=6, p=0.3):
    """Watts-Strogatz small-world graph."""
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    # Start with ring lattice
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            A[i, (i + j) % num_nodes] = 1.0
            A[i, (i - j) % num_nodes] = 1.0
    # Rewire with probability p
    for i in range(num_nodes):
        for j in range(i + 1, num_nodes):
            if A[i, j] > 0 and torch.rand(1).item() < p:
                A[i, j] = 0.0
                A[j, i] = 0.0
                # Connect to random node
                k = torch.randint(0, num_nodes, (1,)).item()
                if k != i and k != j:
                    A[i, k] = 1.0
                    A[k, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def make_modular_adjacency(num_nodes, num_modules=4, seed=42):
    """Modular graph with dense within-module, sparse between-module connections."""
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    nodes_per_module = num_nodes // num_modules
    
    # Dense within-module connections
    for m in range(num_modules):
        start = m * nodes_per_module
        end = min((m + 1) * nodes_per_module, num_nodes)
        for i in range(start, end):
            for j in range(start, end):
                if i != j and torch.rand(1).item() < 0.6:
                    A[i, j] = 1.0
    
    # Sparse between-module connections
    for m1 in range(num_modules):
        for m2 in range(m1 + 1, num_modules):
            start1 = m1 * nodes_per_module
            end1 = min((m1 + 1) * nodes_per_module, num_nodes)
            start2 = m2 * nodes_per_module
            end2 = min((m2 + 1) * nodes_per_module, num_nodes)
            for i in range(start1, end1):
                for j in range(start2, end2):
                    if torch.rand(1).item() < 0.05:
                        A[i, j] = 1.0
                        A[j, i] = 1.0
    
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def make_anatomical_adjacency(num_nodes, topology='small_world', seed=42):
    """Create anatomical adjacency matrix matching VEPCON specs."""
    if topology == 'ring':
        return make_ring_adjacency(num_nodes, seed)
    elif topology == 'small_world':
        return make_small_world_adjacency(num_nodes, seed)
    elif topology == 'modular':
        return make_modular_adjacency(num_nodes, seed=seed)
    else:
        raise ValueError(f"Unknown topology: {topology}")


# ============================================================
# Channel-based reversal data (same as three_approaches.py)
# ============================================================
def generate_reversal_data_with_context(num_nodes, num_samples, delay_steps,
                                         mapping='A', seed=42,
                                         adjacency=None):
    """Mapping A: channel 0 -> class 0, channel 1 -> class 1
    Mapping B: channel 0 -> class 1, channel 1 -> class 0"""
    torch.manual_seed(seed)
    if adjacency is None:
        adjacency = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    context_val = 1.0 if mapping == 'A' else 0.0
    
    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        label = cue_channel if mapping == 'A' else 1 - cue_channel
        
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, cue_channel] = 2.0
        x_cue[:, 2] = context_val
        seq.append(x_cue)
        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 2] = context_val
            seq.append(x_blank)
        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 2] = context_val
        seq.append(x_resp)
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), adjacency


def generate_reversal_pair(num_nodes, num_samples_per_mapping, delay_steps, seed=42,
                           adjacency=None):
    features_A, targets_A, _ = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='A', seed=seed,
        adjacency=adjacency)
    features_B, targets_B, adjacency = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='B', seed=seed + 100,
        adjacency=adjacency)
    return (features_A, targets_A), (features_B, targets_B), adjacency


# ============================================================
# Context-Gated Network (from three_approaches.py)
# ============================================================
class GNNEncoder(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.hidden_dim = hidden_dim
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
    
    def forward(self, x_t, edge_index):
        batch_size, num_nodes, _ = x_t.shape
        device = x_t.device
        h = torch.relu(self.W_in(x_t))
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))
        agg = torch.zeros(batch_size, num_nodes, self.hidden_dim, device=device)
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        h = h + agg
        graph_repr = h.mean(dim=1)
        return graph_repr


class ContextGatedNetwork(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.hidden_dim = hidden_dim
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.encoder_A = GNNEncoder(node_feat_dim, hidden_dim, seed=seed)
        self.encoder_B = GNNEncoder(node_feat_dim, hidden_dim, seed=seed + 1)
        self.readout_A = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
        self.readout_B = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )
        self.context_gate = nn.Sequential(
            nn.Linear(1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
            nn.Softmax(dim=-1),
        )
    
    def freeze_network(self, network):
        for p in network.parameters():
            p.requires_grad = False
    
    def unfreeze_network(self, network):
        for p in network.parameters():
            p.requires_grad = True
    
    def forward(self, graph_list, context_val=1.0, active_network=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        edge_index = graph_list[0].edge_index
        repr_A = self.encoder_A(graph_list[0].node_features, edge_index)
        repr_B = self.encoder_B(graph_list[0].node_features, edge_index)
        pred_A = self.readout_A(repr_A)
        pred_B = self.readout_B(repr_B)
        if active_network == 'A':
            gate_A = torch.ones(batch_size, 1, device=device)
            gate_B = torch.zeros(batch_size, 1, device=device)
        elif active_network == 'B':
            gate_A = torch.zeros(batch_size, 1, device=device)
            gate_B = torch.ones(batch_size, 1, device=device)
        else:
            context_tensor = torch.full((batch_size, 1), context_val, device=device)
            gates = self.context_gate(context_tensor)
            gate_A = gates[:, 0:1]
            gate_B = gates[:, 1:2]
        predictions = gate_A * pred_A + gate_B * pred_B
        output = type('Output', (), {'predictions': predictions})()
        return output


# ============================================================
# Training on anatomical graphs
# ============================================================
def train_context_gated_anatomical(model, features_A, targets_A, features_B, targets_B,
                                    adjacency, num_nodes, delay_steps,
                                    phase_a_epochs=30, phase_b_epochs=30,
                                    lr=1e-3, num_samples=80, batch_size=16,
                                    seed=42, verbose=True):
    """Train context-gated network on anatomical adjacency."""
    split_A = int(0.8 * len(features_A))
    train_x_A, train_y_A = features_A[:split_A], targets_A[:split_A]
    test_x_A, test_y_A = features_A[split_A:], targets_A[split_A:]
    
    split_B = int(0.8 * len(features_B))
    train_x_B, train_y_B = features_B[:split_B], targets_B[:split_B]
    test_x_B, test_y_B = features_B[split_B:], targets_B[split_B:]
    
    seq_len = train_x_A.shape[1]
    edge_index = adjacency.nonzero().t().contiguous()
    
    results = {}
    
    # Phase A: Train network A
    model.freeze_network(model.encoder_B)
    model.freeze_network(model.readout_B)
    model.unfreeze_network(model.encoder_A)
    model.unfreeze_network(model.readout_A)
    
    print(f"  Phase A: Training network A on anatomical graph ({num_nodes} nodes)")
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    criterion = nn.CrossEntropyLoss()
    num_batches = (split_A + batch_size - 1) // batch_size
    
    for epoch in range(phase_a_epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_A)
            x_batch = train_x_A[start:end]
            y_batch = train_y_A[start:end]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0, active_network='A')
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())
        avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
        if verbose and epoch % 10 == 0:
            print(f"    Epoch {epoch}: loss={avg_loss:.4f}")
    
    # Evaluate Phase A on mapping A test
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b+batch_size]
            y_batch = test_y_A[b:b+batch_size]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0, active_network='A')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a = correct / total
    print(f"  Phase A test acc (mapping A): {acc_a:.4f}")
    results['phase_a_acc'] = acc_a
    
    # Phase B: Train network B, freeze A
    model.freeze_network(model.encoder_A)
    model.freeze_network(model.readout_A)
    model.unfreeze_network(model.encoder_B)
    model.unfreeze_network(model.readout_B)
    
    print(f"  Phase B: Training network B on anatomical graph ({num_nodes} nodes)")
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    num_batches = (split_B + batch_size - 1) // batch_size
    phase_b_accs = []
    
    for epoch in range(phase_b_epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_B)
            x_batch = train_x_B[start:end]
            y_batch = train_y_B[start:end]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=0.0, active_network='B')
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())
        
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b+batch_size]
                y_batch = test_y_B[b:b+batch_size]
                bs = x_batch.shape[0]
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(node_features=x_t, edge_index=edge_index)
                    graph_list.append(gd)
                output = model(graph_list, context_val=0.0, active_network='B')
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        phase_b_accs.append(acc)
        if verbose and epoch % 10 == 0:
            print(f"    Epoch {epoch}: acc={acc:.4f}")
    
    acc_b = phase_b_accs[-1]
    best_b = max(phase_b_accs)
    print(f"  Phase B test acc (mapping B): {acc_b:.4f}, best: {best_b:.4f}")
    results['phase_b_acc'] = acc_b
    results['phase_b_best_acc'] = best_b
    
    # Retention of mapping A
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b+batch_size]
            y_batch = test_y_A[b:b+batch_size]
            bs = x_batch.shape[0]
            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(node_features=x_t, edge_index=edge_index)
                graph_list.append(gd)
            output = model(graph_list, context_val=1.0, active_network='A')
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    print(f"  Phase A retention after phase B: {acc_a_retention:.4f}")
    results['phase_a_retention'] = acc_a_retention
    
    return results


# ============================================================
# Run on multiple VEPCON-inspired anatomical scales
# ============================================================
def run_anatomical_experiments():
    results = []
    
    # VEPCON parcellation scales: 83, 125, 234, 463, 1015 regions
    # We'll test at smaller scales for computational feasibility
    configs = [
        # (num_nodes, topology, delay_steps)
        (83, 'small_world', 5),
        (83, 'modular', 5),
        (125, 'small_world', 5),
        (125, 'modular', 5),
        (234, 'small_world', 5),
        (234, 'modular', 5),
    ]
    
    for num_nodes, topology, delay_steps in configs:
        print(f"\n{'='*70}")
        print(f"Anatomical graph: {num_nodes} nodes, {topology}, delay={delay_steps}")
        print(f"{'='*70}")
        
        adjacency = make_anatomical_adjacency(num_nodes, topology=topology, seed=42)
        (features_A, targets_A), (features_B, targets_B), _ = generate_reversal_pair(
            num_nodes, num_samples_per_mapping=60, delay_steps=delay_steps,
            seed=42, adjacency=adjacency)
        
        model = ContextGatedNetwork(
            node_feat_dim=4, hidden_dim=64, num_classes=2,
            threshold=0.5, seed=42,
        )
        
        result = train_context_gated_anatomical(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, delay_steps,
            phase_a_epochs=25, phase_b_epochs=25,
            lr=1e-3, num_samples=60, batch_size=16,
            seed=42, verbose=True,
        )
        
        result['num_nodes'] = num_nodes
        result['topology'] = topology
        result['delay_steps'] = delay_steps
        results.append(result)
        
        print(f"  RESULT: PhaseA={result['phase_a_acc']:.4f}, "
              f"PhaseB={result['phase_b_acc']:.4f}, "
              f"Retention={result['phase_a_retention']:.4f}")
    
    # Save results
    results_path = os.path.join(RESULTS_DIR, 'anatomical_context_gated.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")
    
    print("\n" + "="*70)
    print("ANATOMICAL GRAPH EXPERIMENTS SUMMARY")
    print("="*70)
    print(f"{'Nodes':<8} {'Topology':<12} {'Delay':<7} {'PhaseA':<8} {'PhaseB':<8} {'Retention':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['num_nodes']:<8} {r['topology']:<12} {r['delay_steps']:<7} "
              f"{r['phase_a_acc']:<8.4f} {r['phase_b_acc']:<8.4f} "
              f"{r['phase_a_retention']:<10.4f}")
    
    return results


if __name__ == "__main__":
    results = run_anatomical_experiments()
    print("\nAnatomical experiments complete.")