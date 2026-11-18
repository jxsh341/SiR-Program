"""Tests for the M1 loop and its capability verifiers.

The capability verifiers are the load-bearing part: each one must be able
to FAIL. A verifier that always returns DEMONSTRATED would make the whole
capability report meaningless, so every test below either shows a verifier
rejecting a broken input, or shows the loop's own invariants holding.

These tests run against SYNTHETIC doubles only -- they are fast and they
consume no substrate time. The real-substrate demonstration is a separate,
minute-scale operation (`scripts/m1_demo.py --substrate real`).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.m1.m1_capabilities import (verify_coordination, verify_learning,
                                    verify_memory_across_tasks, verify_planning,
                                    verify_recovery, _probe_distance)
from src.m1.m1_doubles import SyntheticALS, SyntheticIcarus
from src.m1.m1_loop import (DEMONSTRATED, NOT_DEMONSTRATED, PARTIAL,
                             M1Loop)

FEATURES = [0.1] * 16
CUE = "L_A"


def _loop():
    wm, am = SyntheticALS(), SyntheticIcarus()
    return M1Loop(wm, am, substrate_labels={"als": "synthetic", "icarus": "synthetic"})


# ---------------------------------------------------------------------------
# The loop itself
# ---------------------------------------------------------------------------


def test_loop_records_an_ordered_trajectory():
    loop = _loop()
    loop.encode(FEATURES, "x")
    loop.run_task("t", steps=2)
    loop.decode(FEATURES, "x")
    assert [s.index for s in loop.steps] == list(range(len(loop.steps)))
    assert [s.kind for s in loop.steps] == ["encode", "task", "decode"]


def test_loop_digest_is_content_addressed():
    a, b = _loop(), _loop()
    a.encode(FEATURES, "x")
    a.run_task("t", steps=2)
    b.encode(FEATURES, "x")
    b.run_task("t", steps=2)
    assert a.digest() == b.digest()
    b.decode(FEATURES, "x")
    assert a.digest() != b.digest()


def test_loop_checkpoint_restores_the_subsystems():
    loop = _loop()
    loop.encode(FEATURES, "x")
    ck = loop.checkpoint_state()
    loop.wm.als_step([0.9] * 16)
    loop.restore_state(ck)
    # the restored ALS carries the ORIGINAL encode, not the later one
    assert len(loop.wm.encoded) == 1
    assert loop.wm.encoded[0] == FEATURES


def test_loop_restore_preserves_the_icarus_association():
    loop = _loop()
    loop.acquire(CUE, n_trials=5, seed_base=1)
    ck = loop.checkpoint_state()
    loop.am.erase(loop.am.associations[CUE]["id"], 1.0)
    assert CUE not in loop.am.associations
    loop.restore_state(ck)
    assert CUE in loop.am.associations


# ---------------------------------------------------------------------------
# Capability verifiers -- each must be able to FAIL
# ---------------------------------------------------------------------------


def test_memory_across_tasks_fails_when_nothing_was_encoded():
    """No encode -> the decoded state matches a fresh ALS -> NOT DEMONSTRATED."""
    loop = _loop()

    def arrange_no_encode(loop):
        # deliberately do NOT encode
        loop.run_task("intervening", steps=3)

    result = verify_memory_across_tasks(loop, FEATURES, arrange=arrange_no_encode)
    assert result.status == NOT_DEMONSTRATED, result.evidence


def test_memory_across_tasks_passes_after_a_real_encode():
    loop = _loop()
    result = verify_memory_across_tasks(loop, FEATURES)
    assert result.status == DEMONSTRATED, result.evidence
    assert result.evidence["distance_from_matched_als"] > 0.0


def test_learning_fails_when_no_acquisition_happened():
    loop = _loop()

    def arrange_no_acquire(loop):
        return None   # deliberately do NOT acquire

    result = verify_learning(loop, CUE, n_trials=5, seed_base=1,
                             arrange=arrange_no_acquire)
    assert result.status == NOT_DEMONSTRATED, result.evidence
    assert result.evidence["changed"] is False


def test_learning_passes_after_acquisition():
    loop = _loop()
    result = verify_learning(loop, CUE, n_trials=5, seed_base=1)
    assert result.status == DEMONSTRATED, result.evidence
    assert result.evidence["post_readout_hz"] >= result.evidence["threshold_hz"]


def test_learning_is_partial_when_the_readout_moves_but_stays_below_threshold():
    """A substrate that changes without crossing the threshold is PARTIAL,
    not DEMONSTRATED and not NOT DEMONSTRATED."""
    class Weak(SyntheticIcarus):
        def acquire(self, cue, drive, n_trials, seed_base):
            rec = super().acquire(cue, drive, n_trials, seed_base)
            return rec

        def probe(self, cue):
            out = super().probe(cue)
            # changed, but never crosses 41.5 Hz
            return {"readout_hz": 12.0 if cue in self.associations else 0.0,
                    "threshold_hz": self.threshold_hz, "registered": cue in self.associations}

    loop = M1Loop(SyntheticALS(), Weak(),
                  substrate_labels={"als": "synthetic", "icarus": "synthetic"})
    result = verify_learning(loop, CUE, n_trials=5, seed_base=1)
    assert result.status == PARTIAL, result.evidence
    assert result.evidence["changed"] is True
    assert result.evidence["crossed_threshold"] is False


def test_planning_rejects_a_single_step_plan():
    loop = _loop()
    results = verify_planning(loop, "g", [{"step_id": "s1", "action": "only",
                                            "goal_ref": "g", "depends_on": ""}])
    reasoning = next(r for r in results if r.name == "multi_step_reasoning")
    assert reasoning.status == NOT_DEMONSTRATED, reasoning.evidence


def test_planning_rejects_an_unchained_plan():
    """Two steps that do NOT depend on each other are not reasoning."""
    loop = _loop()
    results = verify_planning(loop, "g", [
        {"step_id": "s1", "action": "a", "goal_ref": "g", "depends_on": ""},
        {"step_id": "s2", "action": "b", "goal_ref": "g", "depends_on": "NOPE"},
    ])
    reasoning = next(r for r in results if r.name == "multi_step_reasoning")
    assert reasoning.status == NOT_DEMONSTRATED, reasoning.evidence


def test_goal_directed_planning_rejects_a_fixed_script():
    """If the same plan comes back for a different goal, the planning is
    NOT goal-directed."""
    class FixedLoop(M1Loop):
        def plan_steps(self, goal, steps):
            # ignores the goal entirely
            return super().plan_steps(goal, [
                {"step_id": "f1", "action": "fixed_a", "goal_ref": goal, "depends_on": ""},
                {"step_id": "f2", "action": "fixed_b", "goal_ref": goal, "depends_on": "f1"},
            ])

    loop = FixedLoop(SyntheticALS(), SyntheticIcarus(),
                     substrate_labels={"als": "synthetic", "icarus": "synthetic"})
    results = verify_planning(loop, "g", [
        {"step_id": "s1", "action": "a", "goal_ref": "g", "depends_on": ""},
        {"step_id": "s2", "action": "b", "goal_ref": "g", "depends_on": "s1"},
    ])
    planning = next(r for r in results if r.name == "goal_directed_planning")
    assert planning.status == NOT_DEMONSTRATED, planning.evidence
    assert planning.evidence["alternate_plan_differs"] is False


def test_coordination_fails_when_icarus_supplies_nothing():
    """No acquisition -> Icarus supplies no value -> NOT DEMONSTRATED."""
    loop = _loop()

    def arrange_no_encode(loop):
        # encode, then wipe the ALS memory so it contributes nothing, and
        # acquire nothing so Icarus supplies no value either
        loop.encode(FEATURES, "c")
        loop.wm.encoded = []
        return None

    result = verify_coordination(loop, FEATURES, CUE, n_trials=5, seed_base=1,
                                 arrange=arrange_no_encode)
    # Icarus supplied nothing AND the ALS memory was wiped, so NEITHER
    # subsystem contributed: the verdict is NOT DEMONSTRATED.
    assert result.status == NOT_DEMONSTRATED, result.evidence
    assert result.evidence["icarus_supplied_value"] is False
    assert result.evidence["als_memory_preserved"] is False
    assert result.evidence["memories_are_separate"] is False


def test_coordination_fails_when_the_als_memory_is_clobbered():
    """If the ALS memory is destroyed, coordination fails even though
    Icarus supplied a value."""
    class Clobbering(SyntheticALS):
        """An ALS whose memory is wiped when the Icarus side retrieves."""

        def wipe(self):
            self.encoded = []

    loop = M1Loop(Clobbering(), SyntheticIcarus(),
                  substrate_labels={"als": "synthetic", "icarus": "synthetic"})

    def arrange_then_clobber(loop):
        loop.encode(FEATURES, "c")
        loop.run_task("coord_intervening", steps=2)
        # Icarus DOES acquire, so it will supply a value...
        loop.acquire(CUE, n_trials=5, seed_base=1)
        # ...but the retrieval wipes the ALS memory: the second store
        # overwrites the first
        original_retrieve = loop.am.present_cue

        def clobbering_retrieve(cue):
            out = original_retrieve(cue)
            loop.wm.wipe()
            return out

        loop.am.present_cue = clobbering_retrieve
        return None

    result = verify_coordination(loop, FEATURES, CUE, n_trials=5, seed_base=1,
                                 arrange=arrange_then_clobber)
    assert result.status == PARTIAL, result.evidence
    assert result.evidence["als_memory_preserved"] is False


def test_coordination_passes_when_both_contribute():
    loop = _loop()
    result = verify_coordination(loop, FEATURES, CUE, n_trials=5, seed_base=1)
    assert result.status == DEMONSTRATED, result.evidence
    assert result.evidence["icarus_supplied_value"] is True
    assert result.evidence["als_memory_preserved"] is True


def test_recovery_fails_when_the_checkpoint_is_empty():
    """A checkpoint that captured nothing cannot restore a carried cue."""
    loop = _loop()

    def arrange_empty(loop):
        # deliberately do NOT encode before the checkpoint
        return None

    result = verify_recovery(loop, FEATURES, arrange=arrange_empty)
    assert result.status == NOT_DEMONSTRATED, result.evidence


def test_the_wrong_cue_control_actually_MEASURES_when_no_sweep_ran():
    """The adapter's sweep detail is only populated when the RESOURCE symbol
    was presented, and the ordinary retrieval path does not present it. So
    the control has to measure the other cues ITSELF -- an empty control is
    not a control."""
    from src.m1.m1_capabilities import _wrong_cue_controls

    class MeasurableAM:
        """No last_retrieval_details -- the control must drive the probes."""

        def retrieve_location(self, location_id, seed=0):
            return {"supported": True, "location_id": location_id,
                    "readout_hz": 83.0 if location_id == "L_A" else 0.0,
                    "associations": ["assoc_a"] if location_id == "L_A" else [],
                    "retrieved": location_id == "L_A",
                    "threshold_hz": 41.5}

    class L:
        am = MeasurableAM()

    out = _wrong_cue_controls(L(), "L_A")
    assert out["readouts_hz"] == {"L_B": 0.0, "L_C": 0.0, "L_D": 0.0}, out
    assert out["all_below_threshold"] is True, out
    assert out["no_wrong_cue_association_registered"] is True, out


def test_the_wrong_cue_control_is_recorded_not_hidden():
    """The Icarus threshold (41.5 Hz) sits BELOW the measured innate response
    of an unrelated cue (U1: 72-79 Hz), so a readout above threshold is not
    by itself evidence of a retrieval. The other location cues are the
    wrong-cue controls and their readouts must be RECORDED -- including the
    case where a wrong cue clears the threshold."""
    from src.m1.m1_capabilities import _wrong_cue_controls

    class SweepALS:
        """Not used; the control reads the Icarus adapter's sweep detail."""

    class SweepAM:
        last_retrieval_details = {
            "L_A": {"readout_hz": 83.0, "associations": ["assoc_a"]},
            "L_B": {"readout_hz": 0.0, "associations": []},
            "L_C": {"readout_hz": 74.0, "associations": []},
        }

    class L:
        am = SweepAM()

    out = _wrong_cue_controls(L(), "L_A")
    assert out["readouts_hz"] == {"L_B": 0.0, "L_C": 74.0}, out
    # L_C cleared the threshold -- the control must REPORT that, not filter it
    assert out["all_below_threshold"] is False, out
    assert out["above_threshold"] == {"L_C": 74.0}, out


