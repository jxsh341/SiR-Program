"""
Stage 10: Wisconsin Card Sorting Test (WCST)

Official cognitive benchmark for cognitive flexibility / reversal learning.
Participants sort cards by color, shape, or number. The sorting rule changes
without warning after N consecutive correct responses. Measures:
- Categories completed (out of 4: color, shape, number + one more)
- Perseverative errors (applying old rule after switch)
- Trials to complete each category

Mapped to our Context-Gated Adaptation model: context gate selects which
feature dimension to sort by; when rule switches, gate must reorient.

All work confined to SIR program directory.
"""

import os
import json
import torch
import torch.nn as nn
import sys
from typing import Optional, Dict, Any, List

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
# WCST Card Generation
# ============================================================
COLORS = ['red', 'green', 'blue']
SHAPES = ['circle', 'square', 'triangle']
NUMBERS = [1, 2, 3, 4]
NUM_FEATURES = 3  # color, shape, number

FEATURE_DIM = len(COLORS) + len(SHAPES) + len(NUMBERS)  # 3+3+4 = 10 one-hot


def card_to_vector(color_idx, shape_idx, number_idx):
    """Convert card attributes to one-hot feature vector of dim 10."""
    v = torch.zeros(FEATURE_DIM)
    v[color_idx] = 1.0
    v[len(COLORS) + shape_idx] = 1.0
    v[len(COLORS) + len(SHAPES) + number_idx] = 1.0
    return v


def generate_wcst_trials(num_trials=120, seed=42, switch_every=10):
    """
    Generate WCST trial sequence.
    Rule switches after `switch_every` consecutive correct responses.
    Rules: 0=color, 1=shape, 2=number
    """
    torch.manual_seed(seed)
    np_seed = seed

    # Reference cards (4 cards, one per combination used as targets)
    ref_cards = [
        card_to_vector(0, 0, 0),  # red circle 1
        card_to_vector(1, 1, 1),  # green square 2
        card_to_vector(2, 2, 2),  # blue triangle 3
    ]

    trials = []
    current_rule = 0
    correct_streak = 0
    categories_completed = []
    rule_switches = 0

    for trial_idx in range(num_trials):
        # Generate test card
        c = torch.randint(0, len(COLORS), (1,)).item()
        s = torch.randint(0, len(SHAPES), (1,)).item()
        n = torch.randint(0, len(NUMBERS), (1,)).item()
        test_card = card_to_vector(c, s, n)

        # Determine correct response based on current rule
        # Response = which reference card matches on current rule dimension
        correct_ref = 0  # default
        for i, ref in enumerate(ref_cards):
            # Check match on current rule dimension
            if current_rule == 0:  # color
                if test_card[c] == ref[c]:
                    correct_ref = i
                    break
            elif current_rule == 1:  # shape
                if test_card[len(COLORS) + s] == ref[len(COLORS) + s]:
                    correct_ref = i
                    break
            else:  # number
                if test_card[len(COLORS) + len(SHAPES) + n] == ref[len(COLORS) + len(SHAPES) + n]:
                    correct_ref = i
                    break

        trials.append({
            'test_card': test_card,
            'ref_cards': ref_cards,
            'correct_response': correct_ref,
            'rule': current_rule,
            'trial_idx': trial_idx,
        })

        # Simulate subject response: correct with some probability
        # (In real experiment, subject learns. Here we simulate learning.)
        correct_prob = 0.5 + 0.4 * min(1.0, correct_streak / 5.0)
        is_correct = torch.rand(1).item() < correct_prob

        if is_correct:
            correct_streak += 1
        else:
            correct_streak = 0

        # Switch rule after switch_every consecutive correct
        if correct_streak >= switch_every and rule_switches < 3:
            current_rule = (current_rule + 1) % 3
            correct_streak = 0
            rule_switches += 1
            categories_completed.append(current_rule)

    return trials, categories_completed, rule_switches


