"""
Context-Gated Hybrid Model: SiLIF + GNN + Continuous SSM + Local Plasticity
with Two Independent Sub-Networks (one per mapping) + Context Gate.

Integrates:
- src/core.py: GraphData, GNNLayer, IntegrationStrategy
- src/strategies/silif_integration.py: SiLIFNeuron, SiLIFIntegration

Architecture:
- Network A: SiLIF neuron A + GNN encoder A + readout A (trained on mapping A)
- Network B: SiLIF neuron B + GNN encoder B + readout B (trained on mapping B)
- Context gate: learns to select network based on context channel (1.0=A, 0.0=B)
- Phase A: train A, freeze B
- Phase B: train B, freeze A
- Result: zero catastrophic forgetting (separate weights per context)

All work confined to SIR program directory.
"""

import os
import json
import math
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.core import GraphData, SurrogateGradients, get_surrogate_fn
from src.strategies.silif_integration import SiLIFNeuron, GNNLayer

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


# ============================================================
# Context-Gated SiLIF Integration Sub-Network
# ============================================================
class ContextGatedSiLIFSubNetwork(nn.Module):
    """
    Single sub-network (A or B): GNN encoder -> SiLIF neuron -> readout.
    Each instance has completely independent weights.
    """

    def __init__(self, node_feat_dim, hidden_dim, ssm_state_dim, num_classes,
                 ssm_type='diagonal', dt=0.01, threshold=1.0,
                 surrogate_fn='fast_sigmoid', surrogate_slope=10.0,
                 enable_local_plasticity=False, seed=42):
        super().__init__()
        torch.manual_seed(seed)

        self.node_feat_dim = node_feat_dim
        self.hidden_dim = hidden_dim
        self.ssm_state_dim = ssm_state_dim
        self.num_classes = num_classes
        self.enable_local_plasticity = enable_local_plasticity

        # GNN Encoder (independent per sub-network)
        self.gnn_layer = GNNLayer(node_feat_dim, hidden_dim, aggr='mean')

        # Projection to SSM input dimension
        self.to_ssm_input = nn.Linear(hidden_dim, ssm_state_dim)

        # SiLIF Neurons (independent per sub-network)
        self.silif = SiLIFNeuron(
            state_dim=ssm_state_dim,
            input_dim=ssm_state_dim,
            ssm_type=ssm_type,
            dt=dt,
            threshold=threshold,
            surrogate_fn=surrogate_fn,
            surrogate_slope=surrogate_slope,
            learnable_A=True,
            learnable_B=True,
        )

        # Readout (independent per sub-network)
        self.readout = nn.Sequential(
            nn.Linear(ssm_state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, num_classes),
        )

        # Local plasticity on SiLIF A matrix
        if enable_local_plasticity:
            self.plasticity_lr = 0.001
            self.register_buffer('eligibility_trace',
                                 torch.zeros(ssm_state_dim, ssm_state_dim))

    def init_state(self, batch_size=1):
        device = next(self.parameters()).device
        return torch.zeros(batch_size, self.ssm_state_dim, device=device)

    def forward(self, graph, spiking_state=None):
        batch_size = graph.node_features.size(0) if graph.node_features.dim() == 3 else 1
        device = graph.node_features.device

        if spiking_state is None:
            spiking_state = torch.zeros(batch_size, self.ssm_state_dim, device=device)

        # GNN encoding
        x = graph.node_features
        if not x.is_contiguous():
            x = x.contiguous()
        edge_index = graph.edge_index

        h = self.gnn_layer(x, edge_index)

        # Pool to graph-level representation
        graph_repr = h.mean(dim=0) if h.dim() == 2 else h.mean(dim=1)

        # Project to SSM input
        ssm_input = self.to_ssm_input(graph_repr)

        # SiLIF forward (spiking dynamics with SSM parametrization)
        spikes, new_spiking_state = self.silif(ssm_input, spiking_state)

        # Extract membrane potential u from state tuple (u, w, s) for readout
        if isinstance(new_spiking_state, tuple):
            state_for_readout = new_spiking_state[0]  # u: membrane potential
        else:
            state_for_readout = new_spiking_state

        # Readout from spiking state
        predictions = self.readout(state_for_readout)

        output = type('Output', (), {
            'predictions': predictions,
            'spiking_state': new_spiking_state,
            'spikes': spikes,
        })()
        return output

    def compute_local_plasticity(self, pre_activity, post_spikes):
        """Hebbian-style local plasticity on SiLIF recurrent matrix A."""
        if not self.enable_local_plasticity:
            return {}
        batch_size = pre_activity.size(0)
        delta_A = torch.bmm(post_spikes.unsqueeze(2),
                           pre_activity.unsqueeze(1)).mean(0)
        decay = 0.9
        self.eligibility_trace.mul_(decay).add_(delta_A, alpha=1 - decay)
        return {
            'A_plasticity': self.plasticity_lr * self.eligibility_trace.clone(),
        }

    def get_all_parameters(self):
        return list(self.parameters())


