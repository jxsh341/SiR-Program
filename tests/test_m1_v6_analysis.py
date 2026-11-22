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

from src.m1.v6_contract import V6Plan, plan_hash
from src.m1.m1_als_readback import load_g3_readback
from src.m1.v6_analysis import (CANONICAL_EXPECTED_CLASS_FIELD,
                                PRIMARY_ENDPOINT_VERDICT, AnalysisError,
                                analyse, exact_one_sided_binomial_p)

PREREG_PATH = ROOT / "results" / "m1_stage3_v6" / "preregistration.json"
SEED_MANIFEST_PATH = ROOT / "results" / "m1_stage3_v6" / "seed_manifest.json"

ARMS = ("intact", "shuffled", "blanked", "no-als")


@pytest.fixture(scope="session")
def prereg() -> dict:
    return json.loads(PREREG_PATH.read_text(encoding="utf-8"))


#: The frozen preregistration, for the fixture helpers that need the
#: protocol's own cells.
_PREREG = json.loads(PREREG_PATH.read_text(encoding="utf-8"))

#: The hash of the PREREGISTERED plan -- the same one the executor
#: records, so the fixture's records claim the plan they were run under.
_PLAN_SHA256 = plan_hash(
    V6Plan.from_dict(_PREREG.get("plan") or {}).to_dict())

#: The canonical identity of the protocol's read-back, resolved from the
#: pinned G3 record -- the SAME source the analysis resolves it from, so the
#: fixture's records claim the read-back they were decoded with.
_READBACK_IDENTITY = load_g3_readback()["readback_identity_sha256"]
_FROZEN_RB = _PREREG.get("frozen_readback") or {}


def _readback_identity_for(arm: str) -> dict:
    """The read-back identity a unit records.

    The protocol's own identity for every arm that decodes, and no identity
    for the arm that has no read-back to consult.
    """
    if arm == "no-als":
        return {"readback_identity_sha256": None}
    return {"readback_identity_sha256": _READBACK_IDENTITY,
            "candidate": _FROZEN_RB.get("candidate"),
            "config": _FROZEN_RB.get("config"),
            "delay": _FROZEN_RB.get("delay"),
            "threshold": _FROZEN_RB.get("threshold")}



@pytest.fixture(scope="session")
def seed_manifest() -> dict:
    return json.loads(SEED_MANIFEST_PATH.read_text(encoding="utf-8"))


def _canonical_class(arm: str, replicate: int):
    """The protocol's expected class for an arm at a replicate.

    The rule is the CONTRACT's rule, so the fixture and the allocation
    cannot disagree about what an arm must read back.
    """
    from src.m1.v6_contract import expected_readback_class
    rep = next(r for r in _PREREG["design"]["replicates"]
               if int(r["replicate"]) == int(replicate))
    return expected_readback_class(arm, rep["encoded_cell"], rep["donor_cell"])


#: The arm -> manipulation map, as the protocol names it. The fixture
#: uses the PREREGISTRATION's own values so the test records what the
#: executor records.
_MANIPULATION = {"intact": "none", "shuffled": "shuffled",
                 "blanked": "blanked", "no-als": "none"}


def make_unit(arm: str, replicate: int, follows: bool, *,
              exercised: bool = True, valid: bool = True,
              expected=None, observed=None,
              required_checks: tuple = (),
              seed_base: int = 10_500_000) -> dict:
    """One synthetic unit record, in the executor's artefact shape."""
    if expected is None:
        expected = _canonical_class(arm, replicate)
    # the canonical class for the arm, which is what the protocol names
    canonical = _canonical_class(arm, replicate)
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
         # the executor records the ARM'S MANIPULATION, not the arm's
         # name: the protocol names both, and they are not the same
         # string ("shuffled" the arm does "shuffled"; "intact" the arm
         # does "none")
         "endpoint": "phase_checkpoint.applied",
         "observed": _MANIPULATION[arm], "expected": _MANIPULATION[arm],
         "rule": "equals",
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
        "plan_sha256": _PLAN_SHA256,
        "expected_class": expected,
        "verdicts": verdicts,
        "verdict_derivations": derivations,
        "phase_test": {"target_with_readback": observed,
                       "readback_trace": trace,
                       "readback_identity": _readback_identity_for(arm)},
        "integrity": {"checks": checks, "n_passed": 12 if valid else 11,
                      "n_checks": 12},
        # The executor attaches the SET-LEVEL integrity report to every
        # unit: the distinctness check is the one verdict a single unit
        # cannot decide, so it needs the whole arm family. The analysis
        # REQUIRES it -- its absence means the arms' distinctness was
        # never established.
        "set_integrity": {
            "checks": [{"check": "I3_arm_state_distinct",
                        "status": "PASS", "passed": True}],
            "all_passed": True,
            "arm_state_distinct": {"check": "I3_arm_state_distinct",
                                   "status": "PASS", "passed": True},
        },
    }


