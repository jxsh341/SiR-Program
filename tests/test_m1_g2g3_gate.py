"""Tests for the CORRECTED G2/G3 gate path.

WHAT THESE TESTS ESTABLISH.

1. The corrected path removes each of the three defects:
   F9 (the hand-off substitution), F12 (the swapped result fields) and the
   plan divergence.
2. The frozen v5.1 package STILL EXHIBITS each defect, and is unchanged --
   so the remediation is a successor, not an edit, and the historical
   record stays honest.
3. The V6 contract is the enforcement mechanism: the corrected path's
   results pass the V6 uniform-result check, and the frozen path's do not.

NO EXECUTION, NO SEED, NO FREEZE. The tests read the frozen package's
RECORDED artefacts -- the gate record and the preregistration -- and they
exercise the corrected path's plumbing. The gate's probe, the part that
runs a unit, is supplied by the caller at authorization time and is not
run here.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.g2g3_gate import (GateRefusal, plan_from_preregistration,
                               readback_identity, resolve_readback,
                               run_gate, selection_identity)
from src.m1.v6_contract import check_gate_result_uniform, plan_hash

GATES_PATH = ROOT / "results" / "m1_stage3_v51" / "gates.json"
PREREG_PATH = ROOT / "results" / "m1_stage3_v51" / "preregistration.json"
MANIFEST_PATH = ROOT / "results" / "m1_stage3_v51" / "FROZEN_PROTOCOL_MANIFEST.json"


@pytest.fixture(scope="session")
def frozen_gates() -> dict:
    return json.loads(GATES_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def frozen_prereg() -> dict:
    return json.loads(PREREG_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def g3_selection(frozen_gates: dict) -> dict:
    g3 = next(r for r in frozen_gates["results"] if r["id"] == "G3")
    return g3["evidence"]["selected"]


@pytest.fixture(scope="session")
def frozen_g7(frozen_gates: dict) -> dict:
    return next(r for r in frozen_gates["results"] if r["id"] == "G7")


# ---------------------------------------------- the selection's identity
def test_the_recorded_selection_carries_NO_identity(g3_selection: dict):
    """The frozen G3 selection has no decoder identity: `sha256` is null.

    This is why the F9 substitution was not merely unnoticed -- it was
    UNDETECTABLE.
    """
    assert (g3_selection.get("decoder") or {}).get("sha256") is None


def test_the_corrected_path_computes_one(g3_selection: dict):
    readback = resolve_readback(g3_selection)
    identity = readback["decoder_sha256"]
    assert isinstance(identity, str) and len(identity) == 64
    assert readback_identity(readback) == identity


def test_the_identity_is_content_addressed(g3_selection: dict):
    changed = json.loads(json.dumps(g3_selection))
    changed["decoder"]["W"] = [[x + 1 for x in row] for row in
                               changed["decoder"]["W"]]
    assert selection_identity(changed) != selection_identity(g3_selection)


def test_the_resolved_readback_carries_the_SELECTED_decoder(g3_selection: dict):
    readback = resolve_readback(g3_selection)
    assert readback["decoder"] == g3_selection["decoder"]
    assert readback["cue_prototypes"] == g3_selection["cue_prototypes"]
    assert readback["delay"] == g3_selection["delay"]


def test_a_selection_with_no_decoder_is_refused():
    """A selection with everything EXCEPT the decoder -- so that only the
    decoder rule can catch it."""
    with pytest.raises(GateRefusal):
        resolve_readback({"candidate": "C5", "delay": 6,
                          "cue_prototypes": [[1.0]], "cue_cells": [[0, 0]]})


def test_an_empty_selection_is_refused():
    with pytest.raises(GateRefusal):
        resolve_readback({})


def test_a_selection_with_no_cue_prototypes_is_refused(g3_selection: dict):
    broken = dict(g3_selection)
    broken["cue_prototypes"] = []
    with pytest.raises(GateRefusal):
        resolve_readback(broken)


def test_a_selection_with_no_cue_cells_is_refused(g3_selection: dict):
    broken = json.loads(json.dumps(g3_selection))
    broken["cue_cells"] = []
    broken["decoder"]["cells"] = []
    with pytest.raises(GateRefusal):
        resolve_readback(broken)


# ---------------------------------------------- F9: the hand-off
def test_the_gate_refuses_an_executor_readback_that_is_not_the_selection(
        g3_selection: dict, frozen_prereg: dict):
    """The F9 fix: the executor's read-back must be the one the gate
    resolved, or the gate certifies a decoder the executor does not use."""
    other = json.loads(json.dumps(g3_selection))
    other["decoder"]["W"] = [[x + 1 for x in row] for row in
                             other["decoder"]["W"]]
    executor_readback = resolve_readback(other)

    called = []

    def probe(readback, plan):
        called.append(1)
        return [{"check": "never", "ok": True, "detail": None}]

    result = run_gate("G7", g3_selection, executor_readback, frozen_prereg,
                      probe)
    assert result.passed is False
    assert "would certify a decoder the executor does not use" in result.detail
    assert called == [], "the gate must refuse BEFORE the probe runs"
    assert result.evidence["handoff"]["sender_id"] != \
        result.evidence["handoff"]["receiver_id"]


def test_the_gate_accepts_the_selection_it_resolved(g3_selection: dict,
                                                    frozen_prereg: dict):
    """With a preregistration that carries a plan, the matching read-back
    passes the hand-off."""
    prereg = dict(frozen_prereg)
    prereg["plan"] = {"task": {"interrupt_after": 6}}

    def probe(readback, plan):
        return [{"check": "the_probe_ran", "ok": True, "detail": None}]

    result = run_gate("G7", g3_selection, resolve_readback(g3_selection),
                      prereg, probe)
    assert result.passed is True
    assert result.evidence["checks"][0]["check"] == "the_probe_ran"
    assert result.evidence["handoff"]["sender_id"] == \
        result.evidence["handoff"]["receiver_id"]


def test_the_corrected_path_has_NO_PATH_TO_A_FILE():
    """The structural form of the F9 fix: the read-back resolver takes a
    selection and nothing else. There is no path argument to reach a file
    with -- the substitution is not possible, not merely detected."""
    import inspect
    params = list(inspect.signature(resolve_readback).parameters)
    assert params == ["selection"]


def test_the_gate_fails_when_a_probe_check_fails(g3_selection: dict,
                                                 frozen_prereg: dict):
    """The probe's verdict is the gate's verdict."""
    prereg = dict(frozen_prereg)
    prereg["plan"] = {"task": {"interrupt_after": 6}}
    result = run_gate("G7", g3_selection, resolve_readback(g3_selection),
                      prereg,
                      lambda rb, plan: [{"check": "one", "ok": True,
                                         "detail": None},
                                        {"check": "two", "ok": False,
                                         "detail": "it failed"}])
    assert result.passed is False
    assert "1/2 checks passed" in result.detail


def test_the_result_records_the_handoff(g3_selection: dict,
                                        frozen_prereg: dict):
    prereg = dict(frozen_prereg)
    prereg["plan"] = {"task": {"interrupt_after": 6}}
    result = run_gate("G7", g3_selection, resolve_readback(g3_selection),
                      prereg,
                      lambda rb, plan: [{"check": "c", "ok": True,
                                         "detail": None}])
    handoff = result.evidence["handoff"]
    assert handoff["sender_id"] == handoff["receiver_id"]
    assert handoff["sender_id"] == result.evidence["readback_identity"]


# ---------------------------------------------- F12: the result structure
def test_the_corrected_result_is_uniform(g3_selection: dict,
                                         frozen_prereg: dict):
    prereg = dict(frozen_prereg)
    prereg["plan"] = {"task": {"interrupt_after": 6}}

    def probe(readback, plan):
        return [{"check": "c", "ok": True, "detail": None}]

    result = run_gate("G7", g3_selection, resolve_readback(g3_selection),
                      prereg, probe)
    assert check_gate_result_uniform([result]).passed is True


def test_the_FROZEN_G7_result_is_NOT_uniform(frozen_g7: dict):
    """The characterisation: in the frozen record, G7 is the ONLY gate
    whose `detail` is a dict and whose `evidence` is a string."""
    assert isinstance(frozen_g7["detail"], dict)
    assert isinstance(frozen_g7["evidence"], str)
    assert check_gate_result_uniform([frozen_g7]).passed is False


def test_every_OTHER_frozen_gate_is_uniform(frozen_gates: dict):
    """So the defect is G7's alone -- and the uniformity rule is not a
    blanket refusal."""
    others = [r for r in frozen_gates["results"] if r["id"] != "G7"]
    assert len(others) == 6
    for r in others:
        assert isinstance(r["detail"], str)
        assert isinstance(r["evidence"], dict)


def test_the_frozen_gate_class_swaps_its_fields():
    """The frozen `GateResult` takes (gid, ok, detail, evidence) and G7
    passes them in the wrong order."""
    from scripts.v51_gates import GateResult as FrozenGateResult
    bad = FrozenGateResult("G7", False, {"checks": []}, "a string")
    assert isinstance(bad.detail, dict)
    assert isinstance(bad.evidence, str)
    assert check_gate_result_uniform([bad]).passed is False


# ---------------------------------------------- the plan divergence
def test_the_FROZEN_preregistration_carries_NO_PLAN(frozen_prereg: dict):
    """The executor's plan lives in the EXECUTOR's code, and the gate
    built its own -- so no preregistered plan existed for the gate to
    certify."""
    assert "plan" not in frozen_prereg
    with pytest.raises(GateRefusal):
        plan_from_preregistration(frozen_prereg)


def test_the_corrected_gate_refuses_a_preregistration_with_no_plan(
        g3_selection: dict, frozen_prereg: dict):
    result = run_gate("G7", g3_selection,
                      resolve_readback(g3_selection), frozen_prereg,
                      lambda rb, plan: [{"check": "never", "ok": True,
                                         "detail": None}])
    assert result.passed is False
    assert "no plan" in result.detail


def test_the_corrected_gate_refuses_a_plan_with_no_interrupt_point(
        g3_selection: dict, frozen_prereg: dict):
    prereg = dict(frozen_prereg)
    prereg["plan"] = {"task": {"interrupt_after": None}}
    with pytest.raises(GateRefusal):
        plan_from_preregistration(prereg)


def test_the_FROZEN_G7_plan_diverges_from_the_executor_plan():
    """The characterisation: G7 built `interrupt_after: None` while the
    executor ran `6`."""
    gates_src = (ROOT / "scripts" / "v51_gates.py").read_text(encoding="utf-8")
    execute_src = (ROOT / "scripts" / "v51_execute.py").read_text(encoding="utf-8")
    assert '{"task": {"interrupt_after": None}}' in gates_src
    assert '"interrupt_after": 6' in execute_src


def test_the_corrected_gate_refuses_an_executor_plan_that_differs(
        g3_selection: dict, frozen_prereg: dict):
    prereg = dict(frozen_prereg)
    prereg["plan"] = {"task": {"interrupt_after": 6}}
    result = run_gate("G7", g3_selection, resolve_readback(g3_selection),
                      prereg,
                      lambda rb, plan: [{"check": "never", "ok": True,
                                         "detail": None}],
                      executor_plan={"task": {"interrupt_after": 9}})
    assert result.passed is False
    assert "never runs" in result.detail


def test_the_corrected_gate_accepts_a_matching_executor_plan(
        g3_selection: dict, frozen_prereg: dict):
    prereg = dict(frozen_prereg)
    plan = {"task": {"interrupt_after": 6}}
    prereg["plan"] = plan
    result = run_gate("G7", g3_selection, resolve_readback(g3_selection),
                      prereg,
                      lambda rb, p: [{"check": "c", "ok": True, "detail": None}],
                      executor_plan=plan)
    assert result.passed is True
    assert result.evidence["plan_sha256"] == plan_hash(plan)
    assert result.evidence["executor_plan_sha256"] == plan_hash(plan)


# ---------------------------------------------- the frozen package is intact
def test_the_frozen_package_is_UNCHANGED_by_the_remediation():
    """The remediation is a successor: the frozen files still hash to what
    the manifest pins, and they still carry the defects."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pins = manifest["pinned_file_sha256"]
    for rel in ("scripts/v51_gates.py", "src/m1/stage3_matrix_v51.py"):
        digest = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert digest == pins[rel], f"{rel} changed"


def test_the_FROZEN_runner_loads_its_readback_from_disk():
    """The characterisation of F9: the frozen runner reaches for the file
    instead of using the read-back its caller passed."""
    src = (ROOT / "src" / "m1" / "stage3_matrix_v51.py").read_text(
        encoding="utf-8")
    assert "als_readback = load_frozen_readback(gates_path or GATES_PATH)" \
        in src