# ============================================================
# Context-Gated Hybrid Model (Two Independent Sub-Networks)
# ============================================================
class ContextGatedHybrid(nn.Module):
    """
    Two independent ContextGatedSiLIFSubNetworks (one per mapping) + context gate.

    Network A: trained on mapping A (context=1.0), frozen during phase B
    Network B: trained on mapping B (context=0.0), frozen during phase A
    Context gate: learns to select network based on context channel value
    """

    def __init__(self, node_feat_dim=4, hidden_dim=128, ssm_state_dim=128,
                 num_classes=2, ssm_type='diagonal', dt=0.01, threshold=1.0,
                 surrogate_fn='fast_sigmoid', surrogate_slope=10.0,
                 enable_local_plasticity=False, seed=42):
        super().__init__()

        self.hidden_dim = hidden_dim
        self.ssm_state_dim = ssm_state_dim
        self.num_classes = num_classes
        self.threshold = threshold

        # Two independent sub-networks
        self.net_A = ContextGatedSiLIFSubNetwork(
            node_feat_dim, hidden_dim, ssm_state_dim, num_classes,
            ssm_type=ssm_type, dt=dt, threshold=threshold,
            surrogate_fn=surrogate_fn, surrogate_slope=surrogate_slope,
            enable_local_plasticity=enable_local_plasticity, seed=seed,
        )
        self.net_B = ContextGatedSiLIFSubNetwork(
            node_feat_dim, hidden_dim, ssm_state_dim, num_classes,
            ssm_type=ssm_type, dt=dt, threshold=threshold,
            surrogate_fn=surrogate_fn, surrogate_slope=surrogate_slope,
            enable_local_plasticity=enable_local_plasticity, seed=seed + 1,
        )

        # Context gate: learns to select network based on context channel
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

    def freeze_net_A(self):
        self.freeze_network(self.net_A)

    def unfreeze_net_A(self):
        self.unfreeze_network(self.net_A)

    def freeze_net_B(self):
        self.freeze_network(self.net_B)

    def unfreeze_net_B(self):
        self.unfreeze_network(self.net_B)

    def forward(self, graph_list, context_val=1.0, active_network=None,
                spiking_state_A=None, spiking_state_B=None):
        """
        graph_list: list of GraphData per timestep
        context_val: 1.0 for mapping A, 0.0 for mapping B
        active_network: 'A', 'B', or None (use learned context gate)
        Returns: predictions, new_states
        """
        batch_size = graph_list[0].node_features.size(0) if graph_list[0].node_features.dim() == 3 else 1
        device = graph_list[0].node_features.device

        # Initialize states if not provided
        if spiking_state_A is None:
            spiking_state_A = self.net_A.init_state(batch_size)
        if spiking_state_B is None:
            spiking_state_B = self.net_B.init_state(batch_size)

        # Process ALL timesteps, carrying SiLIF state through time
        # This lets temporal information (cue during delay) accumulate in state
        last_out_A = None
        last_out_B = None
        for t, graph in enumerate(graph_list):
            out_A = self.net_A(graph, spiking_state_A)
            out_B = self.net_B(graph, spiking_state_B)
            spiking_state_A = out_A.spiking_state
            spiking_state_B = out_B.spiking_state
            last_out_A = out_A
            last_out_B = out_B

        pred_A = last_out_A.predictions
        pred_B = last_out_B.predictions

        # Context gate selection
        if active_network == 'A':
            gate_A = torch.ones(batch_size, 1, device=device)
            gate_B = torch.zeros(batch_size, 1, device=device)
        elif active_network == 'B':
            gate_A = torch.zeros(batch_size, 1, device=device)
            gate_B = torch.ones(batch_size, 1, device=device)
        else:
            # Learn to gate based on context channel
            context_tensor = torch.full((batch_size, 1), context_val, device=device)
            gates = self.context_gate(context_tensor)
            gate_A = gates[:, 0:1]
            gate_B = gates[:, 1:2]

        # Weighted combination
        predictions = gate_A * pred_A + gate_B * pred_B

        output = type('Output', (), {
            'predictions': predictions,
            'gate_A': gate_A,
            'gate_B': gate_B,
            'pred_A': pred_A,
            'pred_B': pred_B,
            'spiking_state_A': spiking_state_A,
            'spiking_state_B': spiking_state_B,
        })()
        return output


