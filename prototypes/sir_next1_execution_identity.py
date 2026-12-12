"""NEXT-1 execution identity — the F7 instrumentation.

WHAT THIS IS FOR
================
The SiR-ICE audit established that **none of the 240 executed `cell_run.json`
artefacts records which substrate backend actually ran**. The compiled backend
is proven bitwise identical to the reference, so this does not affect the
science — but it means **no unit can be credited to the faster path**, and the
acceleration's campaign-wide benefit is not demonstrable from the evidence.

**F7 closes that gap prospectively.** This module is the mechanism: it captures
execution identity **at the execution boundary**, from the implementation itself,
and binds it to the artefact that the execution produced.

THE DESIGN RULES, AND WHY EACH EXISTS
======================================
1. **IDENTITY IS READ FROM THE IMPLEMENTATION, NEVER FROM THE CONFIGURATION.**
   A configuration declaration is an intention; this module records what ran.
   The probe is supplied by the implementation, and the record carries BOTH the
   intended backend and the observed one, plus a flag saying whether they agree.
2. **PARTICIPATION MUST BE ATTESTED, NOT ASSUMED.** The implementation reports
   how many dispatches it actually served and a digest of the last dispatch it
   performed. A backend that never ran has no dispatch to attest to, and the
   module REFUSES to produce a record for it.
3. **THE PROBE MUST COME FROM THE IMPLEMENTATION IT DESCRIBES.** The probe
   reports the digest of its own source; that digest must equal the
   implementation digest it claims. A probe lifted from another build is
   rejected.
4. **THE IDENTITY IS BOUND TO THE ARTEFACT.** The record carries the digest of
   the receipts it describes, so the verifier can recompute that digest from the
   artefact and prove the identity belongs to that artefact.
5. **FAIL CLOSED.** If identity cannot be established, the module raises and the
   unit MUST NOT be produced. There is no "unknown backend" record, because an
   unknown backend is exactly the historical defect.

WHAT THIS MODULE DOES NOT DO
============================
It does not read the substrate, run a trial, or decide anything about the
science. It records, validates and binds. The equivalence contracts themselves
are unchanged: **E1 (exact/bitwise) for the Icarus substrate** and **E2
(behavioural plus parameter-hash) for the ALS** — see the NEXT-1
preregistration §4. This module carries the contract name so a record cannot be
read without it.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "sir-next1-execution-identity-v2"

#: The equivalence contract each substrate is held to. **These are the audit's
#: two DIFFERENT contracts and they must not be conflated.**
E1_EXACT_BITWISE = "E1_EXACT_BITWISE"
E2_BEHAVIOURAL_AND_PARAMETER_HASH = "E2_BEHAVIOURAL_AND_PARAMETER_HASH"
EQUIVALENCE_CONTRACTS = (E1_EXACT_BITWISE, E2_BEHAVIOURAL_AND_PARAMETER_HASH)

_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")

REQUIRED_PROBE_KEYS = (
    "the_backend_id",
    "the_implementation_version",
    "the_implementation_commit",
    "the_implementation_digest",
    "the_probe_source_digest",
    "the_dispatch_count",
    "the_last_dispatch_digest",
    "the_participating_modules",
)


class IdentityEstablishmentError(RuntimeError):
    """Raised when execution identity cannot be established.

    **This is the fail-closed path.** A caller that catches this and proceeds to
    write a unit has defeated the purpose of F7, and the verifier will reject
    the unit.
    """


@dataclass(frozen=True)
class ExecutionIdentity:
    """One unit's execution identity, as established at the execution boundary."""

    the_schema: str
    the_backend_id: str
    the_implementation_version: str
    the_implementation_commit: str
    the_implementation_digest: str
    the_probe_source_digest: str
    the_dispatch_count: int
    the_last_dispatch_digest: str
    the_participating_modules: tuple[str, ...]
    the_equivalence_contract: str
    the_config_digest: str
    the_receipt_digest: str
    the_intended_backend_id: str | None
    the_identity_matches_intent: bool
    the_recorded_at_utc: str
    #: **D8: THE PIN RECORD — WHAT WAS LOADED, NOT WHAT WAS INTENDED.**
    #: **IT HAS NO DEFAULT: AN IDENTITY WITHOUT A PIN CANNOT EVEN BE
    #: CONSTRUCTED, WHICH IS STRONGER THAN A RUNTIME CHECK.**
    the_pinned_substrate: Mapping[str, Any]
    the_record_digest: str = field(default="")

    def as_record(self) -> dict[str, Any]:
        """The record as it is written into the artefact.

        **THE RECORD'S OWN DIGEST IS KEPT IN THE BODY**, because it is the field
        the verifier recomputes to detect a post-hoc edit. `compute_record_digest`
        excludes the field when it hashes, so keeping it here is consistent.
        """
        the_body = asdict(self)
        the_body["the_participating_modules"] = list(self.the_participating_modules)
        return the_body


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def digest_of(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def compute_record_digest(body: Mapping[str, Any]) -> str:
    """The digest over the record's own body, excluding the digest field."""
    the_copy = {k: v for k, v in body.items() if k != "the_record_digest"}
    return digest_of(the_copy)


def _require_hex(value: Any, pattern: re.Pattern[str], label: str) -> str:
    if not isinstance(value, str) or not pattern.match(value):
        raise IdentityEstablishmentError(
            f"the execution identity is not established: {label} is not a valid identifier ({value!r})")
    return value


def resolve_execution_identity(
    backend_probe: Callable[[], Mapping[str, Any]],
    *,
    intended_backend_id: str | None = None,
    config_digest: str = "",
    receipt_digest: str = "",
    equivalence_contract: str = E1_EXACT_BITWISE,
    recorded_at_utc: str = "",
    the_pin: Mapping[str, Any],
    the_pin_verification: Mapping[str, Any],
) -> ExecutionIdentity:
    """Establish the identity of the implementation that actually ran.

    `backend_probe` is supplied **by the implementation** and must report the
    implementation's own identity together with participation evidence. It is
    called once, after the execution it describes.

    Raises `IdentityEstablishmentError` — and therefore fails closed — when the
    identity cannot be established.
    """
    if equivalence_contract not in EQUIVALENCE_CONTRACTS:
        raise IdentityEstablishmentError(
            f"the execution identity is not established: unknown equivalence contract {equivalence_contract!r}")
    if not callable(backend_probe):
        raise IdentityEstablishmentError(
            "the execution identity is not established: no backend probe was supplied")
    try:
        the_probe = backend_probe()
    except Exception as the_error:  # noqa: BLE001 - the failure must be contained and explicit
        raise IdentityEstablishmentError(
            f"the execution identity is not established: the backend probe failed ({the_error!r})") from the_error
    if not isinstance(the_probe, Mapping):
        raise IdentityEstablishmentError(
            "the execution identity is not established: the backend probe did not return a mapping")
    missing = [key for key in REQUIRED_PROBE_KEYS if key not in the_probe]
    if missing:
        raise IdentityEstablishmentError(
            "the execution identity is not established: the backend probe omitted "
            + ", ".join(missing))
    backend_id = the_probe["the_backend_id"]
    if not isinstance(backend_id, str) or not backend_id.strip():
        raise IdentityEstablishmentError(
            "the execution identity is not established: the backend id is empty")
    version = the_probe["the_implementation_version"]
    if not isinstance(version, str) or not version.strip():
        raise IdentityEstablishmentError(
            "the execution identity is not established: the implementation version is empty")
    commit = _require_hex(the_probe["the_implementation_commit"], _COMMIT, "the implementation commit")
    implementation_digest = _require_hex(
        the_probe["the_implementation_digest"], _DIGEST, "the implementation digest")
    probe_source_digest = _require_hex(
        the_probe["the_probe_source_digest"], _DIGEST, "the probe source digest")
    if probe_source_digest != implementation_digest:
        raise IdentityEstablishmentError(
            "the execution identity is not established: the probe does not come from the "
            "implementation it describes")
    dispatch_count = the_probe["the_dispatch_count"]
    if not isinstance(dispatch_count, int) or isinstance(dispatch_count, bool) or dispatch_count < 1:
        raise IdentityEstablishmentError(
            "the execution identity is not established: the recorded backend reports no dispatch, "
            "so it did not participate in the execution")
    last_dispatch_digest = _require_hex(
        the_probe["the_last_dispatch_digest"], _DIGEST, "the last dispatch digest")
    modules = the_probe["the_participating_modules"]
    if not isinstance(modules, Sequence) or isinstance(modules, (str, bytes)) or not modules:
        raise IdentityEstablishmentError(
            "the execution identity is not established: no participating module was reported")
    if not receipt_digest:
        raise IdentityEstablishmentError(
            "the execution identity is not established: the record must be bound to the artefact's receipts")
    _require_hex(receipt_digest, _DIGEST, "the receipt digest")

    # **D8: THE PIN IS PART OF THE IDENTITY, AND A PIN MISMATCH IS AN
    # IDENTITY FAILURE.** IF THE SUBSTRATE COULD NOT BE SHOWN TO BE THE PINNED
    # ONE, THEN THE IMPLEMENTATION THAT RAN IS NOT ESTABLISHED - AND THE UNIT
    # IS NOT PRODUCED.
    if the_pin is None or the_pin_verification is None:
        raise IdentityEstablishmentError(
            "the execution identity is not established: the pinned substrate is not established, and an identity "
            "without a pin is not an identity for NEXT-1 - the pin is MANDATORY, not optional")
    try:
        try:
            from sir_next1_substrate_pinning import (
                PinnedSubstrate, PinVerification, SEAL_VALUE,
                assert_verification_is_current, verify_pin_record)
        except ImportError:
            # **THE SIBLING MODULE MUST RESOLVE EVEN WHEN THIS FILE IS LOADED BY
            # PATH** (the manifest builder and the verifier both do that), so its
            # own directory is put on the path and the import is retried. **A
            # GENUINELY MISSING MODULE STILL FAILS CLOSED** - the retry raises,
            # and the outer handler turns it into an identity failure.
            import sys as _sys
            from pathlib import Path as _P
            _here = str(_P(__file__).resolve().parent)
            if _here not in _sys.path:
                _sys.path.insert(0, _here)
            from sir_next1_substrate_pinning import (
                PinnedSubstrate, PinVerification, SEAL_VALUE,
                assert_verification_is_current, verify_pin_record)
        # **THE PIN RECORD's OWN DIGEST — A POST-HOC EDIT OF THE RECORD IS
        # DETECTED.**
        verify_pin_record(the_pin)
        # **THE VERIFICATION EVIDENCE MUST BE **SEALED EVIDENCE PRODUCED BY THE
        # PINNING OPERATION**. **A CALLER-ASSERTED VERDICT IS A CLAIM, NOT
        # EVIDENCE, AND IT IS REFUSED HERE. **THIS IS THE CLOSURE OF THE
        # FABRICATED-VERDICT BYPASS: THE FORMER CODE ACCEPTED ANY MAPPING
        # WHOSE `the_verdict` SAID `PINNED`, WHICH PROVED NOTHING.**
        the_is_sealed = (isinstance(the_pin_verification, PinVerification)
                         or getattr(the_pin_verification, "the_seal", None) == SEAL_VALUE)
        if not the_is_sealed:
            raise IdentityEstablishmentError(
                "the execution identity is not established: the substrate verification evidence is not "
                "sealed evidence produced by the pinning operation - a caller-asserted verdict is a CLAIM, "
                "not evidence, and the identity is refused")
        # **AND THE RESOLVER RE-PERFORMS THE VERIFICATION ITSELF, AGAINST THE
        # PIN RECORD IT WAS GIVEN. **SO EVEN SEALED EVIDENCE CANNOT MAKE THE
        # IDENTITY PASS UNLESS THE SUBSTRATE REALLY IS THE PINNED ONE, AND
        # STALE, INCOMPLETE OR MISMATCHED EVIDENCE IS REFUSED.**
        the_reconstructed = PinnedSubstrate(
            the_name=str(the_pin.get("the_name", "")),
            the_repository=str(the_pin["the_repository"]),
            the_commit=str(the_pin["the_commit"]),
            the_root=str(the_pin["the_root"]),
            the_files={str(k): str(v) for k, v in dict(the_pin["the_files"]).items()},
            the_modules=tuple(str(m) for m in the_pin["the_modules"]))
        assert_verification_is_current(the_reconstructed, the_pin_verification)
    except IdentityEstablishmentError:
        raise
    except ImportError as the_error:
        raise IdentityEstablishmentError(
            "the execution identity is not established: the pinned-substrate record could not be "
            f"verified ({the_error!r})") from the_error
    except Exception as the_error:  # noqa: BLE001 - contained and explicit
        raise IdentityEstablishmentError(
            "the execution identity is not established: the pinned substrate could not be shown to be "
            f"the pinned one ({the_error!r})") from the_error

    the_body = {
        "the_schema": SCHEMA,
        "the_backend_id": backend_id,
        "the_implementation_version": version,
        "the_implementation_commit": commit,
        "the_implementation_digest": implementation_digest,
        "the_probe_source_digest": probe_source_digest,
        "the_dispatch_count": int(dispatch_count),
        "the_last_dispatch_digest": last_dispatch_digest,
        "the_participating_modules": [str(module) for module in modules],
        "the_equivalence_contract": equivalence_contract,
        "the_config_digest": config_digest,
        "the_receipt_digest": receipt_digest,
        "the_intended_backend_id": intended_backend_id,
        "the_identity_matches_intent": (
            intended_backend_id is None or intended_backend_id == backend_id),
        "the_recorded_at_utc": recorded_at_utc,
        "the_pinned_substrate": dict(the_pin) if the_pin is not None else None,
    }
    return ExecutionIdentity(**the_body, the_record_digest=compute_record_digest(the_body))


def verify_execution_identity(
    record: Mapping[str, Any] | ExecutionIdentity,
    *,
    expected_config_digest: str | None = None,
    expected_receipt_digest: str | None = None,
    expected_backend_id: str | None = None,
) -> dict[str, Any]:
    """Verify a recorded identity against the artefact it claims to describe.

    Returns a verdict with the failures listed. **Every check is a check that a
    mutation would break**, so the verifier is a test of the evidence rather
    than a formality.
    """
    the_body = record.as_record() if isinstance(record, ExecutionIdentity) else dict(record)
    failures: list[str] = []

    for key in ("the_schema", "the_backend_id", "the_implementation_version",
                "the_implementation_commit", "the_implementation_digest",
                "the_probe_source_digest", "the_dispatch_count",
                "the_last_dispatch_digest", "the_participating_modules",
                "the_equivalence_contract", "the_config_digest",
                "the_receipt_digest", "the_identity_matches_intent",
                "the_pinned_substrate", "the_record_digest"):
        if key not in the_body:
            failures.append(f"the record is missing {key}")
    if failures:
        return {"the_pass": False, "the_failures": failures, "the_checks": 0}

    if the_body["the_schema"] != SCHEMA:
        failures.append(f"unexpected schema {the_body['the_schema']!r}")
    if the_body["the_equivalence_contract"] not in EQUIVALENCE_CONTRACTS:
        failures.append(f"unknown equivalence contract {the_body['the_equivalence_contract']!r}")
    if not isinstance(the_body["the_dispatch_count"], int) or the_body["the_dispatch_count"] < 1:
        failures.append("the recorded backend reports no dispatch")
    if the_body["the_probe_source_digest"] != the_body["the_implementation_digest"]:
        failures.append("the probe does not come from the implementation it describes")
    if the_body["the_pinned_substrate"] is None:
        failures.append(
            "the record carries no pinned substrate, and a NEXT-1 identity without a pin is not an identity")
    if the_body["the_identity_matches_intent"] is False:
        failures.append(
            f"the executed backend {the_body['the_backend_id']!r} is not the intended backend "
            f"{the_body['the_intended_backend_id']!r}")
    if expected_backend_id is not None and the_body["the_backend_id"] != expected_backend_id:
        failures.append(
            f"the executed backend {the_body['the_backend_id']!r} is not the expected "
            f"{expected_backend_id!r}")
    if expected_config_digest is not None and the_body["the_config_digest"] != expected_config_digest:
        failures.append("the record's config digest does not match the artefact's")
    if expected_receipt_digest is not None and the_body["the_receipt_digest"] != expected_receipt_digest:
        failures.append("the record is not bound to this artefact's receipts")
    for key, pattern, label in (
            ("the_implementation_commit", _COMMIT, "the implementation commit"),
            ("the_implementation_digest", _DIGEST, "the implementation digest"),
            ("the_last_dispatch_digest", _DIGEST, "the last dispatch digest"),
            ("the_receipt_digest", _DIGEST, "the receipt digest")):
        if not isinstance(the_body[key], str) or not pattern.match(the_body[key]):
            failures.append(f"{label} is not a valid identifier")
    if compute_record_digest(the_body) != the_body["the_record_digest"]:
        failures.append("the record's own digest does not match its body")

    the_checks = 11
    return {
        "the_pass": not failures,
        "the_failures": failures,
        "the_checks": the_checks,
        "the_backend_id": the_body.get("the_backend_id"),
        "the_equivalence_contract": the_body.get("the_equivalence_contract"),
    }
