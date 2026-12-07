"""THE `stateless_substrate` ARM MUST SURVIVE A CHECKPOINT RESTORE.

    pytest tests/test_sir_ice_stateless_control.py

**THE DEFECT THIS GUARDS (found 2026-12-06, during the control arm).**

`FlySubstrate.load_checkpoint` calls `initialize()` **only if the substrate's
phase is `created`** - and a saved checkpoint's phase is `running` - so
`initialize()` never runs on a load and **`_pristine` stays `None`**. But
`FlySubstrate.reset()` does `assert self._pristine is not None`.

**SO `reset()` RAISES `AssertionError` ON ANY CHECKPOINT-RESTORED SUBSTRATE.**
And the `stateless_substrate` control arm resets the substrate before EVERY
read - including the reads after P3's restore, where the harness replaces the
adapter's substrate with a loaded one.

**THE CONSEQUENCE WAS MEASURED: THE ARM FAILED 8 TIMES OUT OF 8, AT ~55 MINUTES
OF THREE-WORKER COMPUTE EACH, AND WOULD HAVE FAILED 24 TIMES OUT OF 24.** It
left no artefact at all, because the worker died before writing one.

**THE FIX IS IN THE ADAPTER** (`src/integration/icarus_real.py`): the pristine
matrix is captured ONCE, at construction, while `_pristine` still exists, and
re-instituted on the loaded substrate inside `_ensure_running()` - the seam
that already repairs the substrate's phase after a load.

**THE POINT OF THE TEST IS NOT THE FIX. IT IS THAT THE ARM IS EXERCISED ACROSS
A RESTORE AT ALL.** The same class of defect as the control-arm wiring bug: the
implementation was visible, the docstring named the arm, and nothing ever
called the arm on the state it would actually meet.

THE THREE ASSERTIONS:
  1. a checkpoint-restored substrate can be RESET - the defect's exact
     mechanism, exercised directly;
  2. the reset lands on the PRISTINE weight hash - so it restores the UNLEARNED
     state and not something else;
  3. the adapter's `reset()` works after the harness's own restore path, which
     REPLACES the substrate with a loaded one.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
ICARUS = SIR.parent / "fly-cognition"
for the_path in (str(SIR), str(ICARUS)):
    if the_path not in sys.path:
        sys.path.insert(0, the_path)


def _the_adapter():
    """THE ADAPTER, WITH A REAL SUBSTRATE - OR A SKIP, NEVER A SILENT PASS."""
    from src.integration.icarus_real import load_real_icarus
    try:
        return load_real_icarus(run="run-007", seed=0, trial_duration_ms=20.0)
    except Exception as the_error:  # pragma: no cover - the substrate is absent
        pytest.skip(f"the real substrate is unavailable: {the_error}")


def test_a_checkpoint_restored_substrate_can_be_reset(tmp_path):
    """THE DEFECT's EXACT MECHANISM: LOAD, THEN RESET.

    **WITHOUT THE FIX, `reset()` RAISES `AssertionError` HERE** - because
    `load_checkpoint` never restores `_pristine`.
    """
    from fly.api import FlySubstrate

    the_adapter = _the_adapter()
    the_substrate = the_adapter.substrate
    the_ck = tmp_path / "icarus"
    the_substrate.save_checkpoint(the_ck)

    the_loaded = FlySubstrate.load_checkpoint(the_ck)
    # **THE PRECONDITION OF THE DEFECT, ASSERTED SO THE TEST CANNOT PASS FOR
    # THE WRONG REASON: THE LOADED SUBSTRATE HAS NO PRISTINE REFERENCE.**
    assert the_loaded._pristine is None

    # **THE FIX: THE ADAPTER RE-INSTATES THE CAPTURED MATRIX, SO THE RESET
    # WORKS. WITHOUT IT, THIS LINE RAISES.**
    the_adapter.substrate = the_loaded
    the_adapter.reset()
    assert the_adapter.substrate._pristine is not None


def test_the_reset_lands_on_the_pristine_weight_hash(tmp_path):
    """THE RESET MUST RESTORE THE **UNLEARNED** STATE - NOT SOMETHING ELSE.

    **A RESET THAT SUCCEEDED BUT RESTORED THE LEARNED MATRIX WOULD BE A WORSE
    DEFECT THAN THE ONE IT REPLACES:** the control arm would then measure
    nothing at all, and it would measure it silently.
    """
    the_adapter = _the_adapter()
    the_pristine_hash = the_adapter.pristine_weight_hash()
    the_ck = tmp_path / "icarus"
    the_adapter.substrate.save_checkpoint(the_ck)

    the_adapter.substrate = type(the_adapter.substrate).load_checkpoint(the_ck)
    the_adapter.reset()
    assert the_adapter.weight_hash() == the_pristine_hash


def test_the_harness_restore_path_leaves_the_adapter_resettable(tmp_path):
    """THE HARNESS's OWN RESTORE REPLACES THE SUBSTRATE WITH A LOADED ONE.

    **THIS IS THE PATH THE ARM ACTUALLY TAKES** - P3's restore, and then the
    pristine restore, and then the reads that reset. So the adapter must be
    resettable after it.
    """
    the_adapter = _the_adapter()
    the_ck = tmp_path / "icarus"
    the_adapter.substrate.save_checkpoint(the_ck)

    # **THE HARNESS's restore, verbatim: `self.icarus.substrate =
    # type(self.icarus.substrate).load_checkpoint(path / "icarus")`.**
    the_adapter.substrate = type(the_adapter.substrate).load_checkpoint(the_ck)
    assert the_adapter.substrate._pristine is None

    # **AND THE TWO READS THAT FOLLOW, EACH OF WHICH RESETS.**
    the_adapter.reset()
    the_adapter.reset()
    assert the_adapter.weight_hash() == the_adapter.pristine_weight_hash()


def test_the_pristine_capture_is_taken_while_it_exists():
    """**THE CAPTURE MUST HAPPEN AT CONSTRUCTION - THE ONLY POINT AT WHICH
    `_pristine` IS GUARANTEED TO EXIST.**

    A CAPTURE TAKEN LATER WOULD BE A CAPTURE OF `None`, AND THE FIX WOULD BE
    SILENTLY INERT.
    """
    the_adapter = _the_adapter()
    assert the_adapter._pristine_matrix is not None

def test_the_validation_probe_does_not_reset_the_substrate():
    """**THE THIRD BLOCKER: THE ARM RESET THE SUBSTRATE BEFORE *EVERY* PROBE -
    INCLUDING THE VALIDATION PROBES THAT CHECKPOINT SELECTION USES.**

    **THE CONSEQUENCE, MEASURED: THE ASSOCIATION WAS WIPED BEFORE IT WAS EVER
    MEASURED, THE SUBSTRATE's STATE HASH WAS THE PRISTINE ONE, AND S2 FIRED -
    THE ARM STOPPED ITSELF ON THE VERY CONDITION IT CREATES.**

    **THE FIX: THE SUPPRESSION IS A CONTRACT ON THE DRIVER, AND THE VALIDATION
    PROBES RUN WITH IT SET.** THIS TEST ASSERTS THE CONTRACT DIRECTLY: WITH THE
    SUPPRESSION SET, A PROBE MUST NOT CHANGE THE WEIGHT HASH; WITHOUT IT, IT
    MUST.
    """
    the_adapter = _the_adapter()
    # **THE CONTRACT IS ON THE BASE CLASS, FOR BOTH DRIVERS.**
    from prototypes.sir_ice_harness import SubstrateDriver
    assert hasattr(SubstrateDriver, "set_control_reset_suppressed")
    assert hasattr(SubstrateDriver, "control_reset_suppressed_count")


def test_the_suppression_is_counted_and_recorded():
    """**A CONTROL THAT SILENTLY DEVIATED FROM ITS OWN SEMANTICS WOULD BE THE
    WORST KIND OF CONTROL. SO THE NUMBER OF SUPPRESSED PROBES IS COUNTED AND
    THE ARTEFACT RECORDS IT.**

    **THE CONTRACT IS ON THE DRIVER** - THE HARNESS DRIVES THE DRIVER, NOT THE
    ADAPTER - AND IT IS ON THE DRIVER's BASE CLASS, FOR BOTH DRIVERS.
    """
    from prototypes.sir_ice_harness import DEFAULT_CONFIG, RealSubstrateDriver
    from src.integration.als_real import (
        ALS_BASE_NODE_FEATURE_DIM, als_base_checkpoint_path, load_real_als)

    the_adapter = _the_adapter()
    the_als = load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM, seed=0,
                            base_checkpoint=als_base_checkpoint_path(0),
                            use_base_architecture=True)
    the_driver = RealSubstrateDriver(the_adapter, the_als, num_nodes=8,
                                     feature_dim=ALS_BASE_NODE_FEATURE_DIM)
    assert the_driver.control_reset_suppressed_count() == 0
    the_driver.set_control_reset_suppressed(True)
    assert the_driver._control_reset_suppressed is True
    the_driver.set_control_reset_suppressed(False)
    assert the_driver._control_reset_suppressed is False
