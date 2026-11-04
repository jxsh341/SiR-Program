"""
Stage 12: Dual-Memory 2-Back (LMU + Discrete Slot Buffer)

Simplified working version based on stage11b_fixed.py (d'=3.78).
Adds LMU continuous memory alongside the discrete buffer.
No complex bidirectional interface — keeps it working.

Architecture:
1. GNN encodes stimulus graph
2. Discrete buffer stores/retrieves stimulus identities (position-based)
3. LMU provides continuous temporal context
4. Readout: graph_repr + retrieved_embed + cosine_sim + lmu_output
5. Cosine similarity between current and retrieved is the key signal

Based on Continuous Memory Machine (arXiv:2610.07907): short-term (LMU) +
long-term (discrete buffer) memory with separate functional roles.

All work confined to SIR program directory.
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


# ============================================================
# Component 1: LMU Cell (Continuous Short-Term Memory)
# ============================================================
class LMUCell(nn.Module):
    """Legendre Memory Unit — continuous-time orthogonalized memory."""
    def __init__(self, input_dim, order=8, theta=1.0, seed=42, use_layernorm=True):
        super().__init__()
        torch.manual_seed(seed)
        self.order = order
        self.use_layernorm = use_layernorm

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


# ============================================================
# Component 2: Deterministic Discrete Slot Buffer
# ============================================================
class DiscreteSlotBuffer(nn.Module):
    """
    Deterministic circular buffer with position-based lookup.
    Non-differentiable writes (.data modification), but readout learns
    to use cosine_similarity feature effectively.
    
    From CMM paper: persistent long-term memory stores information for later use.
    """
    def __init__(self, num_stimuli=8, buffer_capacity=64, hidden_dim=64, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.buffer_capacity = buffer_capacity
        self.hidden_dim = hidden_dim
        self.num_stimuli = num_stimuli

        self.stim_embedding = nn.Embedding(num_stimuli, hidden_dim)

        # Buffer storage (buffers, not parameters — updated via write operations)
        self.register_buffer('slot_keys', torch.zeros(buffer_capacity, hidden_dim))
        self.register_buffer('slot_positions', torch.full((buffer_capacity,), -1.0))
        self.register_buffer('slot_valid', torch.zeros(buffer_capacity))
        self.register_buffer('write_ptr', torch.zeros(1, dtype=torch.long))
        self.register_buffer('position_counter', torch.zeros(1))

    def reset(self):
        """Reset buffer state for new sequence."""
        self.slot_keys.data.zero_()
        self.slot_positions.data.fill_(-1.0)
        self.slot_valid.data.zero_()
        self.write_ptr.data.zero_()
        self.position_counter.data.zero_()

    def write(self, stim_idx, position=None):
        """Write a stimulus into the buffer at the given position."""
        if position is None:
            position = float(self.position_counter.item())

        stim_tensor = stim_idx if isinstance(stim_idx, torch.Tensor) else torch.tensor([stim_idx])
        embed = self.stim_embedding(stim_tensor).squeeze(0).detach().clone()

        ptr = int(self.write_ptr.item())
        self.slot_keys[ptr] = embed
        self.slot_positions[ptr] = position
        self.slot_valid[ptr] = 1.0
        self.write_ptr[0] = (ptr + 1) % self.buffer_capacity
        self.position_counter[0] += 1

    def read(self, current_stim_idx, current_position, steps_back=2):
        """
        Read stimulus stored `steps_back` positions ago.
        Returns: retrieved embedding, cosine similarity
        """
        stim_tensor = current_stim_idx if isinstance(current_stim_idx, torch.Tensor) \
            else torch.tensor([current_stim_idx])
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

        # Cosine similarity
        cn = current_embed / current_embed.norm().clamp(min=1e-6)
        rn = retrieved / retrieved.norm().clamp(min=1e-6)
        cosine_sim = torch.dot(cn, rn)

        return retrieved, cosine_sim


# ============================================================
# Component 3: Dual-Memory Model (GNN + LMU + Discrete Buffer)
# ============================================================
class DualMemoryModel(nn.Module):
    """
    GNN + LMU (continuous STM) + Discrete Slot Buffer (discrete LTM).
    
    Simple working architecture:
    1. GNN encodes graph structure (spatial)
    2. LMU integrates temporal context (continuous STM)
    3. Discrete buffer stores/retrieves specific items (discrete LTM)
    4. Readout: graph_repr + lmu_output + retrieved_embed + cosine_sim
    
    Based on CMM (arXiv:2610.07907): separate short-term and long-term
    memory stores with distinct functional roles.
    """
    def __init__(self, node_feat_dim=4, hidden_dim=64, lmu_order=8,
                 buffer_capacity=64, num_stimuli=8, num_classes=2,
                 seed=42, use_stable_lmu=True):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order
        self.buffer_capacity = buffer_capacity
        self.num_stimuli = num_stimuli

        # GNN encoder
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # LMU cell (continuous short-term memory)
        self.lmu = LMUCell(hidden_dim, lmu_order, seed=seed, use_layernorm=use_stable_lmu)

        # Discrete slot buffer (discrete long-term memory)
        self.buffer = DiscreteSlotBuffer(num_stimuli, buffer_capacity, hidden_dim, seed=seed)

        # Readout: graph_repr(64) + lmu_output(64) + retrieved(64) + cosine_sim(1) = 193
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
        """
        Process full sequence through dual-memory architecture.
        """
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

            # Step 1: GNN spatial encoding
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

            # Step 2: LMU continuous memory update
            u_proj = self.lmu.W_input(graph_repr)
            new_memory = memory @ self.lmu.A.T + u_proj * self.lmu.B.unsqueeze(0)
            lmu_output = self.lmu.W_out(new_memory)
            if self.lmu.ln is not None:
                lmu_output = self.lmu.ln(lmu_output)
            memory = new_memory

            # Step 3: Discrete buffer write + read
            current_stim = None
            if stim_indices is not None and t < len(stim_indices):
                current_stim = stim_indices[t]
                if isinstance(current_stim, torch.Tensor):
                    current_stim = current_stim.item() if current_stim.numel() == 1 else current_stim
                current_stim_tensor = torch.tensor([current_stim], device=device, dtype=torch.long)

                # Write to buffer
                self.buffer.write(current_stim_tensor, float(t))

                # Read 2-back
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

            # Step 4: Readout (for t >= steps_back)
            if t >= steps_back:
                # graph_repr(64) + lmu_output(64) + retrieved(64) + cosine_sim(1) = 193
                combined = torch.cat([
                    graph_repr.squeeze(0),
                    lmu_output.squeeze(0),
                    retrieved_embed,
                    cosine_sim.unsqueeze(0)
                ], dim=-1).unsqueeze(0)  # [1, 193]
                
                predictions = self.readout(combined)
                all_predictions.append(predictions)
                all_memories.append(memory)

        return all_predictions, all_memories


# ============================================================
# Data Generators
# ============================================================
def generate_2back_sequence(seq_length=100, num_stimuli=8, target_rate=0.5, seed=42):
    torch.manual_seed(seed)
    stimuli = torch.randint(0, num_stimuli, (seq_length,))
    targets = torch.zeros(seq_length, dtype=torch.long)
    for i in range(2, seq_length):
        if torch.rand(1).item() < target_rate:
            stimuli[i] = stimuli[i - 2]
            targets[i] = 1
        else:
            while True:
                new_val = torch.randint(0, num_stimuli, (1,)).item()
                if new_val != stimuli[i - 2]:
                    stimuli[i] = new_val
                    break
            targets[i] = 0
    return stimuli, targets


def stimulus_to_graph(stim_idx, num_stimuli=8, num_nodes=8):
    x = torch.zeros(num_nodes, num_stimuli)
    x[stim_idx, stim_idx] = 1.0
    edges = []
    for j in range(num_nodes):
        edges.append([j, (j + 1) % num_nodes])
        edges.append([(j + 1) % num_nodes, j])
    edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()
    return GraphData(node_features=x.unsqueeze(0), edge_index=edge_index)


# ============================================================
# Training & Evaluation
# ============================================================
def train_dual_memory(model, sequences, targets_list, stim_indices_list,
                      epochs=20, lr=1e-3, verbose=True):
    class_weights = torch.tensor([1.0, 2.0])
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    best_acc = 0.0
    final_acc = 0.0

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
            valid_t = tgt[2:]
            if len(valid_t) == 0:
                continue

            memory = model.init_memory(1)
            predictions, _ = model.forward_sequence(graph_list, stim_indices, memory)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            loss = criterion(predictions, valid_t)

            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
                valid_t = tgt[2:]
                if len(valid_t) == 0:
                    continue
                memory = model.init_memory(1)
                predictions, _ = model.forward_sequence(graph_list, stim_indices, memory)
                predictions = torch.stack(predictions, dim=0).squeeze(1)
                preds = predictions.argmax(dim=1)
                correct += int((preds == valid_t).sum().item())
                total += valid_t.size(0)

        final_acc = correct / total if total > 0 else 0.0
        best_acc = max(best_acc, final_acc)

        if verbose and epoch % 5 == 0:
            avg_l = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_l:.4f}, acc={final_acc:.4f}")

    return best_acc, final_acc


def eval_dual_memory_metrics(model, sequences, targets_list, stim_indices_list):
    model.eval()
    hits = misses = fas = crs = 0

    with torch.no_grad():
        for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
            valid_t = tgt[2:]
            if len(valid_t) == 0:
                continue
            memory = model.init_memory(1)
            predictions, _ = model.forward_sequence(graph_list, stim_indices, memory)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            preds = predictions.argmax(dim=1)

            for i in range(len(valid_t)):
                a = valid_t[i].item()
                p = preds[i].item()
                if a == 1:
                    if p == 1:
                        hits += 1
                    else:
                        misses += 1
                else:
                    if p == 1:
                        fas += 1
                    else:
                        crs += 1

    tt = hits + misses
    tn = fas + crs
    hr = hits / tt if tt else 0
    fr = fas / tn if tn else 0
    mr = misses / tt if tt else 0
    crr = crs / tn if tn else 0

    def z(p):
        p = min(max(p, 0.001), 0.999)
        return norm.ppf(p)

    dp = z(hr) - z(fr)
    acc = (hits + crs) / (tt + tn) if (tt + tn) else 0

    return {
        'hits': hits, 'misses': misses, 'fas': fas, 'crs': crs,
        'total_targets': tt, 'total_nontargets': tn,
        'hit_rate': hr, 'fa_rate': fr, 'miss_rate': mr, 'cr_rate': crr,
        'd_prime': dp, 'accuracy': acc,
    }


# ============================================================
# Main Dual-Memory 2-Back Experiment
# ============================================================
def run_dual_memory_2back():
    results = {}

    print("=" * 70)
    print("STAGE 12: DUAL-MEMORY 2-BACK (LMU + Discrete Slot Buffer)")
    print("=" * 70)

    seq_length = 60
    num_stimuli = 6
    target_rate = 0.5
    num_nodes = 6
    epochs = 20
    num_sequences = 10
    buffer_capacity = seq_length

    print(f"\n--- Generating {num_sequences} sequences of {seq_length} trials each ---")
    sequences = []
    targets_list = []
    stim_indices_list = []
    for s in range(num_sequences):
        stimuli, targets = generate_2back_sequence(seq_length, num_stimuli, target_rate, seed=42 + s)
        graph_list = [stimulus_to_graph(stimuli[t].item(), num_stimuli, num_nodes)
                      for t in range(seq_length)]
        sequences.append(graph_list)
        targets_list.append(targets)
        stim_indices_list.append(stimuli.tolist())

    n_t = sum(int(t.sum().item()) for t in targets_list)
    n_nt = sum(len(t) - int(t.sum().item()) for t in targets_list)
    print(f"  Sequences: {num_sequences} x {seq_length}")
    print(f"  Targets: {n_t}, Non-targets: {n_nt}")
    print(f"  Buffer capacity: {buffer_capacity}")

    split = int(0.8 * num_sequences)
    tr_seqs = sequences[:split]
    tr_t = targets_list[:split]
    tr_stim = stim_indices_list[:split]
    te_seqs = sequences[split:]
    te_t = targets_list[split:]
    te_stim = stim_indices_list[split:]

    print("\n--- Training Dual-Memory Model ---")
    torch.manual_seed(42)
    model = DualMemoryModel(
        node_feat_dim=num_stimuli, hidden_dim=64, lmu_order=8,
        buffer_capacity=buffer_capacity, num_stimuli=num_stimuli,
        num_classes=2, seed=42, use_stable_lmu=True,
    )
    best_acc, final_acc = train_dual_memory(
        model, tr_seqs, tr_t, tr_stim, epochs=epochs, lr=1e-3, verbose=True,
    )

    print("\n--- Evaluation ---")
    metrics = eval_dual_memory_metrics(model, te_seqs, te_t, te_stim)

    results['dual_memory_2back'] = {
        'seq_length': seq_length,
        'num_stimuli': num_stimuli,
        'target_rate': target_rate,
        'num_sequences': num_sequences,
        'buffer_capacity': buffer_capacity,
        'n_targets': n_t,
        'n_nontargets': n_nt,
        'best_acc': best_acc,
        'final_acc': final_acc,
        'test_acc': metrics['accuracy'],
        'hit_rate': metrics['hit_rate'],
        'fa_rate': metrics['fa_rate'],
        'miss_rate': metrics['miss_rate'],
        'cr_rate': metrics['cr_rate'],
        'd_prime': metrics['d_prime'],
        'chance': 0.5,
    }

    print("\n" + "=" * 70)
    print("STAGE 12: DUAL-MEMORY 2-BACK RESULTS")
    print("=" * 70)
    print(f"  Sequences: {num_sequences} x {seq_length}")
    print(f"  Targets: {n_t}, Non-targets: {n_nt}")
    print(f"  Best accuracy: {best_acc:.4f} (chance: 0.50)")
    print(f"  Test accuracy: {metrics['accuracy']:.4f}")
    print(f"  Hit rate: {metrics['hit_rate']:.4f}")
    print(f"  False alarm rate: {metrics['fa_rate']:.4f}")
    print(f"  Miss rate: {metrics['miss_rate']:.4f}")
    print(f"  Correct rejection rate: {metrics['cr_rate']:.4f}")
    print(f"  d_prime (sensitivity): {metrics['d_prime']:.4f}")
    print("=" * 70)

    print("\n--- Comparison: LMU-only vs Dual-Memory ---")
    print(f"  {'Metric':<20} {'LMU-only':<12} {'Dual-Memory':<14} {'Improvement':<12}")
    print("  " + "-" * 70)
    print(f"  {'Test accuracy':<20} {'0.5051':<12} {metrics['accuracy']:<14.4f} "
          f"{metrics['accuracy'] - 0.5051:+.4f}")
    print(f"  {'Hit rate':<20} {'1.0000':<12} {metrics['hit_rate']:<14.4f} "
          f"{metrics['hit_rate'] - 1.0000:+.4f}")
    print(f"  {'False alarm rate':<20} {'1.0000':<12} {metrics['fa_rate']:<14.4f} "
          f"{metrics['fa_rate'] - 1.0000:+.4f}")
    print(f"  {'d_prime (sensitivity)':<20} {'0.0000':<12} {metrics['d_prime']:<14.4f} "
          f"{metrics['d_prime'] - 0.0000:+.4f}")

    results_path = os.path.join(RESULTS_DIR, 'stage12_dual_memory_2back.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results, model


if __name__ == "__main__":
    results, model = run_dual_memory_2back()
    print("\nStage 12 dual-memory 2-Back complete.")