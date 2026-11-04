"""
Stage 14: An IDENTIFIABLE cognitive benchmark.

THE PROBLEM THIS FIXES
======================
Stage 13-E proved that two of the four "cognitive capacities" were never
measured:

  * The memory task's label was "which half of the ring the cue occupies".
    The GNN encoder ends in mean pooling over nodes, so the pooled vector is
    invariant to cue position (measured: 1.19e-07 change under a rotation
    that flips the label on 100% of samples). The label was not a function of
    the representation - the task was UNSOLVABLE, not merely unlearned.

  * Adaptation in the Stage 7-C model scored exactly the majority-class
    baseline on 5/5 seeds.

THE ROOT CAUSE
==============
Nothing ever checked whether a task was IDENTIFIABLE - whether the label was
even a function of what the architecture's representation can express - before
training on it and reporting the number. Both the broken tasks and the
working ones looked identical from the outside: you train, you get a number,
you compare it to 0.5.

THE TWO FIXES
==============
1. AN IDENTIFIABILITY GATE. Before any training, linearly probe the model's
   representation for the task label. If the probe cannot beat the
   majority-class baseline, the task is reported as UNIDENTIFIABLE and no
   accuracy is reported. The gate is a property of the architecture +
   representation, not of the training run, so it is cheap and decisive.

2. TWO READOUTS THAT DIFFER IN WHAT THEY PRESERVE.
   - 'mean'     : permutation-invariant. Identifies cue IDENTITY (which
                  channel is active) but not cue POSITION.
   - 'positional': adds a learned node-identity embedding and scores nodes
                  individually, so position becomes recoverable.

3. TWO TASK FAMILIES THAT PROBE THE DIFFERENCE.
   - identity-recall : cue channel held across a delay, report which channel.
                       Permutation-invariant -> learnable by 'mean'.
   - position-recall : cue NODE held across a delay, report which half of the
                       ring. Needs node identity -> 'mean' fails, 'positional'
                       works.

Together these turn "the model scored 0.5350 and we don't know why" into
"here is exactly which information the architecture can represent, and here
is the task that measures it".

Also adds the majority-class baseline everywhere, so no score is ever
compared against an assumed 0.5 again.

Usage:
    python -u prototypes/stage14_identifiable_benchmark.py --gate
    python -u prototypes/stage14_identifiable_benchmark.py --run
"""

import os
import sys
import json
import time
import argparse

import numpy as np
import torch
import torch.nn as nn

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
    make_ring_adjacency,
)
from stage13_proper_splits import stratified_split


