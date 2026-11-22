"""Tests for the V6 execution contract.

THE PRINCIPLE THESE TESTS ENFORCE. The checks must inspect the ACTUAL
production execution and its artefacts, not a parallel test-only
representation. So the fixture here is a REAL unit, executed by the
production executor (`scripts/v6_executor.py`) against the REAL substrate,
and every check is tested against THAT unit's recorded artefacts -- and
against a deliberately broken version of them.

A check that cannot fail is worse than no check, because it is trusted.
Each test below breaks exactly one thing in a real execution's record and
asserts that the corresponding check notices.

WHAT IS NOT TESTED HERE. The scientific content of V6 -- the arms'
hypotheses, the thresholds, what may be concluded -- is the owner's
decision, and none of these tests assert it.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import LOCATIONS, seed_base_for
from scripts.v6_executor import execute_unit
from src.m1.v6_contract import (REQUIRED_CHECKS, Donor, DonorError,
                                GateResult, PlanError, V6Plan,
                                check_gate_result_uniform,
                                check_handoff_identity_matches, run_integrity_checks)

CUE = LOCATIONS[0]
SEED = seed_base_for(0)


def _plan(budget: int = 3) -> V6Plan:
    return V6Plan(name="v6-test", acquisition_budget=budget, cues=(CUE,),
                  delays=(6,), interrupt_after=6, thresholds={})


def _gate_plan_sha256() -> str:
    """The gate's certified plan hash for this fixture's SYNTHETIC plan.

    No frozen gate record exists for a synthetic plan, so the gate is
    modelled by deriving the plan hash independently from the plan's own
    dict -- which is what a gate would compute. The executor does NOT get
    to supply this value itself (F-AN-3).
    """
    return V6Plan.from_dict(_plan().to_dict()).plan_sha256


@pytest.fixture(scope="session")
def real_unit() -> dict:
    """ONE real unit, executed by the production executor."""
    result = execute_unit(CUE, SEED, "e2e-md", _plan(),
                          gate_plan_sha256=_gate_plan_sha256())
    return result.artefacts


@pytest.fixture(scope="session")
def real_result(real_unit: dict) -> dict:
    result = execute_unit(CUE, SEED, "e2e-md", _plan(),
                          gate_plan_sha256=_gate_plan_sha256())
    return {"artefacts": result.artefacts,
            "integrity": result.integrity}


def _check(artefacts: dict, check_id: str) -> dict:
    report = run_integrity_checks(artefacts)
    for c in report["checks"]:
        if c["check"] == check_id:
            return c
    raise AssertionError(f"the report carries no check {check_id!r}")


def _broken(real_unit: dict, mutate) -> dict:
    a = copy.deepcopy(real_unit)
    mutate(a)
    return a


# --------------------------------------------------------------- the plan
def test_the_plan_must_carry_an_acquisition_budget():
    """F11: the budget was a literal in the executor, and the phase was cut
    short before the resource could be reached."""
    plan = V6Plan(name="p", acquisition_budget=None, cues=(CUE,),
                  delays=(6,), interrupt_after=6)
    with pytest.raises(PlanError):
        plan.validate()


def test_the_plan_must_carry_an_interrupt_point():
    """F9: the gate validated `interrupt_after: None` while the executor ran
    `6`, so the gate certified a configuration that never ran."""
    plan = V6Plan(name="p", acquisition_budget=3, cues=(CUE,), delays=(6,),
                  interrupt_after=None)
    with pytest.raises(PlanError):
        plan.validate()


def test_the_plan_hash_is_stable_and_content_addressed():
    a = V6Plan(name="p", acquisition_budget=3, cues=(CUE,), delays=(6,),
               interrupt_after=6)
    b = V6Plan(name="p", acquisition_budget=3, cues=(CUE,), delays=(6,),
               interrupt_after=6)
    c = V6Plan(name="p", acquisition_budget=4, cues=(CUE,), delays=(6,),
               interrupt_after=6)
    assert a.plan_sha256 == b.plan_sha256
    assert a.plan_sha256 != c.plan_sha256


# ------------------------------------------------- the real execution
def test_the_real_execution_records_an_observed_acquisition(real_unit: dict):
    """The acquisition is OBSERVED: the substrate's own statement, and the
    event log -- not a declared configuration."""
    acq = real_unit["phase_acquisition"]
    assert acq["reached_resource"] is True
    assert acq["n_encode_events"] == 1
    assert acq["cue_presented"] is True
    assert acq["encode_cell"] is not None
    assert acq["readback_observed_disabled"] is True
    presents = [e for e in real_unit["events"]
                if e["phase"] == "acquisition" and e["api"] == "present_cue"]
    assert len(presents) == acq["n_encode_events"]


def test_the_read_back_was_not_consulted_during_the_acquisition(real_unit: dict):
    calls = [e for e in real_unit["events"]
             if e["phase"] == "acquisition" and e["api"] == "read_back_state"]
    assert calls == []


def test_the_real_execution_reads_back_what_it_encoded(real_unit: dict):
    """The substrate's OWN decode, at the frozen horizon."""
    test = real_unit["phase_test"]
    assert test["target_with_readback"] == real_unit["phase_acquisition"]["encode_cell"]
    assert test["delay"] == 6


