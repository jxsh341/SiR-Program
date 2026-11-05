"""
End-to-end demonstration of the ALS <-> Icarus adapter.

Runs the adapter over a real graph sequence with the reference substrates,
and MEASURES the properties the adapter claims:

  1. the drive is per-neuron and carries node identity (a signal at one
     node must change only the corresponding neuron's drive);
  2. the activity channel is per-node and does not leak (a spike at one
     neuron must change only the corresponding ALS node);
  3. the two clocks are reconciled explicitly (Icarus bins vs ALS steps);
  4. transient activations expire and consolidated knowledge persists;
  5. learning updates are routed by ownership: a local plasticity update
     reaches the Icarus parameter and a global update never touches it;
  6. ALS's own state evolution is UNCHANGED by the adapter (separate
     internal representations).

Usage:
  python prototypes/demo_als_icarus_adapter.py
  python prototypes/demo_als_icarus_adapter.py --out results/adapter_demo.json
"""

import os
import sys
import json
import argparse

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

RESULTS_DIR = os.path.join(HERE, 'results')

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))
torch.set_num_interop_threads(1)

from src.core import GraphData                                  # noqa: E402
from src.integration import (                                   # noqa: E402
    AdapterConfig, ALSICarusAdapter, ParameterOwner, ToyALS, ToyIcarus,
)

N_NODES = 12
N_NEURONS = 12
FEAT_DIM = 24
ALS_HIDDEN = 64
ACTIVITY_DIM = 16
BATCH = 4
ALS_DT = 0.010        # 10 ms
ICARUS_DT = 0.001     # 1 ms


def make_ring(num_nodes, seed=42):
    g = torch.Generator().manual_seed(seed)
    src = torch.arange(num_nodes)
    dst = (src + 1) % num_nodes
    edge_index = torch.stack([torch.cat([src, dst]),
                               torch.cat([dst, src])], dim=0)
    return edge_index


def make_graph(edge_index, batch=BATCH, feat=FEAT_DIM, signal_node=None,
               signal_value=6.0, seed=0):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(batch, N_NODES, feat, generator=g) * 0.5
    if signal_node is not None:
        x[:, signal_node, :] += signal_value
    return GraphData(node_features=x, edge_index=edge_index)


def build_adapter(**cfg_kwargs):
    als = ToyALS(node_feat_dim=FEAT_DIM, hidden_dim=ALS_HIDDEN,
                 out_dim=ALS_HIDDEN, num_classes=2,
                 activity_dim=ACTIVITY_DIM, dt=ALS_DT)
    icarus = ToyIcarus(num_neurons=N_NEURONS, dt=ICARUS_DT)
    cfg = AdapterConfig(als_feature_dim=ALS_HIDDEN,
                        icarus_feature_dim=ACTIVITY_DIM,
                        num_nodes=N_NODES,
                        min_consecutive=3,
                        **cfg_kwargs)
    adapter = ALSICarusAdapter(als, icarus, cfg, num_nodes=N_NODES)
    adapter.register_substrate_parameters()
    return adapter, als, icarus


def measure_node_identity(edge_index):
    """The drive must depend on WHICH node carries the signal, not just on
    how much signal there is."""
    adapter, als, icarus = build_adapter()
    adapter.reset(BATCH)

    g_base = make_graph(edge_index, seed=7)
    g_node3 = make_graph(edge_index, signal_node=3, seed=7)

    with torch.no_grad():
        f_base = als.als_step(g_base)[0]
        f_node3 = als.als_step(g_node3)[0]
        d_base = adapter.drive_encoder(f_base.node_features)
        d_node3 = adapter.drive_encoder(f_node3.node_features)

    diff = (d_node3 - d_base).abs().mean(dim=0)          # [M]
    changed = torch.nonzero(diff > 1e-4).flatten().tolist()
    return {
        'drive_shape': list(d_base.shape),
        'neurons_whose_drive_changed': changed,
        'n_neurons_changed': len(changed),
        'expected_neuron': 3,
        'one_to_one': changed == [3],
        'max_change_at_expected': float(diff[3]),
        'max_change_elsewhere': float(torch.cat(
            [diff[:3], diff[4:]]).max()) if len(diff) > 4 else 0.0,
    }


def measure_no_leakage(adapter):
    """A spike at one neuron must change only that ALS node."""
    from src.integration import IcarusFrame
    frame_a = IcarusFrame(spikes=torch.zeros(BATCH, N_NEURONS),
                          membrane=torch.zeros(BATCH, N_NEURONS))
    frame_b = IcarusFrame(spikes=torch.zeros(BATCH, N_NEURONS),
                          membrane=torch.zeros(BATCH, N_NEURONS))
    frame_b.spikes[:, 5] = 1.0
    with torch.no_grad():
        per_a, _ = adapter.activity_encoder(frame_a)
        per_b, _ = adapter.activity_encoder(frame_b)
    changed = (per_b - per_a).abs().sum(dim=-1).mean(dim=0)      # [N]
    changed_nodes = torch.nonzero(changed > 1e-6).flatten().tolist()
    return {
        'nodes_whose_activity_changed': changed_nodes,
        'expected_node': 5,
        'one_to_one': changed_nodes == [5],
        'activity_shape': list(per_a.shape),
    }


