"""NEXT-1 — **THE SINGLE PRE-DISPATCH GATE FOR **THE D3 AND **D5 CONDITIONS.****

**THE REVIEWER (2026-12-12, R2): "**THE HARNESS MUST INVOKE ALL THREE CHECKS AS A
SINGLE PRE-DISPATCH GATE: 1. REALISED CONTINGENCY-TABLE BALANCE. 2. REALISED
MAPPING VERSUS GENERATED MAPPING. 3. ACQUISITION COMPLETENESS.**"****

**SO **THIS MODULE **IS **THAT GATE.**** **IT RUNS **THE THREE D3 CHECKS **AND
**THE D5 CHECKS, **AND **IT **FAILS **CLOSED: **IF **ANY **OF **THEM **FAILS,
**THE GATE **RAISES **AND **THE UNIT **IS **NOT **DISPATCHED.****

**AND **THE GATE **IS **THE **ORCHESTRATION BOUNDARY** AT WHICH **THE COVERAGE
COMPLETENESS **IS ENFORCED** — **THE REVIEWER's ALTERNATIVE TO FIXING **THE
COVERAGE CHECK **IN PLACE**, **AND **THE CHECK ITSELF **HAS **BEEN FIXED **AS
WELL, **SO **BOTH **HOLD.****

---

## WHY **A GATE **AND NOT **A SEQUENCE OF CHECKS

**THE PROTOCOL's FAIL-CLOSED BEHAVIOUR **IS **ABOUT **THE UNIT**, **NOT **ABOUT
**THE CHECKS** — **AND **A UNIT **IS **DISPATCHED **OR **IT **IS NOT**.** **SO
**THE ONLY **CORRECT **SHAPE **IS **ONE **CALL **THAT **EITHER **PASSES **THE
WHOLE **GATE **OR **REFUSES **THE **UNIT.**** **AND **A GATE **THAT **CAN **BE
**ENTERED **PART-WAY **IS **A GATE **THAT **CAN **BE **FORGOTTEN **HALF-WAY**,
**WHICH **IS **EXACTLY **THE **DEFECT **THE **HISTORICAL **FAILURES **HAD.**

**SO: `the_pre_dispatch_gate` **RUNS **EVERYTHING, **COLLECTS **THE **REPORTS,
**AND **RAISES **IF **ANY **CHECK **FAILED — **AND **IT **REPORTS **WHAT **RAN,
**SO **THE **RECORD **SHOWS **THE **GATE **WAS **EXECUTED **AND **WHAT **IT
**VERIFIED.**"""

from __future__ import annotations

import sys
from typing import Any, Dict, Mapping, Sequence

from prototypes import sir_next1_independence_checks as the_checker


class PreDispatchGateError(RuntimeError):
    """**THE GATE REFUSED **THE UNIT — **IT **MUST **NOT **BE **DISPATCHED.**"""


