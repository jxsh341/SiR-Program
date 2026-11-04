"""
Priority 1: Encoder sanity check.

Can the model learn a single cue with ZERO delay?
- Single cue presented, immediate response (no blank steps)
- Classify cue_node % 2

If this fails, the encoder/spiking path is fundamentally broken and
nothing else will work. If it passes, the problem is specifically
long-term credit assignment / information retention.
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


def make_ring_adjacency(num_nodes, seed=42):
    torch.manual_seed(seed)
    A = torch.zeros(num_nodes, num_nodes)
    for i in range(num_nodes):
        A[i, (i + 1) % num_nodes] = 1.0
        A[(i + 1) % num_nodes, i] = 1.0
    A = A / A.sum(dim=1, keepdim=True).clamp(min=1e-8)
    return A


def generate_zero_delay_data(num_nodes, num_samples, seed=42):
    """
    Single cue at step 0, immediate response at step 1.
    Label = cue_node % 2. No delay.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = cue_node % 2
        seq = []
        x_cue = torch.zeros(num_nodes, 3)
        x_cue[cue_node, 0] = 2.0
        seq.append(x_cue)  # step 0: cue
        x_resp = torch.zeros(num_nodes, 3)
        x_resp[:, 2] = 1.0
        seq.append(x_resp)  # step 1: immediate response
        features.append(torch.stack(seq))
        targets.append(label)
    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


# Minimal model: GNN -> linear readout (no spiking, no recurrent state)
# This tests if the GNN alone can solve the task
class SimpleGNNReadout(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, num_classes, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.readout = nn.Linear(hidden_dim, num_classes)
    
    def forward(self, graph_list):
        # Just use the first timestep (cue)
        x = graph_list[0].node_features  # [batch, nodes, feat]
        edge_index = graph_list[0].edge_index
        
        h = torch.relu(self.W_in(x))
        
        # Message passing
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))
        
        num_nodes = x.size(1)
        agg = torch.zeros(x.size(0), num_nodes, h.size(-1), device=x.device)
        for b in range(x.size(0)):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        
        h = h + agg
        graph_repr = h.mean(dim=1)
        predictions = self.readout(graph_repr)
        
        output = type('Output', (), {'predictions': predictions})()
        return output