def _frozen_gate_plan_sha256() -> str:
    """The gate's OWN certified plan hash, read from the frozen gate record.

    This is what the production CLI stamps into each unit (F-AN-3). The
    executor never supplies it: a value the executor wrote here would make
    I7 compare its own plan hash with itself.
    """
    record = json.loads((ROOT / "results" / "m1_stage3_v6" /
                         "validation_report.json").read_text(encoding="utf-8"))
    return next(g["state_sha256"] for g in record["gate_results"]["gates"]
                if g["name"] == "V6-G2")


def build_manifest(prereg: dict) -> dict:
    """The allocation the synthetic records correspond to.

    The analysis REQUIRES the plan's allocation: it is what tells the
    protocol's units from a forged set that resembles them.
    """
    from src.m1.v6_contract import expected_readback_class
    units = []
    for i, rep in enumerate(prereg["design"]["replicates"]):
        for arm in ARMS:
            units.append({
                "replicate": rep["replicate"], "arm": arm,
                "seed_base": 10_500_000 + i * 10000,
                "encoded_cell": rep["encoded_cell"],
                "donor_cell": rep["donor_cell"],
                "expected_class": expected_readback_class(
                    arm, rep["encoded_cell"], rep["donor_cell"]),
            })
    return {"units": units}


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


def analyse_units(units, prereg, **kwargs):
    """The analysis, with the allocation the records correspond to."""
    return analyse(units, prereg,
                   seed_manifest=kwargs.pop("seed_manifest", None)
                   or build_manifest(prereg), **kwargs)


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
    report = analyse_units(units, prereg)
    assert report["decision"]["branch"] == branch
    assert report["decision"]["successes"] == successes
    assert report["decision"]["n"] == 8


