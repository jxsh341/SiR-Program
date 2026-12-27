"""NEXT-1 — the runner: **I1, THE EXECUTION-PATH PIN WIRING, AND I2, THE
LEDGER ANCHOR AT CREATION.**

WHAT THIS IS FOR
================
The technical review of the submitted package required the **actual NEXT-1
runner** to be wired to the pin:

* "Read the substrate pins from the manifest."
* "Create or verify the exact pinned worktrees."
* "Purge previously imported substrate modules."
* "Pass the pinned roots to both parameterisable substrate loaders."
* "Verify the actual loaded modules before dispatch."
* "Fail closed if a live path, shadow module or mismatched file is detected."
* "**Do not modify frozen SiR-ICE bound files merely to carry the pin. Preserve
  the call-site parameterisation approach.**"

**AND, SEPARATELY, THAT A FAILED VERIFICATION PREVENTS UNIT FINALISATION AND
ACCEPTANCE, AND THAT EACH UNIT's IDENTITY AND RECEIPT DIGESTS ARE ANCHORED IN
THE HASH-CHAINED LEDGER **AT CREATION** — **BEFORE THE ARTEFACT IS
FINALISED.**

THE ORDERED SEQUENCE, AND WHY THE ORDER IS THE POINT
=====================================================
**EVERY GATE IS IN FRONT OF THE THING IT GUARDS:**

1. **READ THE PINS FROM THE MANIFEST** — the manifest is the single source, so
   the commit, the root and the digests cannot disagree with one another.
2. **CREATE OR VERIFY THE PINNED WORKTREES** — an existing worktree at the
   wrong commit, or at the right commit with an edit in it, is a hard failure.
3. **PURGE THE PREVIOUSLY IMPORTED SUBSTRATE MODULES** — a cached module is
   invisible to `sys.path` and would silently keep the live implementation.
4. **LOAD BOTH SUBSTRATES THROUGH THE **PARAMETERISABLE** FROZEN LOADERS, WITH
   THE PINNED ROOTS** — **THE PIN IS PASSED AT THE CALL SITE, SO NO BOUND FILE
   IS EDITED AND THE SiR-ICE 48-FILE BINDING IS UNTOUCHED.**
5. **VERIFY THE ACTUAL LOADED MODULES BEFORE THE FIRST DISPATCH** — and the
   verification is re-performed **at the moment of every dispatch**.
6. **DISPATCH** — through the guard, so an unverified substrate cannot run.
7. **ESTABLISH THE IDENTITY** — from the implementation, against the **sealed**
   pin-verification evidence.
8. **ANCHOR THE IDENTITY AND RECEIPT DIGESTS IN THE LEDGER — **AT CREATION,
   **BEFORE THE ARTEFACT IS FINALISED.****
9. **FINALISE** — and the finalisation is refused if the post-execution
   verification failed.

**THIS MODULE RUNS NO EXPERIMENT BY ITSELF.** The unit's dispatch is supplied
by the caller, and the loader calls are supplied by the caller, because the
model shapes and the task parameters are the protocol's business and not this
module's. **WHAT THIS MODULE OWNS IS THE ORDER, THE PINS AND THE GATES.**
"""
from __future__ import annotations

import hashlib
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Sequence

def _the_sibling(the_name: str):
    """**LOAD A SIBLING MODULE FROM THIS DIRECTORY, **ONCE**, UNDER ITS OWN
    CANONICAL NAME.**

    **THE MODULE MAY BE IMPORTED AS A PACKAGE MEMBER **OR** BY FILE PATH — **AND
    IN THE SECOND CASE THE PACKAGE-RELATIVE IMPORT IS UNAVAILABLE.** **THE
    MODULE IS CACHED IN `sys.modules` SO THAT THE TWO PATHS CANNOT PRODUCE TWO
    COPIES OF THE SAME MODULE, **WHICH WOULD GIVE TWO `PinVerification` CLASSES
    AND TWO LEDGER MODULES.**
    """
    import importlib.util
    the_existing = sys.modules.get(the_name)
    if the_existing is not None:
        return the_existing
    the_path = Path(__file__).resolve().parent / f"{the_name}.py"
    the_spec = importlib.util.spec_from_file_location(the_name, the_path)
    if the_spec is None or the_spec.loader is None:
        raise ImportError(f"the sibling module {the_name} could not be loaded from {the_path}")
    the_module = importlib.util.module_from_spec(the_spec)
    sys.modules[the_name] = the_module
    the_spec.loader.exec_module(the_module)
    return the_module


