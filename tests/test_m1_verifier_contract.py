"""Tests for the M1 verifier contract.

THE CONTRACT UNDER TEST (src/m1/verifier_contract.py):
  R1 state ownership -- a capability that consumes state it does not own
     must not create it;
  R2 reuse when present, acquire only when absent;
  R3 the branch taken is RECORDED, not assumed;
  R4 measurement isolation -- the experimental state does not change during
     a measurement except through a declared transition;
  R5 the verdict is tied to a state identity (a fingerprint).

The fast tests use a DOUBLE adapter, so the rules are exercised
deterministically. Two tests use the REAL substrate, because one property
cannot be established on a double: a READ-ONLY PROBE must not change the
fingerprint (if it did, the isolation detector would fire on every
measurement and the detector would be useless).

The regression suite is proven NON-VACUOUS by mutation:
``scripts/mutation_check_verifier_contract.py`` reverts each rule in a
scratch copy and asserts that the corresponding test FAILS.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.verifier_contract import (  # noqa: E402
    CapabilityContract,
    ContractEnforcer,
    ContractLedger,
    StateHandler,
    association_handler,
    association_present,
    m1_contracts,
    substrate_state_fingerprint,
)


# ---------------------------------------------------------------------------
# doubles
# ---------------------------------------------------------------------------


class FakeLearning:
    def __init__(self, window_hops: int = 1) -> None:
        self.window_hops = window_hops

    def to_dict(self) -> dict:
        return {"window_hops": self.window_hops}


class FakeSubstrate:
    """A substrate handle with no real matrix -- the fingerprint's domains
    (associations, learning configuration) are still real."""

    def __init__(self) -> None:
        self.matrix = None
        self.associations = {}
        self.learning = FakeLearning()


class FakeAdapter:
    def __init__(self, n_associations: int = 0) -> None:
        self._substrate = FakeSubstrate()
        self.n_associations = n_associations
        self.acquisitions = []
        self.restores = 0

    def probe(self, cue: str) -> dict:
        return {"n_associations": self.n_associations, "readout_hz": 0.0}

    def acquire(self, cue, value, n_trials, seed_base):
        self.n_associations += 1
        rec = {"id": f"assoc-{self.n_associations}", "n_edges": n_trials,
               "footprint_sha256": f"fp-{self.n_associations}"}
        self.acquisitions.append({"cue": cue, "n_trials": n_trials,
                                  "seed_base": seed_base})
        self._substrate.associations[rec["id"]] = {
            "cue": [1, 2, 3], "edges": [], "footprint_sha256": rec["footprint_sha256"],
            "n_trials": n_trials}
        self._substrate.learning = FakeLearning(window_hops=2)
        return rec

    def restore(self, state) -> None:
        self.restores += 1
        self._substrate.associations = dict(state.get("associations", {}))

    def present_cue(self, cue):
        class R:
            pass
        r = R()
        r.associations = [{"id": aid} for aid in self._substrate.associations]
        return r


class FakeLoop:
    def __init__(self, adapter: FakeAdapter) -> None:
        self.am = adapter


def _enforcer(loop, contracts, **kw) -> ContractEnforcer:
    return ContractEnforcer(loop, contracts, **kw)


# ---------------------------------------------------------------------------
# R2 / R3 -- reuse, acquire, and the recorded branch
# ---------------------------------------------------------------------------


def test_the_END_to_END_view_counts_a_missing_prerequisite_as_a_FAILURE():
    """A criterion whose prerequisite was ABSENT is not a success.

    This rule was previously unpinned: the mutation check pointed at this
    test's name, but no such test existed, and pytest exits non-zero when
    no test matches -- so the check counted a vacuous "kill". The control
    discipline exposed it. V6's analysis imports this very function, so
    the rule is now pinned where it is used.
    """
    from src.m1.verifier_contract import (NOT_EVALUATED,
                                          end_to_end_view)
    runs = [
        {"capability_status": {"acquire": "DEMONSTRATED",
                               "use": "DEMONSTRATED"}},
        {"capability_status": {"acquire": "DEMONSTRATED",
                               "use": NOT_EVALUATED}},
        {"capability_status": {"acquire": "DEMONSTRATED",
                               "use": "NOT_DEMONSTRATED"}},
    ]
    out = end_to_end_view(runs, ["acquire", "use"])
    assert out["runs"] == 3
    assert out["all_capabilities_demonstrated"] == 1
    assert out["runs_with_a_missing_prerequisite"] == 1
    assert out["success_rate"] == pytest.approx(1 / 3)
    assert out["statuses"] == ["DEMONSTRATED", "NOT_DEMONSTRATED",
                               "NOT_DEMONSTRATED"]


def test_state_present_is_reused_without_acquisition():
    """A consumer that finds the state present must NOT touch the substrate.

    The state is the association THIS RUN established, so the run first
    establishes it (as the learning capability does) and the consumer then
    finds it.
    """
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=123)
    enforcer.resolve("learning_and_adaptation", [handler])
    n_after_learning = len(loop.am.acquisitions)

    out = enforcer.resolve("coordination", [handler])

    assert out["resolutions"][0]["action"] == "reused"
    assert out["resolutions"][0]["present"] is True
    assert out["evaluated"] is True
    # THE DECISIVE ASSERTION: the substrate was not modified.
    assert len(loop.am.acquisitions) == n_after_learning
    assert len(enforcer.ledger.acquisitions) == 1


def test_an_INNATE_association_is_not_the_state_this_run_owns():
    """PRESENCE IS NOT OWNERSHIP.

    The characterized substrate ships with INNATE associations for the
    location cues -- that is where the innate readout comes from. A state
    probe that only asked "does the substrate hold an association for this
    cue?" would say "yes" from the start, and the owner would REUSE an
    innate association instead of establishing its own: the run would
    measure a substrate it never changed, and the learning verdict would be
    a claim about nothing this run did.

    The owned state is the association THIS RUN established, identified by
    its id.
    """
    # the substrate already carries an association for the cue -- an INNATE one
    loop = FakeLoop(FakeAdapter(n_associations=1))
    loop.am._substrate.associations["assoc_innate"] = {
        "cue": [1, 2, 3], "edges": [], "footprint_sha256": "fp-innate",
        "n_trials": 0}
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=123)

    out = enforcer.resolve("learning_and_adaptation", [handler])

    assert out["resolutions"][0]["action"] == "acquired", (
        "an innate association must not satisfy the owner's state")
    assert len(loop.am.acquisitions) == 1
    assert loop.am.acquisitions[0]["n_trials"] == 20
    # and the run's own association is the one now established -- NOT the
    # innate one, which the substrate already carried
    assert len(enforcer.established_ids()) == 1
    assert "assoc_innate" not in enforcer.established_ids()
    # THE EVIDENCE for the ownership rule: the resolution records the ids
    # the substrate held at the moment of the decision (the innate one) and
    # the ids the run had established (none) -- alongside the acquisition
    # record, not instead of it.
    detail = out["resolutions"][0]["detail"]
    assert detail["association_ids_now"] == ["assoc_innate"]
    assert detail["established_ids"] == []
    assert detail["id"] is not None


def test_a_state_that_survives_the_restore_is_reused():
    """The association the learning verifier established survives the
    continuity verifier's restore, so the consumers REUSE it."""
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=123)
    enforcer.resolve("learning_and_adaptation", [handler])

    # the continuity verifier's restore carries the association through
    loop.am.restore({"associations": dict(loop.am._substrate.associations)})

    out = enforcer.resolve("coordination", [handler])
    assert out["resolutions"][0]["action"] == "reused"
    assert out["evaluated"] is True