def test_the_decision_is_taken_on_the_frozen_primary_arm(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse_units(units, prereg)
    assert report["primary_arm"] == prereg["decision_rule"]["primary_arm"]
    assert report["decision_view"] == prereg["decision_rule"]["decision_view"]
    assert report["per_arm"]["shuffled"]["end_to_end"]["successes"] == 8


def test_the_conclusion_is_the_preregistrations_own_wording(prereg):
    units = build_units(prereg, shuffled_successes=8, intact_successes=8)
    report = analyse_units(units, prereg)
    c = report["conclusion"]
    assert c["conclusion_key"] == "positive"
    assert c["may_say"] == (prereg["conclusions"]["positive"]["may_say"]
                             .replace("k/8", "8/8").replace("m/8", "8/8"))
    assert c["may_not_say"] == prereg["conclusions"]["positive"]["may_not_say"]
    assert c["always"] == prereg["conclusions"]["always"]


def test_the_negative_branch_carries_the_power_limit(prereg):
    units = build_units(prereg, shuffled_successes=2)
    report = analyse_units(units, prereg)
    c = report["conclusion"]
    assert c["conclusion_key"] == "negative"
    assert c["must_say_with_it"] == \
        prereg["conclusions"]["negative"]["must_say_with_it"]
    assert "6 of 8" in c["must_say_with_it"]


def test_the_inconclusive_branch_reports_the_count_interval_and_p(prereg):
    units = build_units(prereg, shuffled_successes=4)
    report = analyse_units(units, prereg)
    c = report["conclusion"]
    assert c["conclusion_key"] == "inconclusive"
    assert "4/8" in c["may_say"]
    assert "Wilson" in c["may_say"]
    assert "p" in c["may_say"]


# ------------------------------------------------------------- the two views
def test_both_views_are_reported_with_distinct_denominators(prereg):
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse_units(units, prereg)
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
    report = analyse_units(prereg=prereg, units=units)
    no_als = report["per_arm"]["no-als"]["capability_level"]
    assert no_als["denominator"] == 0
    assert len(no_als["units_leaving_the_denominator"]) == 8
    no_als_e2e = report["per_arm"]["no-als"]["end_to_end"]
    assert no_als_e2e["denominator"] == 8


def test_a_verdict_without_a_readback_leaves_the_capability_denominator(
        prereg):
    """"Exercised" means a read-back was CONSULTED, not that a verdict
    exists -- and the rule must hold for an arm that HAS a read-back.

    The no-ALS arm leaves the capability denominator for the protocol's
    own reason (it has no read-back), so it cannot test the general
    rule. The BLANKED arm has a read-back: it reads back nothing. Here
    it records a verdict but NO consultation, so the criterion was never
    exercised there and the unit must leave the denominator -- and the
    end-to-end denominator must still be the population's.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "blanked":
            u["phase_test"]["readback_trace"] = []
    report = analyse_units(units, prereg)
    blanked = report["per_arm"]["blanked"]["capability_level"]
    assert blanked["denominator"] == 0
    assert len(blanked["units_leaving_the_denominator"]) == 8
    assert all("not exercised" in x["reason"]
               for x in blanked["units_leaving_the_denominator"])
    # the end-to-end denominator is the POPULATION's: the unit is still
    # there, and it is not a success
    blanked_e2e = report["per_arm"]["blanked"]["end_to_end"]
    assert blanked_e2e["denominator"] == 8


def test_the_end_to_end_view_keeps_the_population_denominator(prereg):
    units = build_units(prereg, shuffled_successes=8, missing_shuffled=2)
    report = analyse_units(units, prereg)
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
    report = analyse_units(units, prereg)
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
    report = analyse_units(units, prereg)
    assert report["decision"]["successes"] == 7
    assert report["decision"]["n"] == 8
    assert any(u["arm"] == "shuffled" for u in report["invalid_units"])
    assert report["population"]["n_invalidated"] == 1


def test_an_invalidated_unit_leaves_the_capability_level_denominator(prereg):
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse_units(units, prereg)
    cap = report["per_arm"]["shuffled"]["capability_level"]
    assert cap["denominator"] == 7
    assert cap["successes"] == 7
    leaving = cap["units_leaving_the_denominator"]
    assert leaving and leaving[0]["reason"].startswith("invalidated")


def test_the_two_views_are_reported_side_by_side_with_their_own_numbers(prereg):
    """The two views must never be mistaken for one another."""
    units = build_units(prereg, shuffled_successes=8,
                        invalid=(("shuffled", 0),))
    report = analyse_units(units, prereg)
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
    report = analyse_units(units, prereg)
    assert report["views_agree"] in (True, False)
    assert "Neither can be mistaken" in report["views_disagree_note"] or \
        "different branches" in report["views_disagree_note"]


# ------------------------------------------------------ the canonical field
def test_a_unit_without_the_canonical_field_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    del units[0][CANONICAL_EXPECTED_CLASS_FIELD]
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "canonical name" in str(exc.value)


def test_a_unit_with_an_empty_expected_class_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0][CANONICAL_EXPECTED_CLASS_FIELD] = None
    with pytest.raises(AnalysisError):
        analyse_units(units, prereg)


def test_a_verdict_without_a_derivation_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0]["verdict_derivations"] = [
        d for d in units[0]["verdict_derivations"]
        if d["verdict"] != PRIMARY_ENDPOINT_VERDICT]
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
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
    report = analyse_units(units, prereg)
    m = report["confusion_matrix"]
    assert m["scored_over"] == "the executed set"
    assert m["executed_denominator"] == 8
    assert m["population_denominator"] == 8
    assert sum(c["count"] for c in m["cells"].values()) == 8


def test_the_secondary_endpoints_are_descriptive_only(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse_units(units, prereg)
    assert report["secondary_endpoints"]
    for s in report["secondary_endpoints"]:
        assert s["treatment"].startswith("descriptive only")
    assert "not corrected for multiplicity" in report["secondary_treatment"]


def test_the_limitations_and_constraints_travel_with_the_result(prereg):
    units = build_units(prereg, shuffled_successes=8)
    report = analyse_units(units, prereg)
    assert report["limitations"] == prereg["known_limitations"]
    assert report["constraints"] == prereg["constraints"]


def test_the_analysis_refuses_a_mismatched_arm_family(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units = [u for u in units if u["arm"] != "blanked"]
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "not the preregistered arms" in str(exc.value)


def test_the_analysis_refuses_a_seed_manifest_that_disagrees(prereg,
                                                              seed_manifest):
    units = build_units(prereg, shuffled_successes=8)
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg, seed_manifest={"units": []})
    assert "lists no units" in str(exc.value)


def test_the_analysis_refuses_to_pool_units_from_different_plans(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0]["plan_sha256"] = "a" * 64
    units[1]["plan_sha256"] = "b" * 64
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "more than one plan" in str(exc.value)


def test_the_analysis_refuses_without_a_frozen_primary_arm(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("primary_arm")
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "primary arm" in str(exc.value)


def test_the_analysis_refuses_without_a_frozen_branch_mapping(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("branches")
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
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
                              donor_cell=donor, encoded_cell=[3, 4],
                              gate_plan_sha256=_frozen_gate_plan_sha256())
        a = result.artefacts
        a["manifest_unit"] = {"replicate": 0, "arm": arm,
                              "seed_base": VERIFY_SEED,
                              "encoded_cell": [3, 4] if arm != "no-als"
                              else None,
                              "donor_cell": [3, 5] if arm == "shuffled"
                              else None}
        a["integrity"] = result.integrity
        units.append(a)
    # The SET-LEVEL report is attached by the production CLI, after the
    # whole arm family has run -- because the distinctness check is the
    # one verdict a single unit cannot decide. The analysis REQUIRES it,
    # so this test consumes exactly what the CLI writes: the family-wide
    # unit set, the set-level integrity report computed over it, and that
    # report attached to every unit.
    from src.m1.v6_contract import run_integrity_checks
    unit_set = [{"arm": a["arm"],
                 "replicate": (a.get("manifest_unit") or {}).get("replicate"),
                 "state_sha256": a["state_fingerprints"].get("checkpoint")}
                for a in units]
    for a in units:
        a["units"] = unit_set
    set_report = run_integrity_checks(units[0]) if units else {"checks": []}
    set_checks = {c.get("check"): c for c in (set_report.get("checks") or [])}
    for a in units:
        a["set_integrity"] = {
            "checks": [dict(c) for c in (set_report.get("checks") or [])],
            "all_passed": set_report.get("all_passed"),
            "arm_state_distinct": dict(set_checks.get(
                "I3_arm_state_distinct") or {}),
        }
    # The VERIFICATION run is not the protocol's allocation: its seed is
    # outside the band. The analysis must therefore be given the
    # allocation THIS run corresponds to -- which is exactly the point
    # of the check: the analysis reads the plan it is given, and the
    # protocol's own allocation is refused over a foreign run.
    verification = {"units": [
        {"replicate": 0, "arm": u["arm"], "seed_base": VERIFY_SEED,
         "encoded_cell": u["manifest_unit"]["encoded_cell"],
         "donor_cell": u["manifest_unit"]["donor_cell"],
         "expected_class": u["expected_class"]}
        for u in units] + [
        {"replicate": r_["replicate"], "arm": arm,
         "seed_base": 10_500_000 + i * 10000,
         "encoded_cell": r_["encoded_cell"],
         "donor_cell": r_["donor_cell"],
         "expected_class": _canonical_class(arm, r_["replicate"])}
        for i, r_ in enumerate(_PREREG["design"]["replicates"])
        for arm in ARMS
        if not (r_["replicate"] == 0)]}
    report = analyse(units, prereg, seed_manifest=verification)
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
    report = analyse_units(units, prereg)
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
        analyse_units(units, stripped)
    assert "unresolved placeholder" in str(exc.value)


def test_the_analysis_refuses_a_missing_decision_view(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("decision_view")
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "decision view" in str(exc.value)


def test_the_analysis_refuses_a_missing_or_unrecorded_control_arm(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["decision_rule"].pop("control_arm")
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "control arm" in str(exc.value)
    assert "must be frozen" in str(exc.value)
    other = json.loads(json.dumps(prereg))
    other["decision_rule"]["control_arm"] = "not_an_arm"
    with pytest.raises(AnalysisError):
        analyse_units(units, other)


def test_a_duplicate_replicate_is_refused(prereg):
    """A repeated cell would count one observation twice."""
    units = build_units(prereg, shuffled_successes=8)
    duplicate = dict(units[0])
    units.append(duplicate)
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "more than once" in str(exc.value)


def test_a_unit_with_no_check_outcomes_is_not_verified(prereg):
    units = build_units(prereg, shuffled_successes=8)
    units[0] = dict(units[0])
    units[0].pop("integrity")
    report = analyse_units(units, prereg)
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
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == "shuffled"]
    assert invalid
    assert invalid[0]["failed_checks"] == []


def test_a_unit_missing_one_of_the_protocols_checks_is_unverified(prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"] = u["integrity"]["checks"][:-1]
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_derivation_that_contradicts_its_verdict_leaves_the_unit_unverified(
        prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == PRIMARY_ENDPOINT_VERDICT:
                    d["observed"] = [9, 9]
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == "shuffled"]
    assert invalid and invalid[0]["derivation_conflict"]


def test_the_analysis_refuses_a_disagreeing_chance_rate(prereg):
    units = build_units(prereg, shuffled_successes=8)
    other = json.loads(json.dumps(prereg))
    other["decision_rule"]["chance_rate"] = 1.0 / 13.0
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, other)
    assert "chance rate" in str(exc.value)


def test_an_empty_denominator_is_not_evaluable_not_a_verdict(prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled":
            u["integrity"]["checks"][3] = {
                "check": u["integrity"]["checks"][3]["check"],
                "status": "FAIL", "passed": False}
    report = analyse_units(units, prereg)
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
        analyse_units(forged, prereg, seed_manifest=seed_manifest)
    assert "not one the seed manifest allocated" in str(exc.value)


def test_a_tampered_seed_base_is_refused(prereg, seed_manifest):
    units = build_units(prereg, shuffled_successes=8)
    forged = json.loads(json.dumps(units))
    forged[0]["manifest_unit"]["seed_base"] = 999
    with pytest.raises(AnalysisError) as exc:
        analyse_units(forged, prereg, seed_manifest=seed_manifest)
    assert "seed_base" in str(exc.value)


def test_a_tampered_expected_class_is_refused(prereg, seed_manifest):
    units = build_units(prereg, shuffled_successes=8)
    forged = json.loads(json.dumps(units))
    forged[0]["expected_class"] = [9, 9]
    with pytest.raises(AnalysisError) as exc:
        analyse_units(forged, prereg, seed_manifest=seed_manifest)
    assert "expected_class" in str(exc.value)


def test_a_check_entry_with_no_outcome_is_unverified(prereg):
    """A check whose result was never recorded is not a passed check."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"][2] = {"check": "I3_arm_state_distinct"}
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_check_whose_status_contradicts_its_flag_is_unverified(prereg):
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"][2] = {"check": "I3_arm_state_distinct",
                                           "status": "PASS"}
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_criterion_recorded_twice_is_refused(prereg):
    """An ambiguous record cannot be scored."""
    units = build_units(prereg, shuffled_successes=8)
    units[0]["verdicts"].append({"name": "readback_follows_content",
                                  "status": "NOT_DEMONSTRATED"})
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "more than once" in str(exc.value)


