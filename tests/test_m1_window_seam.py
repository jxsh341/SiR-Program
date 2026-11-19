"""Tests for the acquisition-window SEAM in the M1 repeatability harness.

The standing experimental-integrity requirement says an experimental arm must
prove that its intended manipulation actually OCCURRED, not merely that the
arm executed successfully. For the window axis the manipulation is the
substrate's eligibility rule, so the test asserts that the value the
SUBSTRATE reports is the value that was requested -- and that the substrate
is the thing being read, not the harness's intent.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import (_set_acquisition_window,
                                      _substrate_window, WINDOW_LEG1,
                                      WINDOW_LEG2)


class _FakeLearning:
    def __init__(self, window):
        self.window_hops = window
        self.armed = []

    def arm(self, config=None, window_hops=None):
        if window_hops is not None:
            self.window_hops = window_hops
        self.armed.append(window_hops)


class _FakeSubstrate:
    def __init__(self, window=WINDOW_LEG1):
        self.learning = _FakeLearning(window)


class _FakeAdapter:
    def __init__(self, window=WINDOW_LEG1):
        self._substrate = _FakeSubstrate(window)

    def _load(self):
        return self._substrate


class _FakeLoop:
    def __init__(self, am):
        self.am = am


def test_the_window_reaches_the_substrate_and_is_read_back_from_it():
    am = _FakeAdapter()
    got = _set_acquisition_window(am, WINDOW_LEG2)
    assert got == WINDOW_LEG2
    # read back from the SUBSTRATE, not from the harness's intent
    assert _substrate_window(_FakeLoop(am)) == WINDOW_LEG2
    assert am._substrate.learning.window_hops == WINDOW_LEG2


def test_the_frozen_window_is_the_default_on_a_fresh_substrate():
    am = _FakeAdapter()
    assert _substrate_window(_FakeLoop(am)) == WINDOW_LEG1


def test_an_unrecognised_window_is_refused_before_the_substrate_is_touched():
    am = _FakeAdapter()
    with pytest.raises(ValueError):
        _set_acquisition_window(am, 7)
    # the substrate was not modified
    assert am._substrate.learning.window_hops == WINDOW_LEG1
    assert am._substrate.learning.armed == []


def test_the_window_can_be_selected_back_to_the_frozen_definition():
    am = _FakeAdapter()
    _set_acquisition_window(am, WINDOW_LEG2)
    assert _set_acquisition_window(am, WINDOW_LEG1) == WINDOW_LEG1
    assert _substrate_window(_FakeLoop(am)) == WINDOW_LEG1


def test_a_substrate_that_refuses_the_window_is_reported_not_ignored():
    """If the substrate does not take the window, that is a FAILURE, not a
    detail: a run whose mechanism is not the requested one would be
    evidence about the wrong mechanism."""
    class _Stubborn(_FakeAdapter):
        def _load(self):
            class _S:
                def __init__(self):
                    self.learning = _FakeLearning(WINDOW_LEG1)
                def arm(self, config=None, window_hops=None):
                    # refuses to change
                    pass
            return _S()

    with pytest.raises(RuntimeError):
        _set_acquisition_window(_Stubborn(), WINDOW_LEG2)


def test_a_loop_without_a_substrate_reports_no_window():
    class _NoSubstrate:
        pass
    assert _substrate_window(_NoSubstrate()) is None