def test_a_state_LOST_by_the_restore_is_not_evaluated():
    """If the restore dropped the association, the consumer may not create
    it -- so the capability is NOT EVALUATED, not failed."""
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=123)
    enforcer.resolve("learning_and_adaptation", [handler])

    # a restore that DROPS the association
    loop.am.restore({"associations": {}})

    out = enforcer.resolve("coordination", [handler])
    assert out["resolutions"][0]["action"] == "absent_not_acquirable"
    assert out["evaluated"] is False
    assert len(loop.am.acquisitions) == 1


def test_state_absent_is_acquired_when_the_contract_permits_it():
    """The owner of a state may create it, and the branch is recorded."""
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=123)

    out = enforcer.resolve("learning_and_adaptation", [handler])

    assert out["resolutions"][0]["action"] == "acquired"
    assert out["evaluated"] is True
    assert len(loop.am.acquisitions) == 1
    assert loop.am.acquisitions[0]["n_trials"] == 20
    # the acquisition's own record is carried into the evidence
    assert out["resolutions"][0]["detail"]["id"] == "assoc-1"


def test_consumer_that_may_not_acquire_does_not_acquire():
    """R1: a capability that does not OWN the state may not create it.

    This is the rule that the redundant acquisition violated: the
    coordination verifier consumed the association the learning verifier
    owned, and re-created it.
    """
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=123)

    out = enforcer.resolve("coordination", [handler])

    assert out["resolutions"][0]["action"] == "absent_not_acquirable"
    assert out["evaluated"] is False
    assert "icarus_association:L_D" in out["unresolved"]
    # THE DECISIVE ASSERTION: the substrate was not modified.
    assert loop.am.acquisitions == []
    kinds = [v["kind"] for v in enforcer.ledger.violations]
    assert "required_state_absent" in kinds