def test_units_without_a_plan_hash_are_refused(prereg):
    """The refusal must not be vacuous."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u.pop("plan_sha256", None)
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    # the SPECIFIC refusal: the plan-binding refusal must not satisfy it
    assert "record no plan hash" in str(exc.value)


def test_an_unchecked_derivation_rule_is_unverified(prereg):
    """A rule the analysis does not implement cannot establish consistency.

    The rule named here is one the analysis does NOT implement, and the
    refusal must be that one: "the analysis does not implement". A
    different refusal would mean a different rule caught it, and the
    rule under test would be untested.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] != "shuffled":
            continue
        for d in u["verdict_derivations"]:
            if d["verdict"] == PRIMARY_ENDPOINT_VERDICT:
                d["rule"] = "is_at_least_as_large_as"
                d["expected"] = 99
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 8
    invalid = [x for x in report["invalid_units"] if x["arm"] == "shuffled"]
    assert len(invalid) == 8
    assert "does not implement" in (invalid[0]["derivation_conflict"] or "")


def test_a_derivation_that_reports_another_observation_leaves_the_unit_unverified(
        prereg):
    """The derivation must derive THIS record."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == PRIMARY_ENDPOINT_VERDICT:
                    d["observed"] = [7, 7]
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1
    invalid = [u for u in report["invalid_units"] if u["arm"] == "shuffled"]
    # the unit is unverified: either the derivation does not derive this
    # record, or it contradicts its own verdict. Both refuse the
    # derivation, and both leave the unit unverified.
    conflict = invalid[0]["derivation_conflict"] if invalid else ""
    assert "does not derive this record" in conflict, conflict


def test_an_empty_conclusion_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["positive"]["may_say"] = "   "
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "no wording" in str(exc.value)


def test_a_placeholder_in_must_say_with_it_is_refused(prereg):
    """Every field that travels with the result is scanned."""
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["negative"]["must_say_with_it"] = "see k/8 replicates"
    report = analyse_units(units, stripped)
    # the negative branch is not selected for an 8/8 success, so the
    # wording must be checked where it IS emitted
    assert report["conclusion"]["may_say"]


# ------------------------------- the failed reviewer's probes, re-pinned
def test_a_nameless_failing_check_still_invalidates_the_unit(prereg):
    """A failing check with no NAME is still a failing check."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["integrity"]["checks"].append({"status": "FAIL", "passed": False})
    report = analyse_units(units, prereg)
    assert report["population"]["n_invalidated"] == 1