try:  # **THE PACKAGE-RELATIVE IMPORT IS THE NORMAL ONE.**
    from . import sir_next1_substrate_pinning as pinning
    from . import sir_next1_run_ledger as run_ledger
except ImportError:  # **AND THIS IS THE PATH-RELATIVE ONE, FOR A MODULE LOADED BY FILE.**
    pinning = _the_sibling("sir_next1_substrate_pinning")
    run_ledger = _the_sibling("sir_next1_run_ledger")

try:  # **THE GATE CLASS MUST BE THE SAME OBJECT AS **THE PROVIDER's GATE CLASS.**
    from . import sir_next1_independence_gate as independence_gate
except ImportError:  # **AND THIS IS THE PATH-RELATIVE FALLBACK FOR THE SAME REASON.**
    independence_gate = _the_sibling("sir_next1_independence_gate")


class Next1RunnerError(RuntimeError):
    """Raised when a unit cannot be run safely. **This is the fail-closed
    path: a caller that catches it and writes a unit anyway has defeated the
    pin, and the ledger anchor will not exist for that unit.**"""


def the_receipt_digest(the_receipts: Mapping[str, Any]) -> str:
    """**THE DIGEST OF THE UNIT's RECEIPTS — **THE SAME CANONICAL FORM THE
    IDENTITY MODULE AND THE LEDGER USE, SO THE THREE AGREE.**"""
    return hashlib.sha256(
        json.dumps(the_receipts, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


class Next1Runner:
    """**THE NEXT-1 RUNNER: THE PIN WIRING, THE GATES, AND THE LEDGER ANCHOR.**

    **IT IS CONSTRUCTED WITH THE MANIFEST, THE UNIT, AND THE LOADER CALLABLES,
    AND IT OWNS THE ORDER OF THE OPERATIONS — **NOT THE EXPERIMENT ITSELF.**
    """

    def __init__(
        self,
        the_manifest_path: Path,
        the_unit_id: str,
        *,
        the_loaders: Mapping[str, Callable[..., Any]],
        the_loader_arguments: Mapping[str, Mapping[str, Any]] | None = None,
        the_ledger_path: Path | None = None,
        the_substrate_names: Sequence[str] = ("ICARUS", "ALS"),
    ) -> None:
        self.the_manifest_path = Path(the_manifest_path)
        self.the_unit_id = the_unit_id
        self.the_loaders = dict(the_loaders)
        self.the_loader_arguments = {k: dict(v) for k, v in (the_loader_arguments or {}).items()}
        self.the_ledger_path = Path(the_ledger_path) if the_ledger_path is not None \
            else run_ledger.NEXT1_LEDGER
        self.the_substrate_names = tuple(the_substrate_names)
        self.the_pins: tuple[pinning.PinnedSubstrate, ...] = ()
        self.the_data_materialisation: dict[str, Any] | None = None
        self.the_loaded: dict[str, Any] = {}
        self.the_pin_records: dict[str, dict[str, Any]] = {}
        self.the_evidence: dict[str, pinning.PinVerification] = {}

    # ------------------------------------------------------------------ 1, 2, 3

    def prepare(self) -> tuple[pinning.PinnedSubstrate, ...]:
        """**READ THE PINS FROM THE MANIFEST, PREPARE OR VERIFY THE PINNED
        WORKTREES, AND PURGE THE PREVIOUSLY IMPORTED SUBSTRATE MODULES.**

        **THE PINNED ROOT IN THE MANIFEST IS THE ROOT THE WORKTREE MUST BE AT,
        AND A WORKTREE THAT IS MISSING IS CREATED — **SO THE EXECUTION PATH IS
        RECONSTRUCTIBLE FROM THE MANIFEST ALONE.**
        """
        the_pins: list[pinning.PinnedSubstrate] = []
        for the_name in self.the_substrate_names:
            the_pin = pinning.pinned_substrate_from_manifest(self.the_manifest_path, the_name)
            the_root = Path(the_pin.the_root)
            # **THE WORKTREE IS CREATED IF IT IS ABSENT, AND VERIFIED IF IT IS
            # PRESENT — **AND A WORKTREE AT THE WRONG COMMIT, OR AT THE RIGHT
            # COMMIT WITH AN EDIT IN IT, IS A HARD FAILURE.**
            pinning.prepare_pinned_worktree(
                Path(the_pin.the_repository), the_pin.the_commit, the_root)
            if the_pin.the_name == "ICARUS":
                # **THE RUN-007 SNAPSHOT IS GITIGNORED IN THE ICARUS
                # REPOSITORY, SO A WORKTREE CANNOT CARRY IT. **WHEN THE PIN
                # DECLARES A DATA CHECKSUM MANIFEST, THE MATERIALISATION COPIES
                # THE DATA FROM THE LIVE TREE - READ-ONLY TOWARD THE LIVE TREE -
                # AND VERIFIES EVERY BYTE AGAINST THAT PINNED MANIFEST. **A
                # MISSING SOURCE, A DIGEST MISMATCH OR A SHORT COPY IS A HARD
                # FAILURE, **BEFORE** ANY UNIT EXISTS. **A PIN THAT DECLARES NO
                # DATA MANIFEST SKIPS THE STEP, RECORDED - WHICH IS WHAT THE
                # TEST FIXTURES' TEMPORARY PINS DO.**
                try:
                    pinning.blob_sha256(Path(the_pin.the_repository),
                                        the_pin.the_commit,
                                        pinning.ICARUS_RUN007_DATA_CHECKSUM)
                except pinning.SubstratePinningError:
                    self.the_data_materialisation = {
                        "the_status": "skipped - the pinned commit declares no "
                                      "data checksum manifest"}
                else:
                    self.the_data_materialisation = pinning.materialise_pinned_data(
                        the_pin, pinning.ICARUS_RUN007_DATA_CHECKSUM,
                        Path(the_pin.the_repository))
            the_pins.append(the_pin)
        self.the_pins = tuple(the_pins)
        for the_pin in self.the_pins:
            pinning.purge_substrate_modules(the_pin.the_modules)
        return self.the_pins

    # ------------------------------------------------------------------ 4, 5, 6

    @contextmanager
    def the_pinned_execution(self) -> Iterator[pinning.PinnedExecution]:
        """**THE PINNED EXECUTION CONTEXT: THE PINNED ROOTS ON `sys.path`, THE
        MODULES PURGED, AND THE PRE-DISPATCH VERIFICATION ENFORCED.**"""
        if not self.the_pins:
            self.prepare()
        with pinning.run_with_pinned_substrate(self.the_pins) as the_execution:
            self.the_load_substrates(the_execution)
            the_execution.verify_before_dispatch()
            self.the_evidence = dict(the_execution.the_pre_dispatch_evidence)
            for the_pin in self.the_pins:
                self.the_pin_records[the_pin.the_name] = pinning.pin_record(
                    the_pin, pinning.verify_pinned_modules(the_pin))
            yield the_execution

    def the_load_substrates(self, the_execution: pinning.PinnedExecution) -> dict[str, Any]:
        """**LOAD BOTH SUBSTRATES THROUGH THE **PARAMETERISABLE** FROZEN LOADERS,
        WITH THE PINNED ROOTS PASSED AT THE CALL SITE.**

        **THIS IS THE WHOLE OF I1's "PASS THE PINNED ROOTS TO BOTH
        PARAMETERISABLE SUBSTRATE LOADERS", AND IT IS WHY **NO BOUND FILE IS
        EDITED** — **THE PINNED ROOT IS AN ARGUMENT TO A LOADER THAT ALREADY
        ACCEPTS ONE.**
        """
        for the_pin in self.the_pins:
            the_loader = self.the_loaders.get(the_pin.the_name)
            if the_loader is None:
                raise Next1RunnerError(
                    f"no loader was supplied for the {the_pin.the_name} substrate, so it cannot be "
                    f"loaded from the pinned root")
            the_arguments = dict(self.the_loader_arguments.get(the_pin.the_name, {}))
            the_arguments.update(pinning.pinned_loader_kwargs(the_pin))
            self.the_loaded[the_pin.the_name] = the_loader(**the_arguments)
        return self.the_loaded

    # ------------------------------------------------------------------ 7, 8, 9

    def run_unit(
        self,
        the_dispatch: Callable[[], Any],
        the_backend_probe: Callable[[], Mapping[str, Any]],
        *,
        the_receipts: Mapping[str, Any],
        the_independence_evidence: Callable[[Any], Mapping[str, Any]],
        the_trusted_capture: Any,
        the_config_digest: str = "",
        the_recorded_at_utc: str = "",
        the_intended_backend_id: str | None = None,
        the_equivalence_contract: str = "E1_EXACT_BITWISE",
        the_finaliser: Callable[[Mapping[str, Any]], Any] | None = None,
    ) -> dict[str, Any]:
        """**RUN ONE UNIT, IN THE ORDERED SEQUENCE, WITH EVERY GATE IN FRONT OF
        THE THING IT GUARDS.**

        **THE ARTEFACT IS FINALISED **ONLY** AFTER THE POST-EXECUTION
        VERIFICATION HAS PASSED, **AND THE LEDGER ANCHOR IS WRITTEN **BEFORE**
        THE ARTEFACT IS FINALISED** — **SO A UNIT THAT FAILS ITS FINAL
        VERIFICATION HAS AN ANCHOR BUT NO ARTEFACT, RATHER THAN AN ARTEFACT WITH
        NO ANCHOR.**
        """
        identity_module = _the_sibling("sir_next1_execution_identity")

        with self.the_pinned_execution() as the_execution:
            # **THE ACCEPTED D3/D5 GATE IS MANDATORY AND RUNS IMMEDIATELY BEFORE
            # DISPATCH. A missing evidence object is a call error; an invalid one
            # becomes Next1RunnerError. Neither path can reach the dispatch callable.

            # **THE CAPABILITY BOUNDARY COMES FIRST. **THE PROVIDER GETS **A
            # CONTEXT THAT CAN REQUEST **A CAPTURE, **NOT **AN AUTHORITY THAT CAN
            # ATTEST ARBITRARY CONTENT. **THE RUNNER BINDS **ONE TRUSTED
            # ACQUISITION COMPLETION PATH TO **THE GATEWAY; **ONLY **THAT PATH's
            # RETURN VALUE IS ATTESTED.
            if not callable(the_independence_evidence):
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} requires a capture-provider callable "
                    f"that receives the runner's capture context; a caller-supplied "
                    f"mapping with a self-computed digest is not proof that the "
                    f"evidence came from this unit's acquisition")
            if not isinstance(
                    the_trusted_capture,
                    independence_gate.Next1TrustedAcquisitionSource):
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} requires a "
                    f"Next1TrustedAcquisitionSource, not a caller-supplied callable: "
                    f"a fabricated trusted path would let the caller attest evidence "
                    f"that never came from this unit's acquisition")
            if not the_trusted_capture.the_issuer_mac_is_valid():
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} refused a forged trusted acquisition "
                    f"source: the source was not issued by the harness's trusted "
                    f"acquisition path")
            if not the_config_digest:
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} has no configuration digest, so the "
                    f"evidence cannot be bound to the configured unit")
            the_capture_gateway = independence_gate.Next1CaptureGateway(
                self.the_unit_id, the_config_digest)
            try:
                the_capture_gateway.the_bind_trusted_capture(the_trusted_capture)
            except (TypeError, RuntimeError) as the_error:
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} could not bind its trusted acquisition "
                    f"completion path: {the_error}") from the_error
            the_capture_context = the_capture_gateway.the_capture_context()
            try:
                the_independence_evidence = the_independence_evidence(
                    the_capture_context)
            except independence_gate.Next1CaptureAttestationRefused as the_error:
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} refused an attempt to attest evidence "
                    f"outside the trusted acquisition completion path: {the_error}"
                ) from the_error
            except Exception as the_error:
                raise Next1RunnerError(
                    f"the acquisition capture did not produce attested evidence for "
                    f"unit {self.the_unit_id!r}: {the_error}") from the_error
            if not isinstance(the_independence_evidence, Mapping):
                raise Next1RunnerError(
                    f"the capture provider for unit {self.the_unit_id!r} did not "
                    f"return the realised evidence mapping")
            try:
                the_capture_gateway.verify_origin(the_independence_evidence)
            except ValueError as the_error:
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} refused evidence whose origin was not "
                    f"produced by this unit's trusted acquisition completion path: "
                    f"{the_error}") from the_error
            the_binding = the_independence_evidence.get("the_binding")
            if not isinstance(the_binding, Mapping):
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} has no realised-evidence binding, so "
                    f"the runner cannot establish that the evidence came from this "
                    f"unit's acquisition capture")
            if the_binding.get("the_unit_id") != self.the_unit_id:
                raise Next1RunnerError(
                    f"the evidence is bound to unit {the_binding.get('the_unit_id')!r}, "
                    f"not to {self.the_unit_id!r}")
            if not the_config_digest:
                raise Next1RunnerError(
                    f"unit {self.the_unit_id!r} has no configuration digest, so the "
                    f"evidence cannot be bound to the configured unit")
            if the_binding.get("the_config_digest") != the_config_digest:
                raise Next1RunnerError(
                    f"the evidence is bound to configuration "
                    f"{the_binding.get('the_config_digest')!r}, not to "
                    f"{the_config_digest!r}")
            the_capture_digest = \
                independence_gate.the_realised_evidence_capture_digest(
                    the_independence_evidence)
            if the_binding.get("the_capture_digest") != the_capture_digest:
                raise Next1RunnerError(
                    f"the evidence binding's capture digest does not match unit "
                    f"{self.the_unit_id!r}'s evidence")

            try:
                self.the_independence_gate_report = (
                    independence_gate.the_pre_dispatch_gate(the_independence_evidence))
            except independence_gate.PreDispatchGateError as the_error:
                raise Next1RunnerError(
                    f"the D3/D5 pre-dispatch gate refused unit {self.the_unit_id!r}: "
                    f"{the_error}") from the_error
            # **6. THE DISPATCH — **THROUGH THE GUARD, WHICH RE-VERIFIES AT THE
            # **MOMENT** OF THE CALL.**
            the_execution.dispatch(the_dispatch)
            # **7. THE IDENTITY — **FROM THE IMPLEMENTATION, AGAINST THE SEALED
            # **EVIDENCE OF THE REAL VERIFICATION OPERATION.**
            the_digest = the_receipt_digest_of(the_receipts)
            the_pin = self.the_pin_records.get(self.the_substrate_names[0])
            if the_pin is None:
                raise Next1RunnerError("the pin record was not established, so no identity can be")
            the_evidence = self.the_evidence.get(self.the_substrate_names[0])
            if the_evidence is None:
                raise Next1RunnerError(
                    "the substrate was not verified before the dispatch, so no identity can be")
            the_identity = identity_module.resolve_execution_identity(
                the_backend_probe,
                intended_backend_id=the_intended_backend_id,
                config_digest=the_config_digest,
                receipt_digest=the_digest,
                equivalence_contract=the_equivalence_contract,
                recorded_at_utc=the_recorded_at_utc,
                the_pin=the_pin,
                the_pin_verification=the_evidence,
            )
            the_record = the_identity.as_record()
            # **8. THE LEDGER ANCHOR — **AT CREATION, **BEFORE** THE ARTEFACT IS
            # **FINALISED.****
            run_ledger.anchor_unit(
                self.the_unit_id,
                the_identity.the_record_digest,
                the_digest,
                the_ledger_path=self.the_ledger_path,
                the_pin_record_digest=the_pin.get("the_record_digest", ""),
                the_extra={"the_receipts_digest": the_digest},
            )
            # **9. THE FINALISATION — **REFUSED IF THE POST-EXECUTION VERIFICATION
            # **FAILED.**
            the_outcome: dict[str, Any] = {
                "the_identity": the_record,
                "the_receipt_digest": the_digest,
                "the_independence_gate": self.the_independence_gate_report,
            }
            if the_finaliser is not None:
                the_outcome["the_artefact"] = the_execution.finalise(
                    lambda: the_finaliser(the_outcome))
            else:
                the_execution.verify_after_execution()
            return the_outcome


def the_receipt_digest_of(the_receipts: Mapping[str, Any]) -> str:
    """**THE RECEIPTS' DIGEST — **A NAMED ALIAS, SO THE RUNNER AND THE TESTS
    CALL THE SAME FUNCTION.**"""
    return the_receipt_digest(the_receipts)