def test_the_fingerprint_covers_the_ALS_runtime_state(real_unit: dict):
    full = real_unit["state_fingerprints_full"]
    assert "als_runtime_state" in full["test"]["domains"]
    assert full["test"]["domains"]["als_runtime_state"]


def test_the_real_execution_records_a_state_fingerprint_per_phase(real_unit: dict):
    fps = real_unit["state_fingerprints"]
    assert set(fps) == {"acquisition", "checkpoint", "test"}
    for sha in fps.values():
        assert isinstance(sha, str) and len(sha) == 64


def test_every_evaluable_check_passes_on_the_real_execution(real_result: dict):
    """The checks that CAN be evaluated on a single unit pass.

    The distinctness check is a SET-level check -- a single unit can
    neither satisfy nor fail it -- so it is PENDING, and a pending check is
    never reported as a pass.
    """
    report = real_result["integrity"]
    failed = [c for c in report["checks"] if c["status"] == "FAIL"]
    assert failed == [], failed
    pending = [c for c in report["checks"] if c["status"] == "NOT_EVALUATED"]
    assert [c["check"] for c in pending] == ["I3_arm_state_distinct"]
    assert report["n_checks"] == len(REQUIRED_CHECKS)
    assert report["all_passed"] is False, "a report with a pending check "\
                                       "is not a clean report"


@pytest.fixture(scope="session")
def shuffled_unit() -> dict:
    """ONE real unit of the SHUFFLED arm -- the donor path."""
    result = execute_unit(CUE, SEED, "e2e-md-als-shuffled", _plan(),
                           donor_cell=[2, 4])
    return result.artefacts


def test_the_shuffled_arm_installs_a_constructed_and_verified_donor(shuffled_unit: dict):
    """F10: the donor manipulation was NEVER applied in v5.1, so the A4
    control was a duplicate of the intact arm. Here the donor is
    constructed by the real substrate, verified, and installed."""
    cp = shuffled_unit["phase_checkpoint"]
    assert cp["requested"] == "shuffled"
    assert cp["applied"] == "shuffled"
    assert cp["donor_verified"] is True
    assert cp["donor_state_hash"]
    assert cp["donor_identity"]["constructor"] == "native_als_cue_encode"
    assert cp["donor_identity"]["cell"] == [2, 4]


def test_the_manipulation_changes_the_state_identity(shuffled_unit: dict):
    """The fingerprint must cover the ALS's RUNTIME state -- the thing the
    manipulation actually changes. The substrate's weights and registry are
    unchanged by a donor, so a fingerprint blind to the runtime state would
    report the shuffled arm and the intact arm as the SAME state."""
    fps = shuffled_unit["state_fingerprints"]
    assert fps["checkpoint"] != fps["acquisition"]
    assert shuffled_unit["phase_checkpoint"]["state_hash_before"] != \
        shuffled_unit["phase_checkpoint"]["state_hash_after"]


def test_the_read_back_follows_the_installed_content(shuffled_unit: dict):
    """The substrate's OWN decode, after the donor was installed."""
    test = shuffled_unit["phase_test"]
    assert test["target_with_readback"] == [2, 4]
    assert shuffled_unit["phase_acquisition"]["encode_cell"] == [3, 4]