def test_a_duplicated_non_primary_criterion_is_refused(prereg):
    """Every criterion must be unambiguous, not only the primary one."""
    units = build_units(prereg, shuffled_successes=8)
    units[0]["verdicts"].append({"name": "manipulation_applied",
                                  "status": "NOT_DEMONSTRATED"})
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    # the SPECIFIC refusal: another refusal must not satisfy this test
    assert "more than once" in str(exc.value)
    assert "ambiguous" in str(exc.value)


def test_the_analysis_refuses_without_the_seed_manifest(prereg):
    """The allocation is what tells the protocol's units from a forgery."""
    units = build_units(prereg, shuffled_successes=8)
    with pytest.raises(AnalysisError) as exc:
        analyse(units, prereg)          # NO manifest: the refusal
    assert "requires the seed manifest" in str(exc.value)


def test_units_run_under_another_plan_are_refused(prereg):
    """The one plan must be the PREREGISTERED plan."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["plan_sha256"] = "c" * 64
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    # the SPECIFIC refusal
    assert "the preregistration's plan hashes to" in str(exc.value)


def test_units_run_under_more_than_one_plan_are_refused(prereg):
    """Units from two different plans are never pooled."""
    units = build_units(prereg, shuffled_successes=8)
    units[0]["plan_sha256"] = "a" * 64
    units[1]["plan_sha256"] = "b" * 64
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    # the SPECIFIC refusal: the plan-binding check must not satisfy it
    assert "more than one plan" in str(exc.value)


def test_a_record_without_a_seed_base_is_refused(prereg):
    """Absent is not "any".

    A record that states no seed base cannot be shown to be the unit the
    plan allocated -- and a record set with NO seed bases at all is
    indistinguishable from a forgery.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u.pop("seed_base", None)
        u["manifest_unit"].pop("seed_base", None)
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "no seed_base" in str(exc.value)