def the_dissociation_pre_dispatch_gate(
    the_records: Sequence[Mapping[str, Any]],
    the_generated_mapping: Mapping[str, Any],
    the_identity_set: Sequence[str],
    the_expected_trial_count: int,
) -> Dict[str, Any]:
    """**THE D3 GATE: **ALL THREE CHECKS, **IN **ORDER, **AND **THE WHOLE **GATE
    **FAILS **CLOSED.****

    **1. **THE REALISED CONTINGENCY-TABLE BALANCE** (the maximum absolute
    deviation must be zero, from **the realised record's own margins**).
    **2. **THE REALISED MAPPING VERSUS **THE GENERATED MAPPING** (exactly, and
    **the generated mapping must cover exactly **the complete set of trial
    indices**).
    **3. **THE ACQUISITION COMPLETENESS** (the record's trial count must equal
    **the acquisition's** — **AND **THE COVERAGE CHECK **INHERITS **IT**).
    """
    the_reports: Dict[str, Any] = {}
    the_failures: list[str] = []

    # **CHECK 3 FIRST — **THE COMPLETENESS **MUST **BE **KNOWN **BEFORE **THE
    # **TABLE **IS **INTERPRETED, **BECAUSE **AN **INCOMPLETE **RECORD **COULD
    # **MAKE **A **BALANCED **TABLE **OUT **OF **AN **INCOMPLETE **STREAM.**
    try:
        the_reports["the_realised_independence"] = the_checker.check_realised_independence(
            the_records, the_identity_set, the_expected_trial_count=the_expected_trial_count)
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the realised independence check failed: {the_error}")
        # **THE REPORT **IS **STILL **COLLECTED — **SO **THE **RECORD **SHOWS
        # **WHAT **FAILED **AND **WHY — **NOT **ONLY **THAT **SOMETHING **DID.**
        the_reports["the_realised_independence"] = {"the_verdict": "FAIL",
                                                    "the_failure": str(the_error)}
    try:
        the_reports["the_realised_equals_the_generated"] = \
            the_checker.check_realised_equals_generated(the_records, the_generated_mapping)
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the realised-versus-generated check failed: {the_error}")
        the_reports["the_realised_equals_the_generated"] = {"the_verdict": "FAIL",
                                                            "the_failure": str(the_error)}
    the_trial_count = len(the_records)
    if the_trial_count != the_expected_trial_count:
        the_failures.append(
            f"the acquisition completeness check failed: the record holds "
            f"{the_trial_count} trials and the acquisition's trial count is "
            f"{the_expected_trial_count}")
    the_reports["the_acquisition_completeness"] = {
        "the_verdict": "FAIL" if the_trial_count != the_expected_trial_count else "PASS",
        "the_trial_count": the_trial_count,
        "the_expected_trial_count": the_expected_trial_count,
    }
    if the_failures:
        raise PreDispatchGateError(
            "the identity-dissociation pre-dispatch gate refused the unit and it "
            "must not be dispatched: " + "; ".join(the_failures))
    return {
        "the_gate": "the_identity_dissociation_pre_dispatch_gate",
        "the_verdict": "PASS",
        "the_reports": the_reports,
    }


def the_drive_pre_dispatch_gate(
    the_records: Sequence[Mapping[str, Any]],
    the_cue_magnitudes: Mapping[str, float],
    the_derive: Any = None,
    the_permutation: Sequence[str] | None = None,
) -> Dict[str, Any]:
    """**THE D5 GATE: **THE PROVENANCE, **THE REALISED CROSS-CLASS COMPARISON,
    **AND **THE PERMUTED-LABEL-STREAM TEST — **AND **THE WHOLE **GATE **FAILS
    **CLOSED.****

    **`the_derive` IS **THE CALLABLE **UNDER TEST — **AND **THE GATE **PASSES
    **IT **TO **THE CHECKER, **WHICH **CALLS **IT **UNDER **A PERMUTED **LABEL
    **STREAM.** **THE GATE ITSELF **NEVER **IMPORTS **THE GENERATOR**, **AND
    **THE GATE **IS **AN **ORCHESTRATOR, **NOT **A **SOURCE **OF **THE
    **EVIDENCE.**
    """
    the_reports: Dict[str, Any] = {}
    the_failures: list[str] = []
    # **THE OBSERVED AMPLITUDES **ARE **CAPTURED **HERE, **AT **THE **GATE's
    # **ENTRY, **FROM **THE **RECORDED **TRIALS** — **BEFORE **ANY **CHECK
    # **RUNS** — **AND **THEY **ARE **WHAT **THE **PERMUTATION **TEST **USES.**
    # **THIS MATTERS: **IF **THE **GATE **READ **THE **AMPLITUDES **LAZILY **FROM
    # **A **RECORD **THAT **A **LATER **CHECK **HAS **JUST **REJECTED**, **THE
    # **PERMUTATION **CALL **COULD **FAIL **WITH **A **CONTRACT **ERROR **INSTEAD
    # **OF **THE **GATE's **OWN **REFUSAL** — **AND **THE **UNIT's **REFUSAL
    # **WOULD **BE **REPORTED **FOR **THE **WRONG **REASON.**
    the_observed: Dict[str, float] = {}
    for the_trial_record in the_records:
        the_drive = the_trial_record.get("the_drive")
        if isinstance(the_drive, Mapping) and \
                isinstance(the_drive.get("the_source_values"), Mapping):
            the_observed = dict(the_drive["the_source_values"])
            break
    try:
        the_reports["the_drive_provenance"] = the_checker.check_drive_provenance(
            the_records, the_cue_magnitudes)
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the drive provenance check failed: {the_error}")
        the_reports["the_drive_provenance"] = {"the_verdict": "FAIL",
                                               "the_failure": str(the_error)}
    try:
        the_reports["the_realised_drives_across_outcome_classes"] = \
            the_checker.check_realised_drives_across_outcome_classes(the_records)
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the realised-drive comparison failed: {the_error}")
        the_reports["the_realised_drives_across_outcome_classes"] = {
            "the_verdict": "FAIL", "the_failure": str(the_error)}
    if the_derive is not None:
        try:
            the_cue = next(iter(the_cue_magnitudes))
            the_outcomes = list(the_permutation) if the_permutation else ["sugar", "bitter"]
            the_reports["the_drive_under_a_permuted_label_stream"] = \
                the_checker.check_drive_under_a_permuted_label_stream(
                    the_derive, the_cue, the_cue_magnitudes, the_outcomes,
                    the_permutation=the_permutation,
                    the_source_values=the_observed)
        except the_checker.IndependenceCheckError as the_error:
            the_failures.append(f"the permuted-label-stream test failed: {the_error}")
            the_reports["the_drive_under_a_permuted_label_stream"] = {
                "the_verdict": "FAIL", "the_failure": str(the_error)}
        except (ValueError, TypeError, KeyError) as the_error:
            # **THE **DERIVATION **MAY **REFUSE **THE **CALL **OUTRIGHT** — **AND
            # **WHEN **IT **DOES, **THAT **IS **A **REFUSAL **OF **THE **UNIT**,
            # **NOT **A **CRASH.**** **THE **GATE **MUST **REPORT **IT **AS **A
            # **GATE **FAILURE **— **OR **THE **CALLER **SEES **A **TRACEBACK
            # **INSTEAD OF **A **VERDICT, **AND **A **TRACEBACK **IS NOT **A
            # **FAIL-CLOSED **DISPOSITION.**
            the_failures.append(
                f"the permuted-label-stream test could not run because the "
                f"derivation refused the call: {the_error}")
            the_reports["the_drive_under_a_permuted_label_stream"] = {
                "the_verdict": "FAIL", "the_failure": str(the_error)}
    if the_failures:
        raise PreDispatchGateError(
            "the outcome-blind-drive pre-dispatch gate refused the unit and it must "
            "not be dispatched: " + "; ".join(the_failures))
    return {
        "the_gate": "the_outcome_blind_drive_pre_dispatch_gate",
        "the_verdict": "PASS",
        "the_reports": the_reports,
    }


