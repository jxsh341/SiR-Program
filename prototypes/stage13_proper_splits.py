"""
Stage 13: Proper Train/Validation/Test Splits for Stage 7-C and Stage 9

WHY THIS EXISTS
---------------
The 2026-11-04 audit found that Stages 7-C and 9 selected their reported
accuracy as `max over epochs of accuracy on the evaluation split`. That is a
selection leak: the reported number is an optimistic upper bound, not a
generalisation estimate. Stage 7-C memory, for example, reported 0.8125 while
the converged model sat at 0.1875.

THIS SCRIPT implements the standard protocol:
  1. Split the data ONCE into train / validation / test (stratified, 60/20/20).
  2. Train on the train split only.
  3. After every epoch, evaluate on the VALIDATION split and keep the
     checkpoint with the best validation accuracy.
  4. After training finishes, load that checkpoint and evaluate on the TEST
     split EXACTLY ONCE. The test split is never seen during training or
     model selection.
  5. Repeat over multiple seeds (each seed gets fresh data AND fresh model
     init) and report mean +/- 95% CI.

The final-epoch test accuracy is also recorded, so the new numbers can be
compared directly against the legacy `final_acc` values.

Everything else (model definitions, data generators, hyperparameters) is
reused verbatim from the original scripts, imported below, so the only thing
that changes is the evaluation protocol.

Usage:
    python -u prototypes/stage13_proper_splits.py --stage both
    python -u prototypes/stage13_proper_splits.py --stage synthetic --seeds 5
    python -u prototypes/stage13_proper_splits.py --pilot          # timing check
"""

import os
import sys
import json
import time
import argparse
import copy

import numpy as np
import torch
import torch.nn as nn
from scipy.stats import t as student_t

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
RESULTS_DIR = os.path.join(PROTOTYPES_DIR, 'results')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)
os.makedirs(RESULTS_DIR, exist_ok=True)

# --- Reuse the original Stage 7-C components verbatim ---------------------
from stage7c_cognitive_benchmark_hierarchical import (
    GNNEncoder as S7C_GNNEncoder,
    LMUCell as S7C_LMUCell,
    HierarchicalXORModel as S7C_HierarchicalXORModel,
    ContextGatedAdaptation as S7C_ContextGatedAdaptation,
    generate_memory_data as s7c_generate_memory_data,
    generate_perception_data as s7c_generate_perception_data,
    generate_reasoning_data as s7c_generate_reasoning_data,
    generate_adaptation_data as s7c_generate_adaptation_data,
    build_graph_lists_from_sequences as s7c_build_sequences,
    build_graph_lists_from_static as s7c_build_static,
)

# --- Reuse the original Stage 9 components verbatim -----------------------
import stage9_real_connectome_all4 as S9
from stage9_real_connectome_all4 import (
    MemoryModel as S9_MemoryModel,
    PerceptionModel as S9_PerceptionModel,
    HierarchicalXORModel as S9_HierarchicalXORModel,
    ContextGatedAdaptation as S9_ContextGatedAdaptation,
    generate_memory_data as s9_generate_memory_data,
    generate_perception_data as s9_generate_perception_data,
    generate_reasoning_data as s9_generate_reasoning_data,
    generate_adaptation_data as s9_generate_adaptation_data,
    build_graph_lists_from_sequences as s9_build_sequences,
    build_graph_lists_from_static as s9_build_static,
    load_real_connectome,
    connectome_to_edge_index,
)


# ============================================================
# Protocol helpers
# ============================================================
def stratified_split(labels, train_frac=0.6, val_frac=0.2, seed=42):
    """Label-stratified train/val/test index split."""
    labels = np.asarray(labels)
    rng = np.random.RandomState(seed)
    train_idx, val_idx, test_idx = [], [], []
    for cls in np.unique(labels):
        idx = np.where(labels == cls)[0]
        rng.shuffle(idx)
        n = len(idx)
        n_train = int(round(train_frac * n))
        n_val = int(round(val_frac * n))
        train_idx.extend(idx[:n_train].tolist())
        val_idx.extend(idx[n_train:n_train + n_val].tolist())
        test_idx.extend(idx[n_train + n_val:].tolist())
    rng.shuffle(train_idx)
    rng.shuffle(val_idx)
    rng.shuffle(test_idx)
    return train_idx, val_idx, test_idx


