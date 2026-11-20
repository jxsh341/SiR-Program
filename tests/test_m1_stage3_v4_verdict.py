"""Tests for the frozen V4 verdict-analysis script (V4 review finding F2).

The script is READ-ONLY: it reads the execution evidence and prints the verdict.
These tests exercise its derivation logic against SYNTHETIC evidence in a temp
directory. They never touch the real V4 package.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "stage3_v4_verdict_analysis.py"

spec = importlib.util.spec_from_file_location("v4_verdict", SCRIPT)
v4v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v4v)


def _prereg() -> dict:
    return {
        "protocol_id": "M1-STAGE3-V4",
        "protocol_version": "4.0.0",
        "scope": {
            "new_units": ["e2e-seed200", "e2e-seed201",
                          "e2e-icarus-only-seed200", "e2e-icarus-only-seed201"],
            "evidence_classes": {
                "not_established_by_v4": ["E is not re-established", "A-D rest on V2",
                                          "V4 cannot qualify M1 on its own"],
                "known_limitations_carried_into_v4": ["footprint", "disarm"],
            },
        },
    }


def _write_package(tmp_path: Path, units: dict) -> Path:
    pkg = tmp_path / "results" / "m1_stage3_v4"
    (pkg / "execution").mkdir(parents=True)
    (pkg / "preregistration.json").write_text(json.dumps(_prereg()))
    (pkg / "execution" / "units.json").write_text(json.dumps({"units": units}))
    return pkg


def _unit(uid: str, status: str, endpoints: dict) -> dict:
    return {"status": status, "outcome": {"endpoints": endpoints}}


RESTORE_OK = {"complete": True, "boundary_resumed_complete": True, "retrieved": True,
              "acquisition_ok_in_unit": True, "journal_chain_valid": True,
              "plan_changed_after_perturbation": False, "obstacle_replanned": False,
              "repeated_completed_actions": 0}


def test_restore_verdict_is_satisfied_even_when_the_unit_status_is_failed(tmp_path, monkeypatch, capsys):
    """THE KEY CASE: the frozen gate is unsatisfiable, so the unit is FAILED,
    but the restore-relevant endpoints are all satisfied. The verdict must be
    'restore_path_satisfied' — NOT a failed restore."""
    units = {
        "e2e-seed200": _unit("e2e-seed200", "FAILED", RESTORE_OK),
        "e2e-seed201": _unit("e2e-seed201", "FAILED", RESTORE_OK),
        "e2e-icarus-only-seed200": _unit("e2e-icarus-only-seed200", "COMPLETED", {}),
        "e2e-icarus-only-seed201": _unit("e2e-icarus-only-seed201", "COMPLETED", {}),
    }
    pkg = _write_package(tmp_path, units)
    monkeypatch.setattr(v4v, "V4", pkg)
    monkeypatch.setattr(v4v, "EXEC", pkg / "execution")
    v4v.main()
    out = json.loads(capsys.readouterr().out)
    rv = out["restore_verdict"]
    assert rv["n_units"] == 2
    assert rv["n_restore_path_satisfied"] == 2
    assert rv["resolved"] is True
    assert out["m1_verdict"] == "M1 NOT QUALIFIED"
    assert out["sir_maturity"] == "Level 1"


def test_a_genuinely_failed_restore_is_reported_as_not_satisfied(tmp_path, monkeypatch, capsys):
    """If a restore-relevant endpoint is false, the verdict must say so."""
    bad = dict(RESTORE_OK, boundary_resumed_complete=False)
    units = {
        "e2e-seed200": _unit("e2e-seed200", "FAILED", bad),
        "e2e-seed201": _unit("e2e-seed201", "FAILED", RESTORE_OK),
    }
    pkg = _write_package(tmp_path, units)
    monkeypatch.setattr(v4v, "V4", pkg)
    monkeypatch.setattr(v4v, "EXEC", pkg / "execution")
    v4v.main()
    out = json.loads(capsys.readouterr().out)
    rv = out["restore_verdict"]
    assert rv["n_restore_path_satisfied"] == 1
    assert rv["resolved"] is False
    assert rv["not_satisfied"] == ["e2e-seed200"]


def test_the_structural_gate_caveat_is_always_reported(tmp_path, monkeypatch, capsys):
    """Whatever the evidence, the report must state the structural gate so the
    result cannot be misread as a failed restore."""
    pkg = _write_package(tmp_path, {"e2e-seed200": _unit("e2e-seed200", "FAILED", RESTORE_OK)})
    monkeypatch.setattr(v4v, "V4", pkg)
    monkeypatch.setattr(v4v, "EXEC", pkg / "execution")
    v4v.main()
    out = json.loads(capsys.readouterr().out)
    caveat = out["structural_gate_caveat"]
    assert caveat["pre_existing"] is True
    assert caveat["introduced_by_R1"] is False
    assert caveat["repaired"] is False
    assert "not a verdict" in caveat["consequence"]
    assert "plan_changed_after_perturbation" in caveat["finding"]


def test_the_report_always_states_m1_is_not_qualified_and_level_1(tmp_path, monkeypatch, capsys):
    pkg = _write_package(tmp_path, {"e2e-seed200": _unit("e2e-seed200", "FAILED", RESTORE_OK)})
    monkeypatch.setattr(v4v, "V4", pkg)
    monkeypatch.setattr(v4v, "EXEC", pkg / "execution")
    v4v.main()
    out = json.loads(capsys.readouterr().out)
    assert out["m1_verdict"] == "M1 NOT QUALIFIED"
    assert out["sir_maturity"] == "Level 1"
    assert any("E" in s for s in out["cannot_establish"])


def test_the_verdict_script_writes_nothing(tmp_path, monkeypatch, capsys):
    """READ-ONLY: running the analysis must not create or modify any file."""
    pkg = _write_package(tmp_path, {"e2e-seed200": _unit("e2e-seed200", "FAILED", RESTORE_OK)})
    monkeypatch.setattr(v4v, "V4", pkg)
    monkeypatch.setattr(v4v, "EXEC", pkg / "execution")
    before = {p: p.stat().st_mtime_ns for p in pkg.rglob("*") if p.is_file()}
    v4v.main()
    capsys.readouterr()
    after = {p: p.stat().st_mtime_ns for p in pkg.rglob("*") if p.is_file()}
    assert before == after
    assert len(list(pkg.rglob("*"))) == len(before) + 1  # only the two dirs + 2 files