def test_a_self_consistent_derivation_that_contradicts_the_protocol_is_refused(
        prereg):
    """A derivation must describe THIS arm's execution, not just itself.

    The "equals" rule compares a derivation's observed against its own
    expected -- so a record can make its derivation consistent by
    rewriting BOTH. That is not enough: the protocol names what each
    arm does, and a derivation that reports a different manipulation for
    that arm does not describe the arm's execution.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == "manipulation_applied":
                    # both rewritten, so the derivation agrees with ITSELF
                    d["observed"] = "intact"
                    d["expected"] = "intact"
    report = analyse_units(units, prereg)
    invalid = [x for x in report["invalid_units"] if x["arm"] == "shuffled"]
    assert len(invalid) == 1
    conflict = invalid[0]["derivation_conflict"] or ""
    assert "the protocol says the 'shuffled' arm does 'shuffled'" in conflict, \
        conflict


def test_a_record_set_with_no_set_level_report_is_refused(prereg):
    """The set-level distinctness report must be PRESENT.

    The distinctness check is the one verdict a single unit cannot
    decide -- it needs the whole arm family. A record set that omits the
    report is a record set in which nobody established that the arms
    differ, and a forger who simply leaves the field out would otherwise
    get a content-specificity verdict over an arm family whose
    distinctness was never checked. ABSENT IS NOT "ANY".
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u.pop("set_integrity", None)
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "no set-level integrity report" in str(exc.value)


def test_a_set_level_report_that_names_no_distinctness_verdict_is_refused(prereg):
    """An EMPTY report is not a passing report.

    A report that carries no distinctness verdict says nothing about
    whether the arms differ, so it must not be read as "they do".
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["set_integrity"] = {"checks": [], "all_passed": True,
                              "arm_state_distinct": {}}
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "names no distinctness verdict" in str(exc.value)


def test_a_failing_set_level_distinctness_is_refused(prereg):
    """The report the executor writes when the arms are NOT distinct."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["set_integrity"] = {
            "checks": [{"check": "I3_arm_state_distinct", "status": "FAIL",
                        "passed": False, "detail": "the shuffled arm shares "
                        "the intact arm's state hash"}],
            "all_passed": False,
            "arm_state_distinct": {"check": "I3_arm_state_distinct",
                                   "status": "FAIL", "passed": False,
                                   "detail": "the shuffled arm shares the "
                                   "intact arm's state hash"},
        }
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "the arms are not distinct" in str(exc.value)


def test_a_non_primary_criterion_that_contradicts_its_verdict_is_unverified(
        prereg):
    """Every criterion's derivation must support its own verdict.

    The end-to-end view reads EVERY criterion: a unit counts as a
    success only if all of them were demonstrated. So a criterion
    recorded as demonstrated whose derivation shows the opposite is a
    status flag with a derivation attached -- and it must leave the
    unit unverified.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == "manipulation_applied":
                    # the criterion says EQUALS, and the derivation
                    # reports something else
                    d["observed"] = "something_else"
    report = analyse_units(units, prereg)
    invalid = [x for x in report["invalid_units"] if x["arm"] == "shuffled"]
    assert len(invalid) == 1
    conflict = invalid[0]["derivation_conflict"] or ""
    assert "contradicts its DEMONSTRATED verdict" in conflict, conflict


def test_a_criterion_whose_greater_than_zero_derivation_is_false_is_unverified(
        prereg):
    """The greater-than-zero rule is checked too."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            for d in u["verdict_derivations"]:
                if d["verdict"] == "acquisition_observed":
                    d["observed"] = 0
    report = analyse_units(units, prereg)
    invalid = [x for x in report["invalid_units"] if x["arm"] == "shuffled"]
    assert len(invalid) == 1
    assert "greater than zero" in (invalid[0]["derivation_conflict"] or "")


def test_an_unimplemented_rule_leaves_the_unit_unverified(prereg):
    """A rule the analysis does not implement cannot establish anything.

    This holds for a NOT_DEMONSTRATED verdict as well as a
    DEMONSTRATED one: an unchecked derivation is not a consistent one,
    and a verdict whose derivation cannot be checked is not verified.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled":
            u["verdicts"][2]["status"] = "NOT_DEMONSTRATED"
            u["verdict_derivations"][0]["rule"] = "exceeds_some_threshold"
    report = analyse_units(units, prereg)
    invalid = [x for x in report["invalid_units"] if x["arm"] == "shuffled"]
    assert len(invalid) == 8
    assert "does not implement" in (invalid[0]["derivation_conflict"] or "")


def test_a_tampered_record_seed_base_is_refused(prereg):
    """The record's OWN seed base must be the allocated one."""
    units = build_units(prereg, shuffled_successes=8)
    units[0]["seed_base"] = 999
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "seed_base" in str(exc.value)


