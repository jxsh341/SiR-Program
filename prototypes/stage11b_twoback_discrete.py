"""
Stage 11-B: 2-Back Working Memory Task with Discrete Memory Buffer

Fixes the 2-back limitation by adding a discrete key-value working memory
buffer alongside the LMU. The LMU handles continuous signal integration;
the discrete buffer stores specific stimulus identities for exact comparison.

At timestep t, the model:
1. Encodes current stimulus via GNN
2. Stores stimulus identity in discrete buffer (slot-based, FIFO)
3. Retrieves stimulus from 2 steps ago from buffer
4. Compares current vs 2-back via learned comparator
5. LMU provides temporal context (kept for continuity)

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys
from scipy.stats import norm
from scipy.linalg import expm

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
# 2-Back Sequence Generation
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
# Discrete Working Memory Buffer (Slot-Based)
# ============================================================
class DiscreteWorkingMemoryBuffer(nn.Module):
    """
    Slot-based discrete working memory buffer.
    Stores stimulus identities as key-value pairs:
    - Key: stimulus identity (one-hot embedding)
    - Value: temporal position / recency tag
    
    Supports exact match lookup: given a query stimulus, find if it exists
    in the buffer and how many steps ago it was stored.
    
    Buffer size = buffer_capacity (number of slots).
    Uses soft attention over slots for differentiability.
    """
    def __init__(self, num_stimuli=8, buffer_capacity=10, hidden_dim=64, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.num_stimuli = num_stimuli
        self.buffer_capacity = buffer_capacity
        self.hidden_dim = hidden_dim

        # Stimulus embedding
        self.stim_embedding = nn.Embedding(num_stimuli, hidden_dim)

        # Slot memory: stores (key, value) pairs
        # key: embedded stimulus identity
        # value: temporal position encoding
        self.slot_keys = nn.Parameter(torch.zeros(buffer_capacity, hidden_dim))
        self.slot_values = nn.Parameter(torch.zeros(buffer_capacity, 1))  # temporal position
        self.slot_valid = nn.Parameter(torch.zeros(buffer_capacity, 1))   # validity mask

        # Write gate: decides what to write / where
        self.write_gate = nn.Linear(hidden_dim, buffer_capacity)

        # Read query projection: projects current stimulus to query space
        self.read_query = nn.Linear(hidden_dim, hidden_dim)

        # Comparator: compares current stimulus with retrieved 2-back stimulus
        self.comparator = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),  # match / no-match
        )

        # Position counter (tracks timestep for temporal position encoding)
        self.register_buffer('position_counter', torch.zeros(1))

    def reset(self):
        """Reset buffer state for new sequence."""
        self.slot_keys.data.zero_()
        self.slot_values.data.zero_()
        self.slot_valid.data.zero_()
        self.position_counter.data.zero_()

    def write(self, stim_idx, position):
        """
        Write a stimulus into the buffer at the given temporal position.
        Uses soft attention over slots for differentiability.
        """
        stim_embed = self.stim_embedding(stim_idx)  # [1, hidden_dim] or [batch, hidden_dim]
        if stim_embed.dim() == 1:
            stim_embed = stim_embed.unsqueeze(0)

        # Compute write weights over slots (softmax)
        write_logits = self.write_gate(stim_embed)  # [batch, buffer_capacity]
        write_weights = torch.softmax(write_logits, dim=-1)  # [batch, buffer_capacity]

        # Average write weights across batch
        avg_w = write_weights.mean(dim=0)  # [buffer_capacity]
        stim_avg = stim_embed.mean(dim=0)  # [hidden_dim]

        # Soft update slot keys
        self.slot_keys.data = (1 - avg_w.unsqueeze(-1)) * self.slot_keys.data + \
                              avg_w.unsqueeze(-1) * stim_avg.unsqueeze(0)

        # Soft update slot values with temporal position
        pos_val = torch.tensor([float(position)], device=self.slot_values.device,
                               dtype=self.slot_values.dtype)
        self.slot_values.data = (1 - avg_w) * self.slot_values.data.squeeze(-1) + \
                                avg_w * pos_val
        self.slot_values.data = self.slot_values.data.unsqueeze(-1)

        # Soft update validity
        self.slot_valid.data = torch.clamp(
            self.slot_valid.data.squeeze(-1) + avg_w * 0.5, 0.0, 1.0
        ).unsqueeze(-1)

        # Increment position counter
        self.position_counter.data += 1

    def read_2back(self, current_stim_idx, steps_back=2):
        """
        Read from buffer: find stimulus stored `steps_back` positions ago.
        Returns: retrieved stimulus embedding, match confidence
        """
        current_embed = self.stim_embedding(current_stim_idx)
        if current_embed.dim() == 1:
            current_embed = current_embed.unsqueeze(0)

        # Target temporal position: current position - steps_back
        target_position = self.position_counter.item() - steps_back

        # Compute read weights based on temporal position match
        slot_vals = self.slot_values.data.squeeze(-1)  # [buffer_capacity]
        slot_valids = self.slot_valid.data.squeeze(-1)  # [buffer_capacity]

        position_diff = torch.abs(slot_vals - target_position)  # [buffer_capacity]
        read_logits = -position_diff.unsqueeze(0)  # [1, buffer_capacity]
        read_logits = read_logits + torch.log(slot_valids.clamp(min=1e-6)).unsqueeze(0)
        read_weights = torch.softmax(read_logits, dim=-1)  # [1, buffer_capacity]

        # Retrieve stimulus embedding from slots
        retrieved_embed = torch.sum(
            read_weights.unsqueeze(-1) * self.slot_keys.unsqueeze(0), dim=1
        )  # [1, hidden_dim]

        # Compute match confidence: cosine similarity between current and retrieved
        current_norm = current_embed / (current_embed.norm(dim=-1, keepdim=True).clamp(min=1e-6))
        retrieved_norm = retrieved_embed / (retrieved_embed.norm(dim=-1, keepdim=True).clamp(min=1e-6))
        cosine_sim = torch.sum(current_norm * retrieved_norm, dim=-1)  # [1]

        return retrieved_embed, cosine_sim, read_weights

    def forward(self, current_stim_idx, position):
        """Write current stimulus, then read 2-back."""
        self.write(current_stim_idx, position)
        retrieved_embed, cosine_sim, read_weights = self.read_2back(current_stim_idx, steps_back=2)
        return retrieved_embed, cosine_sim, read_weights


# ============================================================
# Model: GNN + Discrete Buffer + LMU for 2-Back
# ============================================================
class TwoBackDiscreteModel(nn.Module):
    def __init__(self, num_stimuli=8, hidden_dim=64, buffer_capacity=10,
                 lmu_order=8, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.num_stimuli = num_stimuli

        # GNN encoder for spatial processing of stimulus graph
        self.W_in = nn.Linear(num_stimuli, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # Discrete working memory buffer
        self.buffer = DiscreteWorkingMemoryBuffer(
            num_stimuli=num_stimuli,
            buffer_capacity=buffer_capacity,
            hidden_dim=hidden_dim,
            seed=seed,
        )

        # LMU for continuous temporal context (kept for continuity)
        order = lmu_order
        theta = 1.0
        dt = 0.1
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
        Ad_np = expm(A_np * dt)
        A_half_np = expm(A_np * dt / 2)
        Bd_np = dt * A_half_np @ B_cont.numpy()

        self.register_buffer('A', torch.tensor(Ad_np, dtype=torch.float32))
        self.register_buffer('B', torch.tensor(Bd_np, dtype=torch.float32).squeeze(-1))

        self.W_lmu_in = nn.Linear(hidden_dim, order)
        self.W_lmu_out = nn.Linear(order, hidden_dim)

        # Final readout: combines discrete buffer comparison + LMU context
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),  # graph_repr + lmu_output + retrieved_embed
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),  # match / no-match
        )

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.buffer.lmu_order if hasattr(self.buffer, 'lmu_order') else 8,
                           device=next(self.parameters()).device)

    def reset_buffer(self):
        self.buffer.reset()

    def forward_sequence(self, graph_list, memory=None, stim_indices=None):
        """
        Process full sequence with discrete buffer.
        graph_list: [graph_t0, graph_t1, ..., graph_tN]
        stim_indices: [stim_t0, stim_t1, ..., stim_tN] (stimulus identity at each timestep)
        memory: LMU memory state
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if memory is None:
            memory = self.init_memory(batch_size)

        self.reset_buffer()

        all_predictions = []
        all_memories = []

        for t, graph in enumerate(graph_list):
            x = graph.node_features
            edge_index = graph.edge_index

            # GNN encode current stimulus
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

            # LMU update (continuous temporal context)
            u_proj = self.W_lmu_in(graph_repr)
            new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)
            lmu_output = self.W_lmu_out(new_memory)
            memory = new_memory

            # Discrete buffer: write current stimulus, read 2-back
            if stim_indices is not None and t < len(stim_indices):
                current_stim = stim_indices[t]
                if isinstance(current_stim, torch.Tensor):
                    current_stim = current_stim.item() if current_stim.numel() == 1 else current_stim
                current_stim_tensor = torch.tensor([current_stim], device=device, dtype=torch.long)

                retrieved_embed, cosine_sim, read_weights = self.buffer.forward(
                    current_stim_tensor, t
                )

                # Only make prediction for t >= 2
                if t >= 2:
                    combined = torch.cat([graph_repr, lmu_output, retrieved_embed], dim=-1)
                    predictions = self.readout(combined)
                    all_predictions.append(predictions)
                    all_memories.append(memory)
            else:
                if t >= 2:
                    combined = torch.cat([graph_repr, lmu_output, graph_repr], dim=-1)
                    predictions = self.readout(combined)
                    all_predictions.append(predictions)
                    all_memories.append(memory)

        return all_predictions, all_memories, memory


