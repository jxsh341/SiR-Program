"""Tests for the COORDINATION arrangement -- the redundant acquisition.

The coordination verifier asks whether the two subsystems each contribute a
value the other cannot supply, and whether the ALS memory survives the
Icarus retrieval. It does not ask whether the association can be learned:
the learning verifier learned it, and that association is carried through
the continuity verifier's restore.

Re-acquiring was redundant work that changed the substrate's state between
the two measurements -- so the two verdicts were taken on DIFFERENT
substrate states -- and at dose 40 under the leg-2 arm it was the
redundant acquisition ALONE that exceeded the substrate's per-trial spike
budget and cost the cell its coordination capability.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import (_association_present,
                                      _coordination_arrangement)


class _FakeAdapter:
    def __init__(self, n_associations=0, acquire_raises=False):
        self.n_associations = n_associations
        self.acquire_raises = acquire_raises
        self.acquired = []
        self.coordination_arrangement = None

    def probe(self, cue):
        return {"n_associations": self.n_associations}

    def acquire(self, cue, drive, n_trials, seed_base):
        if self.acquire_raises:
            raise RuntimeError("the substrate refused the acquisition")
        self.acquired.append((cue, n_trials, seed_base))
        self.n_associations = 1
        return {"id": "assoc_test", "n_edges": 3}


class _FakeLoop:
    def __init__(self, am, als_cell=(3, 4)):
        self.am = am
        self.als_cell = als_cell
        self.encoded = []
        self.tasks = []

    def encode_cue(self, cell):
        self.encoded.append(("als", cell))

    def run_task(self, name, steps=0):
        self.tasks.append((name, steps))


def test_the_association_presence_is_a_measured_fact():
    am = _FakeAdapter(n_associations=0)
    assert _association_present(am, "L_D") is False
    am.n_associations = 1
    assert _association_present(am, "L_D") is True


def test_a_probe_that_raises_is_not_evidence_of_an_association():
    class _Broken(_FakeAdapter):
        def probe(self, cue):
            raise RuntimeError("the substrate could not be probed")
    assert _association_present(_Broken(), "L_D") is False


def test_the_arrangement_does_NOT_acquire_when_the_association_survived():
    am = _FakeAdapter(n_associations=1)
    loop = _FakeLoop(am)
    _coordination_arrangement(loop, "L_D", 40, 9620000)(loop)
    assert am.acquired == [], "the arrangement re-acquired a present association"
    assert am.coordination_arrangement["association_present_before_acquisition"] is True
    assert am.coordination_arrangement["acquired_by_the_arrangement"] is False


def test_the_arrangement_acquires_when_the_association_is_ABSENT():
    am = _FakeAdapter(n_associations=0)
    loop = _FakeLoop(am)
    _coordination_arrangement(loop, "L_D", 40, 9620000)(loop)
    assert am.acquired == [("L_D", 40, 9620000)]
    assert am.coordination_arrangement["acquired_by_the_arrangement"] is True


def test_the_arrangement_still_does_the_ALS_side_steps():
    """The arrangement owns the WHOLE setup: without the ALS-side steps the
    coordination verifier would be measuring an absent ALS memory."""
    am = _FakeAdapter(n_associations=1)
    loop = _FakeLoop(am)
    _coordination_arrangement(loop, "L_D", 40, 9620000)(loop)
    assert loop.encoded == [("als", (3, 4))]
    assert loop.tasks == [("coord_intervening", 2)]