def test_the_report_carries_every_required_check(real_result: dict):
    names = {c["check"] for c in real_result["integrity"]["checks"]}
    assert set(REQUIRED_CHECKS) <= names


# ------------------------------------------------- I1 -- the acquisition
def test_I1_fails_when_the_acquisition_record_is_missing(real_unit: dict):
    a = _broken(real_unit, lambda x: x.pop("phase_acquisition"))
    assert _check(a, "I1_acquisition_observed")["passed"] is False


def test_I1_fails_when_the_record_contradicts_the_event_log(real_unit: dict):
    """A declared count cannot override the substrate's own log."""
    def mutate(a):
        a["phase_acquisition"]["n_encode_events"] = 99
    a = _broken(real_unit, mutate)
    assert _check(a, "I1_acquisition_observed")["passed"] is False


def test_I1_fails_when_the_read_back_was_consulted_during_acquisition(real_unit: dict):
    def mutate(a):
        a["events"].append({"step": 1, "phase": "acquisition",
                            "api": "read_back_state", "detail": {}})
    a = _broken(real_unit, mutate)
    assert _check(a, "I1_acquisition_observed")["passed"] is False


def test_I1_fails_when_the_read_back_is_declared_enabled(real_unit: dict):
    def mutate(a):
        a["phase_acquisition"]["readback_observed_disabled"] = False
    a = _broken(real_unit, mutate)
    assert _check(a, "I1_acquisition_observed")["passed"] is False


# ------------------------------------------------- I2 -- the manipulation
def test_I2_fails_when_a_requested_manipulation_was_not_applied(real_unit: dict):
    """F10: `{"requested": "shuffled", "applied": "none"}` was accepted by
    every check, and the arm became a copy of the intact arm.

    The broken record is built so that ONLY the requested/applied rule can
    catch it -- the "shuffled" arm's own guards would otherwise catch it
    too, and the test would not be pinning the rule it names.
    """
    def mutate(a):
        a["phase_checkpoint"]["requested"] = "blanked"
        a["phase_checkpoint"]["applied"] = "none"
    a = _broken(real_unit, mutate)
    c = _check(a, "I2_manipulation_applied")
    assert c["passed"] is False
    assert "requested" in c["detail"]


def test_I2_fails_when_the_donor_was_not_verified(real_unit: dict):
    def mutate(a):
        a["phase_checkpoint"]["requested"] = "shuffled"
        a["phase_checkpoint"]["applied"] = "shuffled"
        a["phase_checkpoint"]["donor_verified"] = False
    a = _broken(real_unit, mutate)
    assert _check(a, "I2_manipulation_applied")["passed"] is False


def test_I2_fails_when_the_shuffled_state_is_unchanged(real_unit: dict):
    def mutate(a):
        a["phase_checkpoint"]["requested"] = "shuffled"
        a["phase_checkpoint"]["applied"] = "shuffled"
        a["phase_checkpoint"]["donor_verified"] = True
        a["phase_checkpoint"]["donor_state_hash"] = "x" * 64
        a["phase_checkpoint"]["donor_identity"] = {"cue": CUE}
        a["phase_checkpoint"]["state_hash_after"] = \
            a["phase_checkpoint"]["state_hash_before"]
    a = _broken(real_unit, mutate)
    assert _check(a, "I2_manipulation_applied")["passed"] is False


def test_I2_fails_when_the_unmanipulated_arm_changed_state(real_unit: dict):
    def mutate(a):
        a["phase_checkpoint"]["state_hash_after"] = "f" * 64
    a = _broken(real_unit, mutate)
    assert _check(a, "I2_manipulation_applied")["passed"] is False


# ------------------------------------------------- I3 -- the distinctness
def test_I3_fails_when_a_manipulated_arm_copies_the_intact_arm(real_unit: dict):
    """F10: the shuffled arm and the intact arm shared a state hash."""
    def mutate(a):
        a["units"] = [
            {"arm": "e2e-md", "replicate": 0, "state_sha256": "a" * 64},
            {"arm": "e2e-md-als-shuffled", "replicate": 0,
             "state_sha256": "a" * 64},
        ]
    a = _broken(real_unit, mutate)
    result = _check(a, "I3_arm_state_distinct")
    assert result["status"] == "FAIL", result