# ============================================================
# Training & Evaluation
# ============================================================
def train_2back(model, sequences, targets_list, stim_indices_list, epochs=30, lr=1e-3, verbose=True):
    class_weights = torch.tensor([1.0, 2.0])
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    best_acc = 0.0
    final_acc = 0.0

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
            valid_targets = tgt[2:]
            if len(valid_targets) == 0:
                continue

            memory = model.init_memory(1)
            predictions, _, _ = model.forward_sequence(graph_list, memory, stim_indices)
            predictions = torch.stack(predictions, dim=0).squeeze(1)

            loss = criterion(predictions, valid_targets)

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
                valid_targets = tgt[2:]
                if len(valid_targets) == 0:
                    continue
                memory = model.init_memory(1)
                predictions, _, _ = model.forward_sequence(graph_list, memory, stim_indices)
                predictions = torch.stack(predictions, dim=0).squeeze(1)
                preds = predictions.argmax(dim=1)
                correct += int((preds == valid_targets).sum().item())
                total += valid_targets.size(0)

        final_acc = correct / total if total > 0 else 0.0
        best_acc = max(best_acc, final_acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={final_acc:.4f}")

    return best_acc, final_acc


def eval_2back_metrics(model, sequences, targets_list, stim_indices_list):
    model.eval()
    hits = 0
    misses = 0
    false_alarms = 0
    correct_rejections = 0

    with torch.no_grad():
        for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
            valid_targets = tgt[2:]
            if len(valid_targets) == 0:
                continue
            memory = model.init_memory(1)
            predictions, _, _ = model.forward_sequence(graph_list, memory, stim_indices)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            preds = predictions.argmax(dim=1)

            for i in range(len(valid_targets)):
                actual = valid_targets[i].item()
                pred = preds[i].item()
                if actual == 1:
                    if pred == 1:
                        hits += 1
                    else:
                        misses += 1
                else:
                    if pred == 1:
                        false_alarms += 1
                    else:
                        correct_rejections += 1

    total_targets = hits + misses
    total_nontargets = false_alarms + correct_rejections

    hit_rate = hits / total_targets if total_targets > 0 else 0.0
    fa_rate = false_alarms / total_nontargets if total_nontargets > 0 else 0.0
    miss_rate = misses / total_targets if total_targets > 0 else 0.0
    cr_rate = correct_rejections / total_nontargets if total_nontargets > 0 else 0.0

    def z(p):
        p = min(max(p, 0.001), 0.999)
        return norm.ppf(p)

    d_prime = z(hit_rate) - z(fa_rate)
    accuracy = (hits + correct_rejections) / (total_targets + total_nontargets) if (total_targets + total_nontargets) > 0 else 0.0

    return {
        'hits': hits, 'misses': misses, 'false_alarms': false_alarms, 'correct_rejections': correct_rejections,
        'total_targets': total_targets, 'total_nontargets': total_nontargets,
        'hit_rate': hit_rate, 'fa_rate': fa_rate, 'miss_rate': miss_rate, 'cr_rate': cr_rate,
        'd_prime': d_prime, 'accuracy': accuracy,
    }


# ============================================================
# Main 2-Back Discrete Experiment
# ============================================================
def run_2back_discrete():
    results = {}

    print("=" * 70)
    print("STAGE 11-B: 2-BACK WITH DISCRETE MEMORY BUFFER")
    print("=" * 70)

    seq_length = 100
    num_stimuli = 8
    target_rate = 0.5
    num_nodes = 8
    epochs = 30
    num_sequences = 20
    buffer_capacity = 10

    # Generate multiple 2-back sequences
    print(f"\n--- Generating {num_sequences} sequences of {seq_length} trials each ---")
    sequences = []
    targets_list = []
    stim_indices_list = []
    for s in range(num_sequences):
        stimuli, targets = generate_2back_sequence(
            seq_length=seq_length, num_stimuli=num_stimuli,
            target_rate=target_rate, seed=42 + s,
        )
        graph_list = [stimulus_to_graph(stimuli[t].item(), num_stimuli, num_nodes) for t in range(seq_length)]
        sequences.append(graph_list)
        targets_list.append(targets)
        stim_indices_list.append(stimuli.tolist())

    n_targets = sum(int(t.sum().item()) for t in targets_list)
    n_nontargets = sum(len(t) - int(t.sum().item()) for t in targets_list)
    print(f"  Total targets (2-back matches): {n_targets}")
    print(f"  Total non-targets: {n_nontargets}")

    # Split train/test
    split = int(0.8 * num_sequences)
    train_seqs = sequences[:split]
    train_t = targets_list[:split]
    train_stim = stim_indices_list[:split]
    test_seqs = sequences[split:]
    test_t = targets_list[split:]
    test_stim = stim_indices_list[split:]

    # Train
    print("\n--- Training GNN + Discrete Buffer + LMU 2-Back Model ---")
    torch.manual_seed(42)
    model = TwoBackDiscreteModel(
        num_stimuli=num_stimuli, hidden_dim=64,
        buffer_capacity=buffer_capacity, lmu_order=8, seed=42,
    )
    best_acc, final_acc = train_2back(
        model, train_seqs, train_t, train_stim,
        epochs=epochs, lr=1e-3, verbose=True,
    )

    # Evaluate
    metrics = eval_2back_metrics(model, test_seqs, test_t, test_stim)

    results['twoback_discrete'] = {
        'seq_length': seq_length,
        'num_stimuli': num_stimuli,
        'target_rate': target_rate,
        'num_sequences': num_sequences,
        'buffer_capacity': buffer_capacity,
        'n_targets': n_targets,
        'n_nontargets': n_nontargets,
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
    print("STAGE 11-B: 2-BACK WITH DISCRETE BUFFER — RESULTS")
    print("=" * 70)
    print(f"  Sequences: {num_sequences} x {seq_length} trials")
    print(f"  Buffer capacity: {buffer_capacity}")
    print(f"  Targets: {n_targets}, Non-targets: {n_nontargets}")
    print(f"  Best accuracy: {best_acc:.4f} (chance: 0.50)")
    print(f"  Test accuracy: {metrics['accuracy']:.4f}")
    print(f"  Hit rate: {metrics['hit_rate']:.4f}")
    print(f"  False alarm rate: {metrics['fa_rate']:.4f}")
    print(f"  Miss rate: {metrics['miss_rate']:.4f}")
    print(f"  Correct rejection rate: {metrics['cr_rate']:.4f}")
    print(f"  d' (sensitivity): {metrics['d_prime']:.4f}")
    print("=" * 70)

    # Compare with LMU-only result
    print("\n--- Comparison: LMU-only vs Discrete Buffer ---")
    print(f"  {'Metric':<20} {'LMU-only':<12} {'Discrete Buffer':<18} {'Improvement':<12}")
    print("  " + "-" * 70)
    print(f"  {'Test accuracy':<20} {'0.5051':<12} {metrics['accuracy']:<18.4f} "
          f"{metrics['accuracy'] - 0.5051:+.4f}")
    print(f"  {'Hit rate':<20} {'1.0000':<12} {metrics['hit_rate']:<18.4f} "
          f"{metrics['hit_rate'] - 1.0000:+.4f}")
    print(f"  {'False alarm rate':<20} {'1.0000':<12} {metrics['fa_rate']:<18.4f} "
          f"{metrics['fa_rate'] - 1.0000:+.4f}")
    d_prime_label = "d'"
    print(f"  {d_prime_label:<20} {'0.0000':<12} {metrics['d_prime']:<18.4f} "
          f"{metrics['d_prime'] - 0.0000:+.4f}")

    results_path = os.path.join(RESULTS_DIR, 'stage11b_twoback_discrete.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_2back_discrete()
    print("\nStage 11-B 2-back with discrete buffer complete.")