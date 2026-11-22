"""V6's ANALYSIS — the executable mechanism that turns the unit records into
the protocol's verdict.

WHY THIS EXISTS. The V6 preregistration specifies how its results are
interpreted: the primary endpoint, the two reporting views, the
invalid-unit rule, the exact one-sided binomial test against a 1/14 chance
rate, the Wilson intervals, and the three permitted conclusion branches.
Before this module, that specification existed only as prose and numbers —
nothing in the frozen package APPLIED it. A protocol whose verdict is
computed by hand is a protocol whose verdict can drift, and a drift at the
decision step is invisible to every content hash.

THE RULES THIS MODULE ENFORCES, all read FROM the frozen preregistration
rather than hardcoded here:

  A1  the expected class has ONE canonical name (`expected_class`), and a
      unit that does not carry it is refused, not guessed at;
  A2  a unit's endpoint outcome is the RECORDED verdict, with its recorded
      derivation — never re-derived from a status flag;
  A3  the decision thresholds come from `decision_rule`;
  A4  the chance rate comes from `endpoints.primary.chance_rate`;
  A5  the arm the decision is taken on comes from `decision_rule`;
  A6  the DENOMINATOR is the protocol's POPULATION, not the number of
      records that happened to arrive: a missing unit lowers the rate;
  A7  a unit invalidated by a failed check counts as a FAILURE, and is
      listed;
  A8  the capability-level view's denominator excludes invalid units and
      units that never exercised the criterion;
  A9  BOTH views are reported, with their distinct denominators, and their
      agreement is stated;
  A10 the conclusion is the preregistration's own wording for the branch
      the rule selected, with its placeholders resolved — never a
      paraphrase;
  A11 the confusion matrix is scored over the EXECUTED set, with the
      population denominator reported alongside;
  A12 the secondary endpoints are descriptive only;
  A13 the limitations that bound the claim travel with the result;
  A14 the inputs must match the frozen protocol: the same arms, the same
      number of distinct cells per arm, the same plan — otherwise the
      analysis refuses rather than reports.

The per-run success semantics are NOT re-invented here: they come from the
M1 verifier contract's `end_to_end_view`, which is already mutation-proven,
and `wilson_interval` is imported from the same module — one
implementation of each, so two copies cannot drift apart.
"""

from __future__ import annotations

from math import comb
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .v6_contract import (V6Plan, NO_READBACK_ARMS,
                          expected_readback_class, plan_hash)
from .verifier_contract import (NOT_EVALUATED, end_to_end_view,
                                 wilson_interval)

#: The status literals the EXECUTOR records. They are defined here, once,
#: and a test asserts that the producer uses the same spellings -- the
#: F13 defect class (a producer and a consumer that disagree about a
#: field's name or its values) is caught by that test, not by hope.
DEMONSTRATED = "DEMONSTRATED"
NOT_DEMONSTRATED = "NOT_DEMONSTRATED"

#: The ONE canonical name of the expected-class field. The producer
#: (scripts/v6_executor.py), the consumer (this module) and the tests all
#: use it. A second name is the F13 defect waiting to happen.
CANONICAL_EXPECTED_CLASS_FIELD = "expected_class"

#: The recorded verdict that carries the primary endpoint.
PRIMARY_ENDPOINT_VERDICT = "readback_follows_content"

#: The criteria an end-to-end success must have demonstrated in the unit.
V6_CAPABILITIES = ("acquisition_observed", "manipulation_applied",
                    "readback_follows_content")

#: The derivation rules the analysis EVALUATES. A rule outside this set
#: cannot be checked against the record, so a derivation that names one
#: cannot establish consistency -- and a criterion whose consistency
#: cannot be established is not verified. The set is the analysis's, and
#: it is small on purpose: every rule in it is a rule the analysis can
#: actually decide.
IMPLEMENTED_RULES = ("equals", "is_none", "greater_than_zero")


class AnalysisError(RuntimeError):
    """The analysis REFUSES. The inputs do not support a verdict.

    A refusal is the correct behaviour, not a failure mode: an analysis
    that reports a verdict it cannot justify is worse than one that says
    no.
    """


# ------------------------------------------------------------------ the maths
def exact_one_sided_binomial_p(successes: int, n: int,
                               chance_rate: float) -> float:
    """P(X >= successes) under Binomial(n, chance_rate), computed exactly.

    Exact arithmetic in the combinatorics, floats in the powers: the
    preregistration's verified numbers (p at 8/8 = 6.77604e-10, at 6/8 =
    3.27757e-06, at 3/8 = 0.0155304) are reproduced by this function.
    """
    if n < 0 or successes < 0 or successes > n:
        raise AnalysisError(f"the count {successes}/{n} is not a count")
    if not 0.0 < chance_rate < 1.0:
        raise AnalysisError(f"the chance rate {chance_rate!r} is not a rate")
    total = 0.0
    for i in range(successes, n + 1):
        total += comb(n, i) * (chance_rate ** i) * ((1.0 - chance_rate) ** (n - i))
    return total


# ------------------------------------------------------- the unit adaptation
def _assert_criteria_unambiguous(unit: Mapping[str, Any]) -> None:
    """No criterion may be recorded TWICE.

    The two views read the verdict list differently -- the capability
    view reads the primary criterion by name, the end-to-end view reads
    every criterion -- so a criterion recorded twice is resolved
    differently by each, and the same unit would score differently in
    the two views. The ambiguity is refused for EVERY criterion.
    """
    seen: Dict[str, int] = {}
    for v in unit.get("verdicts") or []:
        name = v.get("name")
        if name is None:
            raise AnalysisError(
                f"a unit of arm {unit.get('arm')!r} records a verdict with "
                "no name: the record is ambiguous")
        seen[name] = seen.get(name, 0) + 1
    duplicates = sorted(n for n, c in seen.items() if c > 1)
    if duplicates:
        raise AnalysisError(
            f"a unit of arm {unit.get('arm')!r} records the criterion(s) "
            f"{duplicates} more than once: the record is ambiguous, and an "
            "ambiguous record cannot be scored")


def _recorded_verdict(unit: Mapping[str, Any], name: str) -> Optional[str]:
    """The unit's RECORDED status for a criterion, or None if absent.

    A criterion recorded TWICE is ambiguous: one view would read the
    first entry and the other the last, and the same unit would score
    differently in the two views. The ambiguity is refused here, so the
    unit is invalid rather than scored twice.
    """
    # The AMBIGUITY is decided once, by _assert_criteria_unambiguous,
    # which covers every criterion. Two checks for one rule would be
    # two rules, and disabling either would leave the other standing --
    # which is how a mutant survives.
    for v in unit.get("verdicts") or []:
        if v.get("name") == name:
            return v.get("status")
    return None


