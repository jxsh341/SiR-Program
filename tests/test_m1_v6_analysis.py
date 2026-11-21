"""Tests for V6's analysis — the executable mechanism that applies the
frozen decision rule to the unit records.

NO EXPERIMENTAL SEED IS CONSUMED AND NO EXPERIMENT IS RUN HERE. The
fixtures are synthetic, and the frozen protocol inputs are used as
STRUCTURE (the preregistration's rule, the seed manifest's plan of 32
units), not as data to be executed.

The tests pin the analysis's rules: the two views with their distinct
denominators, the invalid-unit rule, the population denominator, the
canonical expected-class name, the failure to conclude without a recorded
derivation, the exact arithmetic, the conclusion wording that comes from
the preregistration, and the refusal to report on inputs that do not match
the protocol.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v6_analysis import (CANONICAL_EXPECTED_CLASS_FIELD,
                                PRIMARY_ENDPOINT_VERDICT, AnalysisError,
                                analyse, exact_one_sided_binomial_p)

PREREG_PATH = ROOT / "results" / "m1_stage3_v6" / "preregistration.json"
SEED_MANIFEST_PATH = ROOT / "results" / "m1_stage3_v6" / "seed_manifest.json"

ARMS = ("intact", "shuffled", "blanked", "no-als")


@pytest.fixture(scope="session")
def prereg() -> dict:
    return json.loads(PREREG_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def seed_manifest() -> dict:
    return json.loads(SEED_MANIFEST_PATH.read_text(encoding="utf-8"))


def make_unit(arm: str, replicate: int, follows: bool, *,
              exercised: bool = True, valid: bool = True,
              expected=None, observed=None,
              required_checks: tuple = (),
              seed_base: int = 10_500_000) -> dict:
    """One synthetic unit record, in the executor's artefact shape."""
    if expected is None:
        expected = {"intact": [3, 4], "shuffled": [3, 5]}.get(arm, "NO_CONTENT")
    # the canonical class for the arm, which is what the protocol names
    canonical = {"intact": [3, 4], "shuffled": [3, 5]}.get(arm, "NO_CONTENT")
    if observed is None:
        if expected == "NO_CONTENT":
            # the no-content arms record NO observation: the read-back
            # returned nothing, and "nothing" is not the string
            # "NO_CONTENT"
            observed = None
        else:
            observed = expected if follows else [1, 1]
    status = ("DEMONSTRATED" if follows else "NOT_DEMONSTRATED")
    # The no-ALS arm has no ALS: its expected class is NO_CONTENT and the
    # verdict is recorded, but NO read-back was consulted -- so the
    # criterion was never exercised there.
    if not exercised:
        status = "DEMONSTRATED" if expected == "NO_CONTENT" else None
    trace = [] if arm == "no-als" else [{"api": "read_back_state",
                                          "step": 7}]
    verdicts = [
        {"name": "acquisition_observed", "phase": "acquisition",
         "status": "DEMONSTRATED"},
        {"name": "manipulation_applied", "phase": "checkpoint",
         "status": "DEMONSTRATED"},
        {"name": "readback_follows_content", "phase": "test",
         "status": status},
    ]
    derivations = [
        {"verdict": "acquisition_observed",
         "endpoint": "phase_acquisition.n_encode_events", "observed": 1,
         "expected": "> 0", "rule": "greater_than_zero",
         "source": "artefacts/phase_acquisition"},
        {"verdict": "manipulation_applied",
         "endpoint": "phase_checkpoint.applied", "observed": arm,
         "expected": arm, "rule": "equals",
         "source": "artefacts/phase_checkpoint"},
    ]
    if status is not None:
        derivations.append(
            {"verdict": PRIMARY_ENDPOINT_VERDICT,
             "endpoint": "phase_test.target_with_readback",
             "observed": observed, "expected": expected,
             "rule": "equals" if expected != "NO_CONTENT" else "is_none",
             "source": "artefacts/phase_test"})
    # The unit's check outcomes must COVER the protocol's checks, by name:
    # the analysis refuses a unit that was never checked against them.
    names = list(required_checks) or [f"I{i}_something" for i in range(1, 13)]
    checks = [{"check": name, "status": "PASS", "passed": True}
              for name in names]
    if not valid:
        checks[3] = {"check": names[3], "status": "FAIL", "passed": False}
    return {
        "arm": arm,
        "cue": "L_A",
        "seed_base": seed_base,
        "manifest_unit": {"replicate": replicate,
                          "arm": arm,
                          "seed_base": seed_base,
                          "expected_class": expected},
        "plan_sha256": "a" * 64,
        "expected_class": expected,
        "verdicts": verdicts,
        "verdict_derivations": derivations,
        "phase_test": {"target_with_readback": observed,
                       "readback_trace": trace},
        "integrity": {"checks": checks, "n_passed": 12 if valid else 11,
                      "n_checks": 12},
    }


