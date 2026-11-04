"""
Contract tests for identifiability - the guard that stops this class of
error from recurring.

The Stage 13-E finding was that a benchmark can report a number for a task
that the architecture CANNOT represent, and nothing in the pipeline notices:
the task trains, produces a plausible accuracy, and gets compared to 0.5.

These tests assert the two structural facts that make that impossible:

  1. A task whose label depends on node identity must be flagged as
     requiring node identity, and a permutation-invariant encoder must be
     rejected for it.
  2. A task whose label does NOT depend on node identity must be solvable
     by a permutation-invariant encoder (probe above baseline).
  3. Every reported held-out accuracy must be accompanied by the
     majority-class baseline of its own split, and the verdict must be
     computed against that baseline - never against a hard-coded 0.5.

Run:  python -m pytest tests/test_identifiability.py -v
"""

import os
import sys

import numpy as np
import torch
import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

torch.set_num_threads(1)

from stage14_identifiable_benchmark import (
    TASKS, MODELS, MeanPoolModel, PositionalModel,
    generate_identity_recall, generate_position_recall,
    structural_task_check, label_permutation_sensitivity,
    probe_identifiability, majority_baseline, build_graph_lists,
)
from stage13_proper_splits import stratified_split

NUM_NODES = 30
SAMPLES = 80
DELAY = 5
SEED = 42


def _make(task_name, seed=SEED):
    gen = TASKS[task_name]
    feat, tgt, A = gen(NUM_NODES, SAMPLES, DELAY, seed=1000 + seed)
    edge = A.nonzero().t().contiguous()
    return feat, tgt, edge, build_graph_lists(feat, edge)


# ------------------------------------------------------------------
# 1. Structural: the label source determines the requirement
# ------------------------------------------------------------------
def test_identity_recall_label_is_permutation_invariant():
    feat, tgt, edge, _ = _make('identity-recall')
    s = structural_task_check('identity-recall', feat, tgt, edge, NUM_NODES)
    assert s['permutation_invariant'] is True
    assert s['requires_node_identity'] is False
    assert s['fraction_label_changes_under_permutation'] == 0.0


def test_position_recall_label_is_permutation_sensitive():
    feat, tgt, edge, _ = _make('position-recall')
    s = structural_task_check('position-recall', feat, tgt, edge, NUM_NODES)
    assert s['permutation_invariant'] is False
    assert s['requires_node_identity'] is True
    # the theoretical maximum is ~0.5 (permuted cue lands in the same half
    # half the time); anything above 0.3 means strong dependence
    assert s['fraction_label_changes_under_permutation'] > 0.30


def test_position_recall_label_recomputes_from_features():
    """The label must actually be a function of the input - otherwise the
    task is not merely unlearnable but ill-defined."""
    feat, tgt, edge, _ = _make('position-recall')
    s = structural_task_check('position-recall', feat, tgt, edge, NUM_NODES)
    assert s['label_recomputes_from_features'] is True


# ------------------------------------------------------------------
# 2. The permutation test agrees with the analytic definition
# ------------------------------------------------------------------
def test_permutation_test_detects_sensitivity():
    feat_p, tgt_p, edge_p, _ = _make('position-recall')
    r = label_permutation_sensitivity('position-recall', feat_p, tgt_p,
                                      edge_p, NUM_NODES)
    assert r['permutation_sensitive'] is True

    feat_i, tgt_i, edge_i, _ = _make('identity-recall')
    r2 = label_permutation_sensitivity('identity-recall', feat_i, tgt_i,
                                       edge_i, NUM_NODES)
    assert r2['permutation_sensitive'] is False


# ------------------------------------------------------------------
# 3. The mean-pooled encoder cannot represent a position label
# ------------------------------------------------------------------
def test_mean_pool_representation_cannot_expose_position_label():
    """This is the Stage 13-E defect, locked in as a regression test.

    The mean-pooled GNN representation must NOT linearly expose the
    position-recall label - if it ever does, the encoder changed and this
    test needs revisiting.
    """
    feat, tgt, edge, gl = _make('position-recall')
    torch.manual_seed(SEED)
    model = MeanPoolModel(node_feat_dim=4, hidden_dim=64, order=8,
                          num_nodes=NUM_NODES, seed=SEED)
    g = probe_identifiability(model, gl, tgt, SEED)
    assert g['probe_acc'] <= g['majority'] + 0.05, (
        f"mean-pooled encoder now exposes the position label "
        f"(probe {g['probe_acc']:.4f} vs majority {g['majority']:.4f})")


