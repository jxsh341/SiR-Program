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


if __name__ == '__main__':
    import pytest
    sys.exit(pytest.main([__file__, '-v']))