def wcst_trials_to_graph_lists(trials, num_nodes=10):
    """Convert WCST trials to graph lists for our model."""
    graph_lists = []
    targets = []
    rules = []

    for trial in trials:
        # Build graph: nodes = feature dimensions, edges = fully connected
        x = trial['test_card'].unsqueeze(0).repeat(num_nodes, 1)
        # Add reference card info as node features variation
        for i in range(min(4, num_nodes)):
            x[i] = trial['ref_cards'][i % 3]  # cycle through ref cards

        edge_index = torch.tensor([
            [i for i in range(num_nodes) for _ in range(num_nodes)],
            [j for _ in range(num_nodes) for j in range(num_nodes)],
        ], dtype=torch.long)
        # Remove self-loops
        mask = edge_index[0] != edge_index[1]
        edge_index = edge_index[:, mask]

        graph_lists.append([GraphData(
            node_features=x.unsqueeze(0),
            edge_index=edge_index,
        )])
        targets.append(trial['correct_response'])
        rules.append(trial['rule'])

    return graph_lists, torch.tensor(targets, dtype=torch.long), torch.tensor(rules, dtype=torch.long)


# ============================================================
# Model: Context-Gated for WCST
# ============================================================
class WCSTModel(nn.Module):
    """Context-gated model for WCST rule switching."""
    def __init__(self, input_dim=FEATURE_DIM, hidden_dim=64, num_rules=3, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim

        self.W_in = nn.Linear(input_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # Rule-specific heads (context-gated: separate head per rule)
        self.heads = nn.ModuleList([
            nn.Sequential(
                nn.Linear(hidden_dim, hidden_dim),
                nn.ReLU(),
                nn.Linear(hidden_dim, 4),  # 4 reference cards
            )
            for _ in range(num_rules)
        ])

        # Context gate: selects which rule head to use
        self.context_gate = nn.Linear(hidden_dim, num_rules)

    def forward(self, graph_list, rule=None):
        """graph_list: single graph per trial"""
        graph = graph_list[0]
        x = graph.node_features  # [batch, num_nodes, input_dim]
        edge_index = graph.edge_index
        batch_size = x.size(0)

        # GNN encode
        h = torch.relu(self.W_in(x))
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))

        num_edges = dst.size(0)
        batch_idx = torch.arange(batch_size, device=x.device).unsqueeze(1).expand(-1, num_edges)
        num_nodes = x.size(1)
        flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)
        flat_messages = messages.reshape(-1, self.hidden_dim)
        agg_flat = torch.zeros(batch_size * num_nodes, self.hidden_dim, device=x.device)
        agg_flat.index_add_(0, flat_dst, flat_messages)
        agg = agg_flat.reshape(batch_size, num_nodes, self.hidden_dim)

        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg

        h = h + agg
        graph_repr = h.mean(dim=1)  # [batch, hidden_dim]

        # Context gate selects rule
        gate_logits = self.context_gate(graph_repr)  # [batch, num_rules]
        gate = torch.softmax(gate_logits, dim=-1)

        # All rule heads produce predictions
        all_preds = torch.stack([head(graph_repr) for head in self.heads], dim=1)  # [batch, num_rules, 4]

        # Weighted combination by gate
        predictions = torch.sum(gate.unsqueeze(-1) * all_preds, dim=1)  # [batch, 4]

        output = type('Output', (), {
            'predictions': predictions,
            'gate': gate,
            'gate_logits': gate_logits,
        })()
        return output


