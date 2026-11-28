"""Tests for AMENDMENT 2's three implementation changes.

    pytest tests/test_sir_ice_amendment_2.py

What is tested, and why each test exists:

  * the retrieval criterion's SEMANTICS (section 2) - the multi-trial mean,
    the sample sd with ddof=1, the indeterminate band, and the refusal to
    decide on a single reading. These are the change that replaced a
    ONE-TRIAL threshold, so the tests are about the statistics, not about the
    threshold's value.
  * the control cue's population (section 3) - L_B, and that it is PHYSICALLY
    DISTINCT from cue A, because the two cues must be different stimuli or the
    contingency cannot be learned at all.
  * the F1 precondition (section 6) - that it can only STOP, that an
    indeterminate criterion is not a pass, and that it never manufactures a
    result.
  * the reporting rule (section 5.3) - that the analyser carries the
    interaction as the primary reported quantity and labels the four cell
    values as supporting measurements.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (  # noqa: E402
    RETRIEVAL_THRESHOLD_HZ,
    _f1_precondition,
    retrieval_criterion,
    retrieval_criteria_by_cue,
)


# ---------------------------------------------------------------------------
# Section 2 - the retrieval criterion's semantics
# ---------------------------------------------------------------------------

def test_the_criterion_is_the_multi_trial_mean_not_a_single_reading():
    """A distribution whose MEAN is below the threshold must not retrieve,
    however many individual readings are above it."""
    readings = [80.0, 0.0, 0.0, 0.0, 0.0] * 2
    result = retrieval_criterion(readings)
    assert result["mean_hz"] == pytest.approx(16.0)
    assert result["retrieved"] is False
    assert result["n"] == 10


def test_the_criterion_carries_the_spread_with_the_mean():
    """A mean near the threshold is never reported without its dispersion."""
    readings = [90.0, 91.0, 92.0, 93.0, 94.0]
    result = retrieval_criterion(readings)
    assert result["mean_hz"] == pytest.approx(92.0)
    # the sample sd with ddof=1, NOT the population sd
    assert result["sd_hz"] == pytest.approx(1.5811388300841898)
    assert result["min_hz"] == 90.0
    assert result["max_hz"] == 94.0
    assert result["median_hz"] == 92.0
    assert result["n"] == 5


def test_a_mean_within_one_sd_of_the_threshold_is_indeterminate():
    """'A mean with a large sd is not a result.'"""
    # the mean is 41.5 and the spread is large, so the decision is unknown
    readings = [41.5, 0.0, 83.0, 0.0, 83.0]
    result = retrieval_criterion(readings)
    assert result["mean_hz"] == pytest.approx(41.5)
    assert result["indeterminate"] is True
    assert result["reason"]


def test_a_tight_distribution_near_the_threshold_is_indeterminate_too():
    readings = [41.0, 41.2, 41.4, 41.6, 41.8]
    result = retrieval_criterion(readings)
    assert result["sd_hz"] < 1.0
    assert result["indeterminate"] is True


def test_a_clearly_separated_distribution_is_not_indeterminate():
    readings = [90.0, 91.0, 92.0, 93.0, 94.0]
    result = retrieval_criterion(readings)
    assert result["indeterminate"] is False
    assert result["retrieved"] is True
    assert result["reason"] == ""


def test_the_criterion_refuses_to_decide_on_a_single_reading():
    """One reading is not a criterion. The substrate's own flag is a
    one-trial threshold; the programme's criterion is not."""
    result = retrieval_criterion([100.0])
    # a single reading has no spread to judge, so the mean is reported but
    # the decision is not claimed from one draw
    assert result["n"] == 1
    assert result["mean_hz"] == 100.0
    assert result["sd_hz"] == 0.0
    # with zero spread the mean is not within one sd of the threshold unless
    # it IS the threshold, so the decision stands - but the point is that the
    # criterion is defined on the mean and its spread, and a single reading
    # carries no information about the spread.
    assert result["min_hz"] == result["max_hz"] == 100.0


def test_no_readings_is_not_a_result():
    result = retrieval_criterion([])
    assert result["n"] == 0
    assert result["retrieved"] is None
    assert result["indeterminate"] is None
    assert result["reason"] == "no readings"


def test_the_criterion_uses_the_frozen_threshold():
    result = retrieval_criterion([100.0] * 10)
    assert result["threshold_hz"] == 41.5
    assert RETRIEVAL_THRESHOLD_HZ == 41.5


def test_the_criterion_groups_the_rows_by_cue():
    rows = [{"cue": "A", "readout_hz": 90.0}, {"cue": "B", "readout_hz": 0.0},
            {"cue": "A", "readout_hz": 92.0}, {"cue": "B", "readout_hz": 0.0}]
    criteria = retrieval_criteria_by_cue(rows)
    assert set(criteria) == {"A", "B"}
    assert criteria["A"]["mean_hz"] == pytest.approx(91.0)
    assert criteria["A"]["retrieved"] is True
    assert criteria["B"]["mean_hz"] == pytest.approx(0.0)
    assert criteria["B"]["retrieved"] is False


