"""
Stage 11: 2-Back Working Memory Task (Fixed)

Official cognitive benchmark for working memory with delay.
Participants view a sequence of stimuli and must respond when the current
stimulus matches the one from 2 steps back.

KEY FIX: Feed the full sequence as one graph_list, with LMU carrying
memory across timesteps. At each timestep t>=2, predict whether
stimulus[t] == stimulus[t-2].

Measures: hit rate, false alarm rate, miss rate, d' (signal detection).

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
# Model: GNN + LMU processing full sequence
# ============================================================
class TwoBackModel(nn.Module):
    def __init__(self, num_stimuli=8, hidden_dim=64, lmu_order=8, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.lmu_order = lmu_order

        self.W_in = nn.Linear(num_stimuli, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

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

        self.readout = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.lmu_order, device=next(self.parameters()).device)

    def forward_sequence(self, graph_list, memory=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if memory is None:
            memory = self.init_memory(batch_size)
        all_predictions = []
        all_memories = []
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
            u_proj = self.W_lmu_in(graph_repr)
            new_memory = memory @ self.A.T + u_proj * self.B.unsqueeze(0)
            lmu_output = self.W_lmu_out(new_memory)
            memory = new_memory
            if t >= 2:
                combined = torch.cat([graph_repr, lmu_output], dim=-1)
                predictions = self.readout(combined)
                all_predictions.append(predictions)
                all_memories.append(memory)
        return all_predictions, all_memories, memory


# ============================================================
# Training & Evaluation
# ============================================================
def train_2back(model, sequences, targets_list, epochs=30, lr=1e-3, verbose=True):
    class_weights = torch.tensor([1.0, 2.0])
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    best_acc = 0.0
    final_acc = 0.0
    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for graph_list, tgt in zip(sequences, targets_list):
            valid_targets = tgt[2:]
            if len(valid_targets) == 0:
                continue
            memory = model.init_memory(1)
            predictions, _, _ = model.forward_sequence(graph_list, memory)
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
            for graph_list, tgt in zip(sequences, targets_list):
                valid_targets = tgt[2:]
                if len(valid_targets) == 0:
                    continue
                memory = model.init_memory(1)
                predictions, _, _ = model.forward_sequence(graph_list, memory)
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


def eval_2back_metrics(model, sequences, targets_list):
    model.eval()
    hits = 0
    misses = 0
    false_alarms = 0
    correct_rejections = 0
    with torch.no_grad():
        for graph_list, tgt in zip(sequences, targets_list):
            valid_targets = tgt[2:]
            if len(valid_targets) == 0:
                continue
            memory = model.init_memory(1)
            predictions, _, _ = model.forward_sequence(graph_list, memory)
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
# Main 2-Back Experiment
# ============================================================
def run_2back():
    results = {}
    print("=" * 70)
    print("STAGE 11: 2-BACK WORKING MEMORY TASK (Sequence-Based)")
    print("=" * 70)
    seq_length = 100
    num_stimuli = 8
    target_rate = 0.5
    num_nodes = 8
    epochs = 30
    num_sequences = 20
    print(f"\n--- Generating {num_sequences} sequences of {seq_length} trials each ---")
    sequences = []
    targets_list = []
    for s in range(num_sequences):
        stimuli, targets = generate_2back_sequence(
            seq_length=seq_length, num_stimuli=num_stimuli,
            target_rate=target_rate, seed=42 + s,
        )
        graph_list = [stimulus_to_graph(stimuli[t].item(), num_stimuli, num_nodes) for t in range(seq_length)]
        sequences.append(graph_list)
        targets_list.append(targets)
    n_targets = sum(int(t.sum().item()) for t in targets_list)
    n_nontargets = sum(len(t) - int(t.sum().item()) for t in targets_list)
    print(f"  Total targets (2-back matches): {n_targets}")
    print(f"  Total non-targets: {n_nontargets}")
    split = int(0.8 * num_sequences)
    train_seqs = sequences[:split]
    train_t = targets_list[:split]
    test_seqs = sequences[split:]
    test_t = targets_list[split:]
    print("\n--- Training GNN+LMU 2-Back Model ---")
    torch.manual_seed(42)
    model = TwoBackModel(num_stimuli=num_stimuli, hidden_dim=64, lmu_order=8, seed=42)
    best_acc, final_acc = train_2back(
        model, train_seqs, train_t, epochs=epochs, lr=1e-3, verbose=True,
    )
    metrics = eval_2back_metrics(model, test_seqs, test_t)
    results['twoback'] = {
        'seq_length': seq_length,
        'num_stimuli': num_stimuli,
        'target_rate': target_rate,
        'num_sequences': num_sequences,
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
    print("STAGE 11: 2-BACK RESULTS")
    print("=" * 70)
    print(f"  Sequences: {num_sequences} x {seq_length} trials")
    print(f"  Targets: {n_targets}, Non-targets: {n_nontargets}")
    print(f"  Best accuracy: {best_acc:.4f} (chance: 0.50)")
    print(f"  Test accuracy: {metrics['accuracy']:.4f}")
    print(f"  Hit rate: {metrics['hit_rate']:.4f}")
    print(f"  False alarm rate: {metrics['fa_rate']:.4f}")
    print(f"  Miss rate: {metrics['miss_rate']:.4f}")
    print(f"  Correct rejection rate: {metrics['cr_rate']:.4f}")
    print(f"  d' (sensitivity): {metrics['d_prime']:.4f}")
    print("=" * 70)
    results_path = os.path.join(RESULTS_DIR, 'stage11_twoback.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")
    return results


if __name__ == "__main__":
    results = run_2back()
    print("\nStage 11 2-back complete.")