def test_required_state_without_a_handler_is_not_evaluated():
    """A required state with no handler is a CONTRACT GAP, not a pass."""
    loop = FakeLoop(FakeAdapter())
    enforcer = _enforcer(loop, m1_contracts("L_D"))

    out = enforcer.resolve("coordination", [])  # no handler at all

    assert out["evaluated"] is False
    assert out["resolutions"][0]["action"] == "unhandled"
    kinds = [v["kind"] for v in enforcer.ledger.violations]
    assert "required_state_unhandled" in kinds


def test_the_branch_taken_is_recorded_not_assumed():
    """R3: every resolution carries the branch AND the probe that decided it."""
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=7)
    enforcer.resolve("learning_and_adaptation", [handler])

    enforcer.resolve("coordination", [handler])

    assert len(enforcer.ledger.resolutions) == 2
    rec = enforcer.ledger.resolutions[-1]
    assert rec["capability"] == "coordination"
    assert rec["action"] == "reused"
    assert rec["probe"] == "icarus_association_probe"
    assert rec["present"] is True


# ---------------------------------------------------------------------------
# R4 -- measurement isolation
# ---------------------------------------------------------------------------


def test_unexplained_state_change_is_an_isolation_violation():
    """A change with no declared transition is a RECORDED violation."""
    loop = FakeLoop(FakeAdapter(n_associations=1))
    enforcer = _enforcer(loop, m1_contracts("L_D"))

    enforcer.begin_measurement("coordination")
    # the substrate changes under the measurement, with no declared
    # acquisition and no declared restore
    loop.am.acquire("L_D", {"value": ["L_D"]}, 20, 5)
    rec = enforcer.end_measurement("coordination")

    assert rec["state_changed"] is True
    assert rec["change_explained"] is False
    assert rec["violation"] == "measurement_isolation"
    kinds = [v["kind"] for v in enforcer.ledger.violations]
    assert "measurement_isolation" in kinds