def eval_split(model, graph_lists, targets):
    """Accuracy on a split. Does NOT touch model state."""
    if not graph_lists:
        return 0.0
    model.eval()
    correct = 0
    with torch.no_grad():
        for gl, tgt in zip(graph_lists, targets):
            bs = gl[0].node_features.size(0)
            mem = model.init_memory(bs)
            out = model(gl, mem)
            preds = out.predictions.argmax(dim=1)
            correct += int((preds == tgt.unsqueeze(0)).float().mean().item())
    return correct / len(graph_lists)


def train_select(model, train_gl, train_t, val_gl, val_t, epochs, lr=1e-3):
    """
    Train on `train_gl`; select the checkpoint with the best VALIDATION
    accuracy. The test split is never touched here.

    Returns (best_state, best_val_acc, best_epoch, final_state).
    """
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    best_val = -1.0
    best_epoch = -1
    best_state = None

    for epoch in range(epochs):
        model.train()
        for gl, tgt in zip(train_gl, train_t):
            bs = gl[0].node_features.size(0)
            mem = model.init_memory(bs)
            out = model(gl, mem)
            loss = criterion(out.predictions, tgt.unsqueeze(0))
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        val_acc = eval_split(model, val_gl, val_t)
        if val_acc > best_val:
            best_val = val_acc
            best_epoch = epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}

    final_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    return best_state, best_val, best_epoch, final_state


def held_out_eval(model, state, test_gl, test_t):
    """Load a checkpoint and evaluate on the test split exactly once."""
    model.load_state_dict(state)
    return eval_split(model, test_gl, test_t)


def ci95(values):
    """Mean and 95% CI (t-distribution) over seeds."""
    v = np.asarray(values, dtype=float)
    n = len(v)
    mean = float(v.mean())
    if n < 2:
        return mean, 0.0, float(v.std(ddof=1)) if n > 1 else 0.0
    sd = float(v.std(ddof=1))
    half = float(student_t.ppf(0.975, n - 1) * sd / np.sqrt(n))
    return mean, half, sd


# ============================================================
# Capacity runners — one per capacity, each returning held-out metrics
# ============================================================
def run_memory(feat, tgt, edge_index, build_seq, model_fn, split_seed, epochs):
    tr, va, te = stratified_split(tgt, seed=split_seed)
    gl = build_seq(feat, edge_index)
    model = model_fn()
    best_state, best_val, best_epoch, final_state = train_select(
        model, [gl[i] for i in tr], tgt[tr],
        [gl[i] for i in va], tgt[va], epochs=epochs)
    held = held_out_eval(model, best_state, [gl[i] for i in te], tgt[te])
    final = held_out_eval(model, final_state, [gl[i] for i in te], tgt[te])
    return {
        'held_out_acc': held,
        'final_epoch_test_acc': final,
        'val_acc_at_selection': best_val,
        'selected_epoch': best_epoch,
        'n_train': len(tr), 'n_val': len(va), 'n_test': len(te),
    }


def run_perception(feat, tgt, edge_index, build_static, model_fn, split_seed, epochs):
    tr, va, te = stratified_split(tgt, seed=split_seed)
    gl = build_static(feat, edge_index)
    model = model_fn()
    best_state, best_val, best_epoch, final_state = train_select(
        model, [gl[i] for i in tr], tgt[tr],
        [gl[i] for i in va], tgt[va], epochs=epochs)
    held = held_out_eval(model, best_state, [gl[i] for i in te], tgt[te])
    final = held_out_eval(model, final_state, [gl[i] for i in te], tgt[te])
    return {
        'held_out_acc': held,
        'final_epoch_test_acc': final,
        'val_acc_at_selection': best_val,
        'selected_epoch': best_epoch,
        'n_train': len(tr), 'n_val': len(va), 'n_test': len(te),
    }


def run_reasoning(feat, tgt, edge_index, build_seq, model_fn, split_seed, epochs):
    return run_memory(feat, tgt, edge_index, build_seq, model_fn, split_seed, epochs)


