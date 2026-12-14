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

import hashlib
import hmac
import json
import secrets
import sys
from collections.abc import Mapping, Sequence
from typing import Any, Callable, Dict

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

#: **THE ORIGIN ATTESTATION's SCHEMA. **A CONTENT DIGEST SAYS **WHAT** THE
#: EVIDENCE IS; **ONLY **THE CAPTURE AUTHORITY's HMAC SAYS **WHERE IT CAME FROM.**
THE_REALISED_EVIDENCE_ORIGIN_SCHEMA = "sir-next1-realised-evidence-origin-v1"


#: **THE ONLY QUALIFIED CALL SITE THAT MAY ISSUE **A TRUSTED ACQUISITION SOURCE.**
#: **THIS IS **THE CONSTRUCTION BOUNDARY: **A DIRECT `Next1TrustedAcquisitionSource(...)`
#: CALL CREATES **AN UNISSUED OBJECT, AND **THE RUNNER REFUSES **AN UNISSUED SOURCE.
THE_TRUSTED_SOURCE_ISSUER_QUALNAME = "Harness.next1_trusted_capture"

#: **THE MODULE-PRIVATE ISSUANCE SECRET. **IT NEVER LEAVES **THIS MODULE.
_THE_TRUSTED_SOURCE_ISSUER_SECRET = secrets.token_bytes(32)


class Next1TrustedSourceRefused(RuntimeError):
    """**THE RUNNER REFUSED **A SOURCE THAT **THE HARNESS DID NOT ISSUE.****"""


class Next1CaptureAttestationRefused(RuntimeError):
    """**A CAPTURE CONTEXT CANNOT ATTEST ARBITRARY CONTENT.****

    **THIS IS **THE CAPABILITY BOUNDARY: **ONLY **A TRUSTED ACQUISITION
    COMPLETION PATH MAY PRODUCE ATTESTED EVIDENCE.**
    """


class Next1CaptureContext:
    """**THE ONLY CAPABILITY **A PROVIDER RECEIVES.****

    **IT CAN REQUEST **A CAPTURE FROM **THE RUNNER-BOUND TRUSTED ACQUISITION
    PATH. **IT CANNOT ATTEST **A MAPPING, **AND **IT DOES NOT HAVE **THE
    AUTHORITY's SECRET OR **ATTESTATION METHOD.
    """

    def __init__(self, the_gateway: "Next1CaptureGateway") -> None:
        self._Next1CaptureContext__the_gateway = the_gateway

    @property
    def the_unit_id(self) -> str:
        return self.__the_gateway.the_unit_id

    @property
    def the_config_digest(self) -> str:
        return self.__the_gateway.the_config_digest

    @property
    def the_capture_id(self) -> str:
        return self.__the_gateway.the_capture_id

    def the_request_capture(self, the_spec: Mapping[str, Any]) -> Dict[str, Any]:
        """**ASK **THE TRUSTED ACQUISITION PATH TO PERFORM **ONE CAPTURE.****

        **THE PROVIDER SUPPLIES **A SPEC, **NOT EVIDENCE. **THE BOUND TRUSTED
        ACQUISITION PERFORMS **THE CAPTURE AND **THE GATEWAY ATTESTS **WHAT THAT
        PATH RETURNED.
        """
        return self.__the_gateway._the_completed_capture(self, the_spec)

    def the_attest_evidence(self, the_evidence: Mapping[str, Any]) -> Dict[str, Any]:
        """**ALWAYS REFUSE: **THIS CONTEXT HAS NO ATTESTATION CAPABILITY.****"""
        raise Next1CaptureAttestationRefused(
            "the capture context cannot attest arbitrary mappings; return "
            "the_request_capture(...) from the trusted acquisition path instead")


