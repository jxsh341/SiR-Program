"""
Verification of the Stage 13 evaluation protocol.

The 2026-11-04 audit's central methodological finding was that Stages 7-C and 9
reported `max over epochs of accuracy on the evaluation split` — a selection
leak. Stage 13 fixes this by selecting on a validation split and touching the
test split exactly once, on the selected checkpoint.

This script PROVES that behaviour by instrumenting the evaluation function
and recording every call, then asserting:

  1. The train / validation / test splits are disjoint and cover every sample.
  2. During training, `eval_split` is NEVER called with test data.
  3. The test split is touched exactly twice after training completes:
     once with the validation-selected checkpoint, once with the final one.
  4. The checkpoint that gets selected is the argmax of validation accuracy.
  5. Re-running with a different split seed changes which samples are held out
     (i.e. the split is not accidentally constant).

Run:  python -u prototypes/verify_stage13_protocol.py
"""

import os
import sys
import numpy as np
import torch

# These checks run many tiny (30-node, hidden_dim=64) tensor ops, where OpenMP
# barrier overhead dominates. Pin the thread pool low so the verifier is fast
# and does not thrash a busy machine.
torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTOTYPES_DIR = os.path.join(PROJECT_ROOT, 'prototypes')
for p in (PROJECT_ROOT, PROTOTYPES_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

import stage13_proper_splits as S13

PASSED, FAILED = [], []


def check(name, fn):
    try:
        fn()
        PASSED.append(name)
        print(f"  PASS  {name}")
    except Exception as exc:  # noqa: BLE001
        FAILED.append((name, f"{type(exc).__name__}: {exc}"))
        print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")


def test_splits_are_disjoint_and_complete():
    labels = np.array([0] * 100 + [1] * 100)
    tr, va, te = S13.stratified_split(labels, seed=7)
    assert len(set(tr) & set(va)) == 0, "train/val overlap"
    assert len(set(tr) & set(te)) == 0, "train/test overlap"
    assert len(set(va) & set(te)) == 0, "val/test overlap"
    assert len(set(tr) | set(va) | set(te)) == len(labels), "split does not cover all samples"
    assert len(tr) == 120 and len(va) == 40 and len(te) == 40, \
        f"unexpected split sizes {len(tr)}/{len(va)}/{len(te)}"
    # stratification: both classes present in each split
    for idx in (tr, va, te):
        assert len(set(labels[idx].tolist())) == 2, "a split lost a class"


def test_split_varies_with_seed():
    labels = np.array([0] * 50 + [1] * 50)
    _, _, te_a = S13.stratified_split(labels, seed=1)
    _, _, te_b = S13.stratified_split(labels, seed=2)
    assert set(te_a) != set(te_b), "test split did not change with split seed"


def test_test_split_untouched_during_training():
    """Instrument eval_split and prove the test split is never used for selection."""
    num_nodes, num_samples, delay, epochs = 30, 60, 5, 4

    f, t, adj = S13.s7c_generate_memory_data(num_nodes, num_samples, delay, seed=99)
    edge_index = adj.nonzero().t().contiguous()
    gl = S13.s7c_build_sequences(f, edge_index)

    tr, va, te = S13.stratified_split(t, seed=5)
    train_gl = [gl[i] for i in tr]
    val_gl = [gl[i] for i in va]
    test_gl = [gl[i] for i in te]

    # Fingerprint the splits so we can identify which one eval_split is called on.
    def fingerprint(graphs):
        return tuple(sorted(id(g[0].node_features) for g in graphs))

    fp_val = fingerprint(val_gl)
    fp_test = fingerprint(test_gl)

    calls = []
    original = S13.eval_split

    def spy(model, graphs, targets):
        fp = fingerprint(graphs)
        kind = 'test' if fp == fp_test else ('val' if fp == fp_val else 'other')
        calls.append(kind)
        return original(model, graphs, targets)

    S13.eval_split = spy
    try:
        model = S13._S7C_MemoryModel(seed=3)
        best_state, best_val, best_epoch, final_state = S13.train_select(
            model, train_gl, t[tr], val_gl, t[va], epochs=epochs)
        calls_before_test = list(calls)

        # After training: two test evaluations (selected checkpoint + final).
        S13.held_out_eval(model, best_state, test_gl, t[te])
        S13.held_out_eval(model, final_state, test_gl, t[te])
    finally:
        S13.eval_split = original

    # --- assertions ---
    assert 'test' not in calls_before_test, \
        f"test split was evaluated during training: {calls_before_test}"
    assert calls_before_test, "no evaluation happened during training"
    assert set(calls_before_test) == {'val'}, \
        f"non-validation evaluations during training: {set(calls_before_test)}"
    assert calls[calls_before_test.__len__():] == ['test', 'test'], \
        f"expected exactly two post-training test evaluations, got {calls[calls_before_test.__len__():]}"
    assert len(calls_before_test) == epochs, \
        f"expected one validation eval per epoch ({epochs}), got {len(calls_before_test)}"


def test_selected_checkpoint_is_val_argmax():
    """The returned checkpoint must be the one with the highest validation accuracy."""
    num_nodes, num_samples, delay, epochs = 30, 60, 5, 6

    f, t, adj = S13.s7c_generate_memory_data(num_nodes, num_samples, delay, seed=123)
    edge_index = adj.nonzero().t().contiguous()
    gl = S13.s7c_build_sequences(f, edge_index)

    tr, va, te = S13.stratified_split(t, seed=11)
    train_gl = [gl[i] for i in tr]
    val_gl = [gl[i] for i in va]
    test_gl = [gl[i] for i in te]

    # Record the validation accuracy of every epoch.
    per_epoch_val = []
    original = S13.eval_split

    def spy(model, graphs, targets):
        a = original(model, graphs, targets)
        per_epoch_val.append(a)
        return a

    S13.eval_split = spy
    try:
        model = S13._S7C_MemoryModel(seed=4)
        best_state, best_val, best_epoch, final_state = S13.train_select(
            model, train_gl, t[tr], val_gl, t[va], epochs=epochs)
    finally:
        S13.eval_split = original

    assert len(per_epoch_val) == epochs, f"expected {epochs} val evals, got {len(per_epoch_val)}"
    expected_argmax = int(np.argmax(per_epoch_val))
    assert best_epoch == expected_argmax, \
        f"selected epoch {best_epoch} but val argmax is {expected_argmax}"
    assert abs(best_val - max(per_epoch_val)) < 1e-12, \
        f"best_val {best_val} != max val {max(per_epoch_val)}"

    # And the selected checkpoint must reproduce that validation accuracy.
    model.load_state_dict(best_state)
    recheck = original(model, val_gl, t[va])
    assert abs(recheck - best_val) < 1e-9, \
        f"reloaded checkpoint scores {recheck} on val, expected {best_val}"


def test_held_out_eval_is_deterministic_given_state():
    """Evaluating the same checkpoint twice must give the same answer."""
    num_nodes, num_samples, delay = 30, 40, 5
    f, t, adj = S13.s7c_generate_memory_data(num_nodes, num_samples, delay, seed=55)
    edge_index = adj.nonzero().t().contiguous()
    gl = S13.s7c_build_sequences(f, edge_index)
    tr, va, te = S13.stratified_split(t, seed=13)

    model = S13._S7C_MemoryModel(seed=6)
    best_state, _, _, _ = S13.train_select(
        model, [gl[i] for i in tr], t[tr], [gl[i] for i in va], t[va], epochs=3)
    a1 = S13.held_out_eval(model, best_state, [gl[i] for i in te], t[te])
    a2 = S13.held_out_eval(model, best_state, [gl[i] for i in te], t[te])
    assert a1 == a2, f"non-deterministic evaluation: {a1} vs {a2}"


def test_ci95_helper():
    vals = [0.4, 0.5, 0.6, 0.5, 0.55]
    mean, half, sd = S13.ci95(vals)
    assert abs(mean - np.mean(vals)) < 1e-12
    assert half > 0
    assert abs(sd - np.std(vals, ddof=1)) < 1e-12
    m0, h0, s0 = S13.ci95([0.5])
    assert m0 == 0.5 and h0 == 0.0


def main():
    print("=" * 74)
    print("STAGE 13 PROTOCOL VERIFICATION")
    print("=" * 74)
    check("train/val/test splits are disjoint, complete and stratified",
          test_splits_are_disjoint_and_complete)
    check("test split varies with split seed", test_split_varies_with_seed)
    check("test split is NEVER evaluated during training (leak closed)",
          test_test_split_untouched_during_training)
    check("selected checkpoint is the validation argmax",
          test_selected_checkpoint_is_val_argmax)
    check("held-out evaluation is deterministic given a checkpoint",
          test_held_out_eval_is_deterministic_given_state)
    check("ci95 helper computes mean / CI / std correctly", test_ci95_helper)
    print("=" * 74)
    print(f"PASSED: {len(PASSED)}   FAILED: {len(FAILED)}")
    print("=" * 74)
    for name, err in FAILED:
        print(f"  FAILED: {name} -> {err}")
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