def _has_derivation(unit: Mapping[str, Any], name: str) -> bool:
    """Does the unit carry the derivation of the named verdict?

    A verdict without a derivation is a status flag, and the protocol
    forbids deriving an endpoint from one.
    """
    for d in unit.get("verdict_derivations") or []:
        if d.get("verdict") == name:
            return bool(d.get("endpoint")) and bool(d.get("rule"))
    return False


def _failed_checks(unit: Mapping[str, Any]) -> List[str]:
    """The names of the checks this unit FAILED.

    ONLY a check whose status is "FAIL" is a failure. A check that could
    not be evaluated ("NOT_EVALUATED" -- the set-level distinctness check
    cannot be satisfied by one unit) is PENDING, not failed: treating it
    as a failure would count every unit as a failure and make the
    analysis report a null result for any experiment.
    """
    integrity = unit.get("integrity") or {}
    failed = []
    for c in integrity.get("checks") or []:
        if c.get("status") == "FAIL":
            # A failing check with no NAME is still a failing check: the
            # name is how the failure is reported, not whether it
            # happened. Dropping it would let a nameless failure vanish.
            failed.append(c.get("check") or "an unnamed failing check")
    return failed


def _unverified_checks(unit: Mapping[str, Any],
                       required: Sequence[str]) -> List[str]:
    """The checks this unit could not establish.

    A check that DID NOT RUN is not a failure -- that is F-D's distinction
    -- but the unit that carries it is not a VERIFIED unit either: it
    leaves the claim, and it counts as a failure in the end-to-end view.
    The unit's check outcomes must also COVER the protocol's checks: a
    unit that was never checked against I1-I12 has not been verified.
    """
    integrity = unit.get("integrity")
    if not integrity:
        return ["the unit carries no check outcomes at all"]
    present = {c.get("check") for c in integrity.get("checks") or []}
    missing = [name for name in required if name not in present]
    if missing:
        return [f"the protocol's checks were not all run: {name}"
                for name in missing]
    unverified = []
    for c in integrity.get("checks") or []:
        status = c.get("status")
        passed = c.get("passed")
        if status == "FAIL":
            continue
        if status == "NOT_EVALUATED":
            continue
        if passed is False:
            unverified.append(c.get("check"))
            continue
        if status is None and passed is None:
            # A check entry that states NO outcome at all is not a
            # passed check: it is a check whose result was never
            # recorded. Treating it as a pass is how an UNCHECKED unit
            # survives into the count as a success.
            unverified.append(c.get("check"))
            continue
        if status is None and passed is True:
            unverified.append(c.get("check"))
            continue
        if status == "PASS" and passed is not True:
            # A status that contradicts its own flag is not a pass.
            unverified.append(c.get("check"))
    return [u for u in unverified if u]


def _protocol_expectation(prereg: Mapping[str, Any]) -> Dict[str, Any]:
    """What the PROTOCOL says each arm does, from the preregistration.

    The preregistration names each arm's manipulation. A derivation
    that reports a DIFFERENT manipulation for that arm is not a
    derivation of that arm's execution -- even when it is internally
    consistent (its own observed and expected agreeing). Without this
    the analysis would accept a record claiming the 'shuffled' arm was
    left intact, and the criterion "manipulation_applied" would be
    unverified.
    """
    out: Dict[str, Any] = {}
    for a in prereg.get("arms") or []:
        arm = a.get("arm")
        manipulation = a.get("manipulation")
        if arm and manipulation is not None:
            out[arm] = manipulation
    return out


def _criterion_expectation(criterion: str, unit: Mapping[str, Any],
                           protocol_arms: Mapping[str, Any],
                           ) -> Any:
    """The value the PROTOCOL says this criterion's derivation must show.

    None means the protocol does not state it -- and then the analysis
    checks only what the derivation says about itself.
    """
    if criterion == "manipulation_applied":
        arm = unit.get("arm")
        return protocol_arms.get(arm)
    return None


def _derivation_conflicts(unit: Mapping[str, Any],
                          protocol_arms: Optional[Mapping[str, Any]] = None,
                          ) -> Optional[str]:
    """Does the primary verdict's own derivation contradict it?

    A verdict of DEMONSTRATED whose recorded derivation shows a different
    observation is not a measurement; it is a status flag with a
    derivation attached.

    The rule the derivation names must be one the analysis IMPLEMENTS,
    whatever the verdict says: an unchecked derivation is not a
    consistent one, and a NOT_DEMONSTRATED verdict whose rule cannot be
    checked is just as unverifiable as a DEMONSTRATED one.
    """
    status = _recorded_verdict(unit, PRIMARY_ENDPOINT_VERDICT)
    recorded_observation = _observed(unit)
    for d in unit.get("verdict_derivations") or []:
        rule = d.get("rule")
        criterion = d.get("verdict")
        is_primary = criterion == PRIMARY_ENDPOINT_VERDICT
        # ONE rule per check, and ONE path per rule: a rule enforced in
        # two places is two rules, and disabling either leaves the other
        # standing -- which is how a mutant survives.
        #
        # (1) The rule must be one the analysis IMPLEMENTS. A rule it
        # cannot evaluate cannot establish consistency, for ANY
        # criterion: the end-to-end view reads every criterion, so an
        # unchecked criterion is unverified for the end-to-end claim
        # too, not only for the primary one.
        if rule not in IMPLEMENTED_RULES:
            return (f"the recorded derivation for the criterion "
                    f"{criterion!r} uses the rule {rule!r}, which "
                    "the analysis does not implement: its consistency with "
                    "the recorded verdict cannot be established")
        observed = d.get("observed")
        expected = d.get("expected")
        # (2) For the PRIMARY criterion, the derivation's OBSERVED value
        # must be the record's own observation. A derivation that
        # reports an observation the record does not contain is not a
        # derivation of that record -- and it is how a unit could carry
        # a verdict its own artefacts do not support.
        if is_primary and observed != recorded_observation:
            return ("the recorded derivation reports the observation "
                    f"{observed!r} but the record's own read-back is "
                    f"{recorded_observation!r}: the derivation does not "
                    "derive this record")
        # (3) A criterion recorded as DEMONSTRATED must be SUPPORTED by
        # its own derivation. A NOT_DEMONSTRATED verdict is SUPPOSED to
        # contradict the expectation, so only the rule's implementability
        # is checked for it.
        if _recorded_verdict(unit, criterion) != "DEMONSTRATED":
            continue
        if rule == "greater_than_zero":
            if not isinstance(observed, (int, float)) \
                    or isinstance(observed, bool) or observed <= 0:
                return (f"the recorded derivation for the criterion "
                        f"{criterion!r} reports the observation "
                        f"{observed!r} and claims it is greater than "
                        "zero, which it is not: the derivation contradicts "
                        "its verdict")
        elif rule == "equals":
            if observed != expected:
                return (f"the recorded derivation for the criterion "
                        f"{criterion!r} contradicts its DEMONSTRATED "
                        f"verdict: observed {observed!r} != expected "
                        f"{expected!r}")
            # And the derivation must show what the PROTOCOL says this
            # arm does. A derivation that is consistent with ITSELF is
            # not enough: a record claiming the 'shuffled' arm was left
            # intact, with its observed and expected both rewritten to
            # agree, would otherwise be accepted -- and the criterion
            # "manipulation_applied" would be unverified.
            protocol_expected = _criterion_expectation(
                criterion, unit, protocol_arms or {})
            if protocol_expected is not None and observed != protocol_expected:
                return (f"the recorded derivation for the criterion "
                        f"{criterion!r} reports {observed!r}, but the "
                        f"protocol says the {unit.get('arm')!r} arm does "
                        f"{protocol_expected!r}: the derivation does not "
                        "describe this arm's execution")
        elif rule == "is_none":
            # The rule says the OBSERVED value must be None. The
            # derivation's "expected" field carries the arm's expected
            # CLASS (NO_CONTENT), which is a named expectation and not
            # an observation: it is not what "is_none" compares against.
            if observed is not None:
                return ("the recorded derivation contradicts its "
                        f"DEMONSTRATED verdict: observed {observed!r} is "
                        "not None")
    return None