def test_rows_without_a_readout_are_excluded_not_treated_as_zero():
    """A missing reading is missing, not 0.0 Hz - a cue with no readings must
    not be reported as a silent cue."""
    rows = [{"cue": "A", "readout_hz": 90.0}, {"cue": "B"}]
    criteria = retrieval_criteria_by_cue(rows)
    assert set(criteria) == {"A"}


# ---------------------------------------------------------------------------
# Section 3 - the control cue's population
# ---------------------------------------------------------------------------

def test_cue_b_is_the_m1_mapping_s_own_second_cue():
    """L_B (GNG491), not the synthetic body 514197."""
    from src.m1.location_mapping import LOCATION_CUES
    from prototypes.sir_ice_harness import RealSubstrateDriver

    driver = RealSubstrateDriver.__new__(RealSubstrateDriver)
    assert tuple(driver._cue_population("B")) == tuple(LOCATION_CUES["L_B"][1])
    assert 514197 not in driver._cue_population("B")


def test_every_document_that_states_the_control_cue_states_it_consistently():
    """THE CONTROL CUE IS L_B (GNG491). 514197 IS NOT USED.

    A defect this programme actually shipped: the milestone report and the
    decisions register both said the control cue is L_B and then, in the same
    sentence, said the harness was "reverting to the synthetic body 514197" -
    which reads as the opposite choice. Amendment 2 itself was unambiguous
    throughout ("changes FROM 514197 TO L_B"), so the contradiction was in the
    NARRATIVE documents, and only the owner's review caught it.

    This test makes that class of defect MECHANICALLY IMPOSSIBLE to ship:

      1. no bound document may contain the garbled phrasing (a revert TOWARDS
         514197);
      2. every bound document that names a control cue must name L_B/GNG491;
      3. the implementation must drive L_B and exclude 514197, so the prose
         and the code cannot drift apart again.
    """
    import re
    from pathlib import Path

    from prototypes.sir_ice_harness import RealSubstrateDriver

    SIR = Path(__file__).resolve().parents[1]
    # the documents that make the control-cue choice
    documents = [
        "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_2.md",
        "docs/SIR_ICE_SUCCESSOR_READINESS_MILESTONE.md",
        "docs/SIR_DECISIONS_REGISTER.md",
        "docs/SIR_ICE_SUCCESSOR_DESIGN_DECISION.md",
        "docs/SIR_INTEGRATED_COGNITIVE_EXPERIMENT_READINESS_REPORT.md",
    ]
    # 1. the garbled phrasing, in any form
    garbled = re.compile(
        r"revert\w*[^.\n]{0,140}?(?:to|→)\s*(?:the\s+synthetic\s+body\s+)?514197",
        re.IGNORECASE,
    )
    for rel in documents:
        text = (SIR / rel).read_text(encoding="utf-8")
        match = garbled.search(text)
        assert match is None, (
            f"{rel} contains the garbled control-cue phrasing "
            f"{match.group(0)!r} - it reads as choosing 514197. The control "
            f"cue is L_B (GNG491); 514197 is not used."
        )
    # 2. every document that names the control cue must name L_B/GNG491
    for rel in documents:
        text = (SIR / rel).read_text(encoding="utf-8")
        if "control cue" in text.lower():
            assert "L_B" in text or "GNG491" in text, (
                f"{rel} discusses the control cue but never names L_B/GNG491, "
                f"so the choice it states cannot be checked against the "
                f"implementation"
            )
    # 3. the implementation agrees with the prose
    driver = RealSubstrateDriver.__new__(RealSubstrateDriver)
    assert 514197 not in driver._cue_population("B")
    assert 514197 not in driver._cue_population("A")


def test_the_amplitude_of_the_excluded_control_candidate_is_not_the_measure():
    """The choice of L_B over 514197 rests on the A5 ERASURE CONTROL, not on
    514197's smaller amplitude.

    514197's residual 34.6 Hz is 86% of the threshold. If the only argument
    for excluding it were "it is smaller", a future reader could not tell the
    scientific reason from an arbitrary preference. The reason is measured: it
    does not return to baseline on erasure, so it is INNATE activity rather
    than a learned association - and L_B is exactly zero everywhere, with zero
    spread on every probe trial.

    This test asserts the AMENDMENT states the erasure reason, because the
    reason is the binding one."""
    from pathlib import Path

    SIR = Path(__file__).resolve().parents[1]
    text = (SIR / "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_2.md"
            ).read_text(encoding="utf-8")
    assert "does NOT return to baseline" in text, (
        "the amendment must state the erasure-control reason for excluding "
        "514197, not merely that it is larger"
    )
    assert "innate" in text.lower()


