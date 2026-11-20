"""Tests for the COORDINATION arrangement -- under the verifier contract.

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

The arrangement is now a CONTRACT arrangement, and the contract makes the
rule STRONGER than the old ad-hoc check: the coordination verifier is a
CONSUMER of a state it does not own, so it may not create that state AT
ALL -- not merely "not when the association is already there". If the
state is absent, the capability is NOT EVALUATED (it leaves the
denominator); it is never quietly re-created.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.m1.verifier_contract import (ContractEnforcer, association_handler,
                                        association_ids, association_present,
                                        m1_contracts)
from scripts.m1_repeatability import _contract_arrangement


class _FakeSubstrate:
    def __init__(self):
        self.matrix = None
        self.associations = {}


class _FakeAdapter:
    def __init__(self, n_associations=0, acquire_raises=False):
        self.n_associations = n_associations
        self.acquire_raises = acquire_raises
        self.acquired = []
        self.coordination_arrangement = None
        self._substrate = _FakeSubstrate()

    def probe(self, cue):
        return {"n_associations": self.n_associations}

    def acquire(self, cue, drive, n_trials, seed_base):
        if self.acquire_raises:
            raise RuntimeError("the substrate refused the acquisition")
        self.acquired.append((cue, n_trials, seed_base))
        self.n_associations = 1
        self._substrate.associations["assoc_test"] = {
            "cue": [1], "edges": [], "footprint_sha256": "fp", "n_trials": n_trials}
        return {"id": "assoc_test", "n_edges": 3}

    def present_cue(self, cue):
        class R:
            pass
        r = R()
        r.associations = [{"id": aid} for aid in self._substrate.associations]
        return r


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


def _enforcer(loop):
    return ContractEnforcer(loop, m1_contracts("L_D"))


def _establish(loop, enforcer, dose=40, seed_base=9620000):
    """The learning capability establishes the association."""
    handler = association_handler(loop, "L_D", n_trials=dose,
                                  seed_base=seed_base)
    return enforcer.resolve("learning_and_adaptation", [handler])


def test_the_association_presence_is_a_measured_fact():
    am = _FakeAdapter(n_associations=0)
    assert association_present(am, "L_D") is False
    am.n_associations = 1
    assert association_present(am, "L_D") is True


def test_a_probe_that_raises_is_not_evidence_of_an_association():
    class _Broken(_FakeAdapter):
        def probe(self, cue):
            raise RuntimeError("the substrate could not be probed")
    assert association_present(_Broken(), "L_D") is False


def test_the_arrangement_does_NOT_acquire_when_the_association_survived():
    am = _FakeAdapter(n_associations=0)
    loop = _FakeLoop(am)
    enforcer = _enforcer(loop)
    _establish(loop, enforcer)

    arrange = _contract_arrangement(loop, enforcer, "L_D", "coordination",
                                    40, 9620000, enable_acquire=False)
    out = arrange(loop)

    # the LEARNING capability acquired once; the coordination arrangement
    # must add no acquisition of its own
    assert len(am.acquired) == 1, (
        "the coordination arrangement re-acquired a present association")
    assert out["resolutions"][0]["action"] == "reused"
    assert am.coordination_arrangement["association_present_before_acquisition"] is True
    assert am.coordination_arrangement["acquired_by_the_arrangement"] is False


def test_the_arrangement_CANNOT_acquire_when_the_association_is_ABSENT():
    """STRONGER than the old ad-hoc check.

    The old arrangement acquired when the association was absent. The
    contract forbids it: the coordination verifier does not OWN the
    association, so it may not create it. The capability is NOT EVALUATED,
    and the substrate is untouched.
    """
    am = _FakeAdapter(n_associations=0)
    loop = _FakeLoop(am)
    enforcer = _enforcer(loop)

    arrange = _contract_arrangement(loop, enforcer, "L_D", "coordination",
                                    40, 9620000, enable_acquire=False)
    out = arrange(loop)

    assert am.acquired == [], (
        "a capability that consumes state it does not own must not create it")
    assert out["resolutions"][0]["action"] == "absent_not_acquirable"
    assert out["evaluated"] is False
    assert "icarus_association:L_D" in out["unresolved"]


def test_the_arrangement_still_does_the_ALS_side_steps():
    """The arrangement owns the WHOLE setup: without the ALS-side steps the
    coordination verifier would be measuring an absent ALS memory."""
    am = _FakeAdapter(n_associations=1)
    loop = _FakeLoop(am)
    enforcer = _enforcer(loop)
    _establish(loop, enforcer)

    def als_steps(l):
        if l.als_cell:
            l.encode_cue(l.als_cell)
        else:
            l.encode([], label="coord_location")
        l.run_task("coord_intervening", steps=2)

    arrange = _contract_arrangement(loop, enforcer, "L_D", "coordination",
                                    40, 9620000, enable_acquire=False,
                                    before=als_steps)
    arrange(loop)

    assert loop.encoded == [("als", (3, 4))]
    assert loop.tasks == [("coord_intervening", 2)]


def test_the_association_ids_are_read_from_the_substrate():
    am = _FakeAdapter(n_associations=0)
    assert association_ids(am, "L_D") == []
    am.acquire("L_D", {"value": ["L_D"]}, 40, 9620000)
    assert association_ids(am, "L_D") == ["assoc_test"]