def test_declared_acquisition_explains_the_state_change():
    """An acquisition INSIDE the window explains the change -- no violation."""
    loop = FakeLoop(FakeAdapter(n_associations=1))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)

    enforcer.begin_measurement("learning_and_adaptation")
    loop.am.acquire("L_D", {"value": ["L_D"]}, 20, 5)
    rec = enforcer.end_measurement("learning_and_adaptation")

    assert rec["state_changed"] is True
    assert rec["change_explained"] is True
    assert rec["acquisitions_during"] == 1
    assert "violation" not in rec
    kinds = [v["kind"] for v in enforcer.ledger.violations]
    assert "measurement_isolation" not in kinds


def test_declared_restore_explains_the_state_change():
    """A checkpoint restore is a legitimate, declared transition."""
    loop = FakeLoop(FakeAdapter(n_associations=1))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)

    enforcer.begin_measurement("continuity_and_recovery")
    loop.am.restore({"associations": {}})
    rec = enforcer.end_measurement("continuity_and_recovery")

    assert rec["transitions_during"] == 1
    assert rec["change_explained"] is True
    assert "violation" not in rec


def test_measurement_record_carries_the_state_identity():
    """R5: the verdict is tied to the state it was measured against."""
    loop = FakeLoop(FakeAdapter(n_associations=1))
    enforcer = _enforcer(loop, m1_contracts("L_D"))

    enforcer.begin_measurement("coordination")
    rec = enforcer.end_measurement("coordination")

    assert rec["state_sha256_before"]
    assert rec["state_sha256_after"]
    assert rec["state_sha256_before"] == rec["state_sha256_after"]
    assert len(enforcer.ledger.measurements) == 1
    assert enforcer.ledger.measurements[0]["capability"] == "coordination"


# ---------------------------------------------------------------------------
# the ledger
# ---------------------------------------------------------------------------


def test_acquisitions_are_append_only():
    """A second acquisition of the same object must not hide the first."""
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=1)

    enforcer.resolve("learning_and_adaptation", [handler])
    enforcer.resolve("learning_and_adaptation", [handler])

    # BOTH resolutions are recorded -- the second does not overwrite the
    # first -- and the second one REUSES the state the first one created.
    assert len(enforcer.ledger.resolutions) == 2
    assert [r["action"] for r in enforcer.ledger.resolutions] == ["acquired", "reused"]
    # ONE acquisition is recorded, not two: the resolver and the adapter
    # instrumentation see the same acquisition, and it is recorded once.
    assert len(enforcer.ledger.acquisitions) == 1
    assert enforcer.ledger.acquisitions[0]["capability"] == "learning_and_adaptation"
    assert enforcer.ledger.resolutions[0]["detail"]["id"] == "assoc-1"


def test_acquisition_during_a_measurement_is_attributed_to_the_capability():
    """Which capability was running when the substrate was modified?"""
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    enforcer.instrument(loop.am)

    enforcer.begin_measurement("learning_and_adaptation")
    loop.am.acquire("L_D", {"value": ["L_D"]}, 20, 5)
    enforcer.end_measurement("learning_and_adaptation")

    assert len(enforcer.ledger.acquisitions) == 1
    assert enforcer.ledger.acquisitions[0]["capability"] == "learning_and_adaptation"


def test_evidence_reports_the_contract_and_the_violations():
    loop = FakeLoop(FakeAdapter(n_associations=0))
    enforcer = _enforcer(loop, m1_contracts("L_D"))
    handler = association_handler(loop, "L_D", n_trials=20, seed_base=3)
    enforcer.resolve("coordination", [handler])

    ev = enforcer.evidence()
    assert ev["violation_count"] >= 1
    assert ev["isolation_clean"] is True
    assert ev["contracts"]["coordination"]["may_acquire"] is False
    assert ev["contracts"]["learning_and_adaptation"]["may_acquire"] is True


def test_association_present_is_a_fact_not_an_assumption():
    adapter = FakeAdapter(n_associations=0)
    assert association_present(adapter, "L_D") is False
    adapter.n_associations = 2
    assert association_present(adapter, "L_D") is True


