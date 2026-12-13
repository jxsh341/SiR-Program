"""NEXT-1 — **THE SINGLE PRE-DISPATCH GATE FOR **THE D3 AND **D5 CONDITIONS.****

**THE GATE ACCEPTS EXACTLY ONE ARGUMENT: **A COMPLETE EVIDENCE OBJECT.****

**THE OBJECT MUST CONTAIN **THE D3 GENERATED MAPPING, **THE D5 CUE MAGNITUDES,
**THE DERIVATION CALLABLE **AND **THE REALISED TRIAL RECORDS, **TOGETHER WITH **THE
D3 IDENTITY SET **AND **THE EXPECTED ACQUISITION TRIAL COUNT.** **THE WHOLE
OBJECT IS VALIDATED BEFORE ANY CHECK RUNS.** **A MISSING FIELD RAISES
`PreDispatchGateError`.**

**THIS REMOVES THE REVIEWER's BLOCKING FINDING: **A CALLER CAN NO LONGER OBTAIN AN
OVERALL PASS BY SUPPLYING ONLY THE D3 INPUTS, ONLY THE D5 INPUTS, OR NO
DERIVATION CALLABLE.** **THE COMBINED GATE RUNS BOTH CONDITIONS UNCONDITIONALLY,
AND THE D5 GATE ALWAYS RUNS THE PERMUTED-LABEL-STREAM TEST.**

**THE GATE STILL COLLECTS EACH CHECK's REPORT, **BECAUSE **THE RECORD MUST SHOW
WHAT WAS VERIFIED.** **BUT THE REPORT IS EVIDENCE, **NOT A SUBSTITUTE FOR THE
CHECKS.**"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Dict

from prototypes import sir_next1_independence_checks as the_checker


class PreDispatchGateError(RuntimeError):
    """**THE GATE REFUSED **THE UNIT — **IT **MUST **NOT **BE **DISPATCHED.**"""


#: THE REQUIRED FIELDS OF THE ONE MANDATORY EVIDENCE OBJECT.
#:
#: `the_identity_set` AND `the_expected_trial_count` ARE INCLUDED BECAUSE THE D3
#: CHECKS CANNOT BE RUN WITHOUT THEM. `the_permutation` IS THE ONLY OPTIONAL
#: FIELD; IT IS A TEST PARAMETER, NOT AN OPTIONAL VERIFICATION.
THE_REQUIRED_EVIDENCE_FIELDS = (
    "the_records",
    "the_generated_mapping",
    "the_identity_set",
    "the_expected_trial_count",
    "the_cue_magnitudes",
    "the_derive",
)

#: **THE CONTROL ARMS **THE GATE ITSELF KNOWS.** **AN ORDINARY NEXT-1 UNIT HAS
#: NO `the_control_arm` FIELD. **A DECLARED, PREREGISTERED MISALIGNED CONTROL IS
#: ROUTED TO **ITS OWN D5 GATE**, **NOT THROUGH **THE ORDINARY D5 ACCEPTANCE SET.**
THE_MISALIGNED_CONTROL_ARM = "misaligned_drive"

#: **THE BINDING's OWN SCHEMA. **THE RUNNER REQUIRES **IT; **THE PROTOTYPE GATE
#: ALONE DOES NOT, **BECAUSE **OLDER TEST FIXTURES ARE UNBOUND.**
THE_REALISED_EVIDENCE_BINDING_SCHEMA = "sir-next1-realised-evidence-binding-v1"


def the_realised_evidence_capture_digest(the_evidence: Mapping[str, Any]) -> str:
    """**A CONTENT DIGEST OVER **THE EVIDENCE THE CAPTURE PRODUCED.****

    **THE DERIVATION CALLABLE IS NAMED, NOT PICKLED: **THE DIGEST BINDS **WHICH
    DERIVATION RULE **WAS **USED, **NOT **A PYTHON OBJECT's ADDRESS.**
    """
    import hashlib
    import json

    the_derive = the_evidence.get("the_derive")
    the_payload = {
        "the_records": the_evidence.get("the_records"),
        "the_generated_mapping": the_evidence.get("the_generated_mapping"),
        "the_identity_set": the_evidence.get("the_identity_set"),
        "the_expected_trial_count": the_evidence.get("the_expected_trial_count"),
        "the_cue_magnitudes": the_evidence.get("the_cue_magnitudes"),
        "the_control_arm": the_evidence.get("the_control_arm"),
        "the_derivation": (
            f"{getattr(the_derive, '__module__', '')}."
            f"{getattr(the_derive, '__qualname__', getattr(the_derive, '__name__', ''))}"),
    }
    return hashlib.sha256(json.dumps(
        the_payload, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")).hexdigest()


def _validate_evidence(the_evidence: Mapping[str, Any]) -> Dict[str, Any]:
    """**VALIDATE THE COMPLETE OBJECT BEFORE RUNNING ANY CHECK.****

    **THIS IS STRUCTURAL VALIDATION: **REQUIRED FIELDS, TYPES AND NON-EMPTINESS.
    **THE SCIENTIFIC CHECKS THEMSELVES DECIDE WHETHER THE EVIDENCE PASSES.**
    """
    if not isinstance(the_evidence, Mapping):
        raise PreDispatchGateError(
            "the pre-dispatch gate requires one complete evidence object, and it "
            "must not be dispatched without one")

    the_missing = [the_field for the_field in THE_REQUIRED_EVIDENCE_FIELDS
                   if the_field not in the_evidence or the_evidence[the_field] is None]
    if the_missing:
        raise PreDispatchGateError(
            "the pre-dispatch evidence object is missing the required fields "
            f"{the_missing}, so no check was run and the unit must not be dispatched")

    the_records = the_evidence["the_records"]
    if (not isinstance(the_records, Sequence) or isinstance(the_records, (str, bytes))
            or not the_records):
        raise PreDispatchGateError(
            "the pre-dispatch evidence object's `the_records` field must be a "
            "non-empty sequence of realised trial records")
    for the_index, the_record in enumerate(the_records):
        if not isinstance(the_record, Mapping):
            raise PreDispatchGateError(
                f"the realised trial record at index {the_index} is not a mapping")

    the_generated_mapping = the_evidence["the_generated_mapping"]
    if not isinstance(the_generated_mapping, Mapping) or not the_generated_mapping:
        raise PreDispatchGateError(
            "the pre-dispatch evidence object's `the_generated_mapping` field "
            "must be a non-empty mapping")

    the_identity_set = the_evidence["the_identity_set"]
    if (not isinstance(the_identity_set, Sequence)
            or isinstance(the_identity_set, (str, bytes)) or len(the_identity_set) < 2):
        raise PreDispatchGateError(
            "the pre-dispatch evidence object's `the_identity_set` field must "
            "contain at least two identities")

    the_expected_trial_count = the_evidence["the_expected_trial_count"]
    if (not isinstance(the_expected_trial_count, int)
            or isinstance(the_expected_trial_count, bool) or the_expected_trial_count <= 0):
        raise PreDispatchGateError(
            "the pre-dispatch evidence object's `the_expected_trial_count` field "
            "must be a positive integer")

    the_cue_magnitudes = the_evidence["the_cue_magnitudes"]
    if not isinstance(the_cue_magnitudes, Mapping) or not the_cue_magnitudes:
        raise PreDispatchGateError(
            "the pre-dispatch evidence object's `the_cue_magnitudes` field must "
            "be a non-empty mapping")

    if not callable(the_evidence["the_derive"]):
        raise PreDispatchGateError(
            "the pre-dispatch evidence object's `the_derive` field must be the "
            "derivation callable, so the permuted-label-stream test always runs")

    the_binding = the_evidence.get("the_binding")
    if the_binding is not None:
        if not isinstance(the_binding, Mapping):
            raise PreDispatchGateError(
                "the evidence binding is present but is not a mapping")
        for the_name in ("the_schema", "the_unit_id", "the_capture_digest"):
            if not the_binding.get(the_name):
                raise PreDispatchGateError(
                    f"the evidence binding is missing {the_name!r}")
        if the_binding.get("the_schema") != THE_REALISED_EVIDENCE_BINDING_SCHEMA:
            raise PreDispatchGateError(
                "the evidence binding's schema is not "
                f"{THE_REALISED_EVIDENCE_BINDING_SCHEMA!r}")
        the_digest = the_realised_evidence_capture_digest(the_evidence)
        if the_binding.get("the_capture_digest") != the_digest:
            raise PreDispatchGateError(
                "the evidence binding's capture digest does not match the evidence, "
                "so the evidence was changed or rebound after capture")

    the_permutation = the_evidence.get("the_permutation")
    if the_permutation is not None and (
            not isinstance(the_permutation, Sequence)
            or isinstance(the_permutation, (str, bytes)) or not the_permutation):
        raise PreDispatchGateError(
            "the optional `the_permutation` field, when supplied, must be a "
            "non-empty sequence of outcome labels")

    return dict(the_evidence)


def _the_realised_outcome_stream(
    the_records: Sequence[Mapping[str, Any]],
) -> list[str]:
    """**THE ACTUAL ORDERED OUTCOME STREAM FROM THE REALISED RECORDS.****

    **MISSING OR INCOMPLETE OUTCOMES REFUSE THE UNIT BEFORE ANY CHECK RUNS.**
    """
    the_stream: list[str] = []
    for the_index, the_record in enumerate(the_records):
        the_outcome = the_record.get("the_outcome")
        if the_outcome is None or not str(the_outcome).strip():
            raise PreDispatchGateError(
                f"the realised outcome stream is incomplete at trial index "
                f"{the_index}, and the unit must not be dispatched")
        the_stream.append(str(the_outcome))
    return the_stream


def the_dissociation_pre_dispatch_gate(
    the_evidence: Mapping[str, Any],
) -> Dict[str, Any]:
    """**THE D3 GATE: **ALL THREE CHECKS, **IN **ORDER, **AND **THE WHOLE **GATE
    **FAILS **CLOSED.****"""
    the_validated = _validate_evidence(the_evidence)
    the_records = the_validated["the_records"]
    the_generated_mapping = the_validated["the_generated_mapping"]
    the_identity_set = the_validated["the_identity_set"]
    the_expected_trial_count = the_validated["the_expected_trial_count"]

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
    the_evidence: Mapping[str, Any],
) -> Dict[str, Any]:
    """**THE D5 GATE: **PROVENANCE, REALISED CROSS-CLASS COMPARISON AND THE
    PERMUTED-LABEL-STREAM TEST — **ALL MANDATORY.****"""
    the_validated = _validate_evidence(the_evidence)
    the_records = the_validated["the_records"]
    the_cue_magnitudes = the_validated["the_cue_magnitudes"]
    the_derive = the_validated["the_derive"]
    the_permutation = the_validated.get("the_permutation")

    the_reports: Dict[str, Any] = {}
    the_failures: list[str] = []
    # **THE TRUE ORDERED OUTCOME STREAM IS EXTRACTED BEFORE ANY CHECK RUNS, SO A
    # MISSING OR INCOMPLETE REALISED OUTCOME FAILS CLOSED AT THE GATE BOUNDARY.**
    the_outcomes = _the_realised_outcome_stream(the_records)
    # **CAPTURE THE OBSERVED AMPLITUDES BEFORE ANY CHECK RUNS.**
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
    # **THE DERIVATION IS MANDATORY, SO THIS CHECK ALWAYS RUNS.**
    try:
        the_cue = next(iter(the_cue_magnitudes))
        the_reports["the_drive_under_a_permuted_label_stream"] = \
            the_checker.check_drive_under_a_permuted_label_stream(
                the_derive, the_cue, the_cue_magnitudes, the_outcomes,
                the_permutation=the_permutation,
                the_source_values=the_observed,
                the_records=the_records)
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the permuted-label-stream test failed: {the_error}")
        the_reports["the_drive_under_a_permuted_label_stream"] = {
            "the_verdict": "FAIL", "the_failure": str(the_error)}
    except (ValueError, TypeError, KeyError) as the_error:
        # **A REFUSING DERIVATION IS A GATE FAILURE, NOT A TRACEBACK.**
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


def the_misaligned_drive_pre_dispatch_gate(
    the_evidence: Mapping[str, Any],
) -> Dict[str, Any]:
    """**THE MISALIGNED CONTROL's OWN D5 GATE.****

    **IT PROVES THREE THINGS:** the ordinary D5 checker **would refuse** this
    evidence; the control's own checker **accepts** it; and the magnitude remains
    outcome-blind under the permuted label stream. **AN ORDINARY DRIVE CANNOT
    PASS HERE, AND **THIS CONTROL CANNOT PASS AS **AN ORDINARY DRIVE.**
    """
    the_validated = _validate_evidence(the_evidence)
    if the_validated.get("the_control_arm") != THE_MISALIGNED_CONTROL_ARM:
        raise PreDispatchGateError(
            f"the misaligned gate requires the control arm "
            f"{THE_MISALIGNED_CONTROL_ARM!r}")

    the_reports: Dict[str, Any] = {}
    the_failures: list[str] = []
    # **FIRST, THE ORDINARY D5 CHECK MUST REFUSE THIS CONTROL.** **IF IT EVER
    # ACCEPTS IT, THE CONTROL HAS BECOME INDISTINGUISHABLE FROM AN ORDINARY
    # COMPLIANT DRIVE — **AND **THAT IS **A GATE FAILURE, NOT A PASS.**
    try:
        the_ordinary = the_checker.check_drive_provenance(
            the_validated["the_records"], the_validated["the_cue_magnitudes"])
    except the_checker.IndependenceCheckError as the_error:
        the_reports["the_ordinary_d5_check_refuses_this_control"] = {
            "the_verdict": "PASS",
            "the_expected_refusal": str(the_error),
        }
    else:
        the_reports["the_ordinary_d5_check_refuses_this_control"] = {
            "the_verdict": "FAIL", "the_report": the_ordinary}
        the_failures.append(
            "the ordinary D5 checker accepted the misaligned-control evidence, so "
            "the control is not distinguishable from an ordinary compliant drive")
    try:
        the_reports["the_misaligned_drive_provenance"] = \
            the_checker.check_misaligned_drive_provenance(
                the_validated["the_records"], the_validated["the_cue_magnitudes"])
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the misaligned-drive check failed: {the_error}")
        the_reports["the_misaligned_drive_provenance"] = {
            "the_verdict": "FAIL", "the_failure": str(the_error)}
    # **THE PERMUTATION TEST STILL RUNS, WITH THE CONTROL's OWN DERIVATION.**
    the_outcomes = _the_realised_outcome_stream(the_validated["the_records"])
    the_observed: Dict[str, float] = {}
    for the_trial_record in the_validated["the_records"]:
        the_drive = the_trial_record.get("the_drive")
        if isinstance(the_drive, Mapping) and \
                isinstance(the_drive.get("the_source_values"), Mapping):
            the_observed = dict(the_drive["the_source_values"])
            break
    try:
        the_cue = next(iter(the_validated["the_cue_magnitudes"]))
        the_reports["the_drive_under_a_permuted_label_stream"] = \
            the_checker.check_drive_under_a_permuted_label_stream(
                the_validated["the_derive"], the_cue,
                the_validated["the_cue_magnitudes"], the_outcomes,
                the_permutation=the_validated.get("the_permutation"),
                the_source_values=the_observed,
                the_records=the_validated["the_records"])
    except the_checker.IndependenceCheckError as the_error:
        the_failures.append(f"the permuted-label-stream test failed: {the_error}")
        the_reports["the_drive_under_a_permuted_label_stream"] = {
            "the_verdict": "FAIL", "the_failure": str(the_error)}
    except (ValueError, TypeError, KeyError) as the_error:
        the_failures.append(
            f"the permuted-label-stream test could not run because the "
            f"derivation refused the call: {the_error}")
        the_reports["the_drive_under_a_permuted_label_stream"] = {
            "the_verdict": "FAIL", "the_failure": str(the_error)}
    if the_failures:
        raise PreDispatchGateError(
            "the misaligned-drive control's pre-dispatch gate refused the unit and "
            "it must not be dispatched: " + "; ".join(the_failures))
    return {
        "the_gate": "the_misaligned_drive_pre_dispatch_gate",
        "the_verdict": "PASS",
        "the_reports": the_reports,
    }


def the_pre_dispatch_gate(the_evidence: Mapping[str, Any]) -> Dict[str, Any]:
    """**THE WHOLE GATE: **VALIDATE THE COMPLETE OBJECT, THEN RUN D3 AND D5.****

    **THERE ARE NO OPTIONAL ARGUMENTS AND NO CONDITIONAL VERIFICATIONS. **THE
    ONLY ROUTING IS **BETWEEN **THE ORDINARY D5 GATE AND **THE PREREGISTERED
    MISALIGNED CONTROL's OWN GATE — **AND **EITHER WAY, **A D5 GATE RUNS.
    """
    the_validated = _validate_evidence(the_evidence)
    the_control_arm = the_validated.get("the_control_arm")
    if the_control_arm is None:
        the_d5_report = the_drive_pre_dispatch_gate(the_validated)
        the_d5_name = "the_outcome_blind_drive"
    elif the_control_arm == THE_MISALIGNED_CONTROL_ARM:
        the_d5_report = the_misaligned_drive_pre_dispatch_gate(the_validated)
        the_d5_name = "the_misaligned_drive_control"
    else:
        raise PreDispatchGateError(
            f"the control arm {the_control_arm!r} has no declared D5 evidence path")
    the_reports = {
        "the_identity_dissociation": the_dissociation_pre_dispatch_gate(the_validated),
        the_d5_name: the_d5_report,
    }
    return {
        "the_gate": "the_next1_pre_dispatch_gate",
        "the_verdict": "PASS",
        "the_gates_that_ran": sorted(the_reports),
        "the_reports": the_reports,
    }
