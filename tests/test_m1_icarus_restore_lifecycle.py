"""R1 regression tests: phase-aware Icarus restoration + failure classification.

Why these tests exist
---------------------
The V3 execution failed 10 of 30 units with
``LifecycleError: initialize() from running``. Root cause:
``FlySubstrate.import_state`` restores the phase recorded at export time
(fly/api.py:563), so a snapshot taken while the substrate was RUNNING imports
as RUNNING; the adapter then called ``initialize()`` unconditionally, which the
substrate forbids from any phase other than CREATED (fly/api.py:266-268).

These tests exercise the REAL ``fly.api`` substrate class — not a mock — with a
tiny in-memory 3-node matrix, so the lifecycle contract under test is the
substrate's own. No snapshot, no acquisition, no simulation: the substrate is
never run, only created, phase-advanced, exported and imported.

The lifecycle states covered are exactly the four named in the remediation
review: fresh (CREATED), initialized (INITIALIZED), running (RUNNING), and
restored (a snapshot round-tripped through export_state/import_state).

The classification tests cover the second defect: ``classify_exception`` used
to label ANY ``LifecycleError`` as GUARD_FIRED, which misreported the restore
defect as a spike-guard event. Guard detection must remain exact — the guard
message is the only source of the guard string in the Icarus repository.

If the Icarus repository is not importable, the substrate-lifecycle tests are
SKIPPED (never silently passed), consistent with the convention in
``tests/test_m1_real_icarus.py``.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from src.m1.stage3_matrix import classify_exception

REPO = Path(__file__).resolve().parents[1]
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")

try:  # the real substrate class, imported read-only
    if str(ICARUS_REPO) not in sys.path:
        sys.path.insert(0, str(ICARUS_REPO))
    from fly.api import FlySubstrate, LifecycleError, Phase  # noqa: E402

    HAVE_FLY = True
except Exception:  # pragma: no cover - environment without the Icarus repo
    HAVE_FLY = False

requires_fly = pytest.mark.skipif(
    not HAVE_FLY, reason="the Icarus repository (fly.api) is not importable on this host")


def _substrate():
    """A 3-node in-memory substrate. No snapshot, no simulation."""
    import numpy as np
    from scipy import sparse

    matrix = sparse.csr_matrix(np.array([[0.0, 1.0, 0.0],
                                         [1.0, 0.0, 1.0],
                                         [0.0, 1.0, 0.0]]))
    return FlySubstrate(matrix, [0, 1, 2])


# ---------------------------------------------------------------- lifecycle


@requires_fly
def test_fresh_substrate_starts_created():
    """The fresh state: CREATED, and initialize() is legal from here."""
    s = _substrate()
    assert s.phase == Phase.CREATED
    s.initialize()
    assert s.phase == Phase.INITIALIZED
    s.resume()
    assert s.phase == Phase.RUNNING


@requires_fly
def test_initialized_substrate_cannot_be_re_initialized():
    """The substrate's own contract: initialize() is legal ONLY from CREATED."""
    s = _substrate()
    s.initialize()
    with pytest.raises(LifecycleError):
        s.initialize()


@requires_fly
def test_running_substrate_cannot_be_re_initialized():
    """The exact condition the V3 restore path hit."""
    s = _substrate()
    s.initialize()
    s.resume()
    assert s.phase == Phase.RUNNING
    with pytest.raises(LifecycleError):
        s.initialize()


@requires_fly
def test_import_state_restores_the_exported_phase():
    """import_state restores the exported phase — the root cause of the defect.

    A snapshot exported while RUNNING imports as RUNNING, so a restore must not
    call initialize() on it.
    """
    s = _substrate()
    s.initialize()
    s.resume()
    exported = s.export_state()
    assert exported["phase"] == "running"
    imported = FlySubstrate.import_state(exported)
    assert imported.phase == Phase.RUNNING


@requires_fly
def test_import_state_of_a_created_snapshot_imports_as_created():
    """A snapshot exported before initialize() imports as CREATED."""
    s = _substrate()
    exported = s.export_state()
    assert exported["phase"] == "created"
    imported = FlySubstrate.import_state(exported)
    assert imported.phase == Phase.CREATED


@requires_fly
def test_restore_of_a_running_snapshot_does_not_raise_and_yields_running():
    """THE REGRESSION TEST for the V3 defect.

    Restoring a RUNNING snapshot must not raise, and the restored substrate
    must be RUNNING. Before the fix this raised
    ``LifecycleError: initialize() from running``.
    """
    from src.m1.real_icarus import RealIcarusAssociativeMemory

    s = _substrate()
    s.initialize()
    s.resume()
    handle = {"exported_state": s.export_state(), "locations": {}}

    adapter = RealIcarusAssociativeMemory(repo=ICARUS_REPO, learning_enabled=False)
    adapter.restore(handle)                      # must not raise

    assert adapter._substrate is not None
    assert adapter._substrate.phase == Phase.RUNNING