class Next1CaptureAuthority:
    """**THE RUNNER's ONE-TIME AUTHORITY TO ATTEST **A REAL CAPTURE.****

    **THE RUNNER CREATES **THIS OBJECT INSIDE **A `Next1CaptureGateway`. **THE
    GATEWAY — **NOT **A PROVIDER — INVOKES **THE BOUND TRUSTED ACQUISITION
    COMPLETION PATH AND ASKS **THIS AUTHORITY TO SIGN **WHAT THAT PATH RETURNED.
    **THE SECRET IS NEVER WRITTEN INTO **THE EVIDENCE OR **THE ARTEFACT.**

    **A CALLER CAN COPY **THE EVIDENCE AND RECOMPUTE **ITS CONTENT DIGEST. **IT
    CANNOT RECOMPUTE **THE ORIGIN HMAC WITHOUT **THE CAPTURE AUTHORITY.**
    """

    def __init__(self, the_unit_id: str, the_config_digest: str) -> None:
        import hashlib
        import secrets

        if not the_unit_id or not the_config_digest:
            raise ValueError(
                "a capture authority requires the unit id and configuration digest")
        self.the_unit_id = str(the_unit_id)
        self.the_config_digest = str(the_config_digest)
        self._the_secret = secrets.token_bytes(32)
        self.the_capture_id = hashlib.sha256(
            self._the_secret + self.the_unit_id.encode("utf-8") +
            self.the_config_digest.encode("utf-8")).hexdigest()

    def the_attested_evidence(
            self, the_evidence: Mapping[str, Any]) -> Dict[str, Any]:
        """**ATTEST **ONE CAPTURED EVIDENCE OBJECT FOR **THIS UNIT.****"""
        import copy
        import hashlib
        import hmac
        import json

        if not isinstance(the_evidence, Mapping):
            raise TypeError("the capture authority can attest only a mapping")
        the_evidence = copy.deepcopy(dict(the_evidence))
        the_declared_unit = the_evidence.get("the_unit_id")
        if the_declared_unit is not None and str(the_declared_unit) != self.the_unit_id:
            raise ValueError(
                f"the capture is for unit {the_declared_unit!r}, but the authority "
                f"was issued to {self.the_unit_id!r}")
        the_evidence["the_unit_id"] = self.the_unit_id
        the_binding = dict(the_evidence.get("the_binding") or {})
        the_declared_config = the_binding.get("the_config_digest")
        if the_declared_config is not None and \
                str(the_declared_config) != self.the_config_digest:
            raise ValueError(
                f"the capture is bound to configuration {the_declared_config!r}, but "
                f"the authority was issued for {self.the_config_digest!r}")
        the_binding["the_schema"] = THE_REALISED_EVIDENCE_BINDING_SCHEMA
        the_binding["the_unit_id"] = self.the_unit_id
        the_binding["the_config_digest"] = self.the_config_digest
        the_capture_digest = the_realised_evidence_capture_digest(the_evidence)
        the_binding["the_capture_digest"] = the_capture_digest
        the_origin_payload = json.dumps({
            "the_schema": THE_REALISED_EVIDENCE_ORIGIN_SCHEMA,
            "the_unit_id": self.the_unit_id,
            "the_config_digest": self.the_config_digest,
            "the_capture_id": self.the_capture_id,
            "the_capture_digest": the_capture_digest,
        }, sort_keys=True, separators=(",", ":")).encode("utf-8")
        the_binding["the_origin"] = {
            "the_schema": THE_REALISED_EVIDENCE_ORIGIN_SCHEMA,
            "the_capture_id": self.the_capture_id,
            "the_origin_mac": hmac.new(
                self._the_secret, the_origin_payload, hashlib.sha256).hexdigest(),
        }
        the_evidence["the_binding"] = the_binding
        return the_evidence

    def verify_origin(self, the_evidence: Mapping[str, Any]) -> None:
        """**VERIFY **THE ORIGIN HMAC AGAINST **THIS AUTHORITY, OR REFUSE.****"""
        import hashlib
        import hmac
        import json

        the_binding = the_evidence.get("the_binding") if isinstance(
            the_evidence, Mapping) else None
        the_origin = the_binding.get("the_origin") if isinstance(
            the_binding, Mapping) else None
        if not isinstance(the_origin, Mapping):
            raise ValueError(
                "the evidence carries no origin attestation, so the runner cannot "
                "establish that it came from this unit's capture")
        if the_origin.get("the_schema") != THE_REALISED_EVIDENCE_ORIGIN_SCHEMA:
            raise ValueError(
                f"the origin attestation's schema is not "
                f"{THE_REALISED_EVIDENCE_ORIGIN_SCHEMA!r}")
        if the_origin.get("the_capture_id") != self.the_capture_id:
            raise ValueError(
                "the origin attestation names another capture, not this unit's "
                "runner-issued capture")
        the_origin_payload = json.dumps({
            "the_schema": THE_REALISED_EVIDENCE_ORIGIN_SCHEMA,
            "the_unit_id": self.the_unit_id,
            "the_config_digest": self.the_config_digest,
            "the_capture_id": self.the_capture_id,
            "the_capture_digest": the_realised_evidence_capture_digest(the_evidence),
        }, sort_keys=True, separators=(",", ":")).encode("utf-8")
        the_expected = hmac.new(
            self._the_secret, the_origin_payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(str(the_origin.get("the_origin_mac")), the_expected):
            raise ValueError(
                "the origin attestation does not verify against this unit's "
                "runner-issued capture authority")


class Next1TrustedAcquisitionSource:
    """**THE ONLY KIND OF OBJECT **THE RUNNER WILL BIND AS ITS TRUSTED PATH.****

    **THIS IS **NOT **A CALLABLE HANDED IN BY **THE CALLER. **IT IS **A STRUCTURED
    ACQUISITION SOURCE WITH **ONE FIXED METHOD. **THE RUNNER NEVER INVOKES **THE
    UNDERLYING CAPTURE CLOSURE DIRECTLY AND **DOES NOT ACCEPT **A BARE FUNCTION,
    LAMBDA OR METHOD AS **THE TRUSTED PATH.

    **THE CONSTRUCTION BOUNDARY IS **THE HARNESS's `next1_trusted_capture`. **A
    DIRECT CONSTRUCTOR CALL CREATES **AN UNISSUED OBJECT, AND **THE RUNNER
    REFUSES **AN OBJECT WITHOUT **A VALID ISSUANCE MAC.
    """

    def __init__(self, the_source: Any,
                 the_capture: Callable[[Next1CaptureContext, Mapping[str, Any]],
                                        Mapping[str, Any]], *,
                 the_issuer_mac: str | None = None) -> None:
        if not callable(the_capture):
            raise TypeError(
                "the trusted acquisition source's internal capture must be callable")
        self.the_source = the_source
        self.__the_capture = the_capture
        self.__the_issuer_mac = the_issuer_mac

    @property
    def the_issuer_mac(self) -> str | None:
        """**THE HARNESS's ISSUANCE MAC, **OR `None` FOR **A FORGED SOURCE.****"""
        return self.__the_issuer_mac

    @classmethod
    def _the_issued_source(cls, the_source: Any,
                           the_capture: Callable[[Next1CaptureContext, Mapping[str, Any]],
                                                   Mapping[str, Any]]
                           ) -> "Next1TrustedAcquisitionSource":
        """**ISSUE **A SOURCE, **ONLY FROM **THE HARNESS's OWN `next1_trusted_capture`.**

        **THE ISSUANCE BOUNDARY IS **THE ACTUAL METHOD OBJECT, NOT **ITS NAME:
        **THE CALLING FRAME MUST BE **THE REAL `Harness.next1_trusted_capture`
        CODE OBJECT, **AND **THE SOURCE MUST BE **AN INSTANCE OF **THE REAL
        HARNESS CLASS. **AN UNRELATED CLASS THAT COPIES **THE NAME CANNOT PASS.
        """
        from prototypes import sir_ice_harness as harness
        the_caller = sys._getframe(1)
        the_real_method = harness.Harness.next1_trusted_capture
        if the_caller.f_code is not the_real_method.__code__:
            raise Next1TrustedSourceRefused(
                "a trusted acquisition source may be issued only by the harness's "
                f"own {THE_TRUSTED_SOURCE_ISSUER_QUALNAME!r}, not by "
                f"{getattr(the_caller.f_code, 'co_qualname', the_caller.f_code.co_name)!r}")
        if type(the_source) is not harness.Harness:
            raise Next1TrustedSourceRefused(
                "the trusted acquisition source must be issued by an exact "
                f"{type(harness.Harness).__module__}.{harness.Harness.__qualname__} "
                "instance, not by a subclass that can override its acquisition "
                "completion path")
        # **AN EXACT INSTANCE IS STILL **NOT ENOUGH IF **THE ACQUISITION METHOD IS
        # SHADOWED ON **THE INSTANCE ITSELF. **THE TRUSTED PATH MUST USE **THE
        # CLASS's OWN IMPLEMENTATION, **NOT **A REPLACED INSTANCE ATTRIBUTE.
        # **THIS IS **NOT **A GENERAL IN-PROCESS SECURITY BOUNDARY: **IT DOES NOT
        # DEFEND AGAINST **A PROCESS THAT CAN MONKEYPATCH **THE HARNESS CLASS ITSELF.
        for the_method_name in ("capture_next1_independence_evidence",
                                "next1_independence_capture_spec"):
            if the_method_name in vars(the_source):
                raise Next1TrustedSourceRefused(
                    f"the trusted acquisition source's {the_method_name!r} must be "
                    "the Harness class implementation, not an instance-level "
                    "shadowing of the acquisition path")
        the_payload = json.dumps({
            "the_source_identity": cls._the_source_identity(the_source),
            "the_capture_identity": cls._the_capture_identity(the_capture),
        }, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return cls(the_source, the_capture, the_issuer_mac=hmac.new(
            _THE_TRUSTED_SOURCE_ISSUER_SECRET, the_payload,
            hashlib.sha256).hexdigest())

    def the_issuer_mac_is_valid(self) -> bool:
        """**TRUE ONLY WHEN **THE HARNESS's ISSUANCE MAC VERIFIES.****"""
        if not self.__the_issuer_mac:
            return False
        the_payload = json.dumps({
            "the_source_identity": self._the_source_identity(self.the_source),
            "the_capture_identity": self._the_capture_identity(self.__the_capture),
        }, sort_keys=True, separators=(",", ":")).encode("utf-8")
        the_expected = hmac.new(
            _THE_TRUSTED_SOURCE_ISSUER_SECRET, the_payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(str(self.__the_issuer_mac), the_expected)

    @staticmethod
    def _the_source_identity(the_source: Any) -> str:
        """**THE SOURCE OBJECT's IDENTITY, **NOT EVIDENCE.****"""
        if the_source is None:
            return "<no-source>"
        return ".".join(filter(None, (
            getattr(type(the_source), "__module__", ""),
            getattr(type(the_source), "__qualname__",
                    getattr(type(the_source), "__name__", "")),
        ))) or "<unnamed-source>"

    @staticmethod
    def _the_capture_identity(the_capture: Any) -> str:
        """**A SOURCE-LEVEL IDENTITY FOR **THE UNDERLYING CAPTURE, **NOT EVIDENCE.****"""
        return ".".join(filter(None, (
            getattr(the_capture, "__module__", ""),
            getattr(the_capture, "__qualname__", getattr(the_capture, "__name__", "")),
        ))) or "<unnamed-capture>"

    @property
    def the_capture_identity(self) -> str:
        """**A SOURCE-LEVEL IDENTITY FOR **THE UNDERLYING CAPTURE, **NOT EVIDENCE.****"""
        return self._the_capture_identity(self.__the_capture)

    def the_capture_evidence(self, the_context: Next1CaptureContext,
                             the_spec: Mapping[str, Any]) -> Mapping[str, Any]:
        """**THE FIXED METHOD **THE RUNNER CALLS. **IT RETURNS **THE RAW EVIDENCE.****"""
        the_evidence = self.__the_capture(the_context, the_spec)
        if not isinstance(the_evidence, Mapping):
            raise TypeError(
                "the trusted acquisition source did not return a realised evidence mapping")
        return the_evidence


class Next1CaptureGateway:
    """**THE RUNNER's OWN CAPABILITY BOUNDARY.****

    **THE RUNNER BINDS **ONE TRUSTED ACQUISITION COMPLETION PATH TO **THIS
    GATEWAY. **A PROVIDER RECEIVES **ONLY `Next1CaptureContext`. **IT CAN ASK
    THAT PATH TO PERFORM **A CAPTURE, **BUT IT CANNOT ASK **THE GATEWAY OR **THE
    AUTHORITY TO ATTEST **AN ARBITRARY MAPPING.
    """

    def __init__(self, the_unit_id: str, the_config_digest: str) -> None:
        self.__the_authority = Next1CaptureAuthority(
            the_unit_id, the_config_digest)
        self.__the_trusted_capture: Any = None

    @property
    def the_unit_id(self) -> str:
        return self.__the_authority.the_unit_id

    @property
    def the_config_digest(self) -> str:
        return self.__the_authority.the_config_digest

    @property
    def the_capture_id(self) -> str:
        return self.__the_authority.the_capture_id

    def the_bind_trusted_capture(
            self, the_trusted_capture: Next1TrustedAcquisitionSource) -> None:
        """**BIND **ONE STRUCTURED TRUSTED ACQUISITION SOURCE, **ONCE.****

        **THIS METHOD IS FOR **THE RUNNER's OWN WIRING, **NOT FOR **THE PROVIDER,
        AND **IT NEVER ACCEPTS **A BARE CALLER-SUPPLIED CALLABLE.
        """
        if self.__the_trusted_capture is not None:
            raise RuntimeError(
                "a capture gateway's trusted acquisition path is already bound")
        if not isinstance(the_trusted_capture, Next1TrustedAcquisitionSource):
            raise TypeError(
                "the trusted acquisition completion path must be a "
                "Next1TrustedAcquisitionSource, not an arbitrary callable")
        self.__the_trusted_capture = the_trusted_capture

    def the_capture_context(self) -> Next1CaptureContext:
        """**THE ONLY OBJECT HANDED TO **A CAPTURE PROVIDER.****"""
        return Next1CaptureContext(self)

    def _the_completed_capture(
            self, the_context: Next1CaptureContext,
            the_spec: Mapping[str, Any]) -> Dict[str, Any]:
        """**RUN **THE BOUND TRUSTED PATH, THEN ATTEST **WHAT IT RETURNED.****

        **THE PROVIDER CANNOT CALL **THIS METHOD THROUGH **THE CONTEXT; **THE
        CONTEXT EXPOSES ONLY `the_request_capture`.
        """
        the_trusted_capture = self.__the_trusted_capture
        if the_trusted_capture is None:
            raise RuntimeError(
                "the runner has not bound a trusted acquisition completion path")
        if not isinstance(the_spec, Mapping):
            raise TypeError("the capture spec must be a mapping")
        the_evidence = the_trusted_capture.the_capture_evidence(
            the_context, the_spec)
        if not isinstance(the_evidence, Mapping):
            raise TypeError(
                "the trusted acquisition completion path did not return a mapping")
        return self.__the_authority.the_attested_evidence(the_evidence)

    def verify_origin(self, the_evidence: Mapping[str, Any]) -> None:
        """**VERIFY **THE ORIGIN HMAC WITHOUT EXPOSING **THE AUTHORITY.****"""
        self.__the_authority.verify_origin(the_evidence)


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
