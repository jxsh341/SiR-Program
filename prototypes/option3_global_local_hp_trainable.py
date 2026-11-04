"""
Option 3: Global-Local Hybrid Plasticity (Nature Communications 2021) — Trainable
Two weight branches per connection: w_GP (BPTT) + w_LP (local three-factor plasticity)
with meta-parameter alpha balancing them. Tested on XOR and long delay.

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


# ============================================================
# Global-Local HP Layer: two weight branches + meta alpha
# ============================================================
class GlobalLocalHPLinear(nn.Module):
    """
    Linear layer with two weight branches:
    - w_GP: updated by BPTT (global, error-driven)
    - w_LP: updated by local three-factor plasticity (correlation-driven)
    - Effective: w = sigmoid(alpha) * w_GP + (1 - sigmoid(alpha)) * w_LP
    
    Local plasticity: delta_w_LP = eta_LP * eligibility * modulatory
    eligibility = decay * eligibility + (1-decay) * pre * post
    """

    def __init__(self, in_features, out_features, eta_lp=1e-3,
                 eligibility_decay=0.9, alpha_init=0.0, seed=42):
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.eta_lp = eta_lp
        self.eligibility_decay = eligibility_decay

        torch.manual_seed(seed)

        # Global branch (BPTT-trained)
        self.w_GP = nn.Parameter(torch.randn(out_features, in_features) * 0.1)
        self.b_GP = nn.Parameter(torch.zeros(out_features))

        # Local branch (locally-trained)
        self.w_LP = nn.Parameter(torch.zeros(out_features, in_features))
        self.b_LP = nn.Parameter(torch.zeros(out_features))

        # Meta-parameter: logit of alpha (sigmoid gives mixing ratio)
        self.alpha_logit = nn.Parameter(torch.tensor(alpha_init))

    def get_alpha(self):
        return torch.sigmoid(self.alpha_logit)

    def get_effective_weight(self):
        a = self.get_alpha()
        return a * self.w_GP + (1 - a) * self.w_LP

    def get_effective_bias(self):
        a = self.get_alpha()
        return a * self.b_GP + (1 - a) * self.b_LP

    def forward(self, x, eligibility=None, modulatory=None, apply_lp=False):
        """
        x: [batch, in_features]
        eligibility: [batch, out_features, in_features] — carried eligibility
        modulatory: [batch, out_features] — modulatory signal
        apply_lp: whether to compute and store local updates
        
        Returns: output, new_eligibility, local_weight_updates (detached)
        """
        w = self.get_effective_weight()
        b = self.get_effective_bias()
        output = torch.matmul(x, w.t()) + b  # [batch, out_features]

        new_eligibility = None
        local_updates = None

        if modulatory is not None and eligibility is not None:
            # Three-factor rule
            pre = x.unsqueeze(1)  # [batch, 1, in_features]
            post = output.unsqueeze(2)  # [batch, out_features, 1]
            pre_post = pre * post  # [batch, out_features, in_features]

            new_eligibility = (self.eligibility_decay * eligibility +
                               (1 - self.eligibility_decay) * pre_post)

            mod_expanded = modulatory.unsqueeze(2)  # [batch, out_features, 1]
            local_updates = self.eta_lp * new_eligibility * mod_expanded
            local_updates = local_updates.mean(dim=0)  # [out_features, in_features]

        return output, new_eligibility, local_updates

    def apply_local_updates(self, local_updates):
        """Apply accumulated local updates to w_LP branch (no gradient tracking)."""
        if local_updates is not None:
            with torch.no_grad():
                self.w_LP += local_updates
                # Bias update: average of local updates across input features
                self.b_LP += local_updates.mean(dim=1)


# ============================================================
# Global-Local HP Model: GNN encoder → HP layers → readout
# ============================================================
class GlobalLocalHPModel(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, num_classes,
                 eta_lp=1e-3, eligibility_decay=0.9, alpha_init=0.0, seed=42):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_classes = num_classes

        torch.manual_seed(seed)

        # GNN encoder
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)

        # HP layers
        self.hp1 = GlobalLocalHPLinear(hidden_dim, hidden_dim,
                                        eta_lp=eta_lp,
                                        eligibility_decay=eligibility_decay,
                                        alpha_init=alpha_init, seed=seed)
        self.hp2 = GlobalLocalHPLinear(hidden_dim, hidden_dim,
                                        eta_lp=eta_lp,
                                        eligibility_decay=eligibility_decay,
                                        alpha_init=alpha_init, seed=seed + 1)

        # Readout
        self.readout = nn.Linear(hidden_dim, num_classes)

    def init_eligibility(self, batch_size=1):
        device = next(self.parameters()).device
        return (
            torch.zeros(batch_size, self.hidden_dim, self.hidden_dim, device=device),
            torch.zeros(batch_size, self.hidden_dim, self.hidden_dim, device=device),
        )

    def forward(self, graph_list, eligibility=None, modulatory_signals=None,
                apply_lp=False):
        """
        graph_list: list of GraphData per timestep
        Returns: predictions, final_eligibility
        """
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device

        if eligibility is None:
            eligibility = self.init_eligibility(batch_size)
        elig1, elig2 = eligibility

        last_h = None
        for t, graph in enumerate(graph_list):
            x = graph.node_features
            if not x.is_contiguous():
                x = x.contiguous()
            edge_index = graph.edge_index

            # GNN message passing
            h = torch.relu(self.W_in(x))
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))

            agg = torch.zeros(batch_size, self.hidden_dim, self.hidden_dim, device=device)
            # agg: [batch, num_nodes, hidden_dim]
            agg = torch.zeros(batch_size, x.size(1), self.hidden_dim, device=device)
            for b in range(batch_size):
                agg[b].index_add_(0, dst, messages[b])
            deg = torch.bincount(dst, minlength=x.size(1)).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            h = h + agg

            graph_repr = h.mean(dim=1)  # [batch, hidden_dim]

            # Modulatory signal for this timestep (from prediction error)
            mod_t = None
            if modulatory_signals is not None and t < len(modulatory_signals):
                mod_t = modulatory_signals[t]

            # HP layer 1
            h1, new_elig1, lp1 = self.hp1(graph_repr, elig1, mod_t, apply_lp=apply_lp)
            h1 = torch.relu(h1)

            # HP layer 2
            mod_t2 = modulatory_signals[t + len(graph_list)] if (
                modulatory_signals is not None and t + len(graph_list) < len(modulatory_signals)
            ) else None
            h2, new_elig2, lp2 = self.hp2(h1, elig2, mod_t2, apply_lp=apply_lp)
            h2 = torch.relu(h2)

            # Apply local updates
            if apply_lp and self.training:
                if lp1 is not None:
                    self.hp1.apply_local_updates(lp1.detach())
                if lp2 is not None:
                    self.hp2.apply_local_updates(lp2.detach())

            elig1, elig2 = new_elig1, new_elig2
            last_h = h2

        predictions = self.readout(last_h)
        output = type('Output', (), {'predictions': predictions})()
        return output, (elig1, elig2)


# ============================================================
# Data generators
# ============================================================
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


def generate_xor_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_a_active = torch.randint(0, 2, (1,)).item()
        cue_b_active = torch.randint(0, 2, (1,)).item()
        label = int(cue_a_active != cue_b_active)

        cue_node_a = torch.randint(0, num_nodes, (1,)).item()
        cue_node_b = torch.randint(0, num_nodes, (1,)).item()
        seq = []

        x_a = torch.zeros(num_nodes, 3)
        if cue_a_active:
            x_a[cue_node_a, 0] = 5.0
        x_a[:, 1] = 1.0
        seq.append(x_a)

        x_b = torch.zeros(num_nodes, 3)
        if cue_b_active:
            x_b[cue_node_b, 0] = 5.0
        x_b[:, 1] = 1.0
        seq.append(x_b)

        for _ in range(max(0, delay_steps - 2)):
            x_blank = torch.zeros(num_nodes, 3)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_long_delay_data(num_nodes, num_samples, delay_steps, seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 0 if cue_node < num_nodes // 2 else 1

        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 3)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 3)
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


# ============================================================
# Modulatory signal from prediction error
# ============================================================
def compute_modulatory(output_pred, target, model):
    """modulatory = dL/dpredictions @ readout_weight (detached for LP)
    For CrossEntropyLoss: dL/dp = softmax(p) - one_hot(target)"""
    num_classes = output_pred.size(-1)
    # Softmax probabilities
    probs = torch.softmax(output_pred.detach(), dim=-1)
    # One-hot targets
    one_hot = torch.zeros_like(probs)
    one_hot.scatter_(1, target.unsqueeze(1), 1.0)
    # Error gradient: softmax - one_hot
    error = probs - one_hot  # [batch, num_classes]
    # Backpropagate through readout weight to hidden layer
    mod = torch.matmul(error, model.readout.weight.detach())  # [batch, hidden_dim]
    return mod


# ============================================================
# Training
# ============================================================
def train_eval_hp(model, features, targets, adjacency, num_nodes,
                  epochs=80, lr=1e-3, batch_size=16, seed=42, verbose=True,
                  apply_lp=True):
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
            eligibility = model.init_eligibility(bs)

            # BPTT forward (no LP updates during gradient computation)
            output, eligibility = model(graph_list, eligibility=eligibility,
                                         apply_lp=False)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

            # Local plasticity step with modulatory signal
            if apply_lp:
                mod_signal = compute_modulatory(output.predictions, y_batch, model)
                # Re-forward with modulatory to compute LP updates
                _, _ = model(graph_list, eligibility=eligibility,
                              modulatory_signals=[mod_signal] * len(graph_list),
                              apply_lp=True)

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
                eligibility = model.init_eligibility(bs)

                output, _ = model(graph_list, eligibility=eligibility, apply_lp=False)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)

        acc = correct / total
        best_acc = max(best_acc, acc)
        history.append(acc)

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            alpha1 = model.hp1.get_alpha().item()
            alpha2 = model.hp2.get_alpha().item()
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}, "
                  f"alpha1={alpha1:.3f}, alpha2={alpha2:.3f}")

    return best_acc, history[-1], history


# ============================================================
# Run experiments
# ============================================================
def run_hp_experiments():
    results = []

    # --- Multi-cue XOR ---
    print("\n" + "="*70)
    print("Global-Local HP: Multi-cue XOR")
    print("="*70)

    for num_nodes, hidden_dim, delay_steps, num_samples, epochs in [
        (30, 128, 5, 120, 80),
        (30, 256, 5, 120, 80),
        (30, 256, 10, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_xor_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = GlobalLocalHPModel(
            node_feat_dim=3, hidden_dim=hidden_dim, num_classes=2,
            eta_lp=1e-3, eligibility_decay=0.9, alpha_init=0.0, seed=42,
        )

        best_acc, final_acc, history = train_eval_hp(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
            apply_lp=True,
        )

        results.append({
            'task': 'xor', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc, 'apply_lp': True,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # --- Long Delay ---
    print("\n" + "="*70)
    print("Global-Local HP: Long Delay (50 steps)")
    print("="*70)

    for num_nodes, hidden_dim, delay_steps, num_samples, epochs in [
        (30, 128, 50, 120, 80),
        (30, 256, 50, 120, 80),
    ]:
        print(f"\n  {num_nodes} nodes, hidden={hidden_dim}, delay={delay_steps}")
        features, targets, adjacency = generate_long_delay_data(
            num_nodes, num_samples, delay_steps, seed=42)

        model = GlobalLocalHPModel(
            node_feat_dim=3, hidden_dim=hidden_dim, num_classes=2,
            eta_lp=1e-3, eligibility_decay=0.9, alpha_init=0.0, seed=42,
        )

        best_acc, final_acc, history = train_eval_hp(
            model, features, targets, adjacency, num_nodes,
            epochs=epochs, lr=1e-3, batch_size=16, seed=42, verbose=True,
            apply_lp=True,
        )

        results.append({
            'task': 'long_delay', 'num_nodes': num_nodes, 'hidden_dim': hidden_dim,
            'delay_steps': delay_steps, 'num_samples': num_samples, 'epochs': epochs,
            'best_acc': best_acc, 'final_acc': final_acc, 'apply_lp': True,
        })
        print(f"  RESULT: best_acc={best_acc:.4f}, final_acc={final_acc:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'global_local_hp_trainable.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Summary
    print("\n" + "="*70)
    print("GLOBAL-LOCAL HP (TRAINABLE) SUMMARY")
    print("="*70)
    print(f"{'Task':<12} {'Nodes':<8} {'Hidden':<8} {'Delay':<7} {'Best':<8} {'Final':<8}")
    print("-" * 70)
    for r in results:
        print(f"{r['task']:<12} {r['num_nodes']:<8} {r['hidden_dim']:<8} "
              f"{r['delay_steps']:<7} {r['best_acc']:<8.4f} {r['final_acc']:<8.4f}")

    return results


if __name__ == "__main__":
    results = run_hp_experiments()
    print("\nGlobal-Local HP trainable experiments complete.")