def run_adaptation(featA, tgtA, featB, tgtB, edge_index, build_seq, model_fn,
                   split_seed, epochs):
    """
    Reversal protocol with proper selection.

    Phase A: train on A-train, select on A-val, evaluate on A-test (held out).
    Phase B: CONTINUE the same model on B-train, select on B-val, evaluate on
             B-test (held out) and on A-test (retention, held out).
    """
    trA, vaA, teA = stratified_split(tgtA, seed=split_seed)
    trB, vaB, teB = stratified_split(tgtB, seed=split_seed + 1)

    glA = build_seq(featA, edge_index)
    glB = build_seq(featB, edge_index)

    model = model_fn()

    # --- Phase A ---
    bestA_state, valA, epochA, _ = train_select(
        model,
        [glA[i] for i in trA], tgtA[trA],
        [glA[i] for i in vaA], tgtA[vaA],
        epochs=epochs)
    phaseA_test = held_out_eval(model, bestA_state, [glA[i] for i in teA], tgtA[teA])

    # --- Phase B (continue from the phase-A selected checkpoint) ---
    model.load_state_dict(bestA_state)
    bestB_state, valB, epochB, finalB_state = train_select(
        model,
        [glB[i] for i in trB], tgtB[trB],
        [glB[i] for i in vaB], tgtB[vaB],
        epochs=epochs)
    phaseB_test = held_out_eval(model, bestB_state, [glB[i] for i in teB], tgtB[teB])
    retention = held_out_eval(model, bestB_state, [glA[i] for i in teA], tgtA[teA])

    return {
        'phase_A_held_out': phaseA_test,
        'phase_B_held_out': phaseB_test,
        'phase_A_retention_after_B': retention,
        'val_A': valA, 'val_B': valB,
        'selected_epoch_A': epochA, 'selected_epoch_B': epochB,
        'n_train': len(trA), 'n_val': len(vaA), 'n_test': len(teA),
    }


# ============================================================
# Stage drivers
# ============================================================
def run_synthetic(seeds, samples, epochs, verbose=True):
    """Stage 7-C re-run: synthetic ring graph, 30 nodes."""
    num_nodes = 30
    delay_steps = 5
    results = {}

    print("=" * 74)
    print("STAGE 13A: STAGE 7-C RE-RUN — SYNTHETIC GRAPHS, PROPER SPLITS")
    print("=" * 74)
    print(f"  nodes={num_nodes}  samples={samples}  delay={delay_steps}  epochs={epochs}")
    print(f"  split: 60% train / 20% val / 20% test (stratified)   seeds={seeds}")

    per_seed = []

    for seed in seeds:
        t0 = time.time()
        print(f"\n--- seed {seed} ---")

        # --- MEMORY ---
        f, t, adj = s7c_generate_memory_data(num_nodes, samples, delay_steps, seed=1000 + seed)

        def mem_model():
            torch.manual_seed(seed)
            return _S7C_MemoryModel(seed)

        r_mem = run_memory(f, t, adj.nonzero().t().contiguous(), s7c_build_sequences,
                           mem_model, split_seed=seed, epochs=epochs)
        print(f"  memory    : held-out={r_mem['held_out_acc']:.4f}  "
              f"final-epoch={r_mem['final_epoch_test_acc']:.4f}  "
              f"(val={r_mem['val_acc_at_selection']:.4f} @ep{r_mem['selected_epoch']})")

        # --- PERCEPTION ---
        f, t, adj = s7c_generate_perception_data(num_nodes, samples, seed=2000 + seed)

        def perc_model():
            torch.manual_seed(seed)
            return _S7C_PerceptionModel(seed)

        r_perc = run_perception(f, t, adj.nonzero().t().contiguous(), s7c_build_static,
                                perc_model, split_seed=seed, epochs=epochs)
        print(f"  perception: held-out={r_perc['held_out_acc']:.4f}  "
              f"final-epoch={r_perc['final_epoch_test_acc']:.4f}  "
              f"(val={r_perc['val_acc_at_selection']:.4f} @ep{r_perc['selected_epoch']})")

        # --- REASONING ---
        f, t, adj = s7c_generate_reasoning_data(num_nodes, samples, delay_steps, seed=3000 + seed)

        def reason_model():
            torch.manual_seed(seed)
            return S7C_HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                             lmu_order=8, seed=seed)

        r_reason = run_reasoning(f, t, adj.nonzero().t().contiguous(), s7c_build_sequences,
                                 reason_model, split_seed=seed, epochs=epochs)
        print(f"  reasoning : held-out={r_reason['held_out_acc']:.4f}  "
              f"final-epoch={r_reason['final_epoch_test_acc']:.4f}  "
              f"(val={r_reason['val_acc_at_selection']:.4f} @ep{r_reason['selected_epoch']})")

        # --- ADAPTATION ---
        fA, tA, fB, tB, adj = s7c_generate_adaptation_data(
            num_nodes, samples, delay_steps, seed=4000 + seed)

        def adapt_model():
            torch.manual_seed(seed)
            return S7C_ContextGatedAdaptation(node_feat_dim=4, hidden_dim=64,
                                               order=8, seed=seed)

        r_adapt = run_adaptation(fA, tA, fB, tB, adj.nonzero().t().contiguous(),
                                 s7c_build_sequences, adapt_model,
                                 split_seed=seed, epochs=epochs)
        print(f"  adaptation: A={r_adapt['phase_A_held_out']:.4f}  "
              f"B={r_adapt['phase_B_held_out']:.4f}  "
              f"retention={r_adapt['phase_A_retention_after_B']:.4f}")

        per_seed.append({
            'seed': seed,
            'memory': r_mem, 'perception': r_perc,
            'reasoning': r_reason, 'adaptation': r_adapt,
            'seconds': time.time() - t0,
        })
        print(f"  ({per_seed[-1]['seconds']:.1f}s)")
        # Incremental save: a stalled or killed run must not lose completed seeds.
        results['per_seed'] = list(per_seed)
        results['seeds'] = list(seeds)
        results['summary'] = summarise(per_seed)
        with open(os.path.join(RESULTS_DIR, 'stage13a_synthetic_proper_splits.json'), 'w') as f:
            json.dump(results, f, indent=2)

    results['per_seed'] = per_seed
    results['seeds'] = list(seeds)
    results['protocol'] = {
        'split': 'stratified 60/20/20',
        'selection': 'best epoch by validation accuracy',
        'test_usage': 'evaluated exactly once per capacity, on the selected checkpoint',
        'samples': samples, 'epochs': epochs, 'nodes': num_nodes, 'delay': delay_steps,
    }
    results['summary'] = summarise(per_seed)
    return results


