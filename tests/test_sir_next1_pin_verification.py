"""Tests for the NEXT-1 pin verification — **the bypasses the technical review
named, each turned into a test.**

WHAT THIS FILE IS FOR
=====================
A source-level technical review of the submitted NEXT-1 package returned it for
revision with three critical findings about the pin, and the review's evidence
was specific:

1. **THE FABRICATED PIN-VERDICT BYPASS.** `resolve_execution_identity()`
   accepted a caller-supplied `the_pin_verification` mapping whenever its
   `the_verdict` said `PINNED`. **Recomputing the pin record's own digest does
   not establish that the loaded modules were verified** — and the package
   verifier itself supplied a synthetic pin record and a fabricated `PINNED`
   verdict, which demonstrated nothing about the mechanism.
2. **THE VERIFICATION RAN AFTER THE EXPERIMENT.** The pin context managers
   performed their verification in `finally` blocks, so a failure could not
   prevent the dispatch.
3. **THE SCHEMA ALLOWED A NULL PIN.** The runtime resolver required a pin while
   the bound schema permitted `null` and did not require the property.

**EVERY ONE OF THOSE IS NOW A TEST HERE.** **A BYPASS THAT IS NOT TESTED IS A
BYPASS THAT IS STILL OPEN**, so each test attacks the mechanism rather than
admiring it.

**THE FIXTURE IS GENUINE.** Every test below uses **a real git repository, a
real worktree at a real commit, a real imported module and the real
verification operation** — created by
`prototypes/sir_next1_substrate_pinning.make_temporary_pinned_substrate`. **No
substrate is run, no experiment is executed, and nothing outside the temporary
directory is touched.**
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes import sir_next1_execution_identity as identity_mod  # noqa: E402
from prototypes import sir_next1_substrate_pinning as pinning  # noqa: E402

THE_RECEIPT_DIGEST = "d" * 64
THE_CONFIG_DIGEST = "e" * 64
THE_COMMIT = "a" * 40
THE_IMPLEMENTATION_DIGEST = "b" * 64

#: **THE PACKAGE NAME IS UNIQUE PER FILE, SO NO OTHER MODULE UNDER A PINNED
#: TOP-LEVEL NAME CAN BE LOADED AND TURN THE SHADOW CHECK INTO A FALSE
#: POSITIVE.**
THE_PACKAGE = "the_bypass_pinned_package"
THE_MODULE = "the_bypass_module"

_THE_STATE: dict = {}


def the_genuine_pin():
    """**THE GENUINE PINNED SUBSTRATE: A REAL REPOSITORY, A REAL WORKTREE, A
    REAL COMMIT, A REAL IMPORT.**"""
    if "the_pin" not in _THE_STATE:
        the_pin, the_worktree = pinning.make_temporary_pinned_substrate(
            the_package_name=THE_PACKAGE,
            the_module_name=THE_MODULE,
            the_body="THE_VALUE = 1\n")
        _THE_STATE["the_pin"] = the_pin
        _THE_STATE["the_worktree"] = the_worktree
    return _THE_STATE["the_pin"]


@pytest.fixture(scope="module", autouse=True)
def _the_lifetime():
    """**THE CLEAN-UP, AND IT MATTERS: A LEFTOVER WORKTREE CHANGES WHAT
    `git status` REPORTS IN THE REPOSITORY, AND A LEFTOVER MODULE IN
    `sys.modules` WOULD MAKE THE NEXT TEST's SHADOW CHECK FIRE FOR THE WRONG
    REASON.**"""
    yield
    the_worktree = _THE_STATE.get("the_worktree")
    the_pin = _THE_STATE.get("the_pin")
    sys.modules.pop(f"{THE_PACKAGE}.{THE_MODULE}", None)
    sys.modules.pop(THE_PACKAGE, None)
    while the_worktree is not None and str(the_worktree) in sys.path:
        sys.path.remove(str(the_worktree))
    if the_worktree is not None and the_pin is not None:
        subprocess.run(["git", "-C", str(the_pin.the_repository), "worktree",
                        "remove", "--force", str(the_worktree)], capture_output=True)


def the_import_inside():
    """**THE LOADER's IMPORT, INSIDE THE PINNED CONTEXT.** **THE CONTEXT
    MANAGER PURGES THE SUBSTRATE's MODULES ON ENTRY - **WHICH IS THE POINT: A
    CACHED MODULE WOULD SILENTLY KEEP THE LIVE IMPLEMENTATION - **SO THE MODULE
    MUST BE RE-IMPORTED FROM THE PINNED ROOT INSIDE THE CONTEXT, WHICH IS
    EXACTLY WHAT THE REAL FROZEN LOADER DOES WHEN IT IS GIVEN THE PINNED
    ROOT.**"""
    __import__(f"{THE_PACKAGE}.{THE_MODULE}")


def a_valid_probe(**overrides):
    the_probe = {
        "the_backend_id": "icarus_reference",
        "the_implementation_version": "reference-2026-12-12",
        "the_implementation_commit": THE_COMMIT,
        "the_implementation_digest": THE_IMPLEMENTATION_DIGEST,
        "the_probe_source_digest": THE_IMPLEMENTATION_DIGEST,
        "the_dispatch_count": 1,
        "the_last_dispatch_digest": "c" * 64,
        "the_participating_modules": [f"{THE_PACKAGE}.{THE_MODULE}"],
    }
    the_probe.update(overrides)
    return the_probe


def the_pin_record():
    the_pin = the_genuine_pin()
    return pinning.pin_record(the_pin, pinning.verify_pinned_modules(the_pin))


def resolve(the_pin_verification, the_pin=None):
    return identity_mod.resolve_execution_identity(
        lambda: a_valid_probe(),
        intended_backend_id="icarus_reference",
        config_digest=THE_CONFIG_DIGEST,
        receipt_digest=THE_RECEIPT_DIGEST,
        equivalence_contract=identity_mod.E1_EXACT_BITWISE,
        recorded_at_utc="2026-12-12T00:00:00Z",
        the_pin=the_pin if the_pin is not None else the_pin_record(),
        the_pin_verification=the_pin_verification)


# =============================================================================
# FINDING 1 — THE FABRICATED PIN-VERDICT BYPASS
# =============================================================================


def test_a_fabricated_pinned_verdict_is_refused():
    """**THE BYPASS THE REVIEW NAMED.** A plain mapping whose verdict says
    `PINNED` is a CLAIM, not evidence, and the identity is refused."""
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        resolve({"the_verdict": "PINNED"})
    assert "sealed evidence" in str(the_error.value)


def test_a_fabricated_verdict_with_the_full_shape_is_refused():
    """**A FORGER WHO COPIES THE SHAPE IS STILL REFUSED** — the evidence must
    come from the pinning operation, not merely look like it does."""
    the_forgery = {
        "the_verdict": "PINNED",
        "the_pin_record_digest": "a" * 64,
        "the_resolved_module_paths": {f"{THE_PACKAGE}.{THE_MODULE}": "somewhere"},
        "the_verified_digests": {"a.py": "b" * 64},
        "the_shadowing_candidates": [],
    }
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        resolve(the_forgery)
    assert "sealed evidence" in str(the_error.value)


def test_the_genuine_operation_produces_an_accepted_identity():
    """**THE POSITIVE CASE, ON THE REAL MECHANISM: A REAL REPOSITORY, A REAL
    WORKTREE, A REAL COMMIT, A REAL IMPORT AND THE REAL VERIFICATION
    OPERATION PRODUCE AN IDENTITY.**"""
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_record = resolve(the_evidence)
    assert the_record.the_backend_id == "icarus_reference"
    assert the_record.the_pinned_substrate is not None
    assert the_record.the_pinned_substrate["the_verdict"] == "PINNED"
    assert the_record.the_pinned_substrate["the_resolved_module_paths"]


def test_evidence_for_one_pin_is_refused_against_another():
    """**THE EVIDENCE IS BOUND TO THE EXACT PIN RECORD**, so evidence produced
    for one pin cannot be used to establish another."""
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_other_pin = copy.deepcopy(the_pin_record())
    the_other_pin["the_root"] = str(Path(the_other_pin["the_root"]).parent)
    the_other_pin["the_record_digest"] = pinning.hashlib.sha256(
        json.dumps({k: v for k, v in the_other_pin.items() if k != "the_record_digest"},
                   sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        resolve(the_evidence, the_pin=the_other_pin)


def test_incomplete_evidence_is_refused():
    """**EVIDENCE THAT DOES NOT COVER EVERY PINNED MODULE IS INCOMPLETE AND IS
    REFUSED.**"""
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_incomplete = copy.copy(the_evidence)
    object.__setattr__(the_incomplete, "the_resolved_module_paths", {})
    with pytest.raises(pinning.SubstratePinningError) as the_error:
        pinning.assert_verification_is_current(the_genuine_pin(), the_incomplete)
    assert "STALE" in str(the_error.value) or "INCOMPLETE" in str(the_error.value)


def test_stale_evidence_is_refused_after_the_module_is_edited():
    """**STALE EVIDENCE IS REFUSED: THE VERIFICATION IS RE-PERFORMED, SO AN EDIT
    TO A PINNED FILE AFTER THE EVIDENCE WAS TAKEN IS CAUGHT.**"""
    the_pin = the_genuine_pin()
    the_evidence = pinning.verify_pinned_substrate(the_pin)
    the_module_file = Path(the_pin.the_root) / THE_PACKAGE / f"{THE_MODULE}.py"
    the_original = the_module_file.read_bytes()
    try:
        the_module_file.write_bytes(the_original + b"\n# an edit made after the verification\n")
        with pytest.raises(pinning.SubstratePinningError) as the_error:
            pinning.assert_verification_is_current(the_pin, the_evidence)
        assert "pinned commit's blob" in str(the_error.value)
    finally:
        the_module_file.write_bytes(the_original)


def test_the_identity_refuses_a_pin_record_that_was_edited():
    """**THE PIN RECORD's OWN DIGEST STILL DETECTS A POST-HOC EDIT**, so the
    record and the evidence must agree about WHICH pin they describe."""
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_tampered = the_pin_record()
    the_tampered["the_root"] = "C:/somewhere/else"
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        resolve(the_evidence, the_pin=the_tampered)


# =============================================================================
# FINDING 2 — THE VERIFICATION MUST HAPPEN BEFORE THE DISPATCH
# =============================================================================


def test_a_dispatch_without_a_pre_dispatch_verification_is_refused():
    """**THE CENTRAL CORRECTION: A DISPATCH WITHOUT A PASSED PRE-DISPATCH
    VERIFICATION IS REFUSED.** The old design verified in a `finally` block,
    which ran after the experiment."""
    the_pin = the_genuine_pin()
    with pinning.run_with_pinned_substrate([the_pin]) as the_execution:
        the_import_inside()
        with pytest.raises(pinning.SubstratePinningError) as the_error:
            the_execution.dispatch(lambda: "the experiment ran")
        assert "not verified before the dispatch" in str(the_error.value)


def test_a_dispatch_after_the_pre_dispatch_verification_is_permitted():
    """**THE POSITIVE CASE: WITH THE VERIFICATION PASSED, THE DISPATCH RUNS —
    **AND THE VERIFICATION IS RE-PERFORMED AT THE MOMENT OF THE CALL.**"""
    the_pin = the_genuine_pin()
    with pinning.run_with_pinned_substrate([the_pin]) as the_execution:
        the_import_inside()
        the_evidence = the_execution.verify_before_dispatch()
        assert the_pin.the_name in the_evidence
        assert the_execution.dispatch(lambda: "the experiment ran") == "the experiment ran"


def test_a_substitution_between_the_verification_and_the_dispatch_is_caught():
    """**THE PIN IS RE-VERIFIED AT THE MOMENT OF THE DISPATCH**, so a
    substitution in between is caught BEFORE IT RUNS."""
    the_pin = the_genuine_pin()
    the_module_file = Path(the_pin.the_root) / THE_PACKAGE / f"{THE_MODULE}.py"
    with pinning.run_with_pinned_substrate([the_pin]) as the_execution:
        the_import_inside()
        the_execution.verify_before_dispatch()
        the_original = the_module_file.read_bytes()
        try:
            the_module_file.write_bytes(the_original + b"\n# substituted after the verification\n")
            with pytest.raises(pinning.SubstratePinningError):
                the_execution.dispatch(lambda: "the experiment ran")
        finally:
            the_module_file.write_bytes(the_original)


def test_a_shadow_module_from_outside_the_pinned_root_fails_closed():
    """**A MODULE UNDER A PINNED PACKAGE NAME THAT CAME FROM OUTSIDE THE
    PINNED ROOT IS A SHADOW THAT WON, AND IT FAILS CLOSED.**"""
    the_pin = the_genuine_pin()
    the_shadow = Path(str(the_pin.the_root) + "_shadow")
    the_shadow.mkdir(parents=True, exist_ok=True)
    (the_shadow / THE_PACKAGE).mkdir(parents=True, exist_ok=True)
    (the_shadow / THE_PACKAGE / "__init__.py").write_text("", encoding="utf-8", newline="\n")
    (the_shadow / THE_PACKAGE / f"{THE_MODULE}.py").write_text(
        "THE_VALUE = 999\n", encoding="utf-8", newline="\n")
    try:
        # **THE SHADOW IS LOADED **AFTER** THE PINNED ONE, WHICH IS THE ORDER
        # THAT THE CACHED-MODULE OVERRIDE PRODUCES.**
        sys.path.insert(0, str(the_shadow))
        try:
            # **BOTH THE SUBMODULE **AND** ITS PARENT PACKAGE MUST BE PURGED, OR
            # THE IMPORT SYSTEM RESOLVES THE SUBMODULE FROM THE PARENT's CACHED
            # `__path__` AND **THE SHADOW NEVER GETS A CHANCE - **WHICH WOULD
            # MAKE THE TEST PROVE NOTHING.**
            sys.modules.pop(f"{THE_PACKAGE}.{THE_MODULE}", None)
            sys.modules.pop(THE_PACKAGE, None)
            __import__(f"{THE_PACKAGE}.{THE_MODULE}")
            with pytest.raises(pinning.SubstratePinningError) as the_error:
                pinning.verify_pinned_modules(the_pin)
            assert "OUTSIDE the pinned root" in str(the_error.value)
        finally:
            sys.path.remove(str(the_shadow))
            sys.modules.pop(f"{THE_PACKAGE}.{THE_MODULE}", None)
            sys.modules.pop(THE_PACKAGE, None)
            # **THE PINNED MODULE IS RESTORED, SO THE LATER TESTS ARE NOT
            # AFFECTED BY THIS ONE.**
            the_import_inside()
    finally:
        # **THE FIXTURE's WORKTREE IS **NOT** REMOVED HERE.** **THE PARENT
        # PACKAGE's CACHED `__path__` POINTS AT IT, SO REMOVING IT WOULD MAKE
        # EVERY LATER TEST's RE-IMPORT FAIL — **AND THE MODULE-SCOPED CLEAN-UP
        # ALREADY OWNS THAT TEARDOWN.**"""
        sys.modules.pop(f"{THE_PACKAGE}.{THE_MODULE}", None)
        sys.modules.pop(THE_PACKAGE, None)
        the_import_inside()


