"""Tests for the DENOMINATOR treatment of a run that raises.

A run that raises is a FAILURE of that configuration and must stay in the
denominator -- unless the failure was an instrument fault, in which case the
criterion was never exercised at all. The distinction is made by the CAUSE
the message carries, never by the exception type.

Dropping a limit violation out of the denominator reports the arm as
cleaner than it is, which is the direction that matters: a missing
observation must never read as a success.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import (_failure_cause, aggregate)

LIMIT_ERROR = ("LifecycleError: stability guard fired: "
               "max_spikes_per_trial exceeded: 151030 > 150000")
INSTRUMENT_ERROR = "ImportError: No module named 'fly'"
OTHER_GUARD_ERROR = "LifecycleError: stability guard fired: some other limit"

CAPS = ("memory_across_tasks", "learning_and_adaptation")


def _run(statuses=None, error=None):
    return {"label": "x", "capability_status": dict(statuses or {}),
            "readout_hz": None if error else 10.0, "error": error}


def test_the_cause_is_classified_from_the_message():
    assert _failure_cause(LIMIT_ERROR) == "LIMIT_VIOLATION"
    assert _failure_cause(OTHER_GUARD_ERROR) == "GUARD_OTHER"
    assert _failure_cause(INSTRUMENT_ERROR) == "INSTRUMENT_FAULT"


def test_a_limit_violation_STAYS_in_the_denominator_as_a_failure():
    runs = [_run({"memory_across_tasks": "DEMONSTRATED",
                  "learning_and_adaptation": "DEMONSTRATED"}),
            _run({"memory_across_tasks": "DEMONSTRATED"}, error=LIMIT_ERROR)]
    a = aggregate(runs)
    learn = a["per_capability"]["learning_and_adaptation"]
    # the rejected run is IN the denominator and did NOT demonstrate it
    assert learn["exercised"] == 2
    assert learn["demonstrated"] == 1
    assert a["n_limit_violations"] == 1
    assert a["n_not_evaluated"] == 0
    # the verdict it DID reach before the failure stands
    mem = a["per_capability"]["memory_across_tasks"]
    assert mem["demonstrated"] == 2
    assert mem["exercised"] == 2


def test_an_instrument_fault_is_NOT_evaluated_and_leaves_the_denominator():
    runs = [_run({"memory_across_tasks": "DEMONSTRATED",
                  "learning_and_adaptation": "DEMONSTRATED"}),
            _run({}, error=INSTRUMENT_ERROR)]
    a = aggregate(runs)
    learn = a["per_capability"]["learning_and_adaptation"]
    # the faulted run never exercised the criterion, so it is NOT in the
    # denominator -- and it is reported as not evaluated
    assert learn["exercised"] == 1
    assert learn["demonstrated"] == 1
    assert a["n_not_evaluated"] == 1
    assert a["n_limit_violations"] == 0


def test_dropping_the_rejected_run_would_change_the_verdict():
    """The defect this test pins: without the denominator treatment the
    same evidence reads as a clean 1/1 instead of 1/2."""
    runs = [_run({"learning_and_adaptation": "DEMONSTRATED"}),
            _run({}, error=LIMIT_ERROR)]
    treated = aggregate(runs)["per_capability"]["learning_and_adaptation"]
    dropped = aggregate(runs[:1])["per_capability"]["learning_and_adaptation"]
    assert treated["exercised"] == 2
    assert dropped["exercised"] == 1
    assert treated["wilson_95"][1] < dropped["wilson_95"][1]


def test_the_verdicts_a_failed_run_reached_are_preserved():
    runs = [_run({"memory_across_tasks": "DEMONSTRATED"}, error=LIMIT_ERROR)]
    a = aggregate(runs)
    assert a["per_capability"]["memory_across_tasks"]["demonstrated"] == 1