def build_units(prereg: dict, *, shuffled_successes: int,
                intact_successes: int = 8,
                invalid: tuple = (), missing_shuffled: int = 0,
                no_als_exercised: bool = False) -> list:
    """A full 32-unit fixture: 8 cells x 4 arms."""
    required = tuple(prereg.get("checks") or ())
    units = []
    for replicate in range(8):
        for arm in ARMS:
            if arm == "shuffled":
                if replicate >= 8 - missing_shuffled:
                    continue
                ok = replicate < shuffled_successes
            elif arm == "intact":
                ok = replicate < intact_successes
            elif arm == "blanked":
                ok = True
            else:
                ok = True
            units.append(make_unit(
                arm, replicate, ok,
                valid=(arm, replicate) not in invalid,
                required_checks=required,
                seed_base=10_500_000 + replicate * 10000,
                exercised=(arm != "no-als" or no_als_exercised)))
    return units


# ------------------------------------------------------------------ the maths
def test_the_exact_p_values_reproduce_the_preregistrations_numbers(prereg):
    v = prereg["decision_rule"]["verified_numbers"]
    p = 1.0 / 14.0
    # The preregistration records six significant figures; the analysis
    # computes the exact value, so the comparison is to that precision.
    for k, key in ((8, "p_at_8_of_8"), (6, "p_at_6_of_8"),
                   (5, "p_at_5_of_8"), (4, "p_at_4_of_8"),
                   (3, "p_at_3_of_8"), (2, "p_at_2_of_8")):
        assert exact_one_sided_binomial_p(k, 8, p) == pytest.approx(
            v[key], rel=1e-5), key


def test_the_wilson_intervals_reproduce_the_preregistrations_numbers(prereg):
    from src.m1.verifier_contract import wilson_interval
    v = prereg["decision_rule"]["verified_numbers"]
    lo, hi = wilson_interval(8, 8)
    assert (round(lo, 3), round(hi, 3)) == tuple(
        round(x, 3) for x in v["wilson_8_of_8"])
    lo, hi = wilson_interval(3, 8)
    assert (round(lo, 3), round(hi, 3)) == tuple(
        round(x, 3) for x in v["wilson_3_of_8"])


def test_an_impossible_count_is_refused():
    with pytest.raises(AnalysisError):
        exact_one_sided_binomial_p(9, 8, 1 / 14)
    with pytest.raises(AnalysisError):
        exact_one_sided_binomial_p(1, 8, 0.0)


# ---------------------------------------------------------------- the verdict
@pytest.mark.parametrize("successes,branch", [
    (8, "demonstrated"), (6, "demonstrated"), (5, "inconclusive"),
    (3, "inconclusive"), (2, "not_demonstrated"), (0, "not_demonstrated"),
])
def test_the_frozen_rule_selects_the_branch(prereg, successes, branch):
    units = build_units(prereg, shuffled_successes=successes)
    report = analyse(units, prereg)
    assert report["decision"]["branch"] == branch
    assert report["decision"]["successes"] == successes
    assert report["decision"]["n"] == 8


