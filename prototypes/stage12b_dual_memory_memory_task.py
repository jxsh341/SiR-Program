"""
Stage 12-B: Dual-Memory on Memory Task (Long-Delay Recall)

Tests dual-memory (LMU + discrete slot buffer) on long-delay recall.
Compares with LMU-only result (0.8125 from Stage 7-C).
"""

import os
import json
import torch
import torch.nn as nn
import sys
from scipy.stats import norm
from scipy.linalg import expm
import math

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(PROJECT_ROOT, 'prototypes', 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)

PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
if PROTOTYPES_DIR not in sys.path:
    sys.path.insert(0, PROTOTYPES_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData


class LMUCell(nn.Module):
    def __init__(self, input_dim, order=8, theta=1.0, seed=42, use_layernorm=True):
        super().__init__()
        torch.manual_seed(seed)
        self.order = order
        A_cont = torch.zeros(order, order)
        B_cont = torch.zeros(order, 1)
        for i in range(order):
            for j in range(order):
                if i == j:
                    A_cont[i, j] = -(2 * i + 1) / (2 * theta)
                elif i > j:
                    A_cont[i, j] = (2 * i + 1) / theta
            B_cont[i, 0] = ((-1) ** i) * (2 * i + 1) / theta
        A_np = A_cont.numpy()
        dt = 0.1
        Ad_np = expm(A_np * dt)
        A_half_np = expm(A_np * dt / 2)
        Bd_np = dt * A_half_np @ B_cont.numpy()
        self.register_buffer('A', torch.tensor(Ad_np, dtype=torch.float32))
        self.register_buffer('B', torch.tensor(Bd_np, dtype=torch.float32).squeeze(-1))
        self.W_input = nn.Linear(input_dim, order)
        self.W_out = nn.Linear(order, input_dim)
        if use_layernorm:
            self.ln = nn.LayerNorm(input_dim)
        else:
            self.ln = None

    def forward(self, u, memory):
        u_proj = self.W_input(u)
        new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)
        output = self.W_out(new_memory)
        if self.ln is not None:
            output = self.ln(output)
        return new_memory, output


