"""The backend hand-off correction in `src/integration/icarus_real.py`.

**THE FIRST REAL CAPACITY RUN (2026-12-24) STOPPED BECAUSE EVERY EXECUTION
RAISED `TypeError: FlySubstrate.__init__() got an unexpected keyword
argument 'backend'`** - the shim passed `backend=` into the live fly API,
which has never carried the parameter (`git log -S backend -- fly/api.py`
is empty at the bound substrate revision). THE CORRECTION: THE SHIM
CONSTRUCTS THE REFERENCE SUBSTRATE PLAINLY AND **REFUSES, LOUDLY, ANY
REQUEST FOR THE COMPILED PATHWAY ON THE LIVE TREE** - a silent downgrade
would make a failed acceleration look like a successful one, which is the
shim's own declared principle.

**NO TEST HERE LOADS THE REAL SUBSTRATE OR RUNS A TRIAL.** The fly API and
the SIR-side wrapper are replaced by recorders, so these tests exercise
the HAND-OFF only: the construction call must carry NO `backend` kwarg,
and the compiled request must raise BEFORE any construction.
"""
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.integration.icarus_real as the_shim  # noqa: E402


class _TheFakeSubstrate:
    """A stand-in that records how it was constructed."""

    the_calls: list = []

    @classmethod
    def from_snapshot(cls, the_snapshot, **the_kwargs):
        cls.the_calls.append(dict(the_kwargs))
        return cls()

    def __init__(self):
        self.node_ids = [0, 1]


def _the_snapshot_repo(tmp_path):
    """A minimal snapshot tree, enough to pass the shim's existence check."""
    the_repo = tmp_path
    (the_repo / "data" / "processed" / "neuprint_snapshots" / "run-007"
     ).mkdir(parents=True, exist_ok=True)
    (the_repo / "data" / "processed" / "neuprint_snapshots" / "run-007"
     / "connectivity_matrix_signed.npz").write_bytes(b"x")
    return the_repo


def _the_handoff(monkeypatch, the_repo, **the_overrides):
    """Call the shim's loader with the fly API and the wrapper replaced by
    recorders, so ONLY the backend hand-off is under test."""
    the_calls: list = []
    _TheFakeSubstrate.the_calls = the_calls
    the_fly = types.ModuleType("fly")
    the_api = types.ModuleType("fly.api")
    the_api.FlySubstrate = _TheFakeSubstrate
    the_fly.api = the_api
    monkeypatch.setitem(sys.modules, "fly", the_fly)
    monkeypatch.setitem(sys.modules, "fly.api", the_api)
    monkeypatch.setattr(the_shim, "_load_populations", lambda the_repo: {})
    monkeypatch.setattr(the_shim, "_load_cue_populations",
                        lambda the_repo: {})
    monkeypatch.setattr(the_shim, "RealIcarusSubstrate",
                        lambda *a, **k: the_calls)
    monkeypatch.setattr(the_shim, "MN9_L", 0)
    the_payload = dict(run="run-007", trial_duration_ms=100.0, seed=0)
    the_payload.update(the_overrides)
    the_result = the_shim.load_real_icarus(repo=the_repo, **the_payload)
    return the_result, the_calls


def test_the_default_backend_constructs_without_the_backend_kwarg(
        monkeypatch, tmp_path):
    """THE DEFAULT PATH (`SIR_ICE_BACKEND` UNSET -> `reference`): the
    construction must carry NO `backend` kwarg - the exact kwarg that
    crashed every execution of the first stage."""
    monkeypatch.delenv("SIR_ICE_BACKEND", raising=False)
    the_result, the_calls = _the_handoff(monkeypatch, _the_snapshot_repo(tmp_path))
    assert len(the_calls) == 1, the_calls
    assert "backend" not in the_calls[0], the_calls


def test_an_explicit_reference_backend_constructs_without_the_kwarg(
        monkeypatch, tmp_path):
    monkeypatch.delenv("SIR_ICE_BACKEND", raising=False)
    _the_result, the_calls = _the_handoff(
        monkeypatch, _the_snapshot_repo(tmp_path), backend="reference")
    assert len(the_calls) == 1, the_calls
    assert "backend" not in the_calls[0], the_calls


def test_the_compiled_backend_is_refused_loudly_on_the_live_tree(
        monkeypatch, tmp_path):
    """THE NO-SILENT-DOWNGRADE PROPERTY: a compiled request must RAISE
    BEFORE any construction - never fall back to the reference quietly."""
    monkeypatch.setenv("SIR_ICE_BACKEND", "compiled")
    with pytest.raises(RuntimeError, match="not available on the live fly"):
        _the_handoff(monkeypatch, _the_snapshot_repo(tmp_path))
    assert _TheFakeSubstrate.the_calls == [], (
        "the compiled request must be refused BEFORE any construction")


def test_an_unknown_backend_is_still_refused(monkeypatch, tmp_path):
    """THE ORIGINAL CONTRACT IS UNCHANGED: an unknown value raises."""
    monkeypatch.setenv("SIR_ICE_BACKEND", "turbo")
    with pytest.raises(ValueError, match="not one of"):
        _the_handoff(monkeypatch, _the_snapshot_repo(tmp_path))
    assert _TheFakeSubstrate.the_calls == []