def run_real(seeds, samples, epochs, verbose=True):
    """Stage 9 re-run: real human structural connectome."""
    connectome_np, region_map = load_real_connectome()
    if connectome_np is None:
        print("  ERROR: real connectome not found")
        return {}
    num_nodes = connectome_np.shape[0]
    edge_index = connectome_to_edge_index(connectome_np)
    delay_steps = 5

    results = {}
    print("=" * 74)
    print("STAGE 13B: STAGE 9 RE-RUN — REAL CONNECTOME, PROPER SPLITS")
    print("=" * 74)
    print(f"  nodes={num_nodes}  samples={samples}  delay={delay_steps}  epochs={epochs}")
    print(f"  split: 60% train / 20% val / 20% test (stratified)   seeds={seeds}")
    print(f"  connections={int(np.count_nonzero(connectome_np))}")

    per_seed = []

    for seed in seeds:
        t0 = time.time()
        print(f"\n--- seed {seed} ---")

        # --- MEMORY ---
        f, t, _ = s9_generate_memory_data(num_nodes, samples, delay_steps, seed=1000 + seed)

        def mem_model():
            torch.manual_seed(seed)
            return S9_MemoryModel(node_feat_dim=4, hidden_dim=64, order=8, seed=seed)

        r_mem = run_memory(f, t, edge_index, s9_build_sequences, mem_model,
                           split_seed=seed, epochs=epochs)
        print(f"  memory    : held-out={r_mem['held_out_acc']:.4f}  "
              f"final-epoch={r_mem['final_epoch_test_acc']:.4f}  "
              f"(val={r_mem['val_acc_at_selection']:.4f} @ep{r_mem['selected_epoch']})")

        # --- PERCEPTION ---
        f, t, _ = s9_generate_perception_data(num_nodes, samples, seed=2000 + seed)

        def perc_model():
            torch.manual_seed(seed)
            return S9_PerceptionModel(node_feat_dim=4, hidden_dim=64, seed=seed)

        r_perc = run_perception(f, t, edge_index, s9_build_static, perc_model,
                                split_seed=seed, epochs=epochs)
        print(f"  perception: held-out={r_perc['held_out_acc']:.4f}  "
              f"final-epoch={r_perc['final_epoch_test_acc']:.4f}  "
              f"(val={r_perc['val_acc_at_selection']:.4f} @ep{r_perc['selected_epoch']})")

        # --- REASONING (delay 5 and 10) ---
        r_reason = {}
        for delay, lmu_order in [(5, 8), (10, 16)]:
            f, t, _ = s9_generate_reasoning_data(num_nodes, samples, delay, seed=3000 + seed)

            def reason_model(delay=delay, lmu_order=lmu_order):
                torch.manual_seed(seed)
                return S9_HierarchicalXORModel(node_feat_dim=4, hidden_dim=64,
                                               lmu_order=lmu_order, seed=seed)

            rr = run_reasoning(f, t, edge_index, s9_build_sequences, reason_model,
                               split_seed=seed, epochs=epochs)
            r_reason[f'delay{delay}'] = rr
            print(f"  reasoning d{delay}: held-out={rr['held_out_acc']:.4f}  "
                  f"final-epoch={rr['final_epoch_test_acc']:.4f}  "
                  f"(val={rr['val_acc_at_selection']:.4f} @ep{rr['selected_epoch']})")

        # --- ADAPTATION ---
        fA, tA, fB, tB, _ = s9_generate_adaptation_data(
            num_nodes, samples, delay_steps, seed=4000 + seed)

        def adapt_model():
            torch.manual_seed(seed)
            return S9_ContextGatedAdaptation(node_feat_dim=4, hidden_dim=64,
                                             order=8, seed=seed)

        r_adapt = run_adaptation(fA, tA, fB, tB, edge_index, s9_build_sequences,
                                 adapt_model, split_seed=seed, epochs=epochs)
        print(f"  adaptation: A={r_adapt['phase_A_held_out']:.4f}  "
              f"B={r_adapt['phase_B_held_out']:.4f}  "
              f"retention={r_adapt['phase_A_retention_after_B']:.4f}")

        per_seed.append({
            'seed': seed,
            'memory': r_mem, 'perception': r_perc,
            'reasoning': r_reason, 'adaptation': r_adapt,
            'seconds': time.time() - t0,
        })
        print(f"  ({per_seed[-1]['seconds']:.1f}s)")
        # Incremental save: a stalled or killed run must not lose completed seeds.
        results['per_seed'] = list(per_seed)
        results['seeds'] = list(seeds)
        results['summary'] = summarise(per_seed)
        with open(os.path.join(RESULTS_DIR, 'stage13b_real_connectome_proper_splits.json'), 'w') as f:
            json.dump(results, f, indent=2)

    results['per_seed'] = per_seed
    results['seeds'] = list(seeds)
    results['protocol'] = {
        'split': 'stratified 60/20/20',
        'selection': 'best epoch by validation accuracy',
        'test_usage': 'evaluated exactly once per capacity, on the selected checkpoint',
        'samples': samples, 'epochs': epochs, 'nodes': num_nodes, 'delay': delay_steps,
        'dataset': 'ds007739-main sub-02 DWI connectome',
    }
    results['summary'] = summarise(per_seed)
    return results