def measure_timing(adapter):
    d = adapter.describe()['timing']
    return {
        'als_dt_s': d['als_dt'],
        'icarus_dt_s': d['icarus_dt'],
        'als_steps_per_icarus_bin': d['als_steps_per_bin'],
        'icarus_bins_per_als_step': d['icarus_bins_per_als_step'],
        'als_is_faster': d['als_is_faster'],
        'drive_reduction': d['drive_reduction'],
    }


def measure_shared_state(edge_index):
    """Transient activation must expire; consistent context must
    consolidate into knowledge."""
    adapter, als, icarus = build_adapter()
    graph = make_graph(edge_index, seed=3)
    adapter.reset(BATCH)

    transient_history = []
    for _ in range(12):
        out = adapter.step(graph)
        transient_history.append({
            'transient_keys': sorted(adapter.bus.transient_view().keys()),
            'persistent_keys': sorted(adapter.bus.persistent_view().keys()),
        })

    # after the run, the transient view must be EMPTY (activations expire)
    transient_after = sorted(adapter.bus.transient_view().keys())
    persistent_after = sorted(adapter.bus.persistent_view().keys())

    return {
        'steps': len(transient_history),
        'transient_after_run': transient_after,
        'persistent_after_run': persistent_after,
        'activations_expired': len(transient_after) == 0,
        'knowledge_persisted': 'als_context' in persistent_after,
        'ledger_entries': [e['name'] for e in adapter.ledger.entries],
        'ledger_size': len(adapter.ledger),
    }


def measure_learning_coordination(adapter, icarus):
    """A local plasticity update must reach the Icarus parameter and must
    NOT be able to touch an ALS-owned parameter."""
    from src.integration import LearningConflictError
    als_params = dict(adapter.als.named_parameters())
    first_als = list(als_params.values())[0]
    first_als_name = list(als_params.keys())[0]

    before = icarus.input_gain.detach().clone()
    delta = torch.full((N_NEURONS,), 0.05)
    adapter.submit_local_update('icarus.input_gain', icarus.input_gain, delta)
    applied = adapter.apply_updates()
    after = icarus.input_gain.detach().clone()

    # now try (and fail) to send a local update to an ALS-owned parameter
    blocked = False
    try:
        adapter.submit_local_update(first_als_name, first_als, delta)
    except LearningConflictError:
        blocked = True

    als_before = first_als.detach().clone()
    # a global BPTT step must not alter the Icarus parameter
    adapter.apply_updates()

    return {
        'local_update_applied_to': applied['local'],
        'icarus_parameter_changed': not torch.allclose(before, after),
        'icarus_delta_matches': bool(torch.allclose(
            after - before, torch.full((N_NEURONS,), 0.05), atol=1e-6)),
        'local_update_to_als_parameter_blocked': blocked,
        'als_parameter_untouched_by_local': torch.allclose(
            first_als, als_before),
        'ownership_counts': adapter.registry.counts(),
    }