def test_I3_passes_when_the_arms_carry_different_states(real_unit: dict):
    def mutate(a):
        a["units"] = [
            {"arm": "e2e-md", "replicate": 0, "state_sha256": "a" * 64},
            {"arm": "e2e-md-als-shuffled", "replicate": 0,
             "state_sha256": "b" * 64},
        ]
    a = _broken(real_unit, mutate)
    assert _check(a, "I3_arm_state_distinct")["passed"] is True


def test_I3_decides_on_the_V6_arm_family(real_unit: dict):
    """The check must find the reference arm BY THE ARM FAMILY.

    It used to look up one hardcoded legacy name, so on every V6 set it
    was permanently PENDING and could never catch a copy.
    """
    def mutate(a):
        a["units"] = [
            {"arm": "intact", "replicate": 0, "state_sha256": "a" * 64},
            {"arm": "shuffled", "replicate": 0, "state_sha256": "a" * 64},
        ]
    a = _broken(real_unit, mutate)
    result = _check(a, "I3_arm_state_distinct")
    # the STATUS, not merely "passed": a PENDING check also carries
    # passed=False, and a check that cannot decide is not a check that
    # caught the copy.
    assert result["status"] == "FAIL", result
    assert "shares the reference arm" in result["detail"]


def test_I3_compares_the_arms_within_a_replicate(real_unit: dict):
    """The arms are paired at the same cell, so the comparison is within
    a replicate: a different replicate is a different cell."""
    def mutate(a):
        a["units"] = [
            {"arm": "intact", "replicate": 0, "state_sha256": "a" * 64},
            {"arm": "shuffled", "replicate": 1, "state_sha256": "a" * 64},
        ]
    a = _broken(real_unit, mutate)
    assert _check(a, "I3_arm_state_distinct")["status"] == "NOT_EVALUATED"


# ------------------------------------------------- I4 -- the verdict's state
def test_I4_fails_when_a_verdict_names_no_state(real_unit: dict):
    """A verdict with no state, in a record whose phase carries no
    fingerprint either -- so that ONLY the missing-state rule can catch
    it."""
    def mutate(a):
        a["verdicts"][0]["state_sha256"] = None
        a["state_fingerprints"].pop("acquisition", None)
    a = _broken(real_unit, mutate)
    c = _check(a, "I4_verdict_state_identified")
    assert c["passed"] is False
    assert "names no state" in c["detail"]


def test_I4_fails_when_a_verdict_names_the_wrong_state(real_unit: dict):
    def mutate(a):
        a["verdicts"][0]["state_sha256"] = "b" * 64
    a = _broken(real_unit, mutate)
    assert _check(a, "I4_verdict_state_identified")["passed"] is False


# ------------------------------------------------- I5 -- the isolation
def test_I5_fails_when_a_measurement_changed_the_state_unexplained(real_unit: dict):
    def mutate(a):
        a["measurement_windows"][0]["after"] = "c" * 64
        a["measurement_windows"][0]["explained"] = False
    a = _broken(real_unit, mutate)
    assert _check(a, "I5_measurement_isolation")["passed"] is False


# ------------------------------------------------- I6 -- the hand-off
def test_I6_fails_when_the_two_sides_of_a_handoff_differ(real_unit: dict):
    """F9: the runner overwrote the caller's read-back with the one loaded
    from the on-disk gates.json."""
    def mutate(a):
        a["handoffs"][0]["receiver_id"] = "the previous run's decoder"
    a = _broken(real_unit, mutate)
    assert _check(a, "I6_handoff_identity_matches")["passed"] is False


def test_the_handoff_check_is_reachable_on_its_own():
    result = check_handoff_identity_matches(
        {"handoffs": [{"name": "x", "sender_id": "a", "receiver_id": "b"}]})
    assert result.passed is False


# ------------------------------------------------- I7 -- one plan
def test_I7_fails_when_the_gate_read_a_different_plan(real_unit: dict):
    def mutate(a):
        a["gate_plan_sha256"] = "d" * 64
    a = _broken(real_unit, mutate)
    assert _check(a, "I7_gate_plan_equals_executor_plan")["passed"] is False


def test_I7_passes_when_the_gate_and_the_executor_agree(real_unit: dict):
    assert _check(real_unit, "I7_gate_plan_equals_executor_plan")["passed"] is True


