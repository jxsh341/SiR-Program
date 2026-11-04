"""
PROBE: Is the MEMORY task's label recoverable from the architecture's
representation at all?

The memory task: a cue node is marked (feature channel 0 = 2.0); the label is
whether that cue node lies in the LEFT half of a ring graph (node index < 15).

The GNN encoder used by BOTH Stage 7-C (modular) and Stage 8 (unified) does:

    h = relu(W_in(x))
    ... one round of message passing over the ring edges ...
    h = h + agg
    return h.mean(dim=1)          # <-- MEAN POOL over nodes

Mean pooling over the nodes of a RING is rotation-invariant: rotating the
cue from node i to node (i+k) mod N produces a graph that is isomorphic to
the original under a rotation, and the pooled representation is invariant to
it. A rotation by N/2 maps a left-half cue to a right-half cue. So the label
"which half" is not a function of the pooled representation AT ALL.

If that holds, no model with this encoder can beat the majority-class
baseline on this task, and the observed held-out memory accuracy
(0.5350 +/- 0.0416) being EXACTLY the majority-class baseline on 5/5 seeds
is not a coincidence - it is the task being unsolvable by construction.

This script tests the claim directly, with no training:
  1. Rotate the cue node by N/2 and check whether the representation changes.
  2. Linear-probe the label from the representation.
  3. Linear-probe the cue node index from the representation.
  4. Compare against the same probes on a representation that does NOT pool
     (per-node features), to show what pooling destroys.
  5. Repeat the rotation test for the PERCEPTION task (whose label IS
     permutation-invariant) to show the contrast.

Run:  python -u prototypes/probe_memory_task_identifiability.py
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
    GNNEncoder, generate_memory_data, generate_perception_data,
    make_ring_adjacency,
)
from stage13_proper_splits import stratified_split


def probe_acc(features, labels, seed=0):
    """Logistic-regression probe accuracy on a held-out split."""
    from sklearn.linear_model import LogisticRegression
    features = np.asarray(features, dtype=np.float64)
    labels = np.asarray(labels)
    tr, va, te = stratified_split(labels, seed=seed)
    clf = LogisticRegression(max_iter=3000)
    clf.fit(features[tr], labels[tr])
    return float(clf.score(features[te], labels[te]))


def rotate_cue(feat, k):
    """Return the sample with its node indices cyclically shifted by k.

    feat: (..., T, N, 4) or (T, N, 4). The cue is marked by channel 0 == 2.0
    at t=0. A cyclic shift of node indices keeps the ring's edge set valid
    (the ring is invariant under rotation), so the shifted sample is the
    original graph rotated - an isomorphic graph with the cue moved.
    """
    N = feat.shape[-2]
    perm = torch.roll(torch.arange(N), shifts=k)      # new index i <- old i-k
    return feat[..., perm, :].clone()


def main():
    print("=" * 80)
    print("PROBE: IS THE MEMORY LABEL RECOVERABLE FROM THE MEAN-POOLED RING GNN?")
    print("=" * 80)

    num_nodes, delay_steps, n_samples = 30, 5, 200
    seed = 42
    torch.manual_seed(seed)
    enc = GNNEncoder(4, 64, seed=seed)
    enc.eval()

    # ------------------------------------------------------------------
    print("\n### 1. ROTATION INVARIANCE OF THE MEAN-POOLED ENCODER")
    feat, tgt, A = generate_memory_data(num_nodes, n_samples, delay_steps,
                                        seed=1000 + seed)
    edge_index = A.nonzero().t().contiguous()
    half = num_nodes // 2

    # take samples and their half-rotated versions
    idx = torch.arange(min(60, n_samples))
    base = feat[idx]
    rot = rotate_cue(base, half)        # rotate cue by N/2 -> flips the label

    with torch.no_grad():
        rep_base = enc(base[:, 0], edge_index)
        rep_rot = enc(rot[:, 0], edge_index)

    diff = (rep_base - rep_rot).abs().max().item()
    rel = diff / max(rep_base.abs().max().item(), 1e-12)
    print(f"  max |repr(cue at i) - repr(cue at i+{half})| = {diff:.3e}")
    print(f"  relative to repr scale: {rel:.3e}")
    print(f"  -> mean-pooled ring encoder is rotation-invariant: "
          f"{'YES' if rel < 1e-5 else 'NO'}")

    # and the label really does flip
    cue_base = torch.argmax(base[:, 0, :, 0], dim=1)
    cue_rot = torch.argmax(rot[:, 0, :, 0], dim=1)
    lab_base = (cue_base < half).long()
    lab_rot = (cue_rot < half).long()
    flipped = (lab_base != lab_rot).float().mean().item()
    print(f"  fraction of samples whose LABEL flips under that rotation: "
          f"{flipped:.3f}")
    print(f"  -> the rotation maps the task's label to its opposite: "
          f"{'YES' if flipped > 0.95 else 'NO'}")

    # ------------------------------------------------------------------
    print("\n### 2. LINEAR PROBES ON THE POOLED REPRESENTATION")
    with torch.no_grad():
        reps = []
        for i in range(n_samples):
            g = feat[i]
            reps.append(enc(g[0].unsqueeze(0), edge_index))
        reps = torch.cat(reps, dim=0)
    cue_node = torch.argmax(feat[:, 0, :, 0], dim=1)
    lab = (cue_node < half).long()

    print(f"  probe LABEL (which half) from pooled repr : "
          f"{probe_acc(reps.numpy(), lab.numpy()):.4f}   (chance 0.5000)")
    print(f"  probe CUE NODE INDEX from pooled repr     : "
          f"{probe_acc(reps.numpy(), cue_node.numpy()):.4f}   "
          f"(chance {1.0/num_nodes:.4f})")

    # ------------------------------------------------------------------
    print("\n### 3. THE SAME PROBE ON THE UN-POOLED PER-NODE FEATURES")
    # Use the raw one-hot cue channel per node: does ANY linear read of the
    # node set recover the label? (A linear probe on the node-permutation-
    # invariant statistic cannot; one on the raw matrix can.)
    cue_onehot = torch.zeros(n_samples, num_nodes)
    cue_onehot[torch.arange(n_samples), cue_node] = 1.0
    print(f"  probe LABEL from raw per-node cue one-hot  : "
          f"{probe_acc(cue_onehot.numpy(), lab.numpy()):.4f}   (chance 0.5000)")
    print("  (a linear probe CAN read the raw node set, but the architecture's")
    print("   mean pooling destroys exactly this information before the readout)")

    # ------------------------------------------------------------------
    print("\n### 4. CONTRAST: THE PERCEPTION TASK")
    # Perception's label is "hub vs uniform" - permutation-invariant, so the
    # pooled encoder CAN represent it. This is why perception is the one
    # capacity that holds up.
    f_p, t_p, A_p = generate_perception_data(num_nodes, n_samples, seed=2000 + seed)
    edge_p = A_p.nonzero().t().contiguous()
    with torch.no_grad():
        rp = torch.cat([enc(f_p[i].unsqueeze(0), edge_p) for i in range(len(f_p))],
                       dim=0)
    print(f"  perception label class counts: {np.bincount(t_p.numpy().tolist()).tolist()}")
    print(f"  probe PERCEPTION label from pooled repr: "
          f"{probe_acc(rp.numpy(), t_p.numpy()):.4f}   (chance 0.5000)")
    print("  -> a permutation-invariant label IS recoverable from a")
    print("     permutation-invariant pooled representation.")

    # ------------------------------------------------------------------
    print("\n### 5. SUMMARY")
    print("=" * 80)
    print("  The memory task's label (which half of the ring the cue occupies)")
    print("  is NOT rotation-invariant, but the encoder's mean pooling over a")
    print("  ring IS. The label is therefore not a function of the")
    print("  representation the model sees, and no amount of training can")
    print("  recover it. The observed held-out memory accuracy equals the")
    print("  majority-class baseline on 5/5 seeds because the model IS the")
    print("  majority-class predictor - not because it failed to learn, but")
    print("  because the task admits no solution in this architecture.")
    print("=" * 80)


if __name__ == '__main__':
    main()