def test_a_failed_post_execution_verification_prevents_finalisation():
    """**A FAILED VERIFICATION PREVENTS UNIT FINALISATION AND ACCEPTANCE,
    RATHER THAN BEING RECORDED ALONGSIDE A FINALISED UNIT.**"""
    the_pin = the_genuine_pin()
    the_module_file = Path(the_pin.the_root) / THE_PACKAGE / f"{THE_MODULE}.py"
    the_finalised = []
    with pinning.run_with_pinned_substrate([the_pin]) as the_execution:
        the_import_inside()
        the_execution.verify_before_dispatch()
        the_execution.dispatch(lambda: None)
        the_original = the_module_file.read_bytes()
        try:
            the_module_file.write_bytes(the_original + b"\n# changed during the execution\n")
            with pytest.raises(pinning.SubstratePinningError):
                the_execution.finalise(lambda: the_finalised.append("finalised"))
        finally:
            the_module_file.write_bytes(the_original)
    assert the_finalised == [], "the unit was finalised despite a failed verification"


# =============================================================================
# FINDING 3 — THE SCHEMA MUST REQUIRE THE PIN
# =============================================================================


def the_schema():
    the_path = SIR / "docs" / "sir_next1" / "NEXT1_EXECUTION_IDENTITY.schema.json"
    return json.loads(the_path.read_text(encoding="utf-8"))