# ------------------------------------------------- I8 -- the expected class
def test_I8_fails_when_the_expected_class_is_missing(real_unit: dict):
    def mutate(a):
        a["expected_class"] = None
    a = _broken(real_unit, mutate)
    assert _check(a, "I8_expected_field_canonical")["passed"] is False


def test_I8_fails_when_two_representations_disagree(real_unit: dict):
    def mutate(a):
        a["expected_cell"] = [9, 9]
    a = _broken(real_unit, mutate)
    assert _check(a, "I8_expected_field_canonical")["passed"] is False


# ------------------------------------------------- I9 -- the denominator
def test_I9_fails_when_a_rate_does_not_name_its_population(real_unit: dict):
    def mutate(a):
        a["denominators"]["readback_follows_content"].pop("population")
    a = _broken(real_unit, mutate)
    assert _check(a, "I9_denominator_explicit")["passed"] is False


def test_I9_fails_when_a_denominator_is_zero(real_unit: dict):
    def mutate(a):
        a["denominators"]["readback_follows_content"]["denominator"] = 0
    a = _broken(real_unit, mutate)
    assert _check(a, "I9_denominator_explicit")["passed"] is False


# ------------------------------------------------- I10 -- the scope guards
def test_I10_fails_when_a_guard_has_no_production_caller(real_unit: dict):
    def mutate(a):
        a["scope_guards"]["donor_identity_verified"] = False
    a = _broken(real_unit, mutate)
    assert _check(a, "I10_scope_guards_called")["passed"] is False


# ------------------------------------------------- I11 -- the instruments
def test_I11_fails_when_an_instrument_was_used(real_unit: dict):
    def mutate(a):
        a["instruments"]["oracle"] = True
    a = _broken(real_unit, mutate)
    assert _check(a, "I11_instrument_isolation")["passed"] is False


# ------------------------------------------------- I12 -- the provenance
def test_I12_fails_when_the_verdict_does_not_follow_from_its_endpoint(real_unit: dict):
    def mutate(a):
        a["verdicts"][0]["status"] = "DEMONSTRATED"
        a["verdict_derivations"][0]["observed"] = 0
    a = _broken(real_unit, mutate)
    assert _check(a, "I12_verdict_provenance")["passed"] is False


def test_I12_fails_when_the_verdict_names_a_file_outside_the_package(real_unit: dict):
    def mutate(a):
        a["package_members"] = ["artefacts/phase_acquisition"]
    a = _broken(real_unit, mutate)
    assert _check(a, "I12_verdict_provenance")["passed"] is False


def test_I12_passes_when_the_derivation_holds(real_unit: dict):
    assert _check(real_unit, "I12_verdict_provenance")["passed"] is True


# ------------------------------------------------- the donor
def test_a_donor_that_does_not_carry_the_requested_cue_is_refused():
    from src.m1.v6_contract import verify_donor
    donor = Donor(identity={"cue": "other", "cell": [1, 1]},
                  state_hash="a" * 64, cue="other", cell=(1, 1))
    with pytest.raises(DonorError):
        verify_donor(donor, CUE, [2, 2])


def test_a_donor_that_was_not_verified_is_refused():
    from src.m1.v6_contract import verify_donor
    donor = Donor(identity={"cue": CUE, "cell": [2, 2]},
                  state_hash="a" * 64, cue=CUE, cell=(2, 2), verified=False)
    with pytest.raises(DonorError):
        verify_donor(donor, CUE, [2, 2])


def test_a_donor_that_cannot_be_constructed_fails_closed():
    """The executor must refuse the arm, not skip the manipulation."""
    from scripts.v6_executor import build_donor
    with pytest.raises(DonorError):
        build_donor([99, 99], CUE, 12345, 6)


# ------------------------------------------------- the uniform gate result
def test_the_gate_result_shape_is_uniform():
    good = GateResult(name="G1", passed=True, detail="ok",
                      evidence={"checks": {"a": True}}, state_sha256="a" * 64)
    assert check_gate_result_uniform([good]).passed is True


def test_a_gate_result_with_swapped_fields_is_refused():
    """F12: G7's `detail` and `evidence` were swapped."""
    bad = GateResult(name="G7", passed=True, detail={"checks": {"a": True}},
                     evidence="ok", state_sha256="a" * 64)
    assert check_gate_result_uniform([bad]).passed is False


