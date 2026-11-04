"""
DIAGNOSTIC: Why do two architecturally different models agree on 26/30 cells?

Observed: the modular (Stage 13-A) and unified (Stage 13-D) architectures
produce IDENTICAL held-out accuracy on memory (5/5 seeds), adaptation (5/5),
perception (4/5) and reasoning (4/5) - 26 of 30 cells.

With 40 test samples per seed, accuracy is quantised to 1/40 = 0.025. Two
independent models agreeing on 26/30 quantised cells is not a coincidence.
Either (a) they make the same predictions, or (b) the benchmark is degenerate -
e.g. the graph representation cannot distinguish the label-carrying variable
at all, so every model converges to the same trivial solution.

This script tests both.

Checks:
  1. Class balance of each capacity's data and of the stratified splits.
     A constant predictor's accuracy is the majority-class fraction.
  2. Is the GNN graph representation actually informative about the label?
     - variance of the representation across samples
     - how much of that variance the label explains (eta-squared)
     - accuracy of the BEST POSSIBLE linear probe on that representation
  3. Does the ring's dihedral symmetry erase the cue's half-position?
     - measure cosine similarity between representations of samples whose
       cue is in the left half vs the right half
     - measure whether a linear probe can recover the cue node's index
  4. Do the two trained architectures make the SAME per-sample predictions?

Run:  python -u prototypes/diagnose_architecture_agreement.py
"""

import os
import sys
import numpy as np
import torch
import torch.nn as nn

torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from stage7c_cognitive_benchmark_hierarchical import (
    GNNEncoder as S7C_GNNEncoder,
    generate_memory_data,
    generate_perception_data,
    generate_reasoning_data,
    generate_adaptation_data,
    build_graph_lists_from_sequences,
)
from stage13_proper_splits import stratified_split, _S7C_MemoryModel
from stage8_unified_architecture import UnifiedNeuralArchitecture


def eta_squared(rep, labels):
    """Fraction of representation variance explained by the label."""
    rep = rep.detach().numpy()
    labels = np.asarray(labels)
    grand = rep.mean(axis=0)
    ss_total = ((rep - grand) ** 2).sum()
    ss_between = 0.0
    for c in np.unique(labels):
        sub = rep[labels == c]
        ss_between += len(sub) * ((sub.mean(axis=0) - grand) ** 2).sum()
    return float(ss_between / max(ss_total, 1e-12))


def linear_probe_acc(rep, labels, seed=0):
    """Best-achievable accuracy of a linear probe (logistic regression)."""
    from sklearn.linear_model import LogisticRegression
    rep = rep.detach().numpy()
    labels = np.asarray(labels)
    tr, va, te = stratified_split(labels, seed=seed)
    clf = LogisticRegression(max_iter=2000, C=1.0)
    clf.fit(rep[tr], labels[tr])
    return float(clf.score(rep[te], labels[te]))


def best_constant_acc(labels, seed=0):
    tr, va, te = stratified_split(labels, seed=seed)
    counts = np.bincount(np.asarray(labels)[te])
    return float(counts.max() / len(te))


def gnn_representation(model, graph_lists):
    """Mean-pooled GNN output for each sample (pre-LMU, pre-readout).

    Accepts either a bare GNNEncoder or a wrapper exposing .gnn.
    """
    enc = model.gnn if hasattr(model, 'gnn') else model
    reps = []
    with torch.no_grad():
        for gl in graph_lists:
            g = gl[0]
            reps.append(enc(g.node_features, g.edge_index))
    return torch.cat(reps, dim=0)