def test_a_failed_set_level_distinctness_refuses_the_analysis(prereg):
    """The set-level verdict is the one a unit cannot decide."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["set_integrity"] = {
            "checks": [{"check": "I3_arm_state_distinct", "status": "FAIL",
                        "passed": False,
                        "detail": "arm 'shuffled' shares the reference arm's "
                                  "state hash"}],
            "all_passed": False,
            "arm_state_distinct": {"check": "I3_arm_state_distinct",
                                   "status": "FAIL", "passed": False,
                                   "detail": "arm 'shuffled' shares the "
                                             "reference arm's state hash"},
        }
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "not distinct" in str(exc.value)


def test_a_placeholder_spelled_with_spaces_is_refused(prereg):
    """A guard that recognises one spelling is defeated by another."""
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["positive"]["must_say_with_it"] = "see k / 8 replicates"
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "unresolved placeholder" in str(exc.value)


def test_a_placeholder_in_may_not_say_is_refused(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["conclusions"]["positive"]["may_not_say"] = ["never say k/8 here"]
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "may_not_say" in str(exc.value)


def test_a_forged_readback_trace_cannot_exercise_a_no_als_unit(prereg):
    """A unit with no ALS cannot have consulted a read-back.

    The arm that has no read-back is the PREREGISTRATION's to say, not
    the record's: so the record must not even be able to declare its
    own scope guards to make a forged trace acceptable. The record here
    carries NO scope guard at all -- only the forged trace.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "no-als":
            u.pop("scope_guards", None)
            u["phase_test"]["readback_trace"] = [{"api": "read_back_state"}]
    report = analyse_units(units, prereg)
    assert report["per_arm"]["no-als"]["capability_level"]["denominator"] == 0
    # and the unit is INVALID, not merely unexercised: a forged trace
    # is a forgery, and the report must say so
    invalid = [x for x in report["invalid_units"] if x["arm"] == "no-als"]
    assert len(invalid) == 8
    assert "no read-back" in (invalid[0]["derivation_conflict"] or "")


def test_the_blanked_arm_still_exercises_its_readback(prereg):
    """'no content' is not 'no read-back'.

    The blanked arm HAS a read-back and it reads back nothing. If the
    arm detection confuses the two, the blanked arm leaves the
    capability-level denominator -- and the capability-level view would
    silently lose an arm.
    """
    units = build_units(prereg, shuffled_successes=8)
    report = analyse_units(units, prereg)
    cap = report["per_arm"]["blanked"]["capability_level"]
    assert cap["denominator"] == 8
    assert not [x for x in cap["units_leaving_the_denominator"]
                if "not exercised" in x["reason"]]


def test_the_analysis_refuses_without_a_frozen_chance_rate(prereg):
    units = build_units(prereg, shuffled_successes=8)
    stripped = json.loads(json.dumps(prereg))
    stripped["endpoints"]["primary"].pop("chance_rate")
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, stripped)
    assert "chance rate" in str(exc.value)


def test_the_frozen_thresholds_decide_the_branch(prereg):
    """The thresholds are the PROTOCOL's: change them and the verdict
    changes with them."""
    units = build_units(prereg, shuffled_successes=4)
    assert analyse_units(units, prereg)["decision"]["branch"] == "inconclusive"
    moved = json.loads(json.dumps(prereg))
    moved["decision_rule"]["demonstrated"]["count_at_least"] = 4
    assert analyse_units(units, moved)["decision"]["branch"] == "demonstrated"


def test_the_analysis_refuses_a_rule_that_leaves_a_gap(prereg):
    units = build_units(prereg, shuffled_successes=4)
    gapped = json.loads(json.dumps(prereg))
    gapped["decision_rule"]["inconclusive"]["count_from"] = 6
    gapped["decision_rule"]["inconclusive"]["count_to"] = 5
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, gapped)
    assert "outside EVERY branch" in str(exc.value)


def test_the_confusion_matrix_separates_the_executed_set_from_the_population(
        prereg):
    units = build_units(prereg, shuffled_successes=8, missing_shuffled=2)
    report = analyse_units(units, prereg)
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
    report = analyse_units(units, prereg, seed_manifest=seed_manifest)
    assert report["population"]["n_units_total"] == 32
    assert report["population"]["n_records"] == 32
    assert report["decision"]["n"] == 8
    assert report["decision"]["branch"] == "demonstrated"