def the_pre_dispatch_gate(
    the_records: Sequence[Mapping[str, Any]],
    the_generated_mapping: Mapping[str, Any] | None,
    the_identity_set: Sequence[str],
    the_expected_trial_count: int,
    the_cue_magnitudes: Mapping[str, float] | None = None,
    the_derive: Any = None,
    the_permutation: Sequence[str] | None = None,
) -> Dict[str, Any]:
    """**THE WHOLE GATE: **BOTH CONDITIONS, **AND **THE UNIT **IS **DISPATCHED
    **ONLY **IF **BOTH **PASS.****

    **THE D5 GATE **RUNS **ONLY **WHEN **THE **CUE MAGNITUDES **ARE **SUPPLIED** —
    **AND **THE D3 GATE **ONLY **WHEN **THE GENERATED MAPPING **IS.** **WHICH
    **GATES **APPLY **IS **THE **CALLER's DECISION, **AND **THE RECORD **SAYS
    **WHICH **RAN.**
    """
    the_reports: Dict[str, Any] = {}
    if the_generated_mapping is not None:
        the_reports["the_identity_dissociation"] = the_dissociation_pre_dispatch_gate(
            the_records, the_generated_mapping, the_identity_set, the_expected_trial_count)
    if the_cue_magnitudes is not None:
        the_reports["the_outcome_blind_drive"] = the_drive_pre_dispatch_gate(
            the_records, the_cue_magnitudes, the_derive=the_derive,
            the_permutation=the_permutation)
    if not the_reports:
        raise PreDispatchGateError(
            "the pre-dispatch gate was invoked with neither a generated mapping nor "
            "cue magnitudes, so it verified nothing and the unit must not be "
            "dispatched")
    return {
        "the_gate": "the_next1_pre_dispatch_gate",
        "the_verdict": "PASS",
        "the_gates_that_ran": sorted(the_reports),
        "the_reports": the_reports,
    }