def test_the_decoder_margin_is_DIAGNOSTIC_NOT_A_DECISION_SIGNAL():
    """The margin must remain DIAGNOSTIC. It may be recorded as evidence;
    it must never gate a verdict.

    The existing trust-policy safeguard still applies: a high-margin decode
    is not automatically a trusted one. If the margin ever reached a
    comparison, a near-tie decode could be promoted to a pass -- or a
    low-margin correct decode demoted -- and the capability report would
    silently be gated on a quantity that was never frozen as a criterion.
    """
    import ast
    from pathlib import Path as _P

    for rel in ("src/m1/m1_capabilities.py", "src/m1/m1_loop.py"):
        tree = ast.parse((_P(__file__).resolve().parents[1] / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            # any COMPARISON involving a margin-ish name is a decision
            if isinstance(node, ast.Compare):
                src = ast.dump(node)
                assert "margin" not in src.lower(), (
                    f"{rel}:{node.lineno} -- the decoder margin reaches a "
                    "comparison, so it has become a decision signal")
            # and any boolean operator combining a margin with something else
            if isinstance(node, ast.BoolOp):
                src = ast.dump(node)
                assert "margin" not in src.lower(), (
                    f"{rel}:{node.lineno} -- the decoder margin reaches a "
                    "boolean decision")


def test_the_decoder_margin_is_surfaced_not_dropped():
    """The decoder reports a MARGIN -- how decisively the cue was recovered.
    The loop must not drop it: without it the capability report loses the
    only quantitative statement of decode quality, and a near-tie between
    two cells would look identical to a clean recovery."""
    class MarginALS(SyntheticALS):
        def read_back_state(self):
            return [1.0, 0.0]

        def decode_state(self, state):
            return {"cell": [0, 0], "margin": 0.75, "score": 0.9,
                    "class_index": 0, "decoder_sha256": "abc"}

    loop = M1Loop(MarginALS(), SyntheticIcarus(),
                  substrate_labels={"als": "synthetic", "icarus": "synthetic"},
                  als_cell=[0, 0])
    rec = loop.decode_cue()
    assert rec.get("decoder_margin") == 0.75, rec
    assert rec.get("decoder_score") == 0.9, rec


def test_control_cue_baseline_is_a_different_cell():
    """The memory comparison uses a CONTROL-CUE baseline: the identical
    protocol with a DIFFERENT cue. It must be a different cell from the
    given one, or the comparison measures nothing."""
    from src.m1.m1_loop import M1Loop

    class TwoCellALS(SyntheticALS):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.readback = {"cue_cells": [[0, 0], [1, 1]], "delay": 2}

        def codebook_row(self, cell):
            return [float(cell[0]), float(cell[1])]

        def decode_state(self, state):
            # the first cell in the state wins
            idx = 0 if state[0] >= state[1] else 1
            return {"cell": self.readback["cue_cells"][idx]}

        def present_cue(self, cell, row=None):
            self.encoded.append(list(row or cell))

        def hold_after_delay(self, delay):
            self._hold = delay

        def read_back_state(self):
            return [1.0, 0.0]

    loop = M1Loop(TwoCellALS(), SyntheticIcarus(),
                  substrate_labels={"als": "synthetic", "icarus": "synthetic"},
                  als_cell=[0, 0])
    control = loop.als_control_cell()
    assert control == [1, 1], control
    assert control != loop.als_cell


def test_probe_distance_is_zero_for_identical_probes():
    assert _probe_distance({"norm": 1.0, "steps": 2}, {"norm": 1.0, "steps": 2}) == 0.0
    assert _probe_distance({"norm": 1.0}, {"norm": 2.0}) == 1.0


def test_probe_distance_handles_nested_dictionaries():
    a = {"outer": {"x": 1.0, "y": 2.0}}
    b = {"outer": {"x": 1.0, "y": 3.0}}
    assert _probe_distance(a, b) == 1.0


# ---------------------------------------------------------------------------
# The executable demonstration
# ---------------------------------------------------------------------------


def test_synthetic_demo_runs_and_reports_all_six_capabilities():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "m1_demo", ROOT / "scripts" / "m1_demo.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    report = mod.run_demo("synthetic")
    assert len(report.capabilities) == 6
    assert {c.name for c in report.capabilities} == set(
        ("memory_across_tasks", "multi_step_reasoning", "goal_directed_planning",
         "learning_and_adaptation", "continuity_and_recovery", "coordination"))
    # every capability carries a substrate label and a non-empty detail
    for c in report.capabilities:
        assert c.substrate in ("synthetic", "real_als", "real_icarus", "both", "loop")
        assert c.detail
    # the report must state its own limitations
    assert report.limitations
    assert any("not a preregistered experiment" in lim for lim in report.limitations)