def _pending_checks(unit: Mapping[str, Any]) -> List[str]:
    """The names of the checks this unit could not evaluate.

    These are REPORTED, not counted: the set-level checks are decided on
    the SET of units, by the executor, and the analysis says so.
    """
    integrity = unit.get("integrity") or {}
    pending = []
    for c in integrity.get("checks") or []:
        if c.get("status") == "NOT_EVALUATED":
            pending.append(c.get("check"))
    return [p for p in pending if p]


def _arms_without_a_readback(prereg: Mapping[str, Any]) -> list:
    """The arms the PREREGISTRATION says have no read-back to consult.

    The preregistration states each arm's expected read-back. An arm
    whose expected read-back says there is none -- "no read-back; the
    world answer" -- has nothing to consult, so a record claiming it
    consulted one is not the execution's own record.
    """
    arms = []
    for a in prereg.get("arms") or []:
        expected = str(a.get("expected_readback") or "").lower()
        # "no content" is NOT "no read-back": the blanked arm HAS a
        # read-back and it reads back nothing. Only an arm whose
        # expected read-back says there is no read-BACK has nothing to
        # consult. The distinction is the protocol's, and it is exact.
        if "no read-back" in expected or "no readback" in expected:
            arms.append(a.get("arm"))
    return [a for a in arms if a]


def _unit_row(unit: Mapping[str, Any],
              required_checks: Sequence[str] = (),
              no_readback_arms: Sequence[str] = (),
              protocol_arms: Optional[Mapping[str, Any]] = None,
              ) -> Dict[str, Any]:
    """One unit, in the shape the analysis reasons about.

    Refuses a unit that does not carry the canonical expected class, or
    whose primary verdict has no recorded derivation.
    """
    if CANONICAL_EXPECTED_CLASS_FIELD not in unit:
        raise AnalysisError(
            f"a unit of arm {unit.get('arm')!r} carries no "
            f"{CANONICAL_EXPECTED_CLASS_FIELD!r} field: the expected class "
            "has ONE canonical name and a record without it is refused")
    expected = unit[CANONICAL_EXPECTED_CLASS_FIELD]
    if expected is None or (isinstance(expected, (list, tuple)) and not expected) \
            or (isinstance(expected, str) and not expected.strip()):
        raise AnalysisError(
            f"a unit of arm {unit.get('arm')!r} carries an EMPTY "
            f"{CANONICAL_EXPECTED_CLASS_FIELD!r}: an absent expectation is "
            "not an expectation")
    if not _has_derivation(unit, PRIMARY_ENDPOINT_VERDICT):
        raise AnalysisError(
            f"a unit of arm {unit.get('arm')!r} has no recorded derivation "
            f"for {PRIMARY_ENDPOINT_VERDICT!r}: an endpoint may not be "
            "derived from a status flag")
    _assert_criteria_unambiguous(unit)
    status = _recorded_verdict(unit, PRIMARY_ENDPOINT_VERDICT)
    failed = _failed_checks(unit)
    unverified = _unverified_checks(unit, required_checks)
    conflict = _derivation_conflicts(unit, protocol_arms)
    pending = _pending_checks(unit)
    # "Exercised" means the READ-BACK WAS CONSULTED -- not merely that a
    # verdict exists. The no-ALS arm records a verdict (its expected class
    # is NO_CONTENT) but consults no read-back, so the criterion was never
    # exercised there and the unit leaves the capability-level denominator.
    # The signal is the executor's own record of the consultation --
    # CROSS-CHECKED against the executor's own record of whether there
    # was an ALS to consult. A unit that ran with NO ALS cannot have
    # consulted a read-back, so a trace in such a unit is a forged one,
    # and a forged trace would otherwise pull the unit into the
    # capability-level denominator.
    # "Exercised" means the READ-BACK WAS CONSULTED -- ONE rule, and the
    # signal is the executor's own record of the consultation.
    trace = (unit.get("phase_test") or {}).get("readback_trace")
    exercised = bool(trace)
    # Whether this arm HAS a read-back is a fact of the PROTOCOL: the
    # preregistration says the no-ALS arm's expected read-back is "no
    # read-back; the world answer". So the arm's own expectation, not
    # the record's self-declared scope guard, decides it. A record that
    # CLAIMS to have consulted a read-back in an arm the protocol says
    # has none carries a FORGED trace. That is a record-integrity
    # failure, not a second definition of "exercised": the conflict
    # invalidates the unit, so it leaves the capability-level
    # denominator AND counts as a failure in the end-to-end view. If
    # instead the trace were accepted here, the unit would enter the
    # capability denominator and count as a SUCCESS.
    arm = unit.get("arm")
    protocol_has_no_readback = arm in set(no_readback_arms)
    if protocol_has_no_readback and exercised:
        conflict = (conflict or
                    f"the protocol's arm {arm!r} has no read-back to "
                    "consult, but the unit records a read-back "
                    "consultation: the trace is not the execution's own")
    return {
        "arm": unit.get("arm"),
        "replicate": (unit.get("manifest_unit") or {}).get("replicate"),
        "seed_base": unit.get("seed_base"),
        "expected_class": expected,
        "observed": _observed(unit),
        "status": status,
        "exercised": exercised,
        "invalid": bool(failed) or bool(unverified) or bool(conflict),
        "failed_checks": failed,
        "unverified_checks": unverified,
        "derivation_conflict": conflict,
        "pending_checks": pending,
        "error": ("; ".join(failed) if failed else None),
    }