@requires_fly
def test_restore_of_each_importable_phase_reaches_running():
    """CREATED / INITIALIZED / RUNNING / PAUSED all restore to RUNNING."""
    from src.m1.real_icarus import RealIcarusAssociativeMemory

    for build in ("created", "initialized", "running", "paused"):
        s = _substrate()
        if build in ("initialized", "running", "paused"):
            s.initialize()
        if build in ("running", "paused"):
            s.resume()
        if build == "paused":
            s.pause()
        assert s.phase.value == build

        adapter = RealIcarusAssociativeMemory(repo=ICARUS_REPO, learning_enabled=False)
        adapter.restore({"exported_state": s.export_state(), "locations": {}})
        assert adapter._substrate.phase == Phase.RUNNING, build


@requires_fly
def test_restore_preserves_the_locations_map():
    """The restore carries the location bookkeeping across, unchanged."""
    from src.m1.real_icarus import RealIcarusAssociativeMemory

    s = _substrate()
    s.initialize()
    s.resume()
    handle = {"exported_state": s.export_state(), "locations": {"L_A": [1, 2]}}
    adapter = RealIcarusAssociativeMemory(repo=ICARUS_REPO, learning_enabled=False)
    adapter.restore(handle)
    assert adapter._locations == {"L_A": [1, 2]}


@requires_fly
def test_restore_leaves_learning_disarmed_when_the_adapter_disables_it():
    """A probe-only adapter must never come back with plasticity armed."""
    from src.m1.real_icarus import RealIcarusAssociativeMemory

    s = _substrate()
    s.initialize()
    s.resume()
    adapter = RealIcarusAssociativeMemory(repo=ICARUS_REPO, learning_enabled=False)
    adapter.restore({"exported_state": s.export_state(), "locations": {}})
    assert not adapter._substrate.learning.enabled


# ------------------------------------------------------------ classification


class _LifecycleError(RuntimeError):
    """A lifecycle-contract error that is NOT the substrate's own type.

    Deliberately named with a leading underscore so it can never be confused
    with the substrate's real ``LifecycleError``. The regression tests below
    that matter for the classification defect use the REAL class, imported
    from ``fly.api``, because the defect was specifically that the OLD
    type-based rule matched on ``type(exc).__name__ == "LifecycleError"``.
    A fake with a different name cannot detect a regression to that rule.
    """


def test_classify_exception_still_detects_the_stability_guard():
    """Guard detection is preserved EXACTLY (message-based)."""
    exc = _LifecycleError("stability guard fired: max_spikes_per_trial exceeded: 163356 > 150000")
    assert classify_exception(exc) == "GUARD_FIRED"


def test_classify_exception_does_not_labour_a_restore_fault_as_a_guard_event():
    """THE REGRESSION TEST for the classification defect.

    'initialize() from running' is a lifecycle-contract violation, not a
    spike-guard event. It must be FAILED, so the recorded cause is the true
    cause and the guard-event count is not inflated.
    """
    exc = _LifecycleError("initialize() from running")
    assert classify_exception(exc) == "FAILED"


@requires_fly
def test_classify_exception_on_the_real_substrate_exception_type():
    """PINS THE ROOT CAUSE: the REAL ``fly.api.LifecycleError`` must be FAILED.

    This is the test that actually detects a regression to the old
    type-based rule (``type(exc).__name__ == "LifecycleError"``). The other
    classification tests use a fake class whose name differs from the
    substrate's, so they cannot observe that rule at all — the fix's
    behaviour would look correct to them even if the fix were reverted.

    The production exception class IS named ``LifecycleError``
    (fly/api.py:50), so the old rule classified the V3 restore fault
    'initialize() from running' as GUARD_FIRED. This test fails if that
    rule is ever restored.
    """
    exc = LifecycleError("initialize() from running")
    assert type(exc).__name__ == "LifecycleError"
    assert classify_exception(exc) == "FAILED", (
        "the REAL substrate LifecycleError was classified as "
        f"{classify_exception(exc)}; the type-based rule has regressed")


@requires_fly
def test_classify_exception_detects_a_real_guard_event_from_the_substrate_type():
    """The genuine guard event, raised with the REAL exception type, is still
    GUARD_FIRED. The fix must not have broken guard detection."""
    exc = LifecycleError("stability guard fired: max_spikes_per_trial exceeded: 163356 > 150000")
    assert classify_exception(exc) == "GUARD_FIRED"


@requires_fly
def test_classify_exception_on_real_substrate_type_leaves_other_violations_failed():
    """Every OTHER lifecycle violation raised by the substrate's own class is
    an integration fault, not a guard event."""
    for message in ("subsystem is shut down",
                    "operation requires ['running'], in initialized",
                    "acquire() requires learning armed (learning.arm())",
                    "already shut down"):
        assert classify_exception(LifecycleError(message)) == "FAILED", message


def test_classify_exception_leaves_other_lifecycle_violations_failed():
    for message in ("subsystem is shut down",
                    "operation requires ['running'], in initialized",
                    "acquire() requires learning armed (learning.arm())",
                    "already shut down"):
        assert classify_exception(_LifecycleError(message)) == "FAILED", message


def test_classify_exception_leaves_ordinary_exceptions_failed():
    assert classify_exception(ValueError("boom")) == "FAILED"
    assert classify_exception(RuntimeError("boom")) == "FAILED"


def test_classify_exception_detects_a_guard_message_regardless_of_type():
    """The guard is detected by its message, so it is found even when the
    exception type is not the substrate's LifecycleError."""
    assert classify_exception(RuntimeError("stability guard fired: x")) == "GUARD_FIRED"