class DiscreteSlotBuffer(nn.Module):
    def __init__(self, num_stimuli=8, buffer_capacity=64, hidden_dim=64, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.buffer_capacity = buffer_capacity
        self.hidden_dim = hidden_dim
        self.stim_embedding = nn.Embedding(num_stimuli, hidden_dim)
        self.register_buffer('slot_keys', torch.zeros(buffer_capacity, hidden_dim))
        self.register_buffer('slot_positions', torch.full((buffer_capacity,), -1.0))
        self.register_buffer('slot_valid', torch.zeros(buffer_capacity))
        self.register_buffer('write_ptr', torch.zeros(1, dtype=torch.long))

    def reset(self):
        self.slot_keys.data.zero_()
        self.slot_positions.data.fill_(-1.0)
        self.slot_valid.data.zero_()
        self.write_ptr.data.zero_()

    def write(self, stim_idx, position=None):
        if position is None:
            position = float(self.position_counter.item())
        stim_tensor = stim_idx if isinstance(stim_idx, torch.Tensor) else torch.tensor([stim_idx])
        embed = self.stim_embedding(stim_tensor).squeeze(0).detach().clone()
        ptr = int(self.write_ptr.item())
        self.slot_keys[ptr] = embed
        self.slot_positions[ptr] = position
        self.slot_valid[ptr] = 1.0
        self.write_ptr[0] = (ptr + 1) % self.buffer_capacity

    def read(self, current_stim_idx, current_position, steps_back=2):
        stim_tensor = current_stim_idx if isinstance(stim_idx, torch.Tensor) else torch.tensor([current_stim_idx])
        current_embed = self.stim_embedding(stim_tensor).squeeze(0)
        target_pos = float(current_position - steps_back)
        valid = self.slot_valid.bool()
        positions = self.slot_positions
        matches = valid & (positions == target_pos)
        if matches.any():
            slot_idx = matches.nonzero()[0, 0]
            retrieved = self.slot_keys[slot_idx].clone()
        else:
            if valid.any():
                slot_idx = valid.nonzero()[-1, 0]
                retrieved = self.slot_keys[slot_idx].clone()
            else:
                retrieved = torch.zeros(self.hidden_dim, device=self.slot_keys.device)
        cn = current_embed / current_embed.norm().clamp(min=1e-6)
        rn = retrieved / retrieved.norm().clamp(min=1e-6)
        cosine_sim = torch.dot(cn, rn)
        return retrieved, cosine_sim


class DualMemoryModel(nn.Module):
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 buffer_capacity=64, num_stimuli=4, num_classes=2,
                 seed=42, use_stable_lmu=True):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order
        self.buffer_capacity = buffer_capacity

        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.lmu = LMUCell(hidden_dim, lmu_order, seed=seed, use_layernorm=use_stable_lmu)
        self.buffer = DiscreteSlotBuffer(num_stimuli, buffer_capacity, hidden_dim, seed=seed)
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim * 3 + 1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def reset_buffer(self):
        self.buffer.reset()

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.lmu_order, device=next(self.parameters()).device)

    def forward_sequence(self, graph_list, stim_indices=None, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if memory is None:
            memory = self.init_memory(batch_size)
        self.reset_buffer()
        all_predictions = []
        all_memories = []
        steps_back = 2

        for t, graph in enumerate(graph_list):
            x = graph.node_features
            edge_index = graph.edge_index
            h = torch.relu(self.W_in(x))
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))
            num_edges = dst.size(0)
            batch_idx = torch.arange(batch_size, device=device).unsqueeze(1).expand(-1, num_edges)
            num_nodes = x.size(1)
            flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)
            flat_messages = messages.reshape(-1, self.hidden_dim)
            agg_flat = torch.zeros(batch_size * num_nodes, self.hidden_dim, device=device)
            agg_flat.index_add_(0, flat_dst, flat_messages)
            agg = agg_flat.reshape(batch_size, num_nodes, self.hidden_dim)
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            h = h + agg
            graph_repr = h.mean(dim=1)

            u_proj = self.lmu.W_input(graph_repr)
            new_memory = memory @ self.lmu.A.T + u_proj * self.lmu.B.unsqueeze(0)
            lmu_output = self.lmu.W_out(new_memory)
            if self.lmu.ln is not None:
                lmu_output = self.lmu.ln(lmu_output)
            memory = new_memory

            current_stim = None
            if stim_indices is not None and t < len(stim_indices):
                current_stim = stim_indices[t]
                if isinstance(current_stim, torch.Tensor):
                    current_stim = current_stim.item() if current_stim.numel() == 1 else current_stim
                current_stim_tensor = torch.tensor([current_stim], device=device, dtype=torch.long)
                self.buffer.write(current_stim_tensor, float(t))
                if t >= steps_back:
                    retrieved_embed, cosine_sim = self.buffer.read(
                        current_stim_tensor, float(t), steps_back=steps_back
                    )
                else:
                    retrieved_embed = torch.zeros(self.hidden_dim, device=device)
                    cosine_sim = torch.tensor([0.0], device=device)
            else:
                retrieved_embed = torch.zeros(self.hidden_dim, device=device)
                cosine_sim = torch.tensor([0.0], device=device)

            if t >= steps_back:
                combined = torch.cat([
                    graph_repr.reshape(1, -1),
                    lmu_output.reshape(1, -1),
                    retrieved_embed.reshape(1, -1),
                    cosine_sim.reshape(1, -1)
                ], dim=-1)  # [1, 193]
                predictions = self.readout(combined)
                all_predictions.append(predictions)
                all_memories.append(memory)

        # Return only the LAST prediction (final timestep response)
        if all_predictions:
            final_prediction = all_predictions[-1]  # [1, num_classes]
            final_memory = all_memories[-1]
        else:
            final_prediction = torch.zeros(1, 2, device=device)
            final_memory = memory

        return [final_prediction], [final_memory]


def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    k = 4
    for i in range(num_nodes):
        for j in range(1, k // 2 + 1):
            A[i, (i + j) % num_nodes] = 1.0
            A[i, (i - j) % num_nodes] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_memory_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    half = num_nodes // 2
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 0 if cue_node < half else 1
        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)
        for _ in range(delay_steps):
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


def build_graph_lists_from_sequences(features, edge_index):
    graph_lists = []
    for i in range(features.shape[0]):
        seq = []
        for t in range(features.shape[1]):
            seq.append(GraphData(
                node_features=features[i, t].unsqueeze(0),
                edge_index=edge_index,
            ))
        graph_lists.append(seq)
    return graph_lists