def _observed(unit: Mapping[str, Any]) -> Any:
    """The observed cell the endpoint was measured on."""
    return (unit.get("phase_test") or {}).get("target_with_readback")


# ------------------------------------------------------------------- the views
def _view(successes: int, denominator: int, chance_rate: float,
          label: str) -> Dict[str, Any]:
    """One view: a count, its denominator, its rate, its interval, its p."""
    p = exact_one_sided_binomial_p(successes, denominator, chance_rate)
    return {
        "label": label,
        "successes": successes,
        "denominator": denominator,
        "rate": (successes / denominator) if denominator else None,
        "wilson_95": wilson_interval(successes, denominator),
        "p_one_sided": p,
    }


def _capability_level(rows: Sequence[Mapping[str, Any]], chance_rate: float,
                      ) -> Dict[str, Any]:
    """The CAPABILITY-LEVEL view.

    Its denominator is the units that EXERCISED the criterion and are not
    invalidated: a criterion that was never exercised leaves the
    denominator, and an invalidated unit leaves the claim.
    """
    eligible = [r for r in rows
                if r["exercised"] and not r["invalid"]]
    successes = sum(1 for r in eligible
                     if r["status"] == DEMONSTRATED)
    out = _view(successes, len(eligible), chance_rate, "capability_level")
    out["units_leaving_the_denominator"] = [
        {"arm": r["arm"], "replicate": r["replicate"],
         "reason": ("invalidated by a failed check"
                    if r["invalid"] else "the criterion was not exercised")}
        for r in rows if r not in eligible]
    out["definition"] = (
        "The units that exercised the criterion and passed every check. A "
        "unit invalidated by a failed check leaves this denominator; so does "
        "a unit in which the criterion was never exercised.")
    return out


def _end_to_end(rows: Sequence[Mapping[str, Any]], population: int,
                chance_rate: float) -> Dict[str, Any]:
    """The END-TO-END view.

    Its denominator is the protocol's POPULATION: a unit that is missing,
    invalid or unsuccessful stays in the denominator and is not a success.
    The per-run success semantics come from the M1 verifier contract, so
    there is one implementation of them.
    """
    runs = []
    for r in rows:
        statuses = {}
        for cap in V6_CAPABILITIES:
            st = _recorded_verdict_from_row(r, cap)
            statuses[cap] = st if st is not None else NOT_EVALUATED
        if r["invalid"]:
            # an invalidated unit demonstrated nothing: every criterion in
            # it is not demonstrated
            statuses = {c: NOT_DEMONSTRATED for c in V6_CAPABILITIES}
        runs.append({"capability_status": statuses, "error": r["error"]})
    shared = end_to_end_view(runs, list(V6_CAPABILITIES))
    successes = shared["all_capabilities_demonstrated"]
    out = _view(successes, population, chance_rate, "end_to_end")
    out["runs_recorded"] = shared["runs"]
    out["units_missing_from_the_records"] = population - shared["runs"]
    out["per_run_statuses"] = shared["statuses"]
    out["definition"] = (
        "A unit counts as a success only if every criterion was DEMONSTRATED "
        "in it. The denominator is the protocol's POPULATION of units for "
        "this arm, so a unit that is missing, invalid or unsuccessful "
        "lowers the rate instead of vanishing from it.")
    return out


def _recorded_verdict_from_row(row: Mapping[str, Any], cap: str) -> Optional[str]:
    return row.get("_statuses", {}).get(cap)


