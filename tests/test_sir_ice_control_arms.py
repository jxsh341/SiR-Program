"""THE CONTROL ARMS ARE WIRED. **THIS TEST EXISTS BECAUSE THEY WERE NOT.**

    pytest tests/test_sir_ice_control_arms.py

**THE DEFECT THIS TEST GUARDS.** The harness's driver implements all six
preregistered control arms, and `run_cell_run` has always accepted a `control`
argument and passed it to `driver.set_control(...)` - **but NOTHING EVER PASSED
ONE.** The worker called `run_cell_run(args.cell, args.seed, args.restart)`
with no control, and the scheduler names a control unit by the COMPOUND cell
string `C3/<arm>`, which `config.arm()` then refused with a KeyError.

**So the 144 CONTROL ARMS WERE NEVER EXECUTABLE.** The KeyError is the SAFE
failure - nothing ran, and nothing could be miscounted - but it means the
control arm was never wired, and that was found only because the execution was
about to start. **A control unit that ran as a plain C3 would have been a
control arm that measured nothing, and it would have been counted as one** -
which is the same class of defect as the acceptance instrument's arithmetic bug,
where the measurement stopped measuring and 39 of 39 readiness checks passed.

THE ASSERTIONS:
  1. a compound cell string is PARSED, and the arm reaches the driver;
  2. an UNKNOWN arm is REFUSED, rather than silently running as a plain C3;
  3. the ARTEFACT records the control arm and the compound identity, so a
     control unit is distinguishable from the plain C3 unit it shadows;
  4. the SIX ARMS THE HARNESS OWNS ARE THE SIX THE QUEUE BUILDS - one
     definition, so the queue and the harness cannot disagree.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (  # noqa: E402
    CONTROL_ARMS, DEFAULT_CONFIG, DoubleSubstrateDriver, Harness)
from prototypes.sir_ice_scheduler import (  # noqa: E402
    CONTROL_ARMS as THE_QUEUE_ARMS, build_control_queue)


def test_the_queue_and_the_harness_agree_on_the_six_arms():
    """ONE DEFINITION. THE QUEUE AND THE HARNESS CANNOT DISAGREE."""
    assert THE_QUEUE_ARMS == CONTROL_ARMS
    assert len(CONTROL_ARMS) == 6


def test_the_control_queue_is_144_units_and_every_one_is_compound():
    """EVERY CONTROL UNIT IS NAMED `C3/<arm>` - THE COMPOUND FORM."""
    the_units = build_control_queue(DEFAULT_CONFIG)
    assert len(the_units) == 144
    for the_unit in the_units:
        the_cell, the_arm = the_unit.cell.split("/", 1)
        assert the_cell == "C3"
        assert the_arm in CONTROL_ARMS


def test_an_unknown_control_arm_is_refused(tmp_path):
    """AN UNKNOWN ARM MUST NOT RUN AS A PLAIN C3.

    **THIS IS THE ASSERTION THAT MATTERS MOST.** A control unit that ran
    without its arm would be a control arm that measured nothing, and it would
    be counted.
    """
    the_harness = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "bad")
    with pytest.raises(ValueError) as the_error:
        the_harness.run_cell_run("C3/not_a_registered_arm", 0, 0)
    assert "not one of the registered six" in str(the_error.value)


def test_the_compound_string_reaches_the_driver_as_the_control(tmp_path):
    """THE PARSE: `C3/<arm>` BECOMES THE CELL `C3` AND THE ARM `<arm>`."""
    the_harness = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "ctl")
    the_seen = {}
    the_original = the_harness.driver.set_control

    def the_recording_set_control(mode):
        the_seen["the_control"] = mode
        return the_original(mode)

    the_harness.driver.set_control = the_recording_set_control
    the_harness.run_cell_run("C3/shuffled_response", 0, 0)
    assert the_seen.get("the_control") == "shuffled_response"


def test_the_artefact_records_the_control_arm_and_the_compound_identity(tmp_path):
    """A CONTROL UNIT MUST BE DISTINGUISHABLE FROM THE PLAIN C3 IT SHADOWS."""
    the_harness = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "ctl")
    the_result = the_harness.run_cell_run("C3/random_channel", 0, 0)
    assert the_result["control"] == "random_channel"
    assert the_result["cell"] == "C3/random_channel"
    # **AND THE PLAIN C3 UNIT STILL RECORDS NO CONTROL**, so the two cannot be
    # confused in the ledger, in the artefact or in the analysis.
    the_plain = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "plain")
    the_plain_result = the_plain.run_cell_run("C3", 0, 0)
    assert the_plain_result["control"] is None
    assert the_plain_result["cell"] == "C3"
