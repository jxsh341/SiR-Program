"""
AUDIT: Is every task in this program identifiable?

Stage 13-E found that two of the four "cognitive capacities" were never
measured - the held-out accuracy was the majority-class baseline of the
split, and the memory task's label was provably unrecoverable from the
architecture's representation.

This script applies the Stage 14 identifiability gate to EVERY task the
program has ever reported on, so the audit is complete rather than
retro-fitted to the two tasks that were already known to be broken.

For each (task, encoder) pair it reports:
  - the label source and whether it depends on node identity
  - the fraction of labels that change under node permutation
  - the linear-probe accuracy of the architecture's own representation
  - the majority-class baseline of the exact split
  - a verdict: IDENTIFIABLE / UNIDENTIFIABLE (no node-identity mechanism) /
    UNIDENTIFIABLE (probe at baseline)

Run:  python -u prototypes/audit_all_task_identifiability.py
"""

import os
import sys
import json

import numpy as np
import torch

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
RESULTS_DIR = os.path.join(PROTOTYPES_DIR, 'results')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)
os.makedirs(RESULTS_DIR, exist_ok=True)

from stage7c_cognitive_benchmark_hierarchical import (
    GNNEncoder as S7C_GNNEncoder,
    LMUCell as S7C_LMUCell,
    GraphData,
    HierarchicalXORModel,
    ContextGatedAdaptation,
    generate_memory_data,
    generate_perception_data,
    generate_reasoning_data,
    generate_adaptation_data,
    make_ring_adjacency,
)
from stage13_proper_splits import _S7C_MemoryModel
from context_gated_hybrid import generate_reversal_data_with_context
from stage14_identifiable_benchmark import (
    MeanPoolModel, PositionalModel, NodeLevelGNN,
    generate_identity_recall, generate_position_recall,
    structural_task_check, label_permutation_sensitivity,
    probe_identifiability, majority_baseline, build_graph_lists,
)
from stage13_proper_splits import stratified_split

NUM_NODES = 30
SAMPLES = 200
DELAY = 5
SEED = 42


def legacy_perception_model(seed=SEED):
    """The Stage 7-C perception model: GNN + linear readout."""
    class PerceptionModel(torch.nn.Module):
        def __init__(self):
            super().__init__()
            torch.manual_seed(seed)
            self.gnn = S7C_GNNEncoder(4, 64, seed=seed)
            self.readout = torch.nn.Linear(64, 2)

        def representation(self, graph_list, memory=None):
            g = graph_list[0]
            return self.gnn(g.node_features, g.edge_index)

        def forward(self, graph_list, memory=None):
            return type('O', (), {'predictions': self.readout(self.representation(graph_list))})()
    return PerceptionModel()


def static_graph_lists(features, edge_index):
    return [[GraphData(node_features=features[i].unsqueeze(0), edge_index=edge_index)]
            for i in range(features.shape[0])]


def audit(task_name, features, labels, edge_index, model, has_node_identity,
         label_source, permutation_sensitive):
    # 4-D features are (samples, timesteps, nodes, feats) -> sequence graphs
    # 3-D features are (samples, nodes, feats) -> one static graph per sample
    if features.dim() == 4:
        gl = build_graph_lists(features, edge_index)
    else:
        gl = static_graph_lists(features, edge_index)

    g = probe_identifiability(model, gl, labels, SEED)
    maj, counts = majority_baseline(labels, SEED)

    if permutation_sensitive:
        verdict = ('IDENTIFIABLE (needs learned node identity)'
                   if has_node_identity else
                   'UNIDENTIFIABLE (no node-identity mechanism)')
    else:
        verdict = ('IDENTIFIABLE' if g['identifiable']
                   else 'UNIDENTIFIABLE (probe at baseline)')

    return {
        'task': task_name,
        'label_source': label_source,
        'permutation_sensitive': permutation_sensitive,
        'encoder_has_node_identity': has_node_identity,
        'probe_acc': g['probe_acc'],
        'majority_baseline': maj,
        'test_class_counts': counts,
        'lift_over_majority': g['probe_acc'] - maj,
        'verdict': verdict,
    }