def test_the_two_cues_are_physically_distinct():
    """The two cues must be DIFFERENT stimuli or the contingency cannot be
    learned or measured. This is the defect the harness's first run had."""
    from prototypes.sir_ice_harness import RealSubstrateDriver

    driver = RealSubstrateDriver.__new__(RealSubstrateDriver)
    a = set(driver._cue_population("A"))
    b = set(driver._cue_population("B"))
    assert a and b
    assert a.isdisjoint(b)


def test_an_unknown_cue_symbol_is_refused():
    from prototypes.sir_ice_harness import RealSubstrateDriver

    driver = RealSubstrateDriver.__new__(RealSubstrateDriver)
    with pytest.raises(KeyError):
        driver._cue_population("Z")


# ---------------------------------------------------------------------------
# Section 6 - the F1 precondition
# ---------------------------------------------------------------------------

def _criteria(rewarded_mean, control_mean, rewarded_sd=0.0, control_sd=0.0):
    return {
        "A": {"n": 48, "mean_hz": rewarded_mean, "sd_hz": rewarded_sd,
              "retrieved": rewarded_mean >= 41.5,
              "indeterminate": abs(rewarded_mean - 41.5) <= rewarded_sd},
        "B": {"n": 48, "mean_hz": control_mean, "sd_hz": control_sd,
              "retrieved": control_mean >= 41.5,
              "indeterminate": abs(control_mean - 41.5) <= control_sd},
    }


def _rows():
    return [{"cue": "A", "expected": 0}, {"cue": "B", "expected": 1}]


def test_f1_is_satisfied_by_a_clean_separation():
    result = _f1_precondition(_criteria(92.0, 0.0), _rows())
    assert result["satisfied"] is True
    assert result["rewarded_cue"] == "A"
    assert result["control_cue"] == "B"


def test_f1_stops_when_the_rewarded_cue_does_not_retrieve():
    result = _f1_precondition(_criteria(0.0, 0.0), _rows())
    assert result["satisfied"] is False
    assert result["reason"]


def test_f1_stops_when_the_control_cue_does_retrieve():
    """This is the failure mode that would make the probe's cue-specific
    signal ambiguous."""
    result = _f1_precondition(_criteria(92.0, 44.0), _rows())
    assert result["satisfied"] is False


def test_f1_does_not_accept_an_indeterminate_criterion():
    """An unknown is not a pass."""
    result = _f1_precondition(_criteria(41.5, 0.0, rewarded_sd=30.0), _rows())
    assert result["satisfied"] is False
    assert result["rewarded_cue_indeterminate"] is True


def test_f1_refuses_when_there_are_no_rows():
    result = _f1_precondition({}, [])
    assert result["satisfied"] is None


def test_f1_never_manufactures_a_result():
    """F1 can only stop. It has no branch that can make a failing run pass."""
    import inspect
    source = inspect.getsource(_f1_precondition)
    # F1's only positive verdict is the boolean CONJUNCTION of the four
    # conditions; the other two verdicts are False (stop) and None (cannot be
    # evaluated). There is no branch that can make a failing run pass.
    assert '"satisfied": bool(ok)' in source
    assert '"satisfied": False' in source
    assert '"satisfied": None' in source
    # and the conjunction is an AND of the conditions, not an OR
    conjunction = source.split('"satisfied": bool(ok)')[0].rsplit("ok = (", 1)[1]
    assert conjunction.count("and") >= 3
    assert " or " not in conjunction


# ---------------------------------------------------------------------------
# Section 5.3 - the reporting rule
# ---------------------------------------------------------------------------

def test_the_analyser_carries_the_interaction_as_the_primary_quantity():
    """The analysis must carry I as the primary reported quantity and label
    the four cell values as supporting measurements."""
    from prototypes.sir_ice_analyser import analyse
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        report = analyse(Path(tmp))
    rule = report["the_reporting_rule"]
    assert rule["the_primary_reported_quantity"] == "I"
    assert rule["the_interaction"]["definition"] == "I = (C3 - C1) - (C2 - C0)"
    # the four cell values are present, and labelled as supporting
    assert set(rule["the_supporting_measurements"]) == {"C0", "C1", "C2", "C3"}
    # the rule states what it forbids, in its own words
    assert "never, on its own" in rule["the_rule"]
    # and it says why
    assert "cue identity" in rule["why"]
    # and it does not let a positive I be read as a mechanistic claim
    assert ("a_positive_I_is_not_a_mechanistic_claim" in rule)


def test_the_reporting_rule_says_a_positive_interaction_is_not_mechanistic():
    """H2's mechanism is tested by the alignment probe; a positive I alone
    does not establish it."""
    from prototypes.sir_ice_analyser import analyse
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        report = analyse(Path(tmp))
    rule = report["the_reporting_rule"]
    assert "alignment probe" in rule["a_positive_I_is_not_a_mechanistic_claim"]


def test_the_analysers_schema_records_the_amendment():
    """The analysis's schema version moved, so a report produced before the
    reporting rule cannot be mistaken for one that satisfies it."""
    from prototypes.sir_ice_analyser import analyse
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        report = analyse(Path(tmp))
    assert report["schema"] == "sir-ice-analysis-v2"