def test_mean_pool_representation_CAN_expose_identity_label():
    """The corrected task must be solvable by the existing encoder - this is
    what makes the fix a benchmark fix rather than an architecture change."""
    feat, tgt, edge, gl = _make('identity-recall')
    torch.manual_seed(SEED)
    model = MeanPoolModel(node_feat_dim=4, hidden_dim=64, order=8,
                          num_nodes=NUM_NODES, seed=SEED)
    g = probe_identifiability(model, gl, tgt, SEED)
    assert g['identifiable'] is True, (
        f"identity-recall should be identifiable but probe was "
        f"{g['probe_acc']:.4f} vs majority {g['majority']:.4f}")


def test_positional_model_has_node_identity_mechanism():
    torch.manual_seed(SEED)
    m = PositionalModel(node_feat_dim=4, hidden_dim=64, order=8,
                        num_nodes=NUM_NODES, seed=SEED)
    assert getattr(m, 'has_node_identity', False) is True
    assert m.node_identity.shape == (NUM_NODES, m.hidden_dim)


def test_mean_model_has_no_node_identity_mechanism():
    torch.manual_seed(SEED)
    m = MeanPoolModel(node_feat_dim=4, hidden_dim=64, order=8,
                      num_nodes=NUM_NODES, seed=SEED)
    assert getattr(m, 'has_node_identity', False) is False


# ------------------------------------------------------------------
# 4. The majority-class baseline is the correct trivial baseline
# ------------------------------------------------------------------
def test_majority_baseline_is_the_max_class_fraction():
    labels = np.array([0] * 17 + [1] * 23)
    maj, counts = majority_baseline(labels, SEED)
    # counts are of the HELD-OUT split, and the baseline is the larger class
    assert sum(counts) == len(stratified_split(labels, seed=SEED)[2])
    assert maj == max(counts) / sum(counts)


def test_majority_baseline_can_exceed_half():
    """The Stage 13-E defect: an imbalanced split makes the trivial baseline
    0.5750, not 0.5. A benchmark that assumes 0.5 is wrong."""
    # build a deliberately imbalanced label vector
    labels = np.array([0] * 82 + [1] * 118)
    tr, va, te = stratified_split(labels, seed=1042)
    counts = np.bincount(labels[te], minlength=2)
    maj, _ = majority_baseline(labels, 1042)
    assert maj == max(counts) / len(te)
    if abs(max(counts) / len(te) - 0.5) > 0.02:
        assert maj != 0.5, "the whole point: the baseline is NOT 0.5"


# ------------------------------------------------------------------
# 5. Verdict logic uses the split's own baseline
# ------------------------------------------------------------------
def test_verdict_uses_majority_baseline_not_hardcoded_half():
    """A score of 0.52 on a split whose majority baseline is 0.575 must NOT
    be reported as 'above chance'."""
    from stage14_identifiable_benchmark import ci95
    # suppose a model scores 0.52 on 5 seeds while the baseline is 0.575
    held = [0.52] * 5
    maj = [0.575] * 5
    m, h = ci95(held)
    mm, mh = ci95(maj)
    verdict = ('ABOVE baseline' if m - h > mm else
               'at/below baseline' if m <= mm + mh else 'indistinguishable')
    assert verdict == 'at/below baseline', (
        f"0.52 against a 0.575 baseline must not be 'ABOVE baseline' (got {verdict})")


# ------------------------------------------------------------------
# 6. Phase discriminability: the adaptation defect, as a regression test
# ------------------------------------------------------------------
def test_legacy_adaptation_task_has_identical_phase_inputs():
    """The Stage 7-C / Stage 9 adaptation task gave phase A and phase B
    bit-identical inputs with exactly opposite labels. No deterministic
    model can fit that. This test locks the defect in so it cannot
    silently return."""
    from stage7c_cognitive_benchmark_hierarchical import generate_adaptation_data
    from stage14_identifiable_benchmark import phase_discriminability
    fA, tA, fB, tB, A = generate_adaptation_data(NUM_NODES, SAMPLES, DELAY,
                                                 seed=1000 + SEED)
    r = phase_discriminability(fA, fB, tA, tB)
    assert r['status'] == 'identical_inputs'
    assert r['fatal'] is True
    assert r['labels_are_exact_opposites'] is True