# Minimal model: Spiking encoder -> readout (no recurrent state carried)
# This tests if spiking alone breaks the task
class SpikingOnlyReadout(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_state = nn.Linear(hidden_dim, state_dim)
        self.A_diag = nn.Parameter(torch.full((state_dim,), 0.9))
        self.B = nn.Parameter(torch.randn(state_dim, hidden_dim) * 0.1)
        self.threshold = threshold
        self.input_gain = nn.Parameter(torch.tensor(1.0))
        self.readout = nn.Linear(state_dim, num_classes)
    
    def forward(self, graph_list):
        x = graph_list[0].node_features
        edge_index = graph_list[0].edge_index
        batch_size = x.size(0)
        device = x.device
        
        h = torch.relu(self.W_in(x))
        
        src = edge_index[0]
        dst = edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        msg_input = torch.cat([h_src, h_dst], dim=-1)
        messages = torch.relu(self.W_msg(msg_input))
        
        num_nodes = x.size(1)
        agg = torch.zeros(batch_size, num_nodes, h.size(-1), device=device)
        for b in range(batch_size):
            agg[b].index_add_(0, dst, messages[b])
        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        
        h = h + agg
        graph_repr = h.mean(dim=1)
        
        # SSM state from graph repr
        state = torch.zeros(batch_size, self.A_diag.size(0), device=device)
        ssm_input = self.W_to_state(graph_repr) * self.input_gain
        new_state = self.A_diag * state + torch.matmul(ssm_input, self.B.t())
        
        # Spike
        spikes = (new_state >= self.threshold).float()
        new_state = new_state - spikes * (self.threshold - 0.1)
        
        predictions = self.readout(new_state)
        
        output = type('Output', (), {'predictions': predictions})()
        return output


# Full model with recurrent state but zero delay
class FullModelZeroDelay(nn.Module):
    def __init__(self, node_feat_dim, hidden_dim, state_dim, num_classes,
                 threshold=0.5, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.W_to_input = nn.Linear(hidden_dim, hidden_dim)
        
        # Gated cell
        self.W_f = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_i = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_o = nn.Linear(hidden_dim + state_dim, state_dim)
        self.W_c = nn.Linear(hidden_dim + state_dim, state_dim)
        self.A_base = nn.Parameter(torch.full((state_dim,), 0.95))
        self.B = nn.Parameter(torch.randn(state_dim, hidden_dim) * 0.1)
        self.threshold = threshold
        self.input_gain = nn.Parameter(torch.tensor(1.0))
        
        self.readout = nn.Linear(state_dim, num_classes)
    
    def reset_state(self, batch_size=1, device=None):
        device = device or self.A_base.device
        return (
            torch.zeros(batch_size, self.A_base.size(0), device=device),
            torch.zeros(batch_size, self.A_base.size(0), device=device),
        )
    
    def forward(self, graph_list, state=None):
        batch_size = graph_list[0].node_features.size(0)
        device = graph_list[0].node_features.device
        if state is None:
            state = self.reset_state(batch_size, device)
        
        c, h_state = state
        
        for t, gd in enumerate(graph_list):
            x_t = gd.node_features
            edge_index = gd.edge_index
            
            h = torch.relu(self.W_in(x_t))
            
            src = edge_index[0]
            dst = edge_index[1]
            h_src = h[:, src, :]
            h_dst = h[:, dst, :]
            msg_input = torch.cat([h_src, h_dst], dim=-1)
            messages = torch.relu(self.W_msg(msg_input))
            
            num_nodes = x_t.size(1)
            agg = torch.zeros(batch_size, num_nodes, h.size(-1), device=device)
            for b in range(batch_size):
                agg[b].index_add_(0, dst, messages[b])
            deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
            agg = agg / deg
            
            h = h + agg
            graph_repr = h.mean(dim=1)
            cell_input = self.W_to_input(graph_repr)
            
            combined = torch.cat([cell_input, h_state], dim=-1)
            f = torch.sigmoid(self.W_f(combined))
            i = torch.sigmoid(self.W_i(combined))
            o = torch.sigmoid(self.W_o(combined))
            g = torch.tanh(self.W_c(combined))
            
            new_c = f * c + i * g
            new_c = self.A_base * new_c + torch.matmul(cell_input, self.B.t())
            new_h = o * torch.tanh(new_c)
            
            s_hard = (new_h >= self.threshold).float()
            if self.training:
                x_sig = torch.sigmoid(25.0 * (new_h - self.threshold))
                s_soft = x_sig
                spikes = s_soft + (s_hard - s_soft).detach()
            else:
                spikes = s_hard
            
            new_h = new_h - spikes * (self.threshold - 0.1)
            c, h_state = new_c, new_h
        
        predictions = self.readout(c)
        output = type('Output', (), {'predictions': predictions})()
        return output, (c, h_state)


def train(model, generate_fn, task_name, n_epochs=50, lr=1e-3,
          num_samples=100, num_nodes=30, batch_size=16, seed=42,
          use_state=False):
    features, targets, adjacency = generate_fn(num_nodes, num_samples, seed=seed)
    split = int(0.8 * num_samples)
    train_x, train_y = features[:split], targets[:split]
    test_x, test_y = features[split:], targets[split:]
    seq_len = train_x.shape[1]

    edge_index = adjacency.nonzero().t().contiguous()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.CrossEntropyLoss()

    history = {'train_loss': [], 'test_acc': []}
    num_batches = (split + batch_size - 1) // batch_size

    for epoch in range(n_epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split)
            x_batch = train_x[start:end]
            y_batch = train_y[start:end]
            bs = x_batch.shape[0]
            state = model.reset_state(bs) if hasattr(model, 'reset_state') else None

            graph_list = []
            for t in range(seq_len):
                x_t = x_batch[:, t]
                gd = GraphData(
                    node_features=x_t,
                    edge_index=edge_index,
                )
                graph_list.append(gd)
            
            if use_state:
                output, state = model(graph_list, state=state)
            else:
                output = model(graph_list)
            
            loss = criterion(output.predictions, y_batch)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
        history['train_loss'].append(avg_loss)

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x), batch_size):
                x_batch = test_x[b:b + batch_size]
                y_batch = test_y[b:b + batch_size]
                bs = x_batch.shape[0]
                state = model.reset_state(bs) if hasattr(model, 'reset_state') else None
                
                graph_list = []
                for t in range(seq_len):
                    x_t = x_batch[:, t]
                    gd = GraphData(
                        node_features=x_t,
                        edge_index=edge_index,
                    )
                    graph_list.append(gd)
                
                if use_state:
                    output, state = model(graph_list, state=state)
                else:
                    output = model(graph_list)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        history['test_acc'].append(acc)

        if epoch % 10 == 0 or epoch == n_epochs - 1:
            print(f"  {task_name} Epoch {epoch:2d}: loss={avg_loss:.4f}, acc={acc:.4f}")

    return {
        'final_loss': history['train_loss'][-1] if history['train_loss'] else 0,
        'best_test_acc': max(history['test_acc']) if history['test_acc'] else 0,
        'loss_history': history['train_loss'],
        'acc_history': history['test_acc'],
    }


def run_sanity_checks():
    results = {}

    print("=" * 70)
    print("SANITY CHECK 1: Simple GNN readout (no spiking, zero delay)")
    print("=" * 70)
    model = SimpleGNNReadout(node_feat_dim=3, hidden_dim=128, num_classes=2)
    r = train(model, generate_zero_delay_data, "SimpleGNN", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16, use_state=False)
    results['simple_gnn'] = r
    print(f"  RESULT: loss={r['final_loss']:.4f}, best_acc={r['best_test_acc']:.4f}")

    print("\n" + "=" * 70)
    print("SANITY CHECK 2: Spiking only (no recurrent state, zero delay)")
    print("=" * 70)
    model = SpikingOnlyReadout(node_feat_dim=3, hidden_dim=128, state_dim=128,
                                num_classes=2)
    r = train(model, generate_zero_delay_data, "SpikingOnly", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16, use_state=False)
    results['spiking_only'] = r
    print(f"  RESULT: loss={r['final_loss']:.4f}, best_acc={r['best_test_acc']:.4f}")

    print("\n" + "=" * 70)
    print("SANITY CHECK 3: Full gated model (zero delay)")
    print("=" * 70)
    model = FullModelZeroDelay(node_feat_dim=3, hidden_dim=128, state_dim=128,
                                num_classes=2)
    r = train(model, generate_zero_delay_data, "FullGated", n_epochs=50, lr=1e-3,
              num_samples=100, num_nodes=30, batch_size=16, use_state=True)
    results['full_gated'] = r
    print(f"  RESULT: loss={r['final_loss']:.4f}, best_acc={r['best_test_acc']:.4f}")

    # Save
    results_path = os.path.join(RESULTS_DIR, 'sanity_check.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("SANITY CHECK SUMMARY")
    print("=" * 70)
    for name, r in results.items():
        print(f"  {name:<20} best_acc={r['best_test_acc']:.4f}")

    return results


if __name__ == "__main__":
    results = run_sanity_checks()
    print("\nSanity checks complete.")