def summarise(per_seed):
    """Aggregate held-out metrics across seeds with 95% CIs."""
    out = {}

    def agg(values):
        m, h, sd = ci95(values)
        return {'mean': m, 'ci95_halfwidth': h, 'std': sd,
                'values': [float(v) for v in values]}

    out['memory'] = agg([s['memory']['held_out_acc'] for s in per_seed])
    out['memory']['final_epoch'] = agg([s['memory']['final_epoch_test_acc'] for s in per_seed])
    out['perception'] = agg([s['perception']['held_out_acc'] for s in per_seed])
    out['perception']['final_epoch'] = agg([s['perception']['final_epoch_test_acc'] for s in per_seed])

    # reasoning: delay 5 (synthetic) or both delays (real) -> take delay5 as primary
    def reasoning_key(s):
        r = s['reasoning']
        return r if 'held_out_acc' in r else r['delay5']
    out['reasoning'] = agg([reasoning_key(s)['held_out_acc'] for s in per_seed])
    out['reasoning']['final_epoch'] = agg([reasoning_key(s)['final_epoch_test_acc'] for s in per_seed])

    out['adaptation_phase_A'] = agg([s['adaptation']['phase_A_held_out'] for s in per_seed])
    out['adaptation_phase_B'] = agg([s['adaptation']['phase_B_held_out'] for s in per_seed])
    out['adaptation_retention'] = agg([s['adaptation']['phase_A_retention_after_B'] for s in per_seed])
    return out