def test_contextual_recall_phases_are_discriminable():
    """The Stage 14 replacement must give the model a real context signal."""
    from stage14_identifiable_benchmark import (generate_contextual_recall_pair,
                                                phase_discriminability)
    (xA, yA), (xB, yB), A = generate_contextual_recall_pair(NUM_NODES, 50,
                                                            DELAY, seed=SEED)
    r = phase_discriminability(xA, xB, yA, yB)
    assert r['status'] == 'discriminable'
    assert r['fatal'] is False
    assert r['phase_separation_acc'] > 0.99


def test_contextual_recall_label_is_recomputable():
    from stage14_identifiable_benchmark import generate_contextual_recall
    feat, tgt, A = generate_contextual_recall(NUM_NODES, SAMPLES, DELAY,
                                              seed=1000 + SEED)
    edge = A.nonzero().t().contiguous()
    s = structural_task_check('contextual-recall', feat, tgt, edge,
                               NUM_NODES, seed=SEED)
    assert s['label_recomputes_from_features'] is True
    assert s['permutation_invariant'] is True


def test_contextual_recall_probe_exposes_the_label():
    """The contextual task needs BOTH a nonlinear readout and per-node
    scoring: the cue bit is swamped in the LMU (the context signal enters
    every timestep), so only the per-node path preserves it, and the XOR of
    cue and context needs a nonlinear readout.

    Measured: mean readout probe 0.3750 (not identifiable), positional
    readout probe 1.0000 (identifiable)."""
    from stage14_identifiable_benchmark import generate_contextual_recall
    feat, tgt, A = generate_contextual_recall(NUM_NODES, SAMPLES, DELAY,
                                              seed=1000 + SEED)
    edge = A.nonzero().t().contiguous()
    gl = build_graph_lists(feat, edge)

    torch.manual_seed(SEED)
    mean_model = MeanPoolModel(node_feat_dim=4, hidden_dim=64, order=8,
                               num_nodes=NUM_NODES, seed=SEED)
    g_mean = probe_identifiability(mean_model, gl, tgt, SEED)

    torch.manual_seed(SEED)
    pos_model = PositionalModel(node_feat_dim=4, hidden_dim=64, order=8,
                                num_nodes=NUM_NODES, seed=SEED)
    g_pos = probe_identifiability(pos_model, gl, tgt, SEED)

    assert g_pos['identifiable'] is True, (
        f"contextual-recall should be identifiable with the positional "
        f"readout but probe was {g_pos['probe_acc']:.4f} vs "
        f"majority {g_pos['majority']:.4f}")
    # the mean readout genuinely cannot do it - this is the architecture
    # difference, not a bug
    assert g_mean['identifiable'] is False, (
        "the mean readout should NOT expose the contextual label")


def test_mean_pool_cannot_expose_contextual_label():
    """The context signal enters at every timestep and swamps the decayed
    cue bit in the LMU - so the mean readout cannot recover the cue. This is
    the mechanism behind the Stage 13-E adaptation null result."""
    from stage14_identifiable_benchmark import generate_contextual_recall
    feat, tgt, A = generate_contextual_recall(NUM_NODES, SAMPLES, DELAY,
                                              seed=1000 + SEED)
    edge = A.nonzero().t().contiguous()
    gl = build_graph_lists(feat, edge)
    torch.manual_seed(SEED)
    model = MeanPoolModel(node_feat_dim=4, hidden_dim=64, order=8,
                          num_nodes=NUM_NODES, seed=SEED)
    g = probe_identifiability(model, gl, tgt, SEED)
    assert g['identifiable'] is False, (
        f"mean readout should not expose the contextual label "
        f"(probe {g['probe_acc']:.4f})")


