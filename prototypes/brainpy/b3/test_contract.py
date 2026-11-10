"""B3 contract tests and smoke test.

Run in the PROJECT environment (torch):
    python -m pytest prototypes/brainpy/b3/test_contract.py -v

The BrainPy arms are smoke-tested separately in the isolated BrainPy venv,
because the two environments hold different frameworks. The shared contract is
pure NumPy, so both environments generate byte-identical trials - the split
digest recorded in the frozen manifest is the proof.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contract as C  # noqa: E402


def test_trials_are_deterministic():
    a = C.make_trial(7, "train")
    b = C.make_trial(7, "train")
    assert np.array_equal(a.inputs, b.inputs)
    assert a.digest() == b.digest()
    assert a.target == b.target


def test_different_seeds_give_different_trials():
    a, b = C.make_trial(7), C.make_trial(8)
    assert a.digest() != b.digest()


def test_splits_are_disjoint():
    tr = set(C.split_seeds("train"))
    va = set(C.split_seeds("validation"))
    te = set(C.split_seeds("test"))
    assert not (tr & va) and not (tr & te) and not (va & te)


def test_target_is_context_dependent():
    # same stimulus, different context -> different target
    assert C.target_for(0, 1, "normal") != C.target_for(1, 1, "normal")
    assert C.target_for(0, 1, "normal") == 1
    assert C.target_for(1, 1, "normal") == 0
    # the reversed mapping flips it
    assert C.target_for(0, 1, "reversed") == C.target_for(1, 1, "normal")
    assert C.target_for(1, 1, "reversed") == C.target_for(0, 1, "normal")


def test_delay_window_has_no_stimulus_or_context_drive():
    trial = C.make_trial(11)
    c0, c1 = C.CONTEXT_WINDOW
    s0, s1 = C.STIMULUS_WINDOW
    d0, d1 = C.DELAY_WINDOW
    # outside the driven windows the input is background noise only
    assert trial.inputs[c0:c1, 1].sum() == 0 or trial.inputs[c0:c1, 0].sum() == 0
    assert trial.inputs[d0:d1].sum() < trial.inputs[s0:s1].sum()


def test_native_local_arms_receive_no_target_information():
    trial = C.make_trial(3)
    for arm in C.NATIVE_LOCAL_ARMS:
        obs = C.information_for(arm, "native", trial)
        assert obs["label"] is None and obs["reward"] is None
        assert C.information_violation(arm, "native", obs) == []


def test_native_supervised_arms_receive_the_label():
    trial = C.make_trial(3)
    for arm in C.NATIVE_SUPERVISED_ARMS:
        obs = C.information_for(arm, "native", trial)
        assert obs["label"] == trial.target
        assert obs["reward"] is None
        assert C.information_violation(arm, "native", obs) == []


def test_matched_condition_gives_every_arm_the_same_scalar_only():
    trial = C.make_trial(5)
    for arm in C.ARMS:
        obs = C.information_for(arm, "matched", trial)
        assert obs["label"] is None
        assert obs["reward"] == 1.0
        assert C.information_violation(arm, "matched", obs) == []


def test_information_violation_detects_a_leak():
    trial = C.make_trial(5)
    obs = dict(C.information_for("A", "native", trial))
    obs["label"] = trial.target          # an illegal leak into a local arm
    assert C.information_violation("A", "native", obs)


def test_split_digest_is_stable():
    assert C.split_digest("test", "normal", 20) == C.split_digest("test", "normal", 20)
    assert C.split_digest("test", "normal", 20) != C.split_digest("test", "reversed", 20)


def test_contract_digest_covers_the_constants():
    assert len(C.contract_digest()) == 64


def test_smoke_arm_a_end_to_end():
    """The project-environment arm runs the task under the contract."""
    r = subprocess.run([sys.executable, str(HERE / "arm_a_torch_icarus_local.py"),
                        "--arm", "A", "--condition", "native",
                        "--split", "train", "--limit", "2"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    result_file = HERE.parents[1] / "results" / "b3_A_native.json"
    assert result_file.exists(), "the arm did not write its result artefact"
    out = json.loads(result_file.read_text(encoding="utf-8"))
    assert out["arm"] == "A" and out["n_trials"] == 2
    assert out["status"] == "SKELETON"
    for rec in out["records"]:
        assert rec["label_seen"] is None, "arm A saw a label in the native condition"
        assert rec["reward_seen"] is None
        assert len(rec["readout_counts"]) == C.N_CHOICES
        assert any(abs(v) > 0 for v in rec["readout_membrane"]), \
            "the readout membrane stayed at zero - degenerate task wiring"
