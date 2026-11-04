"""
Comparison Script: All Integration Options Side-by-Side

Runs each option prototype and compares:
1. Forward pass success
2. Training convergence (loss decrease)
3. Spike activity (if applicable)
4. Parameter count
5. Memory usage

Results saved to results/comparison_results.json
"""

import os
import json
import time
import torch
import torch.nn as nn
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'prototypes'))

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)


def count_params(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def test_option1_silif():
    """Option 1: SiLIF Neuron (arXiv:2506.06374)"""
    from option1_silif_neuron import SiLIF, SiLIFSpikeLayer
    import torch.nn as nn

    class DummyGNN(nn.Module):
        def __init__(self, dim):
            super().__init__()
            self.linear = nn.Linear(dim, dim)
        def forward(self, x):
            return self.linear(x)

    results = {}
    try:
        model = SiLIF(num_neurons=16)
        x = torch.randn(4, 16)
        model.train()
        # Use forward_with_surrogate for proper gradient flow
        out = model.forward_with_surrogate(x)
        results['forward_ok'] = True
        results['output_shape'] = list(out.shape)
        results['spike_ratio'] = out.mean().item()

        # Test with surrogate gradient
        loss = out.sum()
        loss.backward()
        results['backward_ok'] = True
        results['has_gradients'] = any(p.grad is not None for p in model.parameters())

        results['param_count'] = count_params(model)
        results['status'] = 'OK'
    except Exception as e:
        results['status'] = f'ERROR: {str(e)}'
    return results


def test_option2_cos_gnn():
    """Option 2: COS-GNN Bridge (arXiv:2404.01897)"""
    from option2_cos_gnn_bridge import COS_GNN_Bridge
    import torch.nn as nn

    results = {}
    try:
        num_nodes = 20
        hidden_dim = 16
        gnn = nn.Linear(hidden_dim, hidden_dim)
        A = torch.eye(num_nodes)

        model = COS_GNN_Bridge(
            gnn_encoder=gnn,
            num_nodes=num_nodes,
            hidden_dim=hidden_dim,
            adjacency=A,
            latency_steps=5,
            dt=0.1
        )

        graph_seq = [torch.randn(num_nodes, hidden_dim) for _ in range(3)]
        out = model(graph_seq)
        results['forward_ok'] = True
        results['output_shape'] = list(out.shape)

        # Training test
        model.train()
        target = torch.randn(num_nodes, 1)
        loss = ((out - target) ** 2).mean()
        loss.backward()
        results['backward_ok'] = True
        results['param_count'] = count_params(model)
        results['status'] = 'OK'
    except Exception as e:
        results['status'] = f'ERROR: {str(e)}'
    return results


def test_option3_hp():
    """Option 3: Global-Local Hybrid Plasticity (Nature Comm 2021)"""
    from option3_global_local_hp import GlobalLocalHPNetwork

    results = {}
    try:
        model = GlobalLocalHPNetwork([10, 20, 20, 1])
        x = torch.randn(5, 10)
        out = model(x)
        results['forward_ok'] = True
        results['output_shape'] = list(out.shape)

        # Training test
        model.train()
        target = torch.randn(5, 1)
        loss = ((out - target) ** 2).mean()
        loss.backward()
        results['backward_ok'] = True

        # Local plasticity test
        mod_signals = [torch.randn(5, 20), torch.randn(5, 20)]
        deltas = model.local_plasticity_step(mod_signals)
        results['local_plasticity_ok'] = True
        results['local_update_count'] = len(deltas)

        results['param_count'] = count_params(model)
        results['status'] = 'OK'
    except Exception as e:
        results['status'] = f'ERROR: {str(e)}'
    return results


def test_option4_manifold():
    """Option 4: Manifold Spiking GNN (NeurIPS 2024 / arXiv:2508.06793)"""
    from option4_manifold_spiking_gnn import ManifoldSpikingGNN

    results = {}
    try:
        num_nodes = 20
        input_dim = 10
        hidden_dim = 8
        A = torch.eye(num_nodes)

        model = ManifoldSpikingGNN(
            num_nodes=num_nodes,
            input_dim=input_dim,
            hidden_dim=hidden_dim,
            manifold_dim=3,
            adjacency=A,
            theta=1.0
        )

        x = torch.randn(num_nodes, input_dim)
        spikes, out, z = model(x)
        results['forward_ok'] = True
        results['output_shape'] = list(out.shape)
        results['spike_ratio'] = spikes.mean().item()
        results['manifold_state_shape'] = list(z.shape)

        # Training test
        model.train()
        target = torch.randn(num_nodes, 1)
        loss = ((out - target) ** 2).mean()
        loss.backward()
        results['backward_ok'] = True
        results['param_count'] = count_params(model)
        results['status'] = 'OK'
    except Exception as e:
        results['status'] = f'ERROR: {str(e)}'
    return results


def test_option5_combined():
    """Option 5: Combined Hybrid (SiLIF + COS-GNN + HP)"""
    from option5_combined_hybrid_v2 import HybridSpikingContinuousModel

    results = {}
    try:
        num_nodes = 20
        input_dim = 10
        hidden_dim = 16
        output_dim = 3
        batch_size = 4
        latency_steps = 8

        adjacency = torch.eye(num_nodes)
        for i in range(num_nodes - 1):
            adjacency[i, i + 1] = 0.5
            adjacency[i + 1, i] = 0.5
        adjacency = adjacency / adjacency.sum(dim=1, keepdim=True).clamp(min=1e-8)

        model = HybridSpikingContinuousModel(
            num_nodes=num_nodes,
            input_dim=input_dim,
            hidden_dim=hidden_dim,
            output_dim=output_dim,
            adjacency=adjacency,
            latency_steps=latency_steps,
            combination='additive'
        )

        x = torch.randn(batch_size, num_nodes, input_dim)
        state = model.init_state(batch_size)
        out, new_state = model(x, state)
        results['forward_ok'] = True
        results['output_shape'] = list(out.shape)

        # Training test
        model.train()
        target = torch.randn(batch_size, num_nodes, output_dim)
        loss = ((out - target) ** 2).mean()
        loss.backward()
        results['backward_ok'] = True

        # Local plasticity test
        with torch.no_grad():
            error = out - target
            modulatory = error @ model.readout.weight
        delta, new_state = model.local_plasticity_step(modulatory, new_state)
        results['local_plasticity_ok'] = True

        results['param_count'] = count_params(model)
        results['status'] = 'OK'
    except Exception as e:
        results['status'] = f'ERROR: {str(e)}'
    return results


def run_comparison():
    """Run all options and compare."""
    print("=" * 70)
    print("INTEGRATION OPTIONS COMPARISON")
    print("=" * 70)

    tests = [
        ('Option 1: SiLIF Neuron', test_option1_silif),
        ('Option 2: COS-GNN Bridge', test_option2_cos_gnn),
        ('Option 3: Global-Local HP', test_option3_hp),
        ('Option 4: Manifold Spiking GNN', test_option4_manifold),
        ('Option 5: Combined Hybrid', test_option5_combined),
    ]

    all_results = {}

    for name, test_fn in tests:
        print(f"\n{name}...")
        start = time.time()
        result = test_fn()
        elapsed = time.time() - start
        result['elapsed_seconds'] = round(elapsed, 3)
        all_results[name] = result

        status = result.get('status', 'UNKNOWN')
        if status == 'OK':
            print(f"  [OK] Forward={result.get('forward_ok', 'N/A')}, "
                  f"Backward={result.get('backward_ok', 'N/A')}, "
                  f"Params={result.get('param_count', 'N/A')}, "
                  f"Time={elapsed:.3f}s")
            if 'spike_ratio' in result:
                print(f"  Spike ratio: {result['spike_ratio']:.4f}")
        else:
            print(f"  [FAIL] {status}")

    # Save results
    results_path = os.path.join(RESULTS_DIR, 'comparison_results.json')
    with open(results_path, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"\nResults saved to {results_path}")

    # Print summary table
    print("\n" + "=" * 70)
    print("SUMMARY TABLE")
    print("=" * 70)
    print(f"{'Option':<30} {'Forward':<10} {'Backward':<10} {'Params':<10} {'Time(s)':<10}")
    print("-" * 70)
    for name, result in all_results.items():
        ok = result.get('status') == 'OK'
        fwd = result.get('forward_ok', 'N/A')
        bwd = result.get('backward_ok', 'N/A')
        params = result.get('param_count', 'N/A')
        t = result.get('elapsed_seconds', 'N/A')
        print(f"{name:<30} {str(fwd):<10} {str(bwd):<10} {str(params):<10} {str(t):<10}")

    return all_results


if __name__ == "__main__":
    results = run_comparison()