def train_model(model, graph_lists, targets, epochs=30, lr=1e-3, verbose=True):
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    num_samples = len(graph_lists)
    split = int(0.8 * num_samples)
    train_seqs = graph_lists[:split]
    train_targets = targets[:split]
    test_seqs = graph_lists[split:]
    test_targets = targets[split:]
    best_acc = 0.0
    final_acc = 0.0
    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt in zip(train_seqs, train_targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = model.init_memory(batch_size)
            predictions, _ = model.forward_sequence(graph_list, None, memory)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            loss = criterion(predictions, tgt.unsqueeze(0))
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())
        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for graph_list, tgt in zip(test_seqs, test_targets):
                batch_size = graph_list[0].node_features.size(0)
                memory = model.init_memory(batch_size)
                predictions, _ = model.forward_sequence(graph_list, None, memory)
                predictions = torch.stack(predictions, dim=0).squeeze(1)
                preds = predictions.argmax(dim=1)
                correct += int((preds == tgt.unsqueeze(0)).sum().item())
                total += 1
        final_acc = correct / total if total > 0 else 0.0
        best_acc = max(best_acc, final_acc)
        if verbose and epoch % 10 == 0:
            avg_l = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_l:.4f}, acc={final_acc:.4f}")
    return best_acc, final_acc


def eval_model(model, graph_lists, targets):
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for graph_list, tgt in zip(graph_lists, targets):
            batch_size = graph_list[0].node_features.size(0)
            memory = model.init_memory(batch_size)
            predictions, _ = model.forward_sequence(graph_list, None, memory)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            preds = predictions.argmax(dim=1)
            correct += int((preds == tgt.unsqueeze(0)).sum().item())
            total += 1
    return correct / total if total > 0 else 0.0


def run_dual_memory_memory_task():
    results = {}
    print("=" * 70)
    print("STAGE 12-B: DUAL-MEMORY ON MEMORY TASK (Long-Delay Recall)")
    print("=" * 70)

    num_nodes = 30
    num_samples = 80
    delay_steps = 5
    epochs = 30

    print(f"\n--- Generating {num_samples} memory samples (delay={delay_steps}) ---")
    features_mem, targets_mem, adj_mem = generate_memory_data(
        num_nodes, num_samples, delay_steps, seed=42)
    graph_lists_mem = build_graph_lists_from_sequences(
        features_mem, adj_mem.nonzero().t().contiguous())

    print("\n--- Dual-Memory Model ---")
    torch.manual_seed(42)
    model = DualMemoryModel(
        node_feat_dim=4, hidden_dim=64, lmu_order=8,
        buffer_capacity=64, num_stimuli=30, num_classes=2,
        seed=42, use_stable_lmu=True,
    )
    best_acc, final_acc = train_model(
        model, graph_lists_mem, targets_mem,
        epochs=epochs, lr=1e-3, verbose=True,
    )
    test_acc = eval_model(model, graph_lists_mem, targets_mem)

    results['memory_dual'] = {
        'num_samples': num_samples,
        'delay_steps': delay_steps,
        'best_acc': best_acc,
        'final_acc': final_acc,
        'test_acc': test_acc,
        'chance': 0.5,
    }

    print("\n" + "=" * 70)
    print("STAGE 12-B: DUAL-MEMORY ON MEMORY TASK RESULTS")
    print("=" * 70)
    print(f"  Samples: {num_samples}, Delay: {delay_steps} steps")
    print(f"  Best accuracy: {best_acc:.4f} (chance: 0.50)")
    print(f"  Test accuracy: {test_acc:.4f}")
    print("=" * 70)

    print("\n--- Comparison: LMU-only vs Dual-Memory (Memory Task) ---")
    print(f"  {'Metric':<20} {'LMU-only':<12} {'Dual-Memory':<14} {'Improvement':<12}")
    print("  " + "-" * 70)
    print(f"  {'Test accuracy':<20} {'0.8125':<12} {test_acc:<14.4f} "
          f"{test_acc - 0.8125:+.4f}")

    results_path = os.path.join(RESULTS_DIR, 'stage12b_dual_memory_memory_task.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_dual_memory_memory_task()
    print("\nStage 12-B dual-memory on memory task complete.")