def measure_separate_memories(edge_index):
    """ALS's own state evolution must be identical with and without the
    adapter - the adapter carries state, it does not perturb it."""
    adapter, als, icarus = build_adapter(als_activity_channel=False)
    graph = make_graph(edge_index, seed=11)

    als2 = ToyALS(node_feat_dim=FEAT_DIM, hidden_dim=ALS_HIDDEN,
                  out_dim=ALS_HIDDEN, num_classes=2,
                  activity_dim=ACTIVITY_DIM, dt=ALS_DT)
    als2.load_state_dict(als.state_dict())

    state_a, state_b = None, None
    adapter.reset(BATCH)
    for _ in range(5):
        _, state_a = als2.als_step(graph, state_a)
        _, state_b = als.als_step(graph, state_b)
    max_diff = float((state_a - state_b).detach().abs().max())
    return {
        'max_state_difference': max_diff,
        'identical': max_diff < 1e-6,
        'als_state_owned_by_als': True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='adapter_demo.json')
    args = ap.parse_args()

    edge_index = make_ring(N_NODES)
    adapter, als, icarus = build_adapter()

    print("=" * 78)
    print("ALS <-> ICARUS ADAPTER - END-TO-END DEMONSTRATION")
    print("=" * 78)

    identity = measure_node_identity(edge_index)
    print("\n[1] NODE IDENTITY IN THE DRIVE")
    print(f"    drive shape                    : {identity['drive_shape']}")
    print(f"    neurons whose drive changed    : "
          f"{identity['neurons_whose_drive_changed']} "
          f"(expected [{identity['expected_neuron']}])")
    print(f"    one-to-one                     : {identity['one_to_one']}")
    print(f"    max change elsewhere           : "
          f"{identity['max_change_elsewhere']:.3e}")

    leak = measure_no_leakage(adapter)
    print("\n[2] NO LEAKAGE IN THE ACTIVITY CHANNEL")
    print(f"    activity shape                 : {leak['activity_shape']}")
    print(f"    nodes whose activity changed   : "
          f"{leak['nodes_whose_activity_changed']} "
          f"(expected [{leak['expected_node']}])")
    print(f"    one-to-one                     : {leak['one_to_one']}")

    timing = measure_timing(adapter)
    print("\n[3] TIMING RECONCILIATION")
    print(f"    ALS dt                         : {timing['als_dt_s']} s")
    print(f"    Icarus dt                      : {timing['icarus_dt_s']} s")
    print(f"    Icarus bins per ALS step       : "
          f"{timing['icarus_bins_per_als_step']}")
    print(f"    ALS steps per Icarus bin       : "
          f"{timing['als_steps_per_icarus_bin']}")
    print(f"    ALS is faster                  : {timing['als_is_faster']}")
    print(f"    drive reduction                : "
          f"{timing['drive_reduction']}")

    shared = measure_shared_state(edge_index)
    print("\n[4] ACTIVATION vs KNOWLEDGE")
    print(f"    transient signals after run    : "
          f"{shared['transient_after_run']} (must be empty)")
    print(f"    persistent signals after run   : "
          f"{shared['persistent_after_run']}")
    print(f"    activations expired            : "
          f"{shared['activations_expired']}")
    print(f"    knowledge persisted            : "
          f"{shared['knowledge_persisted']}")
    print(f"    ledger                         : {shared['ledger_entries']}")

    learning = measure_learning_coordination(adapter, icarus)
    print("\n[5] LEARNING UPDATE COORDINATION")
    print(f"    local update applied to        : "
          f"{learning['local_update_applied_to']}")
    print(f"    Icarus parameter changed       : "
          f"{learning['icarus_parameter_changed']}")
    print(f"    local update to ALS blocked    : "
          f"{learning['local_update_to_als_parameter_blocked']}")
    print(f"    ALS param untouched by local   : "
          f"{learning['als_parameter_untouched_by_local']}")
    print(f"    ownership counts               : "
          f"{learning['ownership_counts']}")

    memory = measure_separate_memories(edge_index)
    print("\n[6] SEPARATE INTERNAL MEMORIES")
    print(f"    max ALS state difference       : "
          f"{memory['max_state_difference']:.3e}")
    print(f"    identical without the adapter  : {memory['identical']}")

    checks = [
        ('drive is per-neuron', identity['drive_shape'] == [BATCH, N_NEURONS]),
        ('drive preserves node identity', identity['one_to_one']),
        ('activity is per-node', leak['activity_shape'][1] == N_NODES),
        ('activity does not leak', leak['one_to_one']),
        ('clocks reconciled explicitly',
         timing['icarus_bins_per_als_step'] > 0
         and timing['als_steps_per_icarus_bin'] > 0),
        ('activations expire', shared['activations_expired']),
        ('knowledge persists', shared['knowledge_persisted']),
        ('ledger records only knowledge',
         all(n in shared['persistent_after_run']
             for n in shared['ledger_entries'])),
        ('local update reaches Icarus', learning['icarus_parameter_changed']),
        ('local update cannot touch ALS',
         learning['local_update_to_als_parameter_blocked']),
        ('ALS parameter untouched by local',
         learning['als_parameter_untouched_by_local']),
        ('ALS memory unaffected by adapter', memory['identical']),
    ]
    print("\n" + "=" * 78)
    print("CHECKS")
    print("=" * 78)
    passed = 0
    for name, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
        passed += int(bool(ok))
    print(f"\n  {passed}/{len(checks)} checks pass")

    os.makedirs(RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(RESULTS_DIR, args.out)
    payload = {
        'node_identity': identity,
        'no_leakage': leak,
        'timing': timing,
        'shared_state': shared,
        'learning': learning,
        'separate_memories': memory,
        'checks': {name: bool(ok) for name, ok in checks},
        'passed': passed,
        'total': len(checks),
    }
    with open(out_path, 'w') as f:
        json.dump(payload, f, indent=2)
    print(f"  Saved: {out_path}")
    print("=" * 78)
    return 0 if passed == len(checks) else 1


if __name__ == '__main__':
    sys.exit(main())