# ============================================================
# Stage 7-C memory/perception model definitions (verbatim from stage7c)
# ============================================================
class _S7C_MemoryModel(nn.Module):
    """Identical to the inline MemoryModel in stage7c_cognitive_benchmark_hierarchical.py."""

    def __init__(self, seed=42):
        super().__init__()
        self.gnn = S7C_GNNEncoder(4, 64, seed=seed)
        self.lmu = S7C_LMUCell(64, 64, order=8, seed=seed)
        self.readout = nn.Linear(64, 2)

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, 8, device=next(self.parameters()).device)

    def forward(self, graph_list, memory=None):
        if memory is None:
            memory = self.init_memory(graph_list[0].node_features.size(0))
        lmu_output = None
        for g in graph_list:
            gr = self.gnn(g.node_features, g.edge_index)
            memory, lmu_output = self.lmu(gr, memory)
        return type('O', (), {'predictions': self.readout(lmu_output), 'memory': memory})()


class _S7C_PerceptionModel(nn.Module):
    """Identical to the inline PerceptionModel in stage7c_cognitive_benchmark_hierarchical.py."""

    def __init__(self, seed=42):
        super().__init__()
        self.gnn = S7C_GNNEncoder(4, 64, seed=seed)
        self.readout = nn.Linear(64, 2)

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, 8, device=next(self.parameters()).device)

    def forward(self, graph_list, memory=None):
        g = graph_list[0]
        gr = self.gnn(g.node_features, g.edge_index)
        return type('O', (), {'predictions': self.readout(gr), 'memory': memory})()


# ============================================================
# Reporting
# ============================================================
def print_summary(title, results):
    s = results.get('summary', {})
    if not s:
        return
    print()
    print("=" * 74)
    print(title)
    print("=" * 74)
    print(f"  {'Capacity':<26} {'Held-out (95% CI)':<24} {'Final-epoch':<14} Chance")
    print("  " + "-" * 74)

    rows = [
        ('Memory', s['memory'], 0.5),
        ('Perception', s['perception'], 0.5),
        ('Reasoning (delay 5)', s['reasoning'], 0.5),
        ('Adaptation phase A', s['adaptation_phase_A'], 0.5),
        ('Adaptation phase B', s['adaptation_phase_B'], 0.5),
        ('Adaptation retention', s['adaptation_retention'], 0.5),
    ]
    for name, agg, chance in rows:
        held = f"{agg['mean']:.4f} +/- {agg['ci95_halfwidth']:.4f}"
        fin = f"{agg['final_epoch']['mean']:.4f}" if 'final_epoch' in agg else '-'
        flag = '' if agg['mean'] > chance else '   <-- AT/BELOW CHANCE'
        print(f"  {name:<26} {held:<24} {fin:<14} {chance}{flag}")
    print("=" * 74)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', choices=['synthetic', 'real', 'both'], default='both')
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--samples', type=int, default=240)
    ap.add_argument('--epochs', type=int, default=30)
    ap.add_argument('--pilot', action='store_true',
                    help='tiny run for timing: 1 seed, 40 samples, 8 epochs')
    args = ap.parse_args()

    if args.pilot:
        args.seeds, args.samples, args.epochs = 1, 40, 8

    seeds = list(range(42, 42 + args.seeds))
    all_results = {}

    if args.stage in ('synthetic', 'both'):
        res = run_synthetic(seeds, args.samples, args.epochs)
        all_results['synthetic'] = res
        print_summary("STAGE 13A SUMMARY — SYNTHETIC, HELD-OUT TEST ACCURACY", res)
        path = os.path.join(RESULTS_DIR, 'stage13a_synthetic_proper_splits.json')
        with open(path, 'w') as f:
            json.dump(res, f, indent=2)
        print(f"  Saved: {path}")

    if args.stage in ('real', 'both'):
        res = run_real(seeds, args.samples, args.epochs)
        all_results['real'] = res
        print_summary("STAGE 13B SUMMARY — REAL CONNECTOME, HELD-OUT TEST ACCURACY", res)
        path = os.path.join(RESULTS_DIR, 'stage13b_real_connectome_proper_splits.json')
        with open(path, 'w') as f:
            json.dump(res, f, indent=2)
        print(f"  Saved: {path}")

    return all_results


if __name__ == '__main__':
    main()