def test_the_schema_requires_the_pinned_substrate():
    the_schema_body = the_schema()
    assert "the_pinned_substrate" in the_schema_body["required"]
    assert the_schema_body["properties"]["the_pinned_substrate"]["type"] == "object"
    assert "null" not in the_schema_body["properties"]["the_pinned_substrate"]["type"]


def test_the_schema_rejects_a_record_with_no_pin():
    jsonschema = pytest.importorskip("jsonschema")
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_record = resolve(the_evidence).as_record()
    del the_record["the_pinned_substrate"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(the_record, the_schema())


def test_the_schema_rejects_a_record_with_a_null_pin():
    jsonschema = pytest.importorskip("jsonschema")
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_record = resolve(the_evidence).as_record()
    the_record["the_pinned_substrate"] = None
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(the_record, the_schema())


def test_the_schema_accepts_a_real_produced_record():
    """**A REAL PRODUCED RECORD VALIDATES AGAINST THE BOUND SCHEMA** — **NOT A
    KEY-PRESENCE CHECK, WHICH IS WHAT THE SECOND COLD REVIEW CAUGHT.**"""
    jsonschema = pytest.importorskip("jsonschema")
    the_evidence = pinning.verify_pinned_substrate(the_genuine_pin())
    the_record = resolve(the_evidence).as_record()
    jsonschema.validate(the_record, the_schema())