def test_a_gate_result_whose_detail_is_not_a_string_is_refused():
    """The detail type is its OWN rule: a result whose detail is a dict is
    malformed even when its evidence is well-formed."""
    bad = GateResult(name="G7", passed=True, detail={"checks": {"a": True}},
                     evidence={"checks": {"a": True}}, state_sha256="a" * 64)
    assert check_gate_result_uniform([bad]).passed is False


def test_a_gate_result_whose_evidence_is_not_a_dict_is_refused():
    """The evidence must BE a dict -- a mapping that merely behaves like
    one is not the shape a uniform consumer reads."""
    from collections.abc import Mapping

    class _Evidence(Mapping):
        def __init__(self, d):
            self._d = dict(d)

        def __getitem__(self, key):
            return self._d[key]

        def __iter__(self):
            return iter(self._d)

        def __len__(self):
            return len(self._d)

    bad = GateResult(name="G7", passed=True, detail="ok",
                     evidence=_Evidence({"checks": {"a": True}}),
                     state_sha256="a" * 64)
    assert check_gate_result_uniform([bad]).passed is False


def test_a_gate_result_without_checks_is_refused():
    """A uniform consumer reads `evidence["checks"]` for every gate, so a
    gate whose evidence carries no checks is not uniform."""
    bad = GateResult(name="G1", passed=True, detail="ok",
                     evidence={"other": 1}, state_sha256="a" * 64)
    assert check_gate_result_uniform([bad]).passed is False


def test_a_gate_result_that_names_no_state_is_refused():
    bad = GateResult(name="G1", passed=True, detail="ok",
                     evidence={"checks": {"a": True}})
    assert check_gate_result_uniform([bad]).passed is False

def test_I6_fails_when_the_protocol_identity_is_absent(real_unit: dict):
    """The binding needs a value from OUTSIDE the executor.

    Without it there is no independent side to compare against, and the
    check must refuse rather than fall back to comparing the executor's
    own two hand-off fields, which it writes from one variable.
    """
    a = _broken(real_unit, lambda x: x.pop("protocol_readback_sha256", None))
    c = _check(a, "I6_handoff_identity_matches")
    assert c["passed"] is False
    assert "no protocol read-back identity" in c["detail"]


def test_I6_fails_when_the_unit_used_a_different_readback(real_unit: dict):
    """The F-AN-2 case: the decoder is not the one the gate certified."""
    def mutate(a):
        a["phase_test"]["readback_identity"]["readback_identity_sha256"] = "0" * 64
    a = _broken(real_unit, mutate)
    c = _check(a, "I6_handoff_identity_matches")
    assert c["passed"] is False
    assert "the identity the gate certified is not the identity the experiment used" in c["detail"]


def test_I6_fails_when_the_measured_identity_is_absent(real_unit: dict):
    """An unmeasured identity is not 'any identity'."""
    def mutate(a):
        a["phase_test"]["readback_identity"]["readback_identity_sha256"] = None
    a = _broken(real_unit, mutate)
    c = _check(a, "I6_handoff_identity_matches")
    assert c["passed"] is False
    assert "does not record WHICH read-back decoded it" in c["detail"]


def test_I6_passes_on_a_no_readback_arm_and_refuses_a_claimed_identity():
    """The no-ALS arm has no read-back to bind -- and must not acquire one."""
    result = execute_unit(CUE, SEED, "no-als", _plan(),
                          gate_plan_sha256=_gate_plan_sha256())
    c = _check(result.artefacts, "I6_handoff_identity_matches")
    assert c["passed"] is True, c["detail"]
    a = copy.deepcopy(result.artefacts)
    a["phase_test"]["readback_identity"]["readback_identity_sha256"] = "0" * 64
    c2 = _check(a, "I6_handoff_identity_matches")
    assert c2["passed"] is False
    assert "has no read-back to consult" in c2["detail"]


def test_I7_fails_when_no_gate_plan_hash_was_recorded(real_unit: dict):
    """F-AN-3: the executor may not certify this comparison itself."""
    a = _broken(real_unit, lambda x: x.pop("gate_plan_sha256", None))
    c = _check(a, "I7_gate_plan_equals_executor_plan")
    assert c["passed"] is False
    assert "no GATE plan hash was recorded" in c["detail"]
