"""
Stage 11-B (Fast): 2-Back with Discrete Memory Buffer - Quick Test

Small scale test to verify the discrete buffer approach works before scaling up.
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
if PROTOTYPES_DIR not in sys.path: sys.path.insert(0, PROTOTYPES_DIR)
if PROJECT_ROOT not in sys.path: sys.path.insert(0, PROJECT_ROOT)
from src.core import GraphData


def generate_2back_sequence(seq_length=60, num_stimuli=6, target_rate=0.5, seed=42):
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


def stimulus_to_graph(stim_idx, num_stimuli=6, num_nodes=6):
    x = torch.zeros(num_nodes, num_stimuli)
    x[stim_idx, stim_idx] = 1.0
    edges = []
    for j in range(num_nodes):
        edges.append([j, (j + 1) % num_nodes])
        edges.append([(j + 1) % num_nodes, j])
    edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()
    return GraphData(node_features=x.unsqueeze(0), edge_index=edge_index)


class DiscreteBuffer(nn.Module):
    """Simple deterministic circular buffer for discrete stimulus identities."""
    def __init__(self, num_stimuli=6, buffer_capacity=10, hidden_dim=32, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.buffer_capacity = buffer_capacity
        self.hidden_dim = hidden_dim
        self.stim_embedding = nn.Embedding(num_stimuli, hidden_dim)
        # Slot storage: key (embedded stim), value (position), valid
        self.register_buffer('slot_keys', torch.zeros(buffer_capacity, hidden_dim))
        self.register_buffer('slot_positions', torch.zeros(buffer_capacity))
        self.register_buffer('slot_valid', torch.zeros(buffer_capacity))
        self.register_buffer('write_ptr', torch.zeros(1, dtype=torch.long))
        self.comparator = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def reset(self):
        self.slot_keys.zero_()
        self.slot_positions.zero_()
        self.slot_valid.zero_()
        self.write_ptr.zero_()

    def write(self, stim_idx, position):
        ptr = int(self.write_ptr.item())
        embed = self.stim_embedding(torch.tensor([stim_idx]))
        self.slot_keys[ptr] = embed.squeeze(0)
        self.slot_positions[ptr] = float(position)
        self.slot_valid[ptr] = 1.0
        self.write_ptr[0] = (ptr + 1) % self.buffer_capacity

    def read_2back(self, current_stim_idx, current_position, steps_back=2):
        target_pos = current_position - steps_back
        # Find slot with matching position
        valid = self.slot_valid.bool()
        positions = self.slot_positions
        matches = valid & (positions == target_pos)
        if matches.any():
            slot_idx = matches.nonzero()[0, 0]
            retrieved = self.slot_keys[slot_idx]
        else:
            # Fallback: most recent valid slot
            if valid.any():
                slot_idx = valid.nonzero()[-1, 0]
                retrieved = self.slot_keys[slot_idx]
            else:
                retrieved = torch.zeros(self.hidden_dim)
        current_embed = self.stim_embedding(torch.tensor([current_stim_idx])).squeeze(0)
        # Cosine similarity
        cn = current_embed / current_embed.norm().clamp(min=1e-6)
        rn = retrieved / retrieved.norm().clamp(min=1e-6)
        cosine_sim = torch.dot(cn, rn)
        return retrieved, cosine_sim


class TwoBackDiscreteFast(nn.Module):
    def __init__(self, num_stimuli=6, hidden_dim=32, buffer_capacity=10, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.W_in = nn.Linear(num_stimuli, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.buffer = DiscreteBuffer(num_stimuli, buffer_capacity, hidden_dim, seed)
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def reset_buffer(self):
        self.buffer.reset()

    def forward_sequence(self, graph_list, stim_indices):
        self.reset_buffer()
        all_predictions = []
        for t, graph in enumerate(graph_list):
            x = graph.node_features
            edge_index = graph.edge_index
            h = torch.relu(self.W_in(x))
            src = edge_index[0]; dst = edge_index[1]
            h_src = h[:, src, :]; h_dst = h[:, dst, :]
            m_in = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(m_in))
            num_edges = dst.size(0)
            batch_idx = torch.arange(x.size(0), device=x.device).unsqueeze(1).expand(-1, num_edges)
            num_nodes = x.size(1)
            flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(x.size(0), -1)).reshape(-1)
            flat_messages = messages.reshape(-1, self.hidden_dim)
            agg_flat = torch.zeros(x.size(0) * num_nodes, self.hidden_dim, device=x.device)
            agg_flat.index_add_(0, flat_dst, flat_messages)
            agg = agg_flat.reshape(x.size(0), num_nodes, self.hidden_dim)
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            h = h + agg
            graph_repr = h.mean(dim=1)

            # Discrete buffer
            current_stim = stim_indices[t]
            self.buffer.write(current_stim, t)
            if t >= 2:
                retrieved, cosine_sim = self.buffer.read_2back(current_stim, t, steps_back=2)
                combined = torch.cat([graph_repr, retrieved.unsqueeze(0)], dim=-1)
                predictions = self.readout(combined)
                all_predictions.append(predictions)
        return all_predictions


def train_model(model, sequences, targets_list, stim_indices_list, epochs=20, lr=1e-3):
    criterion = nn.CrossEntropyLoss(weight=torch.tensor([1.0, 2.0]))
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
            valid_t = tgt[2:]
            if len(valid_t) == 0: continue
            predictions = model.forward_sequence(graph_list, stim_indices)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            loss = criterion(predictions, valid_t)
            optimizer.zero_grad();            loss.backward(retain_graph=True); optimizer.step()
            epoch_losses.append(loss.item())
        model.eval()
        correct = 0; total = 0
        with torch.no_grad():
            for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
                valid_t = tgt[2:]
                if len(valid_t) == 0: continue
                predictions = model.forward_sequence(graph_list, stim_indices)
                predictions = torch.stack(predictions, dim=0).squeeze(1)
                preds = predictions.argmax(dim=1)
                correct += int((preds == valid_t).sum().item()); total += valid_t.size(0)
        acc = correct / total if total > 0 else 0.0
        if epoch % 5 == 0:
            avg_l = sum(epoch_losses)/len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_l:.4f}, acc={acc:.4f}")
    return acc


def eval_metrics(model, sequences, targets_list, stim_indices_list):
    model.eval()
    hits = misses = fas = crs = 0
    with torch.no_grad():
        for graph_list, tgt, stim_indices in zip(sequences, targets_list, stim_indices_list):
            valid_t = tgt[2:]
            if len(valid_t) == 0: continue
            predictions = model.forward_sequence(graph_list, stim_indices)
            predictions = torch.stack(predictions, dim=0).squeeze(1)
            preds = predictions.argmax(dim=1)
            for i in range(len(valid_t)):
                a = valid_t[i].item(); p = preds[i].item()
                if a == 1:
                    if p == 1: hits += 1
                    else: misses += 1
                else:
                    if p == 1: fas += 1
                    else: crs += 1
    tt = hits + misses; tn = fas + crs
    hr = hits/tt if tt else 0; fr = fas/tn if tn else 0
    mr = misses/tt if tt else 0; crr = crs/tn if tn else 0
    def z(p):
        p = min(max(p, 0.001), 0.999); return norm.ppf(p)
    dp = z(hr) - z(fr)
    acc = (hits + crs) / (tt + tn) if (tt + tn) else 0
    return {'hits': hits, 'misses': misses, 'fas': fas, 'crs': crs,
            'hit_rate': hr, 'fa_rate': fr, 'miss_rate': mr, 'cr_rate': crr,
            'd_prime': dp, 'accuracy': acc}


if __name__ == "__main__":
    print("=" * 60)
    print("2-Back Discrete Buffer - Fast Test")
    print("=" * 60)
    seq_len = 60; num_stim = 6; target_rate = 0.5
    num_nodes = 6; epochs = 15; num_seq = 10
    buffer_cap = 8

    sequences = []; targets_list = []; stim_list = []
    for s in range(num_seq):
        stimuli, targets = generate_2back_sequence(seq_len, num_stim, target_rate, seed=42+s)
        gl = [stimulus_to_graph(stimuli[t].item(), num_stim, num_nodes) for t in range(seq_len)]
        sequences.append(gl); targets_list.append(targets); stim_list.append(stimuli.tolist())

    n_t = sum(int(t.sum().item()) for t in targets_list)
    n_nt = sum(len(t) - int(t.sum().item()) for t in targets_list)
    print(f"Sequences: {num_seq} x {seq_len}, Targets: {n_t}, Non-targets: {n_nt}")

    split = int(0.8 * num_seq)
    tr_seqs = sequences[:split]; tr_t = targets_list[:split]; tr_stim = stim_list[:split]
    te_seqs = sequences[split:]; te_t = targets_list[split:]; te_stim = stim_list[split:]

    print("\n--- Training ---")
    torch.manual_seed(42)
    model = TwoBackDiscreteFast(num_stimuli=num_stim, hidden_dim=32,
                                 buffer_capacity=buffer_cap, seed=42)
    acc = train_model(model, tr_seqs, tr_t, tr_stim, epochs=epochs, lr=1e-3)

    print("\n--- Evaluation ---")
    m = eval_metrics(model, te_seqs, te_t, te_stim)
    print(f"Test accuracy: {m['accuracy']:.4f} (chance: 0.50)")
    print(f"Hit rate: {m['hit_rate']:.4f}, FA rate: {m['fa_rate']:.4f}")
    print(f"Miss rate: {m['miss_rate']:.4f}, CR rate: {m['cr_rate']:.4f}")
    print(f"d' (sensitivity): {m['d_prime']:.4f}")

    results = {'buffer_capacity': buffer_cap, 'num_sequences': num_seq,
               'seq_length': seq_len, 'n_targets': n_t, 'n_nontargets': n_nt,
               'test_acc': m['accuracy'], 'hit_rate': m['hit_rate'],
               'fa_rate': m['fa_rate'], 'miss_rate': m['miss_rate'],
               'cr_rate': m['cr_rate'], 'd_prime': m['d_prime'], 'chance': 0.5}
    with open(os.path.join(RESULTS_DIR, 'stage11b_twoback_discrete_fast.json'), 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved to {RESULTS_DIR}/stage11b_twoback_discrete_fast.json")