def test_a_known_location_is_not_a_learned_association():
    """`supported` means the LOCATION IS KNOWN to the mapping.

    The adapter's `retrieve_location` returns `supported: True` for every
    known location id, whether or not anything has been learned for it.
    Reading that flag as evidence of an association is a FALSE POSITIVE: it
    would make an unlearned cue look already learned, and the owner would
    reuse a state that does not exist. Measured on the real substrate: for
    L_C before any acquisition, `n_associations` is 0, `associations` is
    [], and `supported` is True.
    """
    class KnownButUnlearned(FakeAdapter):
        def retrieve_location(self, location_id, seed=0):
            return {"supported": True, "location_id": location_id,
                    "associations": [], "readout_hz": 0.0}

    assert association_present(KnownButUnlearned(), "L_C") is False


def test_a_probe_that_cannot_be_driven_is_not_a_presence():
    class Broken(FakeAdapter):
        def probe(self, cue):
            raise RuntimeError("probe failed")

    assert association_present(Broken(), "L_D") is False


# ---------------------------------------------------------------------------
# the fingerprint
# ---------------------------------------------------------------------------


def test_fingerprint_changes_when_the_learning_configuration_changes():
    """The mechanism in force is part of the experimental condition."""
    loop = FakeLoop(FakeAdapter(n_associations=1))
    before = substrate_state_fingerprint(loop)["state_sha256"]
    loop.am._substrate.learning = FakeLearning(window_hops=2)
    after = substrate_state_fingerprint(loop)["state_sha256"]
    assert before != after


def test_fingerprint_changes_when_the_association_registry_changes():
    loop = FakeLoop(FakeAdapter(n_associations=1))
    before = substrate_state_fingerprint(loop)["state_sha256"]
    loop.am.acquire("L_D", {"value": ["L_D"]}, 20, 5)
    after = substrate_state_fingerprint(loop)["state_sha256"]
    assert before != after


# ---------------------------------------------------------------------------
# the REAL substrate -- two properties a double cannot establish
# ---------------------------------------------------------------------------


def _real_loop():
    # The adapter adds ICARUS_REPO to sys.path LAZILY, when it loads the
    # substrate, so `import fly` fails until then. The repository path is
    # taken from the adapter's own constant (the single source of truth),
    # and the check happens at call time -- a module-level `importorskip`
    # would skip the WHOLE file, including the fast tests.
    from src.m1.real_icarus import ICARUS_REPO
    if str(ICARUS_REPO) not in sys.path:
        sys.path.insert(0, str(ICARUS_REPO))
    pytest.importorskip("fly", reason="the Icarus substrate is not importable")
    from scripts.m1_repeatability import build_real_loop
    return build_real_loop("L_A", seed_base=9_900_000, dose=1)


def test_a_read_only_probe_does_not_change_the_fingerprint():
    """THE property that makes the isolation detector usable.

    If a read-only probe changed the fingerprint, every measurement would
    look like an unexplained state change and the detector would fire on
    everything -- which is how an isolation check becomes noise.
    """
    loop = _real_loop()
    before = substrate_state_fingerprint(loop)["state_sha256"]
    # the PRODUCTION probe path: it seeds the cue population from the frozen
    # location mapping and then drives the substrate read-only.
    loop.probe_cue("L_A")
    after = substrate_state_fingerprint(loop)["state_sha256"]
    assert before == after


def test_an_acquisition_changes_the_fingerprint_on_the_real_substrate():
    loop = _real_loop()
    loop.probe_cue("L_A")   # seed the cue population (the production path)
    before = substrate_state_fingerprint(loop)["state_sha256"]
    loop.am.acquire("L_A", {"value": ["L_A"]}, n_trials=1, seed_base=9_900_000)
    after = substrate_state_fingerprint(loop)["state_sha256"]
    assert before != after