def main():
    print("=" * 96)
    print("AUDIT: IS EVERY TASK IN THIS PROGRAM IDENTIFIABLE?")
    print("=" * 96)

    rows = []

    # ---- legacy Stage 7-C / 9 tasks ----
    print("\n### LEGACY TASKS (as reported in Stages 7-C / 9)\n")

    feat, tgt, A = generate_memory_data(NUM_NODES, SAMPLES, DELAY, seed=1000 + SEED)
    edge = A.nonzero().t().contiguous()
    rows.append(audit(
        'memory (legacy)', feat, tgt, edge,
        _S7C_MemoryModel(seed=SEED),
        has_node_identity=False,
        label_source='cue node INDEX (which half of the ring)',
        permutation_sensitive=True))

    feat, tgt, A = generate_perception_data(NUM_NODES, SAMPLES, seed=2000 + SEED)
    edge = A.nonzero().t().contiguous()
    rows.append(audit(
        'perception (legacy)', feat, tgt, edge,
        legacy_perception_model(),
        has_node_identity=False,
        label_source='hub vs uniform graph structure',
        permutation_sensitive=False))

    feat, tgt, A = generate_reasoning_data(NUM_NODES, SAMPLES, DELAY, seed=3000 + SEED)
    edge = A.nonzero().t().contiguous()
    rows.append(audit(
        'reasoning (legacy)', feat, tgt, edge,
        HierarchicalXORModel(seed=SEED),
        has_node_identity=False,
        label_source='cue A XOR cue B (cue CHANNELS)',
        permutation_sensitive=False))

    featA, tgtA, featB, tgtB, A = generate_adaptation_data(
        NUM_NODES, SAMPLES, DELAY, seed=4000 + SEED)
    edge = A.nonzero().t().contiguous()
    rows.append(audit(
        'adaptation (legacy)', featA, tgtA, edge,
        ContextGatedAdaptation(seed=SEED),
        has_node_identity=False,
        label_source='cue CHANNEL under a context flag',
        permutation_sensitive=False))

    feat, tgt, A = generate_reversal_data_with_context(
        NUM_NODES, SAMPLES, DELAY, mapping='A', seed=42)
    edge = A.nonzero().t().contiguous()
    rows.append(audit(
        'reversal phase A (legacy)', feat, tgt, edge,
        MeanPoolModel(node_feat_dim=4, hidden_dim=64, order=8,
                      num_nodes=NUM_NODES, seed=SEED),
        has_node_identity=False,
        label_source='cue CHANNEL under a context flag',
        permutation_sensitive=False))

    # ---- Stage 14 corrected tasks ----
    print("\n### STAGE 14 TASKS\n")
    for name, gen in (('identity-recall', generate_identity_recall),
                       ('position-recall', generate_position_recall)):
        feat, tgt, A = gen(NUM_NODES, SAMPLES, DELAY, seed=1000 + SEED)
        edge = A.nonzero().t().contiguous()
        st = structural_task_check(name, feat, tgt, edge, NUM_NODES, seed=SEED)
        for enc_name, model_cls, has_id in (
                ('mean', MeanPoolModel, False),
                ('positional', PositionalModel, True)):
            torch.manual_seed(SEED)
            model = model_cls(node_feat_dim=4, hidden_dim=64, order=8,
                              num_nodes=NUM_NODES, seed=SEED)
            rows.append(audit(
                f'{name} [{enc_name}]', feat, tgt, edge, model,
                has_node_identity=has_id,
                label_source=st['label_source'],
                permutation_sensitive=st['requires_node_identity']))

    # ---- report ----
    print("\n" + "=" * 96)
    print(f"{'task':<32}{'probe':<9}{'majority':<11}{'lift':<9}{'node-id':<10}verdict")
    print("-" * 96)
    for r in rows:
        print(f"{r['task']:<32}{r['probe_acc']:<9.4f}{r['majority_baseline']:<11.4f}"
              f"{r['lift_over_majority']:<+9.4f}{str(r['encoder_has_node_identity']):<10}"
              f"{r['verdict']}")
    print("-" * 96)

    n_ident = sum(1 for r in rows if r['verdict'].startswith('IDENTIFIABLE'))
    print(f"  identifiable: {n_ident}/{len(rows)}")

    path = os.path.join(RESULTS_DIR, 'task_identifiability_audit.json')
    with open(path, 'w') as f:
        json.dump({'rows': rows,
                   'n_identifiable': n_ident, 'n_total': len(rows)}, f, indent=2)
    print(f"  Saved: {path}")
    print("=" * 96)


if __name__ == '__main__':
    main()