def main():
    print("=" * 78)
    print("DIAGNOSTIC: WHY DO THE TWO ARCHITECTURES AGREE ON 26/30 CELLS?")
    print("=" * 78)

    seed = 42
    num_nodes, delay_steps, n_samples = 30, 5, 200

    # ------------------------------------------------------------------
    # 1. Memory task: what carries the label?
    # ------------------------------------------------------------------
    print("\n### MEMORY TASK (label = cue node in left half of ring)")
    feat, tgt, A = generate_memory_data(num_nodes, n_samples, delay_steps, seed=1000 + seed)
    edge_index = A.nonzero().t().contiguous()
    gl = build_graph_lists_from_sequences(feat, edge_index)

    tr, va, te = stratified_split(tgt, seed=seed)
    print(f"  labels: {tgt.shape[0]} samples, class counts "
          f"{np.bincount(tgt.numpy().tolist()).tolist()}")
    print(f"  split sizes: train={len(tr)} val={len(va)} test={len(te)}")
    print(f"  test class counts: {np.bincount(tgt.numpy()[te]).tolist()}")
    print(f"  best CONSTANT predictor accuracy on test: {best_constant_acc(tgt, seed):.4f}")

    # which node is the cue? (x[:,0,0] == 2.0 marks the cue node)
    # NOTE: feat is (samples, timesteps, nodes, features) -> cue node is the
    # argmax over NODES of feature channel 0 at timestep 0.
    cue_node = torch.argmax(feat[:, 0, :, 0], dim=1)
    half = num_nodes // 2
    print(f"  cue node: min={cue_node.min().item()} max={cue_node.max().item()} "
          f"half={half}  label agrees with (cue<half): "
          f"{bool(((cue_node < half).long() == tgt).all())}")

    # ------------------------------------------------------------------
    # 2. Is the GNN representation informative about the label?
    # ------------------------------------------------------------------
    print("\n### IS THE GNN GRAPH REPRESENTATION INFORMATIVE ABOUT THE LABEL?")
    torch.manual_seed(seed)
    enc = S7C_GNNEncoder(4, 64, seed=seed)
    rep = gnn_representation(enc, gl)

    print(f"  representation shape: {tuple(rep.shape)}")
    print(f"  variance across samples (mean over dims): {rep.var(dim=0).mean().item():.6e}")
    print(f"  eta^2 of label on representation: {eta_squared(rep, tgt):.6f}")
    print(f"  linear-probe accuracy on held-out: {linear_probe_acc(rep, tgt, seed):.4f}")

    # ------------------------------------------------------------------
    # 3. Does the ring symmetry erase the cue's half-position?
    # ------------------------------------------------------------------
    print("\n### DOES THE MEAN-POOLED RING ENCODER PRESERVE CUE POSITION?")
    left = cue_node < half
    rl = rep[left]
    rr = rep[~left]
    # cosine similarity between the class-conditional means
    cos = nn.functional.cosine_similarity(rl.mean(0, keepdim=True),
                                          rr.mean(0, keepdim=True)).item()
    print(f"  cos(left-half mean, right-half mean) = {cos:.6f}  "
          f"(1.0 = the two halves look identical to the encoder)")

    # can a linear probe recover the cue node INDEX from the representation?
    idx_acc = linear_probe_acc(rep, cue_node.numpy(), seed=seed)
    print(f"  linear-probe accuracy recovering the CUE NODE INDEX: {idx_acc:.4f} "
          f"(chance = {1.0/num_nodes:.4f})")

    # per-sample representation collapse: are reps nearly identical across cues?
    reps_norm = nn.functional.normalize(rep, dim=1)
    sim = reps_norm @ reps_norm.T
    off = sim[~torch.eye(len(sim), dtype=torch.bool)]
    print(f"  mean pairwise cosine similarity between different samples: "
          f"{off.mean().item():.6f}")

    # ------------------------------------------------------------------
    # 4. Do the two trained architectures make the same predictions?
    # ------------------------------------------------------------------
    print("\n### DO THE TWO TRAINED ARCHITECTURES MAKE THE SAME PREDICTIONS?")
    print("  (training both on seed 42 memory, then comparing test predictions)")

    def train_and_predict(model, train_gl, train_t, val_gl, val_t, test_gl,
                          epochs=25, lr=1e-3):
        crit = nn.CrossEntropyLoss()
        opt = torch.optim.Adam(model.parameters(), lr=lr)
        best_val, best_state = -1.0, None
        for ep in range(epochs):
            model.train()
            for g, t in zip(train_gl, train_t):
                out = model(g)
                loss = crit(out.predictions, t.unsqueeze(0))
                opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
            model.eval()
            correct = 0
            with torch.no_grad():
                for g, t in zip(val_gl, val_t):
                    p = model(g).predictions.argmax(dim=1)
                    correct += int((p == t.unsqueeze(0)).float().mean().item())
            va = correct / len(val_gl)
            if va > best_val:
                best_val = va
                best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        model.load_state_dict(best_state)
        model.eval()
        preds = []
        with torch.no_grad():
            for g in test_gl:
                preds.append(int(model(g).predictions.argmax(dim=1).item()))
        return np.array(preds)

    # modular memory model
    torch.manual_seed(seed)
    mm = _S7C_MemoryModel(seed=seed)
    p_mod = train_and_predict(mm, [gl[i] for i in tr], tgt[tr],
                              [gl[i] for i in va], tgt[va], [gl[i] for i in te])

    # unified architecture, same data + same split
    torch.manual_seed(seed)
    um = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64, order=8,
                                   num_classes=2, seed=seed)

    def unified_forward(g):
        bs = g[0].node_features.size(0)
        dev = g[0].node_features.device
        mem = torch.zeros(bs, um.order, device=dev)
        silif_mem = torch.zeros(bs, um.hidden_dim, device=dev)
        silif_spike = torch.zeros(bs, um.hidden_dim, device=dev)
        out = um(g, mem, silif_mem, silif_spike)
        return type('O', (), {'predictions': out.predictions})()

    class Wrap(nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m
        def forward(self, g):
            return unified_forward(g)

    p_uni = train_and_predict(Wrap(um), [gl[i] for i in tr], tgt[tr],
                              [gl[i] for i in va], tgt[va], [gl[i] for i in te])

    y_te = tgt.numpy()[te]
    agree = (p_mod == p_uni).mean()
    print(f"  modular test acc  : {(p_mod == y_te).mean():.4f}")
    print(f"  unified test acc  : {(p_uni == y_te).mean():.4f}")
    print(f"  PER-SAMPLE PREDICTION AGREEMENT: {agree:.4f} "
          f"({int((p_mod == p_uni).sum())}/{len(p_mod)} samples)")
    print(f"  modular predicts class {int(np.bincount(p_mod).argmax())} on "
          f"{int(np.bincount(p_mod).max())}/{len(p_mod)} samples")
    print(f"  unified predicts class {int(np.bincount(p_uni).argmax())} on "
          f"{int(np.bincount(p_uni).max())}/{len(p_uni)} samples")

    print("\n" + "=" * 78)
    print("INTERPRETATION")
    print("=" * 78)
    if agree > 0.95:
        print("  The two architectures make IDENTICAL predictions on essentially every")
        print("  test sample. They are not two models that happen to score the same -")
        print("  they are the SAME predictor. The benchmark is measuring a property of")
        print("  the data/representation, not of the architecture.")
    print("=" * 78)


if __name__ == '__main__':
    main()