# ============================================================
# Training & Evaluation
# ============================================================
def train_wcst(model, graph_lists, targets, rules, epochs=30, lr=1e-3, verbose=True):
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    num_samples = len(graph_lists)
    split = int(0.8 * num_samples)
    train_gl = graph_lists[:split]
    train_t = targets[:split]
    train_r = rules[:split]
    test_gl = graph_lists[split:]
    test_t = targets[split:]
    test_r = rules[split:]

    best_acc = 0.0
    final_acc = 0.0
    best_persev = 0.0

    for epoch in range(epochs):
        model.train()
        epoch_losses = []
        for gl_seq, tgt, r in zip(train_gl, train_t, train_r):
            batch_size = gl_seq[0].node_features.size(0)
            output = model(gl_seq, rule=r.item())
            loss = criterion(output.predictions, tgt.unsqueeze(0))

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        perseverative = 0
        persev_total = 0
        with torch.no_grad():
            for gl_seq, tgt, r in zip(test_gl, test_t, test_r):
                batch_size = gl_seq[0].node_features.size(0)
                output = model(gl_seq, rule=r.item())
                preds = output.predictions.argmax(dim=1)
                correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
                total += 1

                # Perseverative error: gate weight on previous rule when current rule differs
                # (Simplified: if prediction != target and gate weight on wrong rule is high)
                gate = output.gate  # [batch, num_rules]
                if gate.size(1) > 1:
                    # Perseveration = high weight on a rule != current rule
                    wrong_rule_weight = 1.0 - gate[:, r.item()]
                    perseverative += int(round(wrong_rule_weight.mean().item()))
                    persev_total += 1

        final_acc = correct / total if total > 0 else 0.0
        best_acc = max(best_acc, final_acc)
        if persev_total > 0:
            best_persev = max(best_persev, perseverative / persev_total)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:3d}: loss={avg_loss:.4f}, acc={final_acc:.4f}")

    return best_acc, final_acc, best_persev


def eval_wcst(model, graph_lists, targets, rules):
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for gl_seq, tgt, r in zip(graph_lists, targets, rules):
            batch_size = gl_seq[0].node_features.size(0)
            output = model(gl_seq, rule=r.item())
            preds = output.predictions.argmax(dim=1)
            correct += int(round((preds == tgt.unsqueeze(0)).float().mean().item()))
            total += 1
    return correct / total if total > 0 else 0.0


# ============================================================
# Main WCST Experiment
# ============================================================
def run_wcst():
    results = {}

    print("=" * 70)
    print("STAGE 10: WISCONSIN CARD SORTING TEST (WCST)")
    print("=" * 70)

    num_trials = 120
    switch_every = 10
    num_nodes = 10
    epochs = 30

    # Generate WCST data
    print(f"\n--- Generating {num_trials} WCST trials (switch every {switch_every} correct) ---")
    trials, categories_completed, rule_switches = generate_wcst_trials(
        num_trials=num_trials, seed=42, switch_every=switch_every
    )
    print(f"  Rule switches: {rule_switches}")
    print(f"  Categories completed: {categories_completed}")

    graph_lists, targets, rules = wcst_trials_to_graph_lists(trials, num_nodes=num_nodes)

    # Train
    print("\n--- Training Context-Gated WCST Model ---")
    torch.manual_seed(42)
    model = WCSTModel(input_dim=FEATURE_DIM, hidden_dim=64, num_rules=3, seed=42)
    best_acc, final_acc, persev = train_wcst(
        model, graph_lists, targets, rules, epochs=epochs, lr=1e-3, verbose=True,
    )
    test_acc = eval_wcst(model, graph_lists[int(0.8*len(graph_lists)):],
                         targets[int(0.8*len(targets)):],
                         rules[int(0.8*len(rules)):])

    results['wcst'] = {
        'num_trials': num_trials,
        'switch_every': switch_every,
        'rule_switches': rule_switches,
        'categories_completed': categories_completed,
        'best_acc': best_acc,
        'final_acc': final_acc,
        'test_acc': test_acc,
        'perseverative_score': persev,
        'chance': 0.25,  # 4 reference cards
    }

    print("\n" + "=" * 70)
    print("STAGE 10: WCST RESULTS")
    print("=" * 70)
    print(f"  Trials: {num_trials}")
    print(f"  Rule switches: {rule_switches}")
    print(f"  Categories completed: {categories_completed}")
    print(f"  Best accuracy: {best_acc:.4f} (chance: 0.25)")
    print(f"  Test accuracy: {test_acc:.4f}")
    print(f"  Perseverative score: {persev:.4f}")
    print("=" * 70)

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'stage10_wcst.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved to {results_path}")

    return results


if __name__ == "__main__":
    results = run_wcst()
    print("\nStage 10 WCST complete.")