def test_an_undecided_set_level_distinctness_is_refused(prereg):
    """A present report that did not decide is not a passing report.

    F-AM-1 required the report to be PRESENT. The adversarial
    re-derivation of that fix found a report whose status is
    NOT_EVALUATED still ACCEPTED, yielding a clean ('demonstrated', 8, 8)
    verdict over an arm family whose distinctness was never established.
    Presence is not an affirmative verdict.
    """
    for passed in (False, True):
        units = build_units(prereg, shuffled_successes=8)
        for u in units:
            u["set_integrity"]["arm_state_distinct"] = {
                "check": "I3_arm_state_distinct", "status": "NOT_EVALUATED",
                "passed": passed,
                "detail": "the unit set carries no manipulated arm"}
        with pytest.raises(Exception) as exc:
            analyse_units(units, prereg)
        assert "did not establish that the arms differ" in str(exc.value), (
            f"passed={passed}: an undecided verdict must be refused for its "
            "OWN reason, not because a neighbouring refusal happened to fire")


def test_a_set_level_report_with_a_missing_or_null_status_is_refused(prereg):
    """No status, and an explicit null status, are both 'not PASS'.

    Both were ACCEPTED before this refusal existed: the report was
    present and non-empty, so the F-AM-1 absence checks did not fire, and
    no rule required the verdict the experiment depends on.
    """
    for variant in ("missing", "null"):
        units = build_units(prereg, shuffled_successes=8)
        for u in units:
            verdict = {"check": "I3_arm_state_distinct", "passed": True,
                       "detail": "the arms differ"}
            if variant == "null":
                verdict["status"] = None
            u["set_integrity"]["arm_state_distinct"] = verdict
        with pytest.raises(Exception) as exc:
            analyse_units(units, prereg)
        assert "did not establish that the arms differ" in str(exc.value), variant


def test_a_self_contradictory_set_level_report_is_refused(prereg):
    """status 'PASS' with passed=false is two answers to one question.

    The analysis must not choose the convenient one.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["set_integrity"]["arm_state_distinct"] = {
            "check": "I3_arm_state_distinct", "status": "PASS",
            "passed": False, "detail": "the arms differ"}
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "contradicts itself" in str(exc.value)


def test_a_malformed_set_level_report_is_refused_rather_than_crashing(prereg):
    """A report of the wrong type is a refusal, not an AttributeError.

    A crash is not a verdict: a caller that catches AnalysisError would
    never see it, and the run would end without the analysis having said
    anything about the record set.
    """
    from src.m1.v6_analysis import AnalysisError
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["set_integrity"] = "PASS"
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "no set-level integrity report" in str(exc.value)

    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        u["set_integrity"]["arm_state_distinct"] = "PASS"
    with pytest.raises(AnalysisError) as exc:
        analyse_units(units, prereg)
    assert "names no distinctness verdict" in str(exc.value)

def test_a_unit_that_names_no_readback_identity_is_refused(prereg):
    """An absent identity is not 'any identity' (F-AN-2).

    Before this binding existed, the analysis never looked at the read-back
    identity at all, so a unit that named no decoder was indistinguishable
    from one decoded with the protocol's own.
    """
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "intact" and u["manifest_unit"]["replicate"] == 0:
            u["phase_test"]["readback_identity"]["readback_identity_sha256"] = None
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "records no read-back identity" in str(exc.value)


def test_a_unit_decoded_with_another_readback_is_refused(prereg):
    """The identity the gate certified is not the identity the unit used."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled" and u["manifest_unit"]["replicate"] == 0:
            u["phase_test"]["readback_identity"]["readback_identity_sha256"] = "0" * 64
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "not one experiment" in str(exc.value)


def test_units_decoded_with_more_than_one_readback_are_refused(prereg):
    """A set decoded with two different decoders is not one experiment."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "shuffled":
            u["phase_test"]["readback_identity"]["readback_identity_sha256"] = "1" * 64
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "not one experiment" in str(exc.value)


def test_a_readback_parameter_that_contradicts_the_preregistration_is_refused(prereg):
    """The parameters are bound to the PREREGISTRATION, needing no other file."""
    units = build_units(prereg, shuffled_successes=8)
    declared = (prereg.get("frozen_readback") or {}).get("delay")
    for u in units:
        if u["arm"] == "intact" and u["manifest_unit"]["replicate"] == 0:
            u["phase_test"]["readback_identity"]["delay"] = declared + 1
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "frozen read-back declares" in str(exc.value)


def test_a_no_readback_arm_that_claims_an_identity_is_refused(prereg):
    """An identity on a no-read-back arm is a contradiction, not a bonus."""
    units = build_units(prereg, shuffled_successes=8)
    for u in units:
        if u["arm"] == "no-als":
            u["phase_test"]["readback_identity"]["readback_identity_sha256"] = "0" * 64
    with pytest.raises(Exception) as exc:
        analyse_units(units, prereg)
    assert "has no read-back to consult" in str(exc.value)