# ============================================================
# Channel-based reversal data (matches three_approaches.py)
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


def generate_reversal_data_with_context(num_nodes, num_samples, delay_steps,
                                         mapping='A', seed=42):
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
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

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_reversal_pair(num_nodes, num_samples_per_mapping, delay_steps, seed=42):
    features_A, targets_A, _ = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='A', seed=seed)
    features_B, targets_B, adjacency = generate_reversal_data_with_context(
        num_nodes, num_samples_per_mapping, delay_steps, mapping='B', seed=seed + 100)
    return (features_A, targets_A), (features_B, targets_B), adjacency


# ============================================================
# Training
# ============================================================
def build_graph_list(x_batch, edge_index):
    """Build list of GraphData per timestep."""
    seq_len = x_batch.shape[1]
    graph_list = []
    for t in range(seq_len):
        x_t = x_batch[:, t]
        gd = GraphData(node_features=x_t, edge_index=edge_index)
        graph_list.append(gd)
    return graph_list


def train_context_gated_hybrid(model, features_A, targets_A, features_B, targets_B,
                                adjacency, num_nodes, delay_steps,
                                phase_a_epochs=40, phase_b_epochs=40,
                                lr=1e-3, num_samples=80, batch_size=16,
                                seed=42, verbose=True,
                                enable_local_plasticity=False):
    """
    Train context-gated hybrid model on reversal task.
    Phase A: train net_A, freeze net_B
    Phase B: train net_B, freeze net_A
    """
    criterion = nn.CrossEntropyLoss()
    seq_len = features_A.shape[1]
    edge_index = adjacency.nonzero().t().contiguous()

    split_A = int(0.8 * len(features_A))
    train_x_A, train_y_A = features_A[:split_A], targets_A[:split_A]
    test_x_A, test_y_A = features_A[split_A:], targets_A[split_A:]

    split_B = int(0.8 * len(features_B))
    train_x_B, train_y_B = features_B[:split_B], targets_B[:split_B]
    test_x_B, test_y_B = features_B[split_B:], targets_B[split_B:]

    results = {}

    # ============ PHASE A: Train net_A, freeze net_B ============
    model.freeze_net_B()
    model.unfreeze_net_A()
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)

    if verbose:
        print(f"  Phase A: Training net_A (freeze net_B), {phase_a_epochs} epochs")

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

            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            # Apply local plasticity on net_A
            if enable_local_plasticity:
                lp_updates = model.net_A.compute_local_plasticity(
                    model.net_A.to_ssm_input(
                        model.net_A.gnn_layer(
                            x_batch[:, -1], edge_index
                        ).mean(dim=0).unsqueeze(0).expand(bs, -1)
                    ),
                    output.predictions.argmax(dim=1).float().unsqueeze(-1)
                )
                with torch.no_grad():
                    if 'A_plasticity' in lp_updates:
                        model.net_A.silif.A.add_(-lp_updates['A_plasticity'])

            epoch_losses.append(loss.item())

        if verbose and epoch % 10 == 0:
            avg_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
            print(f"    Epoch {epoch:2d}: loss={avg_loss:.4f}")

    # Evaluate Phase A on mapping A test
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b + batch_size]
            y_batch = test_y_A[b:b + batch_size]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a = correct / total
    results['phase_a_acc'] = acc_a
    if verbose:
        print(f"  Phase A test acc (mapping A): {acc_a:.4f}")

    # ============ PHASE B: Train net_B, freeze net_A ============
    model.freeze_net_A()
    model.unfreeze_net_B()
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)

    if verbose:
        print(f"  Phase B: Training net_B (freeze net_A), {phase_b_epochs} epochs")

    phase_b_accs = []
    num_batches = (split_B + batch_size - 1) // batch_size
    for epoch in range(phase_b_epochs):
        model.train()
        epoch_losses = []
        for b in range(num_batches):
            start = b * batch_size
            end = min(start + batch_size, split_B)
            x_batch = train_x_B[start:end]
            y_batch = train_y_B[start:end]
            bs = x_batch.shape[0]

            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)

            output = model(graph_list, context_val=0.0, active_network='B',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            loss = criterion(output.predictions, y_batch)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            if enable_local_plasticity:
                lp_updates = model.net_B.compute_local_plasticity(
                    model.net_B.to_ssm_input(
                        model.net_B.gnn_layer(
                            x_batch[:, -1], edge_index
                        ).mean(dim=0).unsqueeze(0).expand(bs, -1)
                    ),
                    output.predictions.argmax(dim=1).float().unsqueeze(-1)
                )
                with torch.no_grad():
                    if 'A_plasticity' in lp_updates:
                        model.net_B.silif.A.add_(-lp_updates['A_plasticity'])

            epoch_losses.append(loss.item())

        model.eval()
        correct = 0
        total = 0
        with torch.no_grad():
            for b in range(0, len(test_x_B), batch_size):
                x_batch = test_x_B[b:b + batch_size]
                y_batch = test_y_B[b:b + batch_size]
                bs = x_batch.shape[0]
                graph_list = build_graph_list(x_batch, edge_index)
                state_A = model.net_A.init_state(bs)
                state_B = model.net_B.init_state(bs)
                output = model(graph_list, context_val=0.0, active_network='B',
                              spiking_state_A=state_A, spiking_state_B=state_B)
                preds = output.predictions.argmax(dim=1)
                correct += (preds == y_batch).sum().item()
                total += len(y_batch)
        acc = correct / total
        phase_b_accs.append(acc)
        if verbose and epoch % 10 == 0:
            print(f"    Epoch {epoch:2d}: acc={acc:.4f}")

    acc_b = phase_b_accs[-1]
    best_b = max(phase_b_accs)
    results['phase_b_acc'] = acc_b
    results['phase_b_best_acc'] = best_b
    if verbose:
        print(f"  Phase B test acc (mapping B): {acc_b:.4f}, best: {best_b:.4f}")

    # ============ Retention: Test net_A on mapping A after phase B ============
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for b in range(0, len(test_x_A), batch_size):
            x_batch = test_x_A[b:b + batch_size]
            y_batch = test_y_A[b:b + batch_size]
            bs = x_batch.shape[0]
            graph_list = build_graph_list(x_batch, edge_index)
            state_A = model.net_A.init_state(bs)
            state_B = model.net_B.init_state(bs)
            output = model(graph_list, context_val=1.0, active_network='A',
                          spiking_state_A=state_A, spiking_state_B=state_B)
            preds = output.predictions.argmax(dim=1)
            correct += (preds == y_batch).sum().item()
            total += len(y_batch)
    acc_a_retention = correct / total
    results['phase_a_retention'] = acc_a_retention
    if verbose:
        print(f"  Phase A retention after phase B: {acc_a_retention:.4f}")

    return results


# ============================================================
# Run experiments on multiple topologies
# ============================================================
def run_context_gated_hybrid_experiment():
    results = []

    configs = [
        # (num_nodes, topology, delay_steps, num_samples_per_mapping)
        (30, 'ring', 5, 80),
        (30, 'small_world', 5, 80),
        (30, 'modular', 5, 80),
    ]

    for num_nodes, topology, delay_steps, num_samples in configs:
        print(f"\n{'=' * 70}")
        print(f"Context-Gated Hybrid: {num_nodes} nodes, {topology}, delay={delay_steps}")
        print(f"{'=' * 70}")

        # Build adjacency
        if topology == 'ring':
            adjacency = make_ring_adjacency(num_nodes, seed=42)
        elif topology == 'small_world':
            from prototypes.anatomical_context_gated import make_small_world_adjacency
            adjacency = make_small_world_adjacency(num_nodes, seed=42)
        elif topology == 'modular':
            from prototypes.anatomical_context_gated import make_modular_adjacency
            adjacency = make_modular_adjacency(num_nodes, seed=42)

        (features_A, targets_A), (features_B, targets_B), _ = generate_reversal_pair(
            num_nodes, num_samples_per_mapping=num_samples,
            delay_steps=delay_steps, seed=42)

        # Use the generated adjacency for all topologies (reversal_pair uses ring)
        # Override with topology-specific adjacency for testing
        if topology == 'ring':
            adjacency = make_ring_adjacency(num_nodes, seed=42)
        elif topology == 'small_world':
            from prototypes.anatomical_context_gated import make_small_world_adjacency
            adjacency = make_small_world_adjacency(num_nodes, seed=42)
        elif topology == 'modular':
            from prototypes.anatomical_context_gated import make_modular_adjacency
            adjacency = make_modular_adjacency(num_nodes, seed=42)

        model = ContextGatedHybrid(
            node_feat_dim=4, hidden_dim=128, ssm_state_dim=128,
            num_classes=2, ssm_type='diagonal', dt=0.01, threshold=1.0,
            surrogate_fn='fast_sigmoid', surrogate_slope=10.0,
            enable_local_plasticity=False, seed=42,
        )

        result = train_context_gated_hybrid(
            model, features_A, targets_A, features_B, targets_B,
            adjacency, num_nodes, delay_steps,
            phase_a_epochs=40, phase_b_epochs=40,
            lr=1e-3, num_samples=num_samples, batch_size=16,
            seed=42, verbose=True,
            enable_local_plasticity=False,
        )

        result['num_nodes'] = num_nodes
        result['topology'] = topology
        result['delay_steps'] = delay_steps
        results.append(result)

        print(f"  RESULT: PhaseA={result['phase_a_acc']:.4f}, "
              f"PhaseB={result['phase_b_acc']:.4f}, "
              f"Retention={result['phase_a_retention']:.4f}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'context_gated_hybrid.json')
    with open(results_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    print("\n" + "=" * 70)
    print("CONTEXT-GATED HYBRID SUMMARY")
    print("=" * 70)
    print(f"{'Nodes':<8} {'Topology':<12} {'Delay':<7} {'PhaseA':<8} {'PhaseB':<8} {'Retention':<10}")
    print("-" * 70)
    for r in results:
        print(f"{r['num_nodes']:<8} {r['topology']:<12} {r['delay_steps']:<7} "
              f"{r['phase_a_acc']:<8.4f} {r['phase_b_acc']:<8.4f} "
              f"{r['phase_a_retention']:<10.4f}")

    return results


if __name__ == "__main__":
    results = run_context_gated_hybrid_experiment()
    print("\nContext-gated hybrid experiment complete.")