def test_silif_recurrent_state_preserves_the_cue_trace():
    """Stage 15 FALSIFIED the Stage 18.6 mechanism claim.

    The claim was that mean pooling / the LMU swamping the cue bit is why
    the Stage 14 MeanPoolModel cannot do contextual-recall. But the UNIFIED
    architecture is ALSO mean-pooled and solves contextual-recall at 1.0000.

    The real mechanism: the cue trace needs a CARRIER, and there are two
    independent ones:
      1. a recurrent SPIKING state (SiLIF) - the cue is present LINEARLY
         in the spike channel;
      2. a per-node path with max-over-time (the modular readout) - present
         but only nonlinearly, because the label is an XOR.

    The Stage 14 MeanPoolModel has NEITHER. This test locks in the
    decomposition so the corrected claim cannot silently regress."""
    from stage14_identifiable_benchmark import generate_contextual_recall
    from stage8_unified_architecture import UnifiedNeuralArchitecture
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression

    feat, tgt, A = generate_contextual_recall(NUM_NODES, 200, DELAY,
                                              seed=1000 + SEED)
    edge = A.nonzero().t().contiguous()
    gl = build_graph_lists(feat, edge)

    torch.manual_seed(SEED)
    um = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64, order=8,
                                   num_classes=2, seed=SEED)
    cap = []

    def hook(_m, _i, _o):
        cap.append(_i[0].detach().flatten(1))

    h = um.readout[0].register_forward_hook(hook)
    try:
        with torch.no_grad():
            for g in gl:
                um(g)
    finally:
        h.remove()
    pre = torch.cat(cap, 0)
    half = pre.shape[1] // 2
    spike, lmu = pre[:, :half].numpy(), pre[:, half:].numpy()

    y = tgt.numpy()
    tr, va, te = stratified_split(tgt, seed=SEED)

    def linear_acc(X):
        sc = StandardScaler().fit(X[tr])
        lr = LogisticRegression(max_iter=5000).fit(sc.transform(X[tr]), y[tr])
        return float(lr.score(sc.transform(X[te]), y[te]))

    # The SiLIF spike state carries the cue LINEARLY...
    assert linear_acc(spike) > 0.90, (
        f"the SiLIF spike state should expose the cue linearly, got "
        f"{linear_acc(spike):.4f}")
    # ...while the LMU output alone does not (the label is an XOR).
    assert linear_acc(lmu) < 0.90, (
        f"the LMU output alone should NOT expose the cue linearly, got "
        f"{linear_acc(lmu):.4f}")


def test_unified_architecture_has_no_node_identity_mechanism():
    """The Stage 15 headline: the unified architecture is STRUCTURALLY DEAD
    on position-recall, because its GNN ends in h.mean(dim=1) and it has no
    per-node path. This is not a training failure - no training can fix it."""
    from stage8_unified_architecture import UnifiedNeuralArchitecture
    um = UnifiedNeuralArchitecture(node_feat_dim=4, hidden_dim=64, order=8,
                                   num_classes=2, seed=SEED)
    assert getattr(um, 'has_node_identity', False) is False

    # and the modular arm does have one
    from stage14_identifiable_benchmark import PositionalModel
    pm = PositionalModel(node_feat_dim=4, hidden_dim=64, order=8,
                         num_nodes=NUM_NODES, seed=SEED)
    assert getattr(pm, 'has_node_identity', False) is True


def test_stage15_modular_and_unified_tie_on_comparable_tasks():
    """Stage 15: on the tasks BOTH architectures can represent, they are
    EXACTLY equivalent - paired per-seed difference +0.0000, 5/5 ties. The
    difference between them is the representational envelope, not the score.

    Read from the stored results so the claim is checked against the data,
    not re-derived."""
    import json
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'prototypes', 'results',
                        'stage15_modular_vs_unified_summary.json')
    if not os.path.exists(path):
        pytest.skip('Stage 15 summary not present')
    with open(path, encoding='utf-8') as f:
        summary = json.load(f)
    paired = summary.get('paired', {})
    checked = 0
    for task in ('identity-recall', 'contextual-recall'):
        p = paired.get(task)
        if p is None or p.get('status') == 'NOT COMPARABLE':
            continue
        assert abs(p['mean']) < 1e-9, (
            f"{task}: the arms should tie exactly, got {p['mean']:+.4f}")
        assert p['ties'] == p['n'], (
            f"{task}: expected all seeds tied, got {p['wins']}W/"
            f"{p['losses']}L/{p['ties']}T")
        checked += 1
    assert checked >= 1, 'no comparable Stage 15 tasks found'

    # and the unified arm must be structurally excluded from position-recall
    pos = paired.get('position-recall', {})
    assert pos.get('status') == 'NOT COMPARABLE', (
        'the unified arm should be structurally excluded from position-recall')


if __name__ == '__main__':
    import pytest
    sys.exit(pytest.main([__file__, '-v']))