# ---------------------------------------------------------------- the verdict
def _apply_frozen_rule(successes: int, n: int, chance_rate: float,
                       rule: Mapping[str, Any]) -> Dict[str, Any]:
    """Apply the FROZEN decision rule. The thresholds come from the rule."""
    dem = rule.get("demonstrated") or {}
    nd = rule.get("not_demonstrated") or {}
    inc = rule.get("inconclusive") or {}
    try:
        at_least = int(dem["count_at_least"])
        p_below = float(dem["p_below"])
        at_most = int(nd["count_at_most"])
        from_k = int(inc["count_from"])
        to_k = int(inc["count_to"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AnalysisError(
            f"the frozen decision rule is incomplete: {exc}") from exc
    if n <= 0:
        # An empty denominator is not a result. It is reported as NOT
        # EVALUATED, never as "not demonstrated".
        return {"branch": None, "not_evaluable": True, "successes": 0,
                "n": 0, "p_one_sided": None, "wilson_95": [None, None],
                "rule_applied": {"demonstrated_count_at_least": at_least,
                                 "demonstrated_p_below": p_below,
                                 "not_demonstrated_count_at_most": at_most,
                                 "inconclusive_count_from": from_k,
                                 "inconclusive_count_to": to_k}}
    p = exact_one_sided_binomial_p(successes, n, chance_rate)
    if successes >= at_least and p < p_below:
        branch = "demonstrated"
    elif successes <= at_most:
        branch = "not_demonstrated"
    elif from_k <= successes <= to_k:
        branch = "inconclusive"
    else:
        raise AnalysisError(
            f"the count {successes}/{n} falls outside EVERY branch of the "
            "frozen decision rule: the rule and the data disagree")
    return {"branch": branch, "successes": successes, "n": n,
            "p_one_sided": p, "wilson_95": wilson_interval(successes, n),
            "rule_applied": {"demonstrated_count_at_least": at_least,
                             "demonstrated_p_below": p_below,
                             "not_demonstrated_count_at_most": at_most,
                             "inconclusive_count_from": from_k,
                             "inconclusive_count_to": to_k}}


def _conclusion(branch: str, prereg: Mapping[str, Any], verdict: Mapping[str, Any],
                control: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """The conclusion the preregistration permits for this branch.

    The WORDING is the preregistration's own, with its placeholders
    resolved. Nothing here paraphrases a branch.
    """
    rule = prereg.get("decision_rule") or {}
    branches = rule.get("branches") or {}
    conclusion_key = branches.get(branch)
    if not conclusion_key:
        raise AnalysisError(
            f"the frozen rule's branch {branch!r} names no conclusion "
            "branch: the mapping must be frozen, not assumed")
    conclusions = prereg.get("conclusions") or {}
    text = conclusions.get(conclusion_key)
    if not text:
        raise AnalysisError(
            f"the preregistration carries no conclusion branch "
            f"{conclusion_key!r}")
    k = verdict["successes"]
    n = verdict["n"]
    lo, hi = verdict["wilson_95"]
    p = verdict["p_one_sided"]
    may_say = text.get("may_say") or ""
    if not may_say.strip():
        raise AnalysisError(
            f"the {conclusion_key!r} conclusion carries no wording: an "
            "empty sentence is not a permitted conclusion")
    # The FULL pattern FIRST: a blanket "k/8" replacement would destroy
    # the very text the full pattern looks for, and the inconclusive
    # branch's sentence would then ship an unresolved placeholder.
    may_say = may_say.replace("(k/8, Wilson [lo, hi], exact one-sided p)",
                              f"({k}/{n}, Wilson [{lo:.3f}, {hi:.3f}], "
                              f"exact one-sided p = {p:.3g})")
    may_say = may_say.replace("[lo, hi]", f"[{lo:.3f}, {hi:.3f}]")
    may_say = may_say.replace("k/8", f"{k}/{n}")
    if control is not None:
        may_say = may_say.replace("m/8",
                                  f"{control['successes']}/{control['n']}")
    # NOTHING unresolved may reach a conclusion. The permitted conclusion
    # is the preregistration's own wording with its numbers filled in --
    # a placeholder left in place is a conclusion that says nothing.
    import re as _re
    leftovers = [ph for ph in ("k/8", "m/8", "[lo, hi]") if ph in may_say]
    if _re.search(r"exact one-sided p(?!\s*=)", may_say):
        leftovers.append("exact one-sided p")
    if leftovers:
        raise AnalysisError(
            f"the {conclusion_key!r} conclusion still carries the "
            f"unresolved placeholder(s) {leftovers}: the permitted wording "
            "must be resolved in full or not emitted at all")
    out = {
        "branch": branch,
        "conclusion_key": conclusion_key,
        "may_say": may_say,
        "must_say_with_it": text.get("must_say_with_it"),
        "may_not_say": list(text.get("may_not_say") or []),
        "always": list((prereg.get("conclusions") or {}).get("always") or []),
        "_always_travels": list((prereg.get("conclusions") or {}).get("always") or []),
        "numbers": {"successes": k, "n": n,
                    "wilson_95": verdict["wilson_95"],
                    "p_one_sided": p},
    }
    # EVERY field that travels with the result is scanned, not only
    # may_say: a placeholder left in must_say_with_it, or in one of the
    # statements that always accompany the result, is the same defect in
    # a different place.
    import re as _re2
    def _unresolved(value: Any) -> List[str]:
        if not isinstance(value, str):
            return []
        bad = [ph for ph in ("k/8", "m/8", "[lo, hi]") if ph in value]
        if _re2.search(r"exact one-sided p(?!\s*=)", value):
            bad.append("exact one-sided p")
        # The SAME placeholders, spelled with spaces. A guard that only
        # recognises one spelling is defeated by writing "k / 8".
        squeezed = _re2.sub(r"\s+", "", value)
        for ph in ("k/8", "m/8", "[lo,hi]"):
            if ph in squeezed and ph not in bad:
                bad.append(ph)
        if "exactone-sidedp" in squeezed and "exact one-sided p" not in bad:
            bad.append("exact one-sided p")
        return bad

    for _field in ("must_say_with_it",):
        _bad = _unresolved(out.get(_field))
        if _bad:
            raise AnalysisError(
                f"the {conclusion_key!r} conclusion's {_field!r} carries the "
                f"unresolved placeholder(s) {_bad}: the permitted wording "
                "must be resolved in full or not emitted at all")
    for _index, _value in enumerate(out.get("may_not_say") or []):
        _bad = _unresolved(_value)
        if _bad:
            raise AnalysisError(
                f"the {conclusion_key!r} conclusion's may_not_say[{_index}] "
                f"carries the unresolved placeholder(s) {_bad}: the "
                "permitted wording must be resolved in full or not emitted "
                "at all")
    for _value in out.get("always") or []:
        _bad = _unresolved(_value)
        if _bad:
            raise AnalysisError(
                f"the {conclusion_key!r} conclusion's always-travels "
                f"statement carries the unresolved placeholder(s) {_bad}: "
                "the permitted wording must be resolved in full or not "
                "emitted at all")
    return out


# ------------------------------------------------------------------ the report
def _protocol_readback_identity() -> str:
    """The protocol's read-back identity, resolved from the PINNED G3 record.

    Deliberately NOT read from the unit records: it is the other side of
    the comparison, and if both sides came from the executor the comparison
    would be self-certification. If it cannot be resolved, the analysis
    refuses -- a missing prerequisite is not a successful prerequisite.
    """
    from .m1_als_readback import load_g3_readback
    try:
        identity = load_g3_readback().get("readback_identity_sha256")
    except Exception as exc:
        raise AnalysisError(
            "the protocol's read-back cannot be resolved from the frozen G3 "
            f"record: {exc}. Without it the analysis cannot bind the units' "
            "decoder to the protocol's read-back")
    if not identity:
        raise AnalysisError(
            "the protocol's read-back carries no canonical identity, so the "
            "units' decoder cannot be bound to it")
    return identity


def analyse(units: Sequence[Mapping[str, Any]],
            prereg: Mapping[str, Any],
            seed_manifest: Optional[Mapping[str, Any]] = None
            ) -> Dict[str, Any]:
    """Apply the frozen protocol to the recorded units.

    `units` are the artefact records the executor wrote (one per unit);
    `prereg` is the frozen preregistration. Refuses rather than reports
    when the inputs do not match the protocol.
    """
    design = prereg.get("design") or {}
    endpoints = prereg.get("endpoints") or {}
    rule = prereg.get("decision_rule") or {}
    primary = endpoints.get("primary") or {}

    # A4 the chance rate is the protocol's, not a constant here.
    try:
        chance_rate = float(primary["chance_rate"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AnalysisError(
            f"the preregistration carries no primary chance rate: {exc}"
        ) from exc

    rule_chance = rule.get("chance_rate")
    if rule_chance is not None and abs(float(rule_chance) - chance_rate) > 1e-12:
        raise AnalysisError(
            f"the decision rule's chance rate {rule_chance!r} and the "
            f"primary endpoint's {chance_rate!r} disagree: the protocol "
            "must name one chance rate")

    # A5 the arm the decision is taken on is the protocol's.
    primary_arm = rule.get("primary_arm")
    if not primary_arm:
        raise AnalysisError(
            "the frozen decision rule names no primary arm: the arm the "
            "verdict is taken on must be frozen, not assumed")

    # A6 the population is the protocol's, not the number of records.
    try:
        n_total = int(design["n_units_total"])
        n_per_arm = int(design["n_per_arm"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AnalysisError(
            f"the preregistration carries no design denominators: {exc}"
        ) from exc

    declared_arms = {a.get("arm") for a in (prereg.get("arms") or [])}
    recorded_arms = {u.get("arm") for u in units}
    # A14 the inputs must match the frozen protocol.
    if recorded_arms != declared_arms:
        raise AnalysisError(
            f"the recorded arms {sorted(recorded_arms)} are not the "
            f"preregistered arms {sorted(declared_arms)}")
    if seed_manifest is None:
        # The seed manifest is the plan's ALLOCATION -- which replicate,
        # which arm, which seed, which cell. Without it the analysis
        # cannot tell the protocol's units from a forged set that merely
        # resembles them, and it would emit the protocol's own words
        # ("in 8/8 distinct codebook cells") over records that say no
        # such thing. So the analysis REQUIRES it.
        raise AnalysisError(
            "the analysis requires the seed manifest: it is the plan's "
            "allocation, and without it the records cannot be checked "
            "against the protocol")
    if seed_manifest is not None:
        # The manifest's SIZE is the package's own consistency, checked
        # by the FREEZE (which builds it from the preregistration). The
        # analysis checks the RECORDS against the manifest, and the
        # protocol's population is the analysis's DENOMINATOR -- not the
        # number of records that happened to arrive. A manifest that
        # describes a partial run is therefore legitimate here.
        planned = len(seed_manifest.get("units") or [])
        if planned == 0:
            raise AnalysisError(
                "the seed manifest lists no units: there is no allocation "
                "against which the records can be checked")
        # A14 the records must be the units the plan ALLOCATED -- the same
        # arm, the same replicate, the same seed, the same cells and the
        # same expected class. A record set that merely LOOKS like the
        # experiment (the right arms, the right counts) is not the
        # experiment: the conclusion speaks of DISTINCT codebook cells,
        # and nothing but the allocation says which cells they were.
        allocated = {(u.get("arm"), u.get("replicate")): u
                     for u in (seed_manifest.get("units") or [])}
        for unit in units:
            key = (unit.get("arm"),
                   (unit.get("manifest_unit") or {}).get("replicate"))
            planned_unit = allocated.get(key)
            if planned_unit is None:
                raise AnalysisError(
                    f"the {unit.get('arm')!r} arm's replicate "
                    f"{key[1]!r} is not one the seed manifest allocated: "
                    "the records are not the units the plan specified")
            # The seed base must be the one the plan allocated -- in
            # BOTH places the record states it. The manifest_unit is a
            # copy the record carries; the top-level field is the
            # record's own statement, and the two must agree with the
            # plan and with each other.
            allocated_seed = planned_unit.get("seed_base")
            for where, recorded_seed in (
                    ("the manifest unit",
                     (unit.get("manifest_unit") or {}).get("seed_base")),
                    ("the record", unit.get("seed_base"))):
                if recorded_seed is None:
                    # Absent is not "any". A record that states no seed
                    # base cannot be shown to be the unit the plan
                    # allocated -- and a record set with NO seed bases
                    # at all is indistinguishable from a forgery.
                    raise AnalysisError(
                        f"the {unit.get('arm')!r} arm's replicate "
                        f"{key[1]!r} records no seed_base in {where}: "
                        "the unit cannot be shown to be the one the plan "
                        "allocated")
                if recorded_seed != allocated_seed:
                    raise AnalysisError(
                        f"the {unit.get('arm')!r} arm's replicate "
                        f"{key[1]!r} records {where}'s seed_base="
                        f"{recorded_seed!r} but the plan allocated "
                        f"{allocated_seed!r}")
            # The expected class must be the CANONICAL class for that
            # arm -- the one the protocol names -- and not merely what
            # the record happens to carry. A record that says its
            # expected class is whatever it observed would otherwise
            # score itself as a success.
            canonical = expected_readback_class(
                unit.get("arm"),
                planned_unit.get("encoded_cell"),
                planned_unit.get("donor_cell"))
            if canonical is not None:
                recorded_class = unit.get(CANONICAL_EXPECTED_CLASS_FIELD)
                if recorded_class is not None and \
                        recorded_class != canonical:
                    raise AnalysisError(
                        f"the {unit.get('arm')!r} arm's replicate "
                        f"{key[1]!r} records expected_class="
                        f"{recorded_class!r} but the protocol's class for "
                        f"that arm is {canonical!r}")

    # The set-level distinctness check is the one verdict a single unit
    # cannot decide: it needs the whole arm family. If the executor's
    # set-level report says the arms are NOT distinct -- the shuffled
    # arm was a copy of the intact one -- then no per-unit record can
    # rescue the result, and the analysis must refuse rather than report
    # a content-specificity verdict over it.
    for unit in units:
        # PRESENT, and of a readable shape. A record set that omits the
        # report is one in which nobody established that the arms differ;
        # a report of the wrong type is not a verdict either, and must be
        # REFUSED cleanly rather than crash the analysis with an
        # AttributeError -- a crash is not a verdict, and a caller that
        # catches only AnalysisError would never see the refusal.
        raw_set = unit.get("set_integrity")
        if not isinstance(raw_set, Mapping) or not raw_set:
            raise AnalysisError(
                "a unit records no set-level integrity report. The "
                "set-level distinctness check is the one verdict a single "
                "unit cannot decide -- it needs the whole arm family -- so "
                "its absence means the arms' distinctness was never "
                "established. The analysis refuses to report a "
                "content-specificity result without it.")
        raw_distinct = raw_set.get("arm_state_distinct")
        if not isinstance(raw_distinct, Mapping) or not raw_distinct:
            raise AnalysisError(
                "the set-level integrity report names no distinctness "
                "verdict. The analysis refuses to report a "
                "content-specificity result over an arm family whose "
                "distinctness was never checked.")
        distinct = raw_distinct
        status = distinct.get("status")
        if status == "FAIL":
            raise AnalysisError(
                "the set-level integrity report records that the arms are "
                "not distinct: "
                f"{distinct.get('detail') or 'the distinctness check failed'}"
                ". The content-specificity claim cannot rest on an arm "
                "that is a copy of the arm it controls.")
        if status not in (None, "PASS", "NOT_EVALUATED"):
            raise AnalysisError(
                f"the set-level distinctness check has an unreadable "
                f"status {status!r}: the analysis refuses "
                "to report over a verdict it cannot read")
        # ... and the report must AFFIRMATIVELY establish distinctness.
        # Requiring the report to exist is not the same as requiring it to
        # say the arms differ. A null status, a missing status, or a
        # NOT_EVALUATED verdict each mean the check did not decide -- and an
        # undecided check is not a passing one. F-AM-1 closed the absent and
        # empty cases; the adversarial re-derivation of that fix found these
        # still ACCEPTED, each yielding a clean ('demonstrated', 8, 8) over
        # an arm family whose distinctness was never established. The rule
        # is the same one, stated positively this time: the verdict the
        # experiment depends on must be the verdict the record carries.
        if status != "PASS":
            raise AnalysisError(
                f"the set-level distinctness check did not establish that "
                f"the arms differ: its status is {status!r}, not 'PASS'. A "
                "report that is present but does not affirmatively "
                "establish distinctness is not evidence of it -- an "
                "undecided or missing verdict is not a passing verdict, and "
                "the analysis refuses to report a content-specificity "
                "result over it.")
        # A report may not contradict itself either: status 'PASS' with
        # passed=false is two answers to one question, and the analysis
        # must not choose the convenient one.
        if distinct.get("passed") is False:
            raise AnalysisError(
                "the set-level distinctness report records status 'PASS' "
                "with passed=false: a report that contradicts itself "
                "establishes nothing, and the analysis refuses to report a "
                "content-specificity result over it.")

    # ------------------------------------------------------------------
    # F-AN-2: the read-back the units were decoded with must BE the
    # protocol's read-back. The protocol's identity is resolved HERE, from
    # the pinned G3 record, NOT from any field the executor wrote -- so the
    # comparison has two independent sides, which is the whole point.
    # ------------------------------------------------------------------
    protocol_identity = _protocol_readback_identity()
    identities = set()
    for unit in units:
        identity = (unit.get("phase_test") or {}).get("readback_identity")
        measured = ((identity or {}).get("readback_identity_sha256")
                    if isinstance(identity, Mapping) else None)
        if unit.get("arm") in NO_READBACK_ARMS:
            if measured:
                raise AnalysisError(
                    f"the {unit.get('arm')!r} arm has no read-back to "
                    f"consult, yet records the read-back identity "
                    f"{measured}: an identity on a no-read-back arm is a "
                    "contradiction, not a bonus")
            continue
        if not measured:
            raise AnalysisError(
                f"the {unit.get('arm')!r} arm's replicate "
                f"{(unit.get('manifest_unit') or {}).get('replicate')!r} "
                "records no read-back identity. The analysis cannot "
                "establish that the decoder the unit used is the "
                "protocol's, and an absent identity is not 'any identity'")
        identities.add(measured)
        for key in ("candidate", "config", "delay", "threshold"):
            declared = (prereg.get("frozen_readback") or {}).get(key)
            if declared is not None and isinstance(identity, Mapping) and \
                    identity.get(key) != declared:
                raise AnalysisError(
                    f"the {unit.get('arm')!r} arm's read-back records "
                    f"{key}={identity.get(key)!r} but the preregistration's "
                    f"frozen read-back declares {declared!r}")
    if identities != {protocol_identity}:
        raise AnalysisError(
            "the units were decoded with read-back identity/identities "
            f"{sorted(identities)} but the protocol's read-back is "
            f"{protocol_identity}. Either the decoder is not the one the "
            "gate certified, or the units of this set were not all decoded "
            "with the SAME read-back -- and a set decoded with more than "
            "one read-back is not one experiment")

    required_checks = list(prereg.get("checks") or [])
    # The arms the PROTOCOL says have no read-back, read from the frozen
    # preregistration -- the rule is the protocol's, not the record's.
    no_readback_arms = _arms_without_a_readback(prereg)
    protocol_arms = _protocol_expectation(prereg)
    rows = [_unit_row(u, required_checks, no_readback_arms, protocol_arms)
            for u in units]
    # A unit set may be INCOMPLETE -- a missing replicate lowers the rate
    # rather than vanishing from it -- but it may not DUPLICATE one: a
    # repeated replicate would count one cell twice and could turn a
    # missing cell into an apparent success.
    for arm in sorted(recorded_arms):
        replicates = [r["replicate"] for r in rows if r["arm"] == arm]
        duplicates = sorted({x for x in replicates
                             if replicates.count(x) > 1})
        if duplicates:
            raise AnalysisError(
                f"the {arm!r} arm records the replicate(s) {duplicates} more "
                "than once: a repeated cell would count one observation "
                "twice")
        if len(replicates) > n_per_arm:
            raise AnalysisError(
                f"the {arm!r} arm records {len(replicates)} units but the "
                f"protocol's population is {n_per_arm}")
    # the per-capability statuses the shared view needs
    for row, unit in zip(rows, units):
        row["_statuses"] = {v.get("name"): v.get("status")
                             for v in (unit.get("verdicts") or [])}

    # The refusal must not be VACUOUS. A set in which NO unit carries a
    # plan hash cannot be shown to be one plan, and "no evidence of
    # mixing" is not "evidence of one plan": the check has to decide
    # something. The plan hash is REQUIRED of every unit.
    # The units must have been run under ONE plan, and that plan must be
    # the PREREGISTERED one. Two rules, two refusals, and no third path
    # that could mask either of them: a unit with no plan hash yields a
    # plan-hash set that cannot be the expected one, so the binding
    # check below refuses it too.
    plan_hashes = {u.get("plan_sha256") for u in units}
    if len(plan_hashes) > 1:
        raise AnalysisError(
            "the units were run under more than one plan: the analysis "
            "refuses to pool them")
    expected_plan = plan_hash(V6Plan.from_dict(
        prereg.get("plan") or {}).to_dict())
    if plan_hashes != {expected_plan}:
        missing = sum(1 for u in units if not u.get("plan_sha256"))
        if missing:
            raise AnalysisError(
                f"{missing} unit(s) record no plan hash: the units cannot "
                "be shown to have been run under one plan, and the "
                "analysis refuses to pool what it cannot place")
        raise AnalysisError(
            f"the units were run under plan hash(es) {sorted(plan_hashes)} "
            f"but the preregistration's plan hashes to {expected_plan}: "
            "the records are not this protocol's experiment")

    per_arm: Dict[str, Any] = {}
    for arm in sorted(recorded_arms):
        arm_rows = [r for r in rows if r["arm"] == arm]
        population = n_per_arm
        cap = _capability_level(arm_rows, chance_rate)
        e2e = _end_to_end(arm_rows, population, chance_rate)
        per_arm[arm] = {"capability_level": cap, "end_to_end": e2e,
                        "n_records": len(arm_rows),
                        "invalid_units": [
                            {"replicate": r["replicate"],
                             "failed_checks": r["failed_checks"],
                             "unverified_checks": r["unverified_checks"],
                             "derivation_conflict": r["derivation_conflict"]}
                            for r in arm_rows if r["invalid"]],
                        "pending_checks": sorted({p for r in arm_rows
                                                  for p in r["pending_checks"]})}

    # A9 both views are reported, and their agreement is stated.
    decision_rows = [r for r in rows if r["arm"] == primary_arm]
    cap_view = per_arm[primary_arm]["capability_level"]
    e2e_view = per_arm[primary_arm]["end_to_end"]
    cap_verdict = _apply_frozen_rule(cap_view["successes"],
                                      cap_view["denominator"],
                                      chance_rate, rule)
    e2e_verdict = _apply_frozen_rule(e2e_view["successes"],
                                     e2e_view["denominator"],
                                     chance_rate, rule)
    # the decision is taken on the view the protocol names.
    decision_view = rule.get("decision_view")
    if not decision_view:
        raise AnalysisError(
            "the frozen rule names no decision view: the view the verdict "
            "is taken on must be frozen, not assumed")
    if decision_view == "end_to_end":
        verdict = e2e_verdict
    elif decision_view == "capability_level":
        verdict = cap_verdict
    else:
        raise AnalysisError(
            f"the frozen rule names an unknown decision view "
            f"{decision_view!r}")
    views_agree = cap_verdict["branch"] == e2e_verdict["branch"]

    # the control arm's count, for the conclusion's wording.
    control_arm = rule.get("control_arm")
    if not control_arm:
        raise AnalysisError(
            "the frozen rule names no control arm: the control's count is "
            "part of the permitted conclusion's wording, so it must be "
            "frozen, not assumed")
    if control_arm not in per_arm:
        raise AnalysisError(
            f"the frozen rule's control arm {control_arm!r} is not among "
            f"the recorded arms {sorted(per_arm)}: the conclusion would "
            "otherwise carry an unresolved count")
    control = None
    if control_arm in per_arm:
        c = per_arm[control_arm]["end_to_end"]
        control = {"successes": c["successes"], "n": c["denominator"]}

    conclusion = _conclusion(verdict["branch"], prereg, verdict, control)

    # A11 the confusion matrix is scored over the EXECUTED set.
    executed = [r for r in rows if r["arm"] == primary_arm]
    matrix = {"scored_over": "the executed set",
              "executed_denominator": len(executed),
              "population_denominator": n_per_arm,
              "cells": {}}
    for r in executed:
        key = f"expected={r['expected_class']}|observed={r['observed']}"
        cell = matrix["cells"].setdefault(
            key, {"count": 0, "replicates": []})
        cell["count"] += 1
        cell["replicates"].append(r["replicate"])
    for cell in matrix["cells"].values():
        cell["matches"] = all(
            r["expected_class"] == r["observed"]
            for r in executed if r["replicate"] in cell["replicates"]
            and r["arm"] == primary_arm)

    # A12 the secondary endpoints are descriptive only.
    secondary = [{"name": s.get("name"), "definition": s.get("definition"),
                  "treatment": "descriptive only; not the claim and not "
                               "corrected for multiplicity"}
                 for s in (endpoints.get("secondary") or [])]

    if views_agree:
        views_note = (
            "The two views agree on the branch, but their denominators "
            "differ. Neither can be mistaken for the other: the "
            "capability-level view's denominator excludes invalid and "
            "unexercised units, and the end-to-end view's is the "
            "protocol's population.")
    else:
        views_note = (
            "The two views report DIFFERENT branches. Both are reported; "
            "neither can be mistaken for the other. The capability-level "
            "view's denominator excludes invalid and unexercised units, and "
            "the end-to-end view's is the protocol's population.")

    return {
        "protocol_id": prereg.get("protocol_id"),
        "protocol_version": prereg.get("protocol_version"),
        "primary_endpoint": primary.get("name"),
        "primary_arm": primary_arm,
        "decision_view": decision_view,
        "chance_rate": chance_rate,
        "population": {
            "n_units_total": n_total,
            "n_per_arm": n_per_arm,
            "n_records": len(rows),
            "n_executed": len(rows),
            "n_invalidated": sum(1 for r in rows if r["invalid"]),
        },
        "per_arm": per_arm,
        "decision": verdict,
        "decision_view_capability_level": cap_verdict,
        "decision_view_end_to_end": e2e_verdict,
        "views_agree": views_agree,
        "views_disagree_note": views_note,
        "confusion_matrix": matrix,
        "conclusion": conclusion,
        "secondary_endpoints": secondary,
        "secondary_treatment": endpoints.get("secondary_treatment"),
        "limitations": list(prereg.get("known_limitations") or []),
        "constraints": list(prereg.get("constraints") or []),
        "invalid_units": [
            {"arm": r["arm"], "replicate": r["replicate"],
             "failed_checks": r["failed_checks"],
             "unverified_checks": r["unverified_checks"],
             "derivation_conflict": r["derivation_conflict"]}
            for r in rows if r["invalid"]],
        "pending_checks": [
            {"arm": r["arm"], "replicate": r["replicate"],
             "pending_checks": r["pending_checks"]}
            for r in rows if r["pending_checks"]],
        "pending_checks_note": (
            "A check whose status is NOT_EVALUATED could not be decided on "
            "ONE unit -- the set-level distinctness check is decided on the "
            "SET of units, by the executor. A pending check is REPORTED, "
            "not counted: only a FAILING check invalidates a unit."),
        "plan_sha256": sorted(plan_hashes)[0] if plan_hashes else None,
    }