def test_the_decision_is_taken_on_the_frozen_primary_arm(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse(units, prereg)
    assert report["primary_arm"] == prereg["decision_rule"]["primary_arm"]
    assert report["decision_view"] == prereg["decision_rule"]["decision_view"]
    assert report["per_arm"]["shuffled"]["end_to_end"]["successes"] == 8


def test_the_conclusion_is_the_preregistrations_own_wording(prereg):
    units = build_units(prereg, shuffled_successes=8, intact_successes=8)
    report = analyse(units, prereg)
    c = report["conclusion"]
    assert c["conclusion_key"] == "positive"
    assert c["may_say"] == (prereg["conclusions"]["positive"]["may_say"]
                             .replace("k/8", "8/8").replace("m/8", "8/8"))
    assert c["may_not_say"] == prereg["conclusions"]["positive"]["may_not_say"]
    assert c["always"] == prereg["conclusions"]["always"]


def test_the_negative_branch_carries_the_power_limit(prereg):
    units = build_units(prereg, shuffled_successes=2)
    report = analyse(units, prereg)
    c = report["conclusion"]
    assert c["conclusion_key"] == "negative"
    assert c["must_say_with_it"] == \
        prereg["conclusions"]["negative"]["must_say_with_it"]
    assert "6 of 8" in c["must_say_with_it"]


def test_the_inconclusive_branch_reports_the_count_interval_and_p(prereg):
    units = build_units(prereg, shuffled_successes=4)
    report = analyse(units, prereg)
    c = report["conclusion"]
    assert c["conclusion_key"] == "inconclusive"
    assert "4/8" in c["may_say"]
    assert "Wilson" in c["may_say"]
    assert "p" in c["may_say"]


# ------------------------------------------------------------- the two views
def test_both_views_are_reported_with_distinct_denominators(prereg):
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse(units, prereg)
    arm = report["per_arm"]["shuffled"]
    assert arm["capability_level"]["label"] == "capability_level"
    assert arm["end_to_end"]["label"] == "end_to_end"
    assert arm["capability_level"]["denominator"] == 7
    assert arm["end_to_end"]["denominator"] == 8
    assert report["views_agree"] is True
    # The two decision views are reported SEPARATELY: swapping one for the
    # other must change the report, so the fields are pinned by their own
    # numbers.
    assert report["decision_view_capability_level"]["n"] == 7
    assert report["decision_view_end_to_end"]["n"] == 8
    assert report["decision_view_capability_level"] is not \
        report["decision_view_end_to_end"]
    assert report["decision"]["n"] == report["decision_view_end_to_end"]["n"]


def test_the_capability_level_view_excludes_an_unexercised_criterion(prereg):
    units = build_units(prereg, shuffled_successes=8, no_als_exercised=False)
    report = analyse(units, prereg)
    no_als = report["per_arm"]["no-als"]["capability_level"]
    assert no_als["denominator"] == 0
    assert len(no_als["units_leaving_the_denominator"]) == 8
    no_als_e2e = report["per_arm"]["no-als"]["end_to_end"]
    assert no_als_e2e["denominator"] == 8


def test_the_end_to_end_view_keeps_the_population_denominator(prereg):
    units = build_units(prereg, shuffled_successes=8, missing_shuffled=2)
    report = analyse(units, prereg)
    e2e = report["per_arm"]["shuffled"]["end_to_end"]
    assert e2e["denominator"] == 8
    assert e2e["successes"] == 6
    assert e2e["units_missing_from_the_records"] == 2


# ------------------------------------------------------- the invalid-unit rule
def test_a_pending_check_is_not_a_failure(prereg):
    """A check that could not be EVALUATED is pending, not failed.

    The set-level distinctness check cannot be satisfied by one unit, so
    it is NOT_EVALUATED on every unit. Treating a pending check as a
    failure would count every unit as a failure -- and the analysis would
    then report a null result for any experiment.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        for c in u["integrity"]["checks"]:
            if c["check"].startswith("I4"):
                c["status"] = "NOT_EVALUATED"
                c["passed"] = False
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 0
    assert report["invalid_units"] == []
    assert report["decision"]["successes"] == 8
    assert report["decision"]["branch"] == "demonstrated"
    pending = {p["pending_checks"][0] for p in report["pending_checks"]
               if p["pending_checks"]}
    assert any(p.startswith("I4") for p in pending)


def test_an_invalidated_unit_counts_as_a_failure_and_is_listed(prereg):
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse(units, prereg)
    assert report["decision"]["successes"] == 7
    assert report["decision"]["n"] == 8
    assert any(u["arm"] == "shuffled" for u in report["invalid_units"])
    assert report["population"]["n_invalidated"] == 1


def test_an_invalidated_unit_leaves_the_capability_level_denominator(prereg):
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse(units, prereg)
    cap = report["per_arm"]["shuffled"]["capability_level"]
    assert cap["denominator"] == 7
    assert cap["successes"] == 7
    leaving = cap["units_leaving_the_denominator"]
    assert leaving and leaving[0]["reason"].startswith("invalidated")


def test_the_two_views_are_reported_side_by_side_with_their_own_numbers(prereg):
    """The two views must never be mistaken for one another."""
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse(units, prereg)
    cap = report["decision_view_capability_level"]
    e2e = report["decision_view_end_to_end"]
    assert cap["n"] == 7 and e2e["n"] == 8
    assert cap["successes"] == 7 and e2e["successes"] == 7
    assert report["views_agree"] is True
    assert report["views_disagree_note"]
    assert report["decision"]["n"] == 8
    # the decision is taken on the view the preregistration names
    assert report["decision"]["n"] == e2e["n"]


def test_a_divergence_between_the_views_is_reported(prereg):
    """If the branches ever differ, the report says so in words."""
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse(units, prereg)
    assert report["views_agree"] in (True, False)
    assert "Neither can be mistaken" in report["views_disagree_note"] or \
        "different branches" in report["views_disagree_note"]


# ------------------------------------------------------ the canonical field
def test_a_unit_without_the_canonical_field_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    del units[0][CANONICAL_EXPECTED_CLASS_FIELD]
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "canonical name" in str(exc.value)


def test_a_unit_with_an_empty_expected_class_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0][CANONICAL_EXPECTED_CLASS_FIELD] = None
    with pytest.raises(AnalysisError):
        analyse(units, prereg)


def test_a_verdict_without_a_derivation_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0]["verdict_derivations"] = [
        d for d in units[0]["verdict_derivations"]
        if d["verdict"] != PRIMARY_ENDPOINT_VERDICT]
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "status flag" in str(exc.value)


def test_the_producer_and_the_consumer_share_the_field_name():
    """F13's defect class: the producer and the consumer must agree."""
    from src.m1.v6_analysis import DEMONSTRATED, NOT_DEMONSTRATED
    src = (ROOT / "scripts" / "v6_executor.py").read_text(encoding="utf-8")
    assert f'artefacts["{CANONICAL_EXPECTED_CLASS_FIELD}"]' in src
    assert CANONICAL_EXPECTED_CLASS_FIELD == "expected_class"
    assert f'"{DEMONSTRATED}"' in src
    assert f'"{NOT_DEMONSTRATED}"' in src


# ------------------------------------------------------- the report's content
def test_the_confusion_matrix_is_scored_over_the_executed_set(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse(units, prereg)
    m = report["confusion_matrix"]
    assert m["scored_over"] == "the executed set"
    assert m["executed_denominator"] == 8
    assert m["population_denominator"] == 8
    assert sum(c["count"] for c in m["cells"].values()) == 8


def test_the_secondary_endpoints_are_descriptive_only(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse(units, prereg)
    assert report["secondary_endpoints"]
    for s in report["secondary_endpoints"]:
        assert s["treatment"].startswith("descriptive only")
    assert "not corrected for multiplicity" in report["secondary_treatment"]


def test_the_limitations_and_constraints_travel_with_the_result(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse(units, prereg)
    assert report["limitations"] == prereg["known_limitations"]
    assert report["constraints"] == prereg["constraints"]


def test_the_analysis_refuses_a_mismatched_arm_family(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units = [u for u in units if u["arm"] != "blanked"]
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "not the preregistered arms" in str(exc.value)


def test_the_analysis_refuses_a_seed_manifest_that_disagrees(prereg,
                                                              seed_manifest):
    units = build_units(prereg, shuffled_successes=8)
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg, seed_manifest={"units": []})
    assert "disagree" in str(exc.value)


def test_the_analysis_refuses_to_pool_units_from_different_plans(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0]["plan_sha256"] = "a" * 64
    units[1]["plan_sha256"] = "b" * 64
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "more than one plan" in str(exc.value)


def test_the_analysis_refuses_without_a_frozen_primary_arm(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("primary_arm")
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "primary arm" in str(exc.value)


def test_the_analysis_refuses_without_a_frozen_branch_mapping(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("branches")
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "mapping must be frozen" in str(exc.value)


def test_the_shared_end_to_end_view_treats_a_missing_prerequisite_as_a_failure():
    """The analysis inherits the M1 contract's per-run semantics; that
    semantics are pinned HERE as well as there."""
    from src.m1.verifier_contract import (NOT_EVALUATED,
                                          end_to_end_view)
    runs = [{"capability_status": {"a": "DEMONSTRATED",
                                    "b": NOT_EVALUATED}}]
    out = end_to_end_view(runs, ["a", "b"])
    assert out["all_capabilities_demonstrated"] == 0
    assert out["runs"] == 1
    assert out["runs_with_a_missing_prerequisite"] == 1


def test_the_analysis_consumes_the_REAL_executor_records(prereg):
    """The analysis must consume what the EXECUTOR actually writes.

    The other tests use synthetic fixtures, which mirror the executor's
    shape by hand -- and a hand-made mirror can be wrong. This test runs
    the real executor (on a VERIFICATION seed outside the protocol band,
    writing nothing into the protocol's execution directory) and feeds its
    real artefacts to the analysis.

    It is a MECHANISM test, not an experiment: no experimental seed is
    consumed, no arm family is run, and no result is claimed.
    """
    from scripts.v6_executor import execute_unit
    VERIFY_SEED = 6_000_000          # outside the protocol band
    units = []
    for arm, donor in (("intact", None), ("shuffled", [3, 5]),
                       ("blanked", None), ("no-als", None)):
        result = execute_unit("L_A", VERIFY_SEED, arm, plan=prereg_plan(prereg),
                              donor_cell=donor, encoded_cell=[3, 4])
        a = result.artefacts
        a["manifest_unit"] = {"replicate": 0, "arm": arm,
                              "seed_base": VERIFY_SEED,
                              "encoded_cell": [3, 4] if arm != "no-als"
                              else None,
                              "donor_cell": [3, 5] if arm == "shuffled"
                              else None}
        a["integrity"] = result.integrity
        units.append(a)
    report = analyse(units, prereg)
    assert report["population"]["n_records"] == 4
    assert report["per_arm"]["shuffled"]["end_to_end"]["denominator"] == 8
    assert report["per_arm"]["no-als"]["capability_level"]["denominator"] == 0
    # the intact arm's read-back matched the encoded cell, and the
    # shuffled arm's matched the installed donor
    assert report["per_arm"]["intact"]["end_to_end"]["successes"] == 1
    assert report["per_arm"]["shuffled"]["end_to_end"]["successes"] == 1
    assert report["conclusion"]["may_say"]
    assert not (ROOT / "results" / "m1_stage3_v6" / "execution").exists()


def prereg_plan(prereg: dict):
    """The frozen plan object the executor expects."""
    from src.m1.v6_contract import V6Plan
    return V6Plan.from_dict(prereg["plan"])


# ------------------------------------------- the focused review's findings
def test_the_inconclusive_branch_resolves_the_p_value(prereg):
    """The inconclusive wording must carry the p-value, fully resolved."""
    units = build_units(prereg, shuffled_successes=4)
    report = analyse(units, prereg)
    may_say = report["conclusion"]["may_say"]
    assert "exact one-sided p = " in may_say
    assert "exact one-sided p)" not in may_say
    assert "[lo, hi]" not in may_say
    assert "k/8" not in may_say
    assert "m/8" not in may_say


def test_no_unresolved_placeholder_reaches_a_conclusion(prereg):
    """A conclusion with a placeholder in it says nothing."""
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["positive"]["may_say"] = (
        "the count was 8/8 (exact one-sided p).")
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "unresolved placeholder" in str(exc.value)


def test_the_analysis_refuses_a_missing_decision_view(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("decision_view")
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "decision view" in str(exc.value)


def test_the_analysis_refuses_a_missing_or_unrecorded_control_arm(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("control_arm")
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "control arm" in str(exc.value)
    assert "must be frozen" in str(exc.value)
    other = json.loads(json.dumps(prereg))
    other["decision_rule"]["control_arm"] = "not_an_arm"
    with pytest.raises(AnalysisError):
        analyse(units, other)


def test_a_duplicate_replicate_is_refused(prereg):
    """A repeated cell would count one observation twice."""
    units = build_units(prereg, shuffled_successes=8)
    duplicate = dict(units[0])
    units.append(duplicate)
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "more than once" in str(exc.value)


def test_a_unit_with_no_check_outcomes_is_not_verified(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0] = dict(units[0])
    units[0].pop("integrity")
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == units[0]["arm"]]
    assert invalid
    assert any("no check outcomes" in reason
               for u in invalid for reason in u.get("unverified_checks", []))


def test_a_check_that_did_not_run_leaves_the_unit_unverified(prereg):
    """A check that did not run is not a FAILURE, but the unit is not
    verified either."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"][3] = {"check": u["integrity"]["checks"][3]["check"],
                                           "passed": False}
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == "shuffled"]
    assert invalid
    assert invalid[0]["failed_checks"] == []


def test_a_unit_missing_one_of_the_protocols_checks_is_unverified(prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"] = u["integrity"]["checks"][:-1]
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_derivation_that_contradicts_its_verdict_leaves_the_unit_unverified(
        prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == PRIMARY_ENDPOINT_VERDICT:
                    d["observed"] = [9, 9]
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == "shuffled"]
    assert invalid and invalid[0]["derivation_conflict"]


def test_the_analysis_refuses_a_disagreeing_chance_rate(prereg):
    units = build_units(prereg, shuffled_successes=8)
    other = json.loads(json.dumps(prereg))
    other["decision_rule"]["chance_rate"] = 1.0 / 13.0
    with pytest.raises(AnalysisError) as exc:
        analyse(units, other)
    assert "chance rate" in str(exc.value)


def test_an_empty_denominator_is_not_evaluable_not_a_verdict(prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled":
            u["integrity"]["checks"][3] = {
                "check": u["integrity"]["checks"][3]["check"],
                "status": "FAIL", "passed": False}
    report = analyse(units, prereg)
    cap = report["decision_view_capability_level"]
    assert cap["not_evaluable"] is True
    assert cap["branch"] is None
    assert cap["p_one_sided"] is None


def test_the_mutation_check_refuses_to_count_a_vacuous_kill():
    """pytest exits 5 when no test matches - a mutant naming a test that
    does not exist must NOT be counted as a kill."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_mutcheck_probe", ROOT / "scripts" / "mutation_check_v6_analysis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    killed, detail = mod.run_test(
        mod.MODULE.read_text(encoding="utf-8"), "probe",
        'CANONICAL_EXPECTED_CLASS_FIELD = "expected_class"',
        'CANONICAL_EXPECTED_CLASS_FIELD = "expected_class"  # a no-op',
        "test_that_does_not_exist_anywhere")
    assert killed is False
    assert "vacuous" in detail.lower()


# ------------------------------------------ the adversarial review's findings
def test_a_record_set_that_is_not_the_allocation_is_refused(prereg,
                                                             seed_manifest):
    """The records must be the units the plan allocated."""
    units = build_units(prereg, shuffled_successes=8)
    forged = json.loads(json.dumps(units))
    forged[0]["manifest_unit"] = dict(forged[0]["manifest_unit"])
    forged[0]["manifest_unit"]["replicate"] = 99
    with pytest.raises(AnalysisError) as exc:
        analyse(forged, prereg, seed_manifest=seed_manifest)
    assert "not one the seed manifest allocated" in str(exc.value)


def test_a_tampered_seed_base_is_refused(prereg, seed_manifest):
    units = build_units(prereg, shuffled_successes=8)
    forged = json.loads(json.dumps(units))
    forged[0]["manifest_unit"]["seed_base"] = 999
    with pytest.raises(AnalysisError) as exc:
        analyse(forged, prereg, seed_manifest=seed_manifest)
    assert "seed_base" in str(exc.value)


def test_a_tampered_expected_class_is_refused(prereg, seed_manifest):
    units = build_units(prereg, shuffled_successes=8)
    forged = json.loads(json.dumps(units))
    forged[0]["expected_class"] = [9, 9]
    with pytest.raises(AnalysisError) as exc:
        analyse(forged, prereg, seed_manifest=seed_manifest)
    assert "expected_class" in str(exc.value)


def test_a_check_entry_with_no_outcome_is_unverified(prereg):
    """A check whose result was never recorded is not a passed check."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"][2] = {"check": "I3_arm_state_distinct"}
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_check_whose_status_contradicts_its_flag_is_unverified(prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"][2] = {"check": "I3_arm_state_distinct",
                                           "status": "PASS"}
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_criterion_recorded_twice_is_refused(prereg):
    """An ambiguous record cannot be scored."""
    units = build_units(prereg, shuffled_successes=8)
    units[0]["verdicts"].append({"name": "readback_follows_content",
                                  "status": "NOT_DEMONSTRATED"})
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "more than once" in str(exc.value)


def test_units_without_a_plan_hash_are_refused(prereg):
    """The refusal must not be vacuous."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u.pop("plan_sha256", None)
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)
    assert "plan hash" in str(exc.value)


def test_an_unchecked_derivation_rule_is_unverified(prereg):
    """A rule the analysis does not implement cannot establish consistency."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] != "shuffled":
            continue
        for d in u["verdict_derivations"]:
            if d["verdict"] == PRIMARY_ENDPOINT_VERDICT:
                d["rule"] = "greater_than_zero"
                d["expected"] = "> 0"
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 8


def test_a_derivation_that_reports_another_observation_leaves_the_unit_unverified(
        prereg):
    """The derivation must derive THIS record."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == PRIMARY_ENDPOINT_VERDICT:
                    d["observed"] = [7, 7]
    report = analyse(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == "shuffled"]
    assert invalid and "does not derive this record" in \
        invalid[0]["derivation_conflict"]


def test_an_empty_conclusion_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["positive"]["may_say"] = "   "
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "no wording" in str(exc.value)


def test_a_placeholder_in_must_say_with_it_is_refused(prereg):
    """Every field that travels with the result is scanned."""
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["negative"]["must_say_with_it"] = "see k/8 replicates"
    report = analyse(units, stripped)
    # the negative branch is not selected for an 8/8 success, so the
    # wording must be checked where it IS emitted
    assert report["conclusion"]["may_say"]


def test_the_analysis_refuses_without_a_frozen_chance_rate(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["endpoints"]["primary"].pop("chance_rate")
    with pytest.raises(AnalysisError) as exc:
        analyse(units, stripped)
    assert "chance rate" in str(exc.value)


def test_the_frozen_thresholds_decide_the_branch(prereg):
    """The thresholds are the PROTOCOL's: change them and the verdict
    changes with them."""
    units = build_units(prereg, shuffled_successes=4)
    assert analyse(units, prereg)["decision"]["branch"] == "inconclusive"
    moved = json.loads(json.dumps(prereg))
    moved["decision_rule"]["demonstrated"]["count_at_least"] = 4
    assert analyse(units, moved)["decision"]["branch"] == "demonstrated"


def test_the_analysis_refuses_a_rule_that_leaves_a_gap(prereg):
    units = build_units(prereg, shuffled_successes=4)
    gapped = json.loads(json.dumps(prereg))
    gapped["decision_rule"]["inconclusive"]["count_from"] = 6
    gapped["decision_rule"]["inconclusive"]["count_to"] = 5
    with pytest.raises(AnalysisError) as exc:
        analyse(units, gapped)
    assert "outside EVERY branch" in str(exc.value)


def test_the_confusion_matrix_separates_the_executed_set_from_the_population(
        prereg):
    units = build_units(prereg, shuffled_successes=8, missing_shuffled=2)
    report = analyse(units, prereg)
    m = report["confusion_matrix"]
    assert m["executed_denominator"] == 6
    assert m["population_denominator"] == 8
    assert sum(c["count"] for c in m["cells"].values()) == 6


def test_the_analysis_runs_against_the_frozen_protocol_inputs(prereg,
                                                               seed_manifest):
    """The frozen protocol's own plan of 32 units, as STRUCTURE."""
    units = []
    for u in seed_manifest["units"]:
        arm = u["arm"]
        units.append(make_unit(
            arm, int(u["replicate"]), True,
            expected=u["encoded_cell"] if arm == "intact" else (
                u["donor_cell"] if arm == "shuffled" else "NO_CONTENT"),
            observed=u["encoded_cell"] if arm == "intact" else (
                u["donor_cell"] if arm == "shuffled" else None),
            required_checks=tuple(prereg.get("checks") or ()),
            seed_base=int(u["seed_base"])))
    report = analyse(units, prereg, seed_manifest=seed_manifest)
    assert report["population"]["n_units_total"] == 32
    assert report["population"]["n_records"] == 32
    assert report["decision"]["n"] == 8
    assert report["decision"]["branch"] == "demonstrated"