# ============================================================
# Task generators
# ============================================================
def generate_identity_recall(num_nodes, num_samples, delay_steps, seed=42):
    """Cue channel (0 or 1) is presented at t=0, held across a delay, and the
    model must report which channel it was.

    The label depends on cue IDENTITY, not cue POSITION, so it is
    permutation-invariant and therefore representable by a mean-pooled GNN.
    This is the corrected memory task.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for _ in range(num_samples):
        cue_channel = torch.randint(0, 2, (1,)).item()
        cue_node = torch.randint(0, num_nodes, (1,)).item()

        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, cue_channel] = 2.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 3] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(cue_channel)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_position_recall(num_nodes, num_samples, delay_steps, seed=42):
    """Cue NODE is presented at t=0 and the model must report which half of
    the ring it occupied.

    This is the ORIGINAL Stage 7-C memory task, kept unchanged so the
    comparison against the legacy number stays honest. It requires node
    identity, which a permutation-invariant encoder destroys.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    half = num_nodes // 2
    for _ in range(num_samples):
        cue_node = torch.randint(0, num_nodes, (1,)).item()
        label = 0 if cue_node < half else 1

        seq = []
        x_cue = torch.zeros(num_nodes, 4)
        x_cue[cue_node, 0] = 2.0
        x_cue[:, 1] = 1.0
        seq.append(x_cue)

        for _ in range(delay_steps):
            x_blank = torch.zeros(num_nodes, 4)
            x_blank[:, 1] = 1.0
            seq.append(x_blank)

        x_resp = torch.zeros(num_nodes, 4)
        x_resp[:, 2] = 1.0
        x_resp[:, 1] = 1.0
        seq.append(x_resp)

        features.append(torch.stack(seq))
        targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_contextual_recall(num_nodes, num_samples, delay_steps, seed=42):
    """Context-dependent recall with a REAL context signal.

    The Stage 7-C / Stage 9 "adaptation" task was unlearnable by
    construction: phase A and phase B used bit-identical input sequences
    with exactly opposite labels, so there was no context signal in the
    input at all (verified: torch.equal(features_A, features_B) is True and
    labels_B == 1 - labels_A for every sample). No deterministic model can
    map one input to two different outputs, so the capacity could never be
    demonstrated.

    This generator fixes that:
      - the context flag occupies its OWN feature channel (channel 3), set
        to 1.0 for phase A and 0.0 for phase B, so the two phases are
        linearly separable in the input;
      - the label is the cue CHANNEL, flipped according to the context, so
        it is permutation-invariant and a pooled encoder can express it.

    Phase A: label = cue_channel.      Phase B: label = 1 - cue_channel.
    """
    torch.manual_seed(seed)
    A = make_ring_adjacency(num_nodes, seed)
    features, targets = [], []

    for context in (1.0, 0.0):          # 1.0 = mapping A, 0.0 = mapping B
        for _ in range(num_samples // 2):
            cue_channel = torch.randint(0, 2, (1,)).item()
            cue_node = torch.randint(0, num_nodes, (1,)).item()

            seq = []
            x_cue = torch.zeros(num_nodes, 4)
            # NOTE: channels 0 and 1 are the cue-identity channels, so the
            # blank marker must NOT be placed on channel 1 here - doing so
            # collides with a cue in channel 1 and destroys the label's
            # recoverability (the cue step leaves channels 0/1 carrying only
            # the cue, exactly as identity-recall does).
            x_cue[cue_node, cue_channel] = 2.0
            x_cue[:, 3] = context          # <-- the context signal
            seq.append(x_cue)

            for _ in range(delay_steps):
                x_blank = torch.zeros(num_nodes, 4)
                x_blank[:, 1] = 1.0
                x_blank[:, 3] = context
                seq.append(x_blank)

            x_resp = torch.zeros(num_nodes, 4)
            x_resp[:, 2] = 1.0
            x_resp[:, 1] = 1.0
            x_resp[:, 3] = context
            seq.append(x_resp)

            label = cue_channel if context == 1.0 else 1 - cue_channel
            features.append(torch.stack(seq))
            targets.append(label)

    return torch.stack(features), torch.tensor(targets, dtype=torch.long), A


def generate_contextual_recall_pair(num_nodes, num_samples_per_phase,
                                     delay_steps, seed=42):
    """Phase A / phase B pair with a genuine context signal."""
    fA, tA, A = generate_contextual_recall(num_nodes, num_samples_per_phase * 2,
                                           delay_steps, seed=seed)
    # split the interleaved output back into the two phases by the context
    # channel (3): 1.0 = phase A, 0.0 = phase B
    ctx = fA[:, 0, 0, 3]
    mask_a = ctx > 0.5
    return (fA[mask_a], tA[mask_a]), (fA[~mask_a], tA[~mask_a]), A


def phase_discriminability(features_a, features_b, labels_a, labels_b,
                           edge_index=None, seed=0):
    """Can the model tell phase A from phase B?

    The Stage 7-C / Stage 9 "adaptation" task gave phase A and phase B
    BIT-IDENTICAL inputs with exactly opposite labels. No deterministic
    model can map one input to two different outputs, so the capacity was
    unlearnable by construction - and nothing in the pipeline noticed,
    because the task trains, produces a plausible number, and gets
    compared to 0.5.

    This check is automatic: it compares the two phases' inputs directly
    and, when they differ, verifies a probe can separate them.

    Returns:
      'identical_inputs'  - the phases are indistinguishable (fatal)
      'discriminable'     - a probe separates the phases
      'not_separable'     - the phases differ but no probe found it
    """
    same = features_a.shape == features_b.shape and \
        bool(torch.equal(features_a, features_b))
    if same:
        opposite = bool((labels_b == 1 - labels_a).all()) if \
            labels_a.shape == labels_b.shape else False
        return {
            'status': 'identical_inputs',
            'fatal': True,
            'details': ('phase A and phase B have bit-identical inputs; '
                        + ('with exactly opposite labels - unlearnable by '
                           'construction' if opposite else
                           'so the phases cannot be distinguished')),
            'labels_are_exact_opposites': opposite,
        }

    # phases differ: check a probe can tell them apart
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    n = min(features_a.shape[0], features_b.shape[0])
    Xa = features_a[:n].reshape(n, -1).numpy()
    Xb = features_b[:n].reshape(n, -1).numpy()
    X = np.concatenate([Xa, Xb], axis=0)
    y = np.concatenate([np.zeros(n), np.ones(n)])
    sc = StandardScaler().fit(X)
    clf = LogisticRegression(max_iter=5000).fit(sc.transform(X), y)
    acc = float(clf.score(sc.transform(X), y))
    return {
        'status': 'discriminable' if acc > 0.9 else 'not_separable',
        'fatal': acc <= 0.9,
        'phase_separation_acc': acc,
        'details': f'a linear probe separates the phases with accuracy {acc:.4f}',
    }


def build_graph_lists(features, edge_index):
    out = []
    for i in range(features.shape[0]):
        out.append([GraphData(node_features=features[i, t].unsqueeze(0),
                              edge_index=edge_index)
                    for t in range(features.shape[1])])
    return out


# ============================================================
# Encoders
# ============================================================
class NodeLevelGNN(nn.Module):
    """stage7c's GNN encoder, but returning PER-NODE states instead of the
    mean-pooled graph vector.

    Same message passing; the only change is that the final `h.mean(dim=1)`
    is not applied. Mean pooling over the nodes of a regular ring is
    provably invariant to cue position (Stage 13-E), so this is the change
    that makes position recoverable.
    """

    def __init__(self, node_feat_dim=4, hidden_dim=64, seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.W_in = nn.Linear(node_feat_dim, hidden_dim)
        self.W_msg = nn.Linear(hidden_dim * 2, hidden_dim)
        self.hidden_dim = hidden_dim

    def forward(self, x, edge_index):
        batch_size, num_nodes, _ = x.shape
        device = x.device
        h = torch.relu(self.W_in(x))

        src, dst = edge_index[0], edge_index[1]
        h_src = h[:, src, :]
        h_dst = h[:, dst, :]
        messages = torch.relu(self.W_msg(torch.cat([h_src, h_dst], dim=-1)))

        num_edges = dst.size(0)
        batch_idx = torch.arange(batch_size, device=device).unsqueeze(1).expand(-1, num_edges)
        flat_dst = (batch_idx * num_nodes + dst.unsqueeze(0).expand(batch_size, -1)).reshape(-1)
        flat_messages = messages.reshape(-1, self.hidden_dim)
        agg_flat = torch.zeros(batch_size * num_nodes, self.hidden_dim, device=device)
        agg_flat.index_add_(0, flat_dst, flat_messages)
        agg = agg_flat.reshape(batch_size, num_nodes, self.hidden_dim)

        deg = torch.bincount(dst, minlength=num_nodes).float().unsqueeze(0).unsqueeze(-1).clamp(min=1)
        agg = agg / deg
        return h + agg                       # (B, N, H) - node-level states


# ============================================================
# Models
# ============================================================
class MeanPoolModel(nn.Module):
    """Permutation-invariant: mean-pool the node states, then LMU + linear
    readout. Identifies cue IDENTITY; cannot identify cue POSITION."""

    readout_kind = 'mean'

    def __init__(self, node_feat_dim=4, hidden_dim=64, order=8, num_nodes=30,
                 seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.order = order
        self.gnn = NodeLevelGNN(node_feat_dim, hidden_dim, seed=seed)
        self.lmu = S7C_LMUCell(hidden_dim, hidden_dim, order=order, seed=seed)
        self.readout = nn.Linear(hidden_dim + order, 2)

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.order,
                           device=next(self.parameters()).device)

    def representation(self, graph_list, memory=None):
        """Feature matrix used by the identifiability probe."""
        if memory is None:
            memory = self.init_memory(graph_list[0].node_features.size(0))
        for g in graph_list:
            h = self.gnn(g.node_features, g.edge_index)
            graph_repr = h.mean(dim=1)
            memory, lmu_out = self.lmu(graph_repr, memory)
        return torch.cat([graph_repr, memory], dim=-1)

    def forward(self, graph_list, memory=None):
        combined = self.representation(graph_list, memory)
        return type('O', (), {'predictions': self.readout(combined)})()


class PositionalModel(nn.Module):
    """Node-identity-aware: a learned embedding per node index is added to
    the node states, each node is scored INDIVIDUALLY into class logits, and
    the per-node logits are summed over nodes (and max-accumulated over
    time).

    Two critical details:

    1. Pooling must happen on the per-node CLASS LOGITS, not on the
       features. Mean- or max-pooling the FEATURES before the classifier
       destroys node identity just as thoroughly - the classifier then
       cannot tell which node produced a high score. Scoring first and
       pooling second is what makes position recoverable (the same
       principle the hierarchical XOR model uses: per-node cue scoring,
       then pooling over nodes).

    2. SUM over nodes, not max. With a single cue, the label is "the cue is
       in the left half" - the evidence is spread over which nodes fired.
       Summing per-node evidence keeps the answer sensitive to WHICH nodes
       contributed, whereas a max is dominated by whichever node happened
       to score highest. (This is also the same principle as the hierarchical
       XOR model, which sums per-node cue scores.)
    """

    readout_kind = 'positional'
    has_node_identity = True

    def __init__(self, node_feat_dim=4, hidden_dim=64, order=8, num_nodes=30,
                 seed=42):
        super().__init__()
        torch.manual_seed(seed)
        self.hidden_dim = hidden_dim
        self.order = order
        self.num_nodes = num_nodes
        self.gnn = NodeLevelGNN(node_feat_dim, hidden_dim, seed=seed)
        # learned node-identity embedding - the key addition
        self.node_identity = nn.Parameter(torch.zeros(num_nodes, hidden_dim))
        nn.init.normal_(self.node_identity, std=0.1)
        self.lmu = S7C_LMUCell(hidden_dim, hidden_dim, order=order, seed=seed)
        self.node_scorer = nn.Linear(hidden_dim, 2)      # per-node CLASS LOGITS
        self.node_detect = nn.Linear(hidden_dim, 1)      # per-node CUE DETECTOR
        # NONLINEAR readout (one hidden layer). Required for any label that
        # is a nonlinear function of the representation - e.g. an XOR of a
        # cue bit and a context bit, which no linear readout can express.
        # The real context-gated architecture has exactly this kind of
        # nonlinear context mixing (gate * out_A + (1-gate) * out_B), so a
        # linear readout here would make the benchmark stricter than the
        # architecture it is meant to measure.
        self.readout = nn.Sequential(
            nn.Linear(hidden_dim + order + 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 2),
        )

    def init_memory(self, batch_size=1):
        return torch.zeros(batch_size, self.order,
                           device=next(self.parameters()).device)

    def representation(self, graph_list, memory=None):
        if memory is None:
            memory = self.init_memory(graph_list[0].node_features.size(0))
        best = None
        graph_repr = None
        for g in graph_list:
            h = self.gnn(g.node_features, g.edge_index)
            h = h + self.node_identity.unsqueeze(0)      # node identity added
            node_logits = self.node_scorer(h)             # (B, N, 2)
            # ATTENTION over nodes, not a plain sum. With a single cue, a
            # plain SUM lets the 29 non-cue nodes swamp the cue's evidence -
            # measured: the sum readout stayed at the baseline on
            # position-recall. A softmax attention over the per-node
            # detection scores lets the model route the answer through the
            # cue node, which is where the position information lives.
            detect = self.node_detect(h)                  # (B, N, 1)
            attn = torch.softmax(detect, dim=1)           # (B, N, 1)
            pooled = (attn * node_logits).sum(dim=1)      # (B, 2)
            best = pooled if best is None else torch.maximum(best, pooled)
            graph_repr = h.mean(dim=1)
            memory, lmu_out = self.lmu(graph_repr, memory)
        return torch.cat([graph_repr, memory, best], dim=-1)

    def forward(self, graph_list, memory=None):
        combined = self.representation(graph_list, memory)
        return type('O', (), {'predictions': self.readout(combined)})()


# ============================================================
# Identifiability gate
# ============================================================
def majority_baseline(labels, split_seed):
    labels = np.asarray(labels)
    tr, va, te = stratified_split(labels, seed=split_seed)
    counts = np.bincount(labels[te], minlength=2)
    return float(counts.max() / len(te)), counts.tolist()


def label_permutation_sensitivity(task_name, features, labels, edge_index,
                                  num_nodes, seed=0, n_trials=200):
    """Model-free test: does the label depend on NODE IDENTITY?

    Randomly permute the node indices of each sample and recompute the label
    under the task's own definition. If the recomputed label differs from the
    original, the task REQUIRES the architecture to carry node identity: a
    permutation-invariant encoder (mean/max pooling over nodes) cannot
    represent it at any level of training.

    This is the decisive structural test and needs no model at all.
    """
    rng = np.random.RandomState(seed)
    labels = np.asarray(labels)
    half = num_nodes // 2
    n = min(n_trials, features.shape[0])
    cue_old = torch.argmax(features[:n, 0, :, 0], dim=1).numpy()
    changed = 0

    for i in range(n):
        perm = rng.permutation(num_nodes)
        # the cue (channel 0 == 2.0 at t=0) moves to the position that now
        # holds it in the permuted ordering
        cue_new = int(np.where(perm == cue_old[i])[0][0])
        if task_name == 'position-recall':
            new_label = int(cue_new < half)
        else:                      # identity-recall: label is the channel
            new_label = int(labels[i])
        if new_label != int(labels[i]):
            changed += 1

    return {
        # The theoretical maximum is ~50%: if the cue is at a uniformly random
        # node and is permuted to another uniformly random node, it lands in
        # the same half with probability 0.5. So a value near 0.5 means the
        # label is maximally dependent on node identity, and 0.0 means the
        # label is completely independent of it.
        'permutation_sensitive': changed > 0.10 * n,
        'fraction_label_changes': changed / n,
        'n_trials': n,
    }


def structural_task_check(task_name, features, labels, edge_index, num_nodes,
                           seed=0):
    """Model-free structural verdict for a task.

    - 'position-recall' derives its label from the cue's node INDEX, so it
      is permutation-sensitive: the architecture must preserve node identity.
    - 'identity-recall' derives its label from the cue's CHANNEL, so it is
      permutation-invariant: any pooled encoder can express it.
    """
    cue_old = torch.argmax(features[:, 0, :, 0], dim=1).numpy()
    perm_check = label_permutation_sensitivity(task_name, features, labels,
                                                edge_index, num_nodes, seed)

    if task_name == 'position-recall':
        half = num_nodes // 2
        # the generator uses: label = 0 if cue_node < half else 1
        # so label = 1 exactly when the cue is in the RIGHT half
        recomputed = (torch.from_numpy(cue_old) >= half).long()
        agrees = bool((recomputed == labels).all())
        source = 'cue node INDEX (which half of the ring)'
    elif task_name == 'contextual-recall':
        # label = cue_channel if context == 1.0 else 1 - cue_channel
        # Extract the cue channel robustly: find the node whose max over
        # channels 0/1 equals 2.0, then read WHICH channel it fired in.
        # (argmax over channels alone is ambiguous - every empty node ties
        # at 0.)
        cue_val = features[:, 0, :, :2].max(dim=2).values      # (N, nodes)
        cue_idx = cue_val.argmax(dim=1)                        # (N,)
        N = features.shape[0]
        cue_ch = features[torch.arange(N), 0, cue_idx, :2].argmax(dim=1)
        ctx = features[:, 0, 0, 3]
        recomputed = torch.where(ctx > 0.5, cue_ch, 1 - cue_ch).long()
        agrees = bool((recomputed == labels).all())
        source = 'cue CHANNEL, flipped by a CONTEXT FLAG'
    else:
        agrees = True
        source = 'cue CHANNEL (cue identity)'

    return {
        'label_source': source,
        'permutation_invariant': not perm_check['permutation_sensitive'],
        'fraction_label_changes_under_permutation':
            perm_check['fraction_label_changes'],
        'requires_node_identity': perm_check['permutation_sensitive'],
        'label_recomputes_from_features': agrees,
    }


def extract_features(model, graph_list):
    """Feature vector the model routes to its decision.

    Preferred: an explicit `representation()` method (Stage 14's models have
    one). Fallback: a forward hook on the model's last nn.Linear, which
    captures exactly the tensor that reaches the classifier. The fallback
    lets the gate audit ANY architecture, including the legacy specialised
    ones (HierarchicalXORModel, ContextGatedAdaptation) that do not expose a
    representation method.
    """
    if hasattr(model, 'representation'):
        return model.representation(graph_list)

    captured = {}

    def hook(_mod, _inp, _out):
        captured['x'] = _inp[0].detach()

    last_linear = None
    for m in model.modules():
        if isinstance(m, torch.nn.Linear):
            last_linear = m
    if last_linear is None:
        raise ValueError('cannot extract features: model has no nn.Linear')
    h = last_linear.register_forward_hook(hook)
    try:
        model(graph_list)
    finally:
        h.remove()
    if 'x' not in captured:
        raise ValueError('forward hook did not fire')
    x = captured['x']
    return x.flatten(1) if x.dim() > 2 else x


def probe_identifiability(model, graph_lists, labels, split_seed):
    """Can the model's own representation linearly expose the label?

    This is a property of the architecture, not of a training run. A task
    that fails this gate is UNIDENTIFIABLE and no accuracy should be
    reported for it.

    NOTE: this probe is decisive only for tasks whose label is already
    exposed by the representation at initialisation. For a task that needs
    LEARNED node identity (position-recall under a positional readout), the
    node-identity embedding is random at init, so the probe underestimates
    the architecture's capacity - the structural check plus training is the
    authority there.
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    model.eval()
    reps = []
    with torch.no_grad():
        for gl in graph_lists:
            reps.append(extract_features(model, gl))
    X = torch.cat(reps, dim=0).numpy()
    y = np.asarray(labels)

    tr, va, te = stratified_split(y, seed=split_seed)
    if len(np.unique(y[tr])) < 2:
        return {'probe_acc': float('nan'), 'majority': None, 'identifiable': False,
                'reason': 'training split has a single class'}

    # Feature scaling is REQUIRED, not cosmetic: the representation mixes
    # graph features, LMU memory and (for the positional model) pooled
    # logits on very different scales. Without it the probe collapses to
    # the majority class even when the signal is plainly there
    # (measured: probe 0.5000 unscaled vs 1.0000 scaled, same features).
    scaler = StandardScaler().fit(X[tr])
    Xtr = scaler.transform(X[tr])
    Xte = scaler.transform(X[te])

    # TWO probes, because the architecture's readout is NONLINEAR:
    #  - linear: is the label a linear function of the representation?
    #  - MLP:    can a small nonlinear readout express the label?
    # The architecture has a ReLU readout, so a task whose label is a
    # nonlinear function of the representation (e.g. an XOR of a cue bit and
    # a context bit) IS expressible even though no linear probe can see it.
    # Reporting only the linear probe would wrongly flag such tasks.
    clf = LogisticRegression(max_iter=5000, C=1.0)
    clf.fit(Xtr, y[tr])
    linear_acc = float(clf.score(Xte, y[te]))

    mlp_acc = linear_acc
    try:
        from sklearn.neural_network import MLPClassifier
        mlp = MLPClassifier(hidden_layer_sizes=(32,), max_iter=1500,
                            random_state=0, early_stopping=False)
        mlp.fit(Xtr, y[tr])
        mlp_acc = float(mlp.score(Xte, y[te]))
    except Exception:
        pass

    probe_acc = max(linear_acc, mlp_acc)
    maj, counts = majority_baseline(y, split_seed)
    return {
        'probe_acc': probe_acc,
        'linear_probe_acc': linear_acc,
        'mlp_probe_acc': mlp_acc,
        'majority': maj,
        'test_class_counts': counts,
        'identifiable': bool(probe_acc > maj + 0.05),
        'lift_over_majority': probe_acc - maj,
    }


# ============================================================
# Held-out training
# ============================================================
def eval_split(model, graph_lists, labels):
    if not graph_lists:
        return 0.0
    model.eval()
    correct = 0
    with torch.no_grad():
        for gl, t in zip(graph_lists, labels):
            p = model(gl).predictions.argmax(dim=1)
            correct += int((p == t.unsqueeze(0)).float().mean().item())
    return correct / len(graph_lists)


def train_select(model, train_gl, train_t, val_gl, val_t, epochs, lr=1e-3):
    criterion = nn.CrossEntropyLoss()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    best_val, best_epoch, best_state = -1.0, -1, None

    for epoch in range(epochs):
        model.train()
        for gl, t in zip(train_gl, train_t):
            loss = criterion(model(gl).predictions, t.unsqueeze(0))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        val = eval_split(model, val_gl, val_t)
        if val > best_val:
            best_val, best_epoch = val, epoch
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    final_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    return best_state, best_val, best_epoch, final_state


def held_out_eval(model, state, test_gl, test_t):
    model.load_state_dict(state)
    return eval_split(model, test_gl, test_t)


def ci95(values):
    from scipy.stats import t as student_t
    v = np.asarray(values, dtype=float)
    n = len(v)
    if n < 2:
        return float(v.mean()), 0.0
    sd = float(v.std(ddof=1))
    return float(v.mean()), float(student_t.ppf(0.975, n - 1) * sd / np.sqrt(n))


# ============================================================
# Main
# ============================================================
TASKS = {
    'identity-recall': generate_identity_recall,
    'position-recall': generate_position_recall,
    'contextual-recall': generate_contextual_recall,
}
MODELS = {'mean': MeanPoolModel, 'positional': PositionalModel}


def compute_gate(task_name, readout_name, model_cls, args, seed):
    """Full identifiability verdict for one (task, readout) pair.

    Combines the structural check (does the label depend on node identity?)
    with the representation probe (does the model expose it?), and applies
    the architectural requirement:

      - a task whose label depends on node identity is only identifiable if
        the architecture HAS a node-identity mechanism;
      - a task whose label does not is identifiable if the probe beats the
        split's majority-class baseline.

    Shared by the --gate and --run paths so they can never disagree.
    """
    gen = TASKS[task_name]
    feat, tgt, A = gen(args.num_nodes, args.samples, args.delay,
                       seed=1000 + seed)
    edge = A.nonzero().t().contiguous()
    st = structural_task_check(task_name, feat, tgt, edge, args.num_nodes,
                                seed=seed)
    gl = build_graph_lists(feat, edge)
    torch.manual_seed(seed)
    model = model_cls(node_feat_dim=4, hidden_dim=64, order=8,
                      num_nodes=args.num_nodes, seed=seed)
    g = probe_identifiability(model, gl, tgt, seed)
    g['structural'] = st

    model_has_identity = getattr(model, 'has_node_identity', False)
    if st['requires_node_identity']:
        if model_has_identity:
            g['structural_verdict'] = 'IDENTIFIABLE (needs learned node identity)'
            g['identifiable'] = True
        else:
            g['structural_verdict'] = 'UNIDENTIFIABLE (no node-identity mechanism)'
            g['identifiable'] = False
    else:
        g['structural_verdict'] = ('IDENTIFIABLE' if g['identifiable']
                                   else 'UNIDENTIFIABLE (probe at baseline)')
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gate', action='store_true', help='identifiability gate only')
    ap.add_argument('--run', action='store_true', help='train + held-out eval')
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--samples', type=int, default=200)
    ap.add_argument('--epochs', type=int, default=25)
    ap.add_argument('--num-nodes', type=int, default=30)
    ap.add_argument('--delay', type=int, default=5)
    ap.add_argument('--only', type=str, default=None,
                    help='comma-separated task|readout pairs to run, e.g. '
                         '"position-recall|positional". Default: all.')
    args = ap.parse_args()

    if not args.gate and not args.run:
        args.gate = args.run = True

    only = None
    if args.only:
        only = set(s.strip() for s in args.only.split(',') if s.strip())

    seeds = list(range(42, 42 + args.seeds))
    out_path = os.path.join(RESULTS_DIR, 'stage14_identifiable_benchmark.json')

    print("=" * 78)
    print("STAGE 14: IDENTIFIABLE COGNITIVE BENCHMARK")
    print("=" * 78)
    print(f"  nodes={args.num_nodes} delay={args.delay} samples={args.samples} "
          f"epochs={args.epochs} seeds={seeds}")
    if only:
        print(f"  running only: {sorted(only)}")

    # merge with any existing results so a partial run never discards
    # completed work from a previous invocation
    results = {'config': vars(args), 'gate': {}, 'heldout': {}}
    if os.path.exists(out_path):
        try:
            with open(out_path, encoding='utf-8') as f:
                prev = json.load(f)
            results['gate'].update(prev.get('gate', {}))
            results['heldout'].update(prev.get('heldout', {}))
            if prev.get('structural'):
                results['structural'] = prev['structural']
            print(f"  merged previous results: {len(results['heldout'])} held-out entries")
        except Exception:
            pass

    # ---------------- GATE ----------------
    if args.gate:
        print("\n" + "-" * 78)
        print("IDENTIFIABILITY GATE")
        print("-" * 78)
        print("  Part 1 - STRUCTURAL (model-free): does the label depend on node identity?")
        print(f"  {'task':<20}{'label source':<38}{'perm-invariant':<16}")
        structural = {}
        for task_name, gen in TASKS.items():
            feat, tgt, A = gen(args.num_nodes, args.samples, args.delay,
                               seed=1000 + seeds[0])
            edge = A.nonzero().t().contiguous()
            s = structural_task_check(task_name, feat, tgt, edge,
                                      args.num_nodes, seed=seeds[0])
            structural[task_name] = s
            results['structural'] = structural
            print(f"  {task_name:<20}{s['label_source']:<38}"
                  f"{str(s['permutation_invariant']):<16}")
            print(f"  {'':<20}  label changes under node permutation in "
                  f"{s['fraction_label_changes_under_permutation']:.1%} of samples")

        print("\n  Part 2 - PROBE (model-based): does the representation expose the label?")
        print(f"  {'task':<20}{'readout':<14}{'probe':<10}{'majority':<11}"
              f"{'lift':<10}{'verdict'}")
        for task_name, gen in TASKS.items():
            for readout_name, model_cls in MODELS.items():
                key = f'{task_name}|{readout_name}'
                if only and key not in only:
                    continue
                seed = seeds[0]
                g = compute_gate(task_name, readout_name, model_cls, args, seed)
                results['gate'][key] = g
                print(f"  {task_name:<20}{readout_name:<14}{g['probe_acc']:<10.4f}"
                      f"{g['majority']:<11.4f}{g['lift_over_majority']:<+10.4f}"
                      f"{g['structural_verdict']}")
        with open(out_path, 'w') as f:
            json.dump(results, f, indent=2)

    # ---------------- HELD-OUT RUN ----------------
    if args.run:
        for task_name, gen in TASKS.items():
            for readout_name, model_cls in MODELS.items():
                key = f'{task_name}|{readout_name}'
                if only and key not in only:
                    continue
                gate = results.get('gate', {}).get(key)
                if gate is None or 'structural_verdict' not in gate:
                    # Use the SAME gate helper as the --gate path, so the two
                    # can never disagree. (An earlier version recomputed the
                    # raw probe here and silently dropped the structural
                    # override, which wrongly skipped position-recall under
                    # the positional readout.)
                    gate = compute_gate(task_name, readout_name, model_cls,
                                         args, seeds[0])
                    results['gate'][key] = gate

                print("\n" + "-" * 78)
                print(f"HELD-OUT: {task_name} / {readout_name} readout")
                print("-" * 78)
                if not gate['identifiable']:
                    print("  UNIDENTIFIABLE - the label is not a function of this")
                    print("  architecture's representation. No accuracy is reported.")
                    results['heldout'][key] = {'status': 'UNIDENTIFIABLE',
                                               'gate': gate}
                    continue

                per_seed = []
                for seed in seeds:
                    t0 = time.time()
                    feat, tgt, A = gen(args.num_nodes, args.samples, args.delay,
                                       seed=1000 + seed)
                    edge = A.nonzero().t().contiguous()
                    gl = build_graph_lists(feat, edge)
                    tr, va, te = stratified_split(tgt, seed=seed)

                    torch.manual_seed(seed)
                    model = model_cls(node_feat_dim=4, hidden_dim=64, order=8,
                                      num_nodes=args.num_nodes, seed=seed)
                    best, val, ep, final = train_select(
                        model, [gl[i] for i in tr], tgt[tr],
                        [gl[i] for i in va], tgt[va], epochs=args.epochs)
                    held = held_out_eval(model, best, [gl[i] for i in te], tgt[te])
                    fin = held_out_eval(model, final, [gl[i] for i in te], tgt[te])
                    maj, counts = majority_baseline(tgt, seed)
                    per_seed.append({'seed': seed, 'held_out_acc': held,
                                     'final_epoch_acc': fin, 'majority': maj,
                                     'test_class_counts': counts,
                                     'val_acc': val, 'selected_epoch': ep,
                                     'seconds': time.time() - t0})
                    print(f"  seed {seed}: held-out={held:.4f}  final={fin:.4f}  "
                          f"majority={maj:.4f}  (val={val:.4f} @ep{ep})  "
                          f"[{per_seed[-1]['seconds']:.1f}s]")

                    # incremental save: a stalled or killed run must not
                    # lose completed seeds
                    results['heldout'][key] = {
                        'status': 'IN PROGRESS', 'gate': gate,
                        'per_seed': list(per_seed),
                    }
                    with open(out_path, 'w') as f:
                        json.dump(results, f, indent=2)

                held_vals = [p['held_out_acc'] for p in per_seed]
                maj_vals = [p['majority'] for p in per_seed]
                m, h = ci95(held_vals)
                mm, mh = ci95(maj_vals)
                verdict = ('ABOVE baseline' if m - h > mm else
                           'at/below baseline' if m <= mm + mh else 'indistinguishable')
                print(f"  HELD-OUT {m:.4f} +/- {h:.4f}   majority {mm:.4f} +/- {mh:.4f}"
                      f"   -> {verdict}")
                results['heldout'][key] = {
                    'status': 'OK', 'gate': gate,
                    'heldout_mean': m, 'heldout_ci95': h,
                    'majority_mean': mm, 'majority_ci95': mh,
                    'verdict': verdict, 'per_seed': per_seed,
                }
                with open(out_path, 'w') as f:
                    json.dump(results, f, indent=2)

    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    print(f"  {'task | readout':<34}{'probe':<10}{'held-out':<22}{'majority':<12}")
    for key, g in results.get('gate', {}).items():
        ho = results.get('heldout', {}).get(key, {})
        if ho.get('status') == 'OK':
            hs = f"{ho['heldout_mean']:.4f} +/- {ho['heldout_ci95']:.4f}"
            ms = f"{ho['majority_mean']:.4f}"
        else:
            hs = 'n/a (unidentifiable)'
            ms = f"{g['majority']:.4f}"
        print(f"  {key:<34}{g['probe_acc']:<10.4f}{hs:<22}{ms:<12}")
    print(f"\n  Saved: {out_path}")
    print("=" * 78)


if __name__ == '__main__':
    main()
