"""Tests for the NEXT-1 execution-identity instrumentation (F7).

THE POINT OF THESE TESTS
=========================
The audit found that the historical 240 units record **no backend**, and that
the `random_channel` receipt recorded the wrong quantity. Both are cases where
an instrument produced a plausible-looking record that could not answer the
question. **So these tests are written to break the instrument, not to admire
it:** every rule in the verifier is attacked by a mutation, and the fail-closed
path is proved by supplying a probe that cannot establish identity.

**NO SUBSTRATE IS RUN HERE AND NO EXPERIMENT IS EXECUTED.** The probe is a
stub, exactly as it will be in the unit tests of the future harness.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes import sir_next1_execution_identity as identity_mod  # noqa: E402

THE_COMMIT = "a" * 40
THE_IMPLEMENTATION_DIGEST = "b" * 64
THE_DISPATCH_DIGEST = "c" * 64
THE_RECEIPT_DIGEST = "d" * 64
THE_CONFIG_DIGEST = "e" * 64


def a_valid_probe(**overrides):
    the_probe = {
        "the_backend_id": "icarus_reference",
        "the_implementation_version": "reference-2026-12-11",
        "the_implementation_commit": THE_COMMIT,
        "the_implementation_digest": THE_IMPLEMENTATION_DIGEST,
        "the_probe_source_digest": THE_IMPLEMENTATION_DIGEST,
        "the_dispatch_count": 17,
        "the_last_dispatch_digest": THE_DISPATCH_DIGEST,
        "the_participating_modules": ["ICARUS/fly/api.py", "src/integration/icarus_real.py"],
    }
    the_probe.update(overrides)
    return the_probe


#: **THE GENUINE PIN IS A REAL REPOSITORY, A REAL WORKTREE, A REAL COMMIT AND A
#: REAL IMPORT - **NOT A PLACEHOLDER.** **THE REVIEW FOUND THAT THE PREVIOUS
#: VERSION OF THIS FILE SUPPLIED `{"the_verdict": "PINNED"}` AS THE VERIFICATION
#: EVIDENCE, WHICH PROVED NOTHING ABOUT THE PIN MECHANISM AT ALL - SO THE
#: FIXTURE IS NOW THE REAL THING.**
_THE_GENUINE: dict = {}


def the_genuine_pin():
    """**THE GENUINE PINNED SUBSTRATE: A REAL GIT REPOSITORY, A REAL WORKTREE AT
    A REAL COMMIT, AND A REAL IMPORTED MODULE.**"""
    if "the_pin" not in _THE_GENUINE:
        from prototypes import sir_next1_substrate_pinning as pinning
        the_pin, the_worktree = pinning.make_temporary_pinned_substrate(
            the_package_name="the_f7_pinned_package",
            the_module_name="the_f7_module",
            the_body="THE_VALUE = 1\n")
        _THE_GENUINE["the_pin"] = the_pin
        _THE_GENUINE["the_worktree"] = the_worktree
    return _THE_GENUINE["the_pin"]


def the_genuine_evidence():
    """**THE SEALED VERIFICATION EVIDENCE, PRODUCED BY THE REAL VERIFICATION
    OPERATION.**"""
    from prototypes import sir_next1_substrate_pinning as pinning
    return pinning.verify_pinned_substrate(the_genuine_pin())


@pytest.fixture(scope="module", autouse=True)
def _the_genuine_pin_lifetime():
    """**THE CLEAN-UP: THE IMPORTED MODULE LEAVES `sys.modules`, THE PATH LEAVES
    `sys.path`, AND THE WORKTREE IS REMOVED FROM ITS REPOSITORY - **A LEFTOVER
    WORKTREE CHANGES WHAT `git status` REPORTS IN THE REPOSITORY.**"""
    yield
    from prototypes import sir_next1_substrate_pinning as pinning
    the_worktree = _THE_GENUINE.get("the_worktree")
    the_pin = _THE_GENUINE.get("the_pin")
    sys.modules.pop("the_f7_pinned_package.the_f7_module", None)
    sys.modules.pop("the_f7_pinned_package", None)
    while the_worktree is not None and str(the_worktree) in sys.path:
        sys.path.remove(str(the_worktree))
    if the_worktree is not None and the_pin is not None:
        import subprocess
        subprocess.run(["git", "-C", str(the_pin.the_repository), "worktree",
                        "remove", "--force", str(the_worktree)], capture_output=True)


def an_identity(**overrides):
    the_kwargs = dict(
        backend_probe=lambda: a_valid_probe(),
        intended_backend_id="icarus_reference",
        config_digest=THE_CONFIG_DIGEST,
        receipt_digest=THE_RECEIPT_DIGEST,
        equivalence_contract=identity_mod.E1_EXACT_BITWISE,
        recorded_at_utc="2026-12-11T00:00:00Z",
    )
    the_kwargs.update(overrides)
    # **THE PIN IS MANDATORY**, AND THE VERIFICATION EVIDENCE MUST BE **SEALED
    # EVIDENCE FROM THE PINNING OPERATION** - **A CALLER-ASSERTED VERDICT IS
    # NOW REFUSED, AND THAT REFUSAL IS TESTED IN
    # `tests/test_sir_next1_pin_verification.py`.**
    if "the_pin" not in the_kwargs:
        the_kwargs["the_pin"] = a_valid_pin()
    if "the_pin_verification" not in the_kwargs:
        the_kwargs["the_pin_verification"] = the_genuine_evidence()
    return identity_mod.resolve_execution_identity(**the_kwargs)


def a_valid_pin() -> dict:
    """**THE PIN RECORD OF THE GENUINE PIN, PRODUCED BY THE REAL VERIFICATION
    OPERATION** - **SO ITS OWN DIGEST RECOMPUTES AND ITS CONTENTS ARE TRUE.**"""
    from prototypes import sir_next1_substrate_pinning as pinning
    the_pin = the_genuine_pin()
    return pinning.pin_record(the_pin, pinning.verify_pinned_modules(the_pin))


def test_an_identity_without_a_pin_is_refused():
    """**THE PIN IS MANDATORY.** A record with no pin is a record that cannot say
    which implementation ran, which is the whole point of F7 and D8."""
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        identity_mod.resolve_execution_identity(
            lambda: {
                "the_backend_id": "icarus_reference",
                "the_implementation_version": "1.0.0",
                "the_implementation_commit": "b" * 40,
                "the_implementation_digest": "a" * 64,
                "the_probe_source_digest": "a" * 64,
                "the_dispatch_count": 1,
                "the_last_dispatch_digest": "c" * 64,
                "the_participating_modules": ("fly.api",),
            },
            receipt_digest=THE_RECEIPT_DIGEST,
            the_pin=None,
            the_pin_verification=None,
        )


# --------------------------------------------------------------------- happy path


def test_a_well_attested_probe_establishes_the_identity():
    the_record = an_identity()
    assert the_record.the_backend_id == "icarus_reference"
    assert the_record.the_dispatch_count == 17
    assert the_record.the_identity_matches_intent is True
    assert the_record.the_equivalence_contract == identity_mod.E1_EXACT_BITWISE
    assert the_record.the_record_digest


def test_the_verifier_accepts_a_well_formed_record():
    the_record = an_identity()
    the_verdict = identity_mod.verify_execution_identity(
        the_record,
        expected_config_digest=THE_CONFIG_DIGEST,
        expected_receipt_digest=THE_RECEIPT_DIGEST,
        expected_backend_id="icarus_reference")
    assert the_verdict["the_pass"] is True, the_verdict["the_failures"]
    assert the_verdict["the_failures"] == []


def test_the_als_may_hold_the_behavioural_contract():
    """**E1 IS FOR THE ICARUS AND E2 IS FOR THE ALS - **THEY MUST NOT BE
    CONFLATED, AND THE RECORD CARRIES WHICH ONE APPLIED."""
    the_record = an_identity(equivalence_contract=identity_mod.E2_BEHAVIOURAL_AND_PARAMETER_HASH)
    assert the_record.the_equivalence_contract == identity_mod.E2_BEHAVIOURAL_AND_PARAMETER_HASH
    the_verdict = identity_mod.verify_execution_identity(the_record)
    assert the_verdict["the_pass"] is True


def test_an_unknown_equivalence_contract_is_refused():
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        an_identity(equivalence_contract="E3_SOMETHING_ELSE")


# ------------------------------------------------------------------ fail closed


def test_a_probe_that_reports_no_dispatch_fails_closed():
    """**THE HISTORICAL DEFECT, REPRODUCED: A BACKEND THAT DID NOT RUN MUST NOT
    PRODUCE A RECORD.**"""
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        an_identity(backend_probe=lambda: a_valid_probe(the_dispatch_count=0))
    assert "did not participate" in str(the_error.value)


def test_a_probe_that_omits_participation_evidence_fails_closed():
    the_probe = a_valid_probe()
    del the_probe["the_last_dispatch_digest"]
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        an_identity(backend_probe=lambda: the_probe)
    assert "omitted" in str(the_error.value)


def test_a_probe_that_raises_fails_closed():
    def the_broken_probe():
        raise RuntimeError("the implementation could not be identified")
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        an_identity(backend_probe=the_broken_probe)
    assert "the backend probe failed" in str(the_error.value)


def test_a_non_mapping_probe_fails_closed():
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        an_identity(backend_probe=lambda: ["not", "a", "mapping"])


def test_a_probe_from_another_build_fails_closed():
    """**THE PROBE MUST COME FROM THE IMPLEMENTATION IT DESCRIBES.**"""
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        an_identity(backend_probe=lambda: a_valid_probe(the_probe_source_digest="f" * 64))
    assert "does not come from the implementation it describes" in str(the_error.value)


def test_a_malformed_commit_fails_closed():
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        an_identity(backend_probe=lambda: a_valid_probe(the_implementation_commit="not-a-commit"))


def test_a_record_without_a_receipt_binding_fails_closed():
    with pytest.raises(identity_mod.IdentityEstablishmentError) as the_error:
        an_identity(receipt_digest="")
    assert "bound to the artefact's receipts" in str(the_error.value)


def test_an_absent_probe_fails_closed():
    with pytest.raises(identity_mod.IdentityEstablishmentError):
        an_identity(backend_probe=None)


# ------------------------------------------------- the verifier has teeth


def test_a_tampered_backend_id_is_detected():
    the_body = an_identity().as_record()
    the_body["the_backend_id"] = "icarus_compiled"
    the_verdict = identity_mod.verify_execution_identity(the_body)
    assert the_verdict["the_pass"] is False
    assert any("own digest" in failure for failure in the_verdict["the_failures"])


def test_a_tampered_dispatch_count_is_detected():
    the_body = an_identity().as_record()
    the_body["the_dispatch_count"] = 0
    the_verdict = identity_mod.verify_execution_identity(the_body)
    assert the_verdict["the_pass"] is False
    assert any("no dispatch" in failure for failure in the_verdict["the_failures"])


def test_a_swapped_probe_digest_is_detected():
    the_body = an_identity().as_record()
    the_body["the_probe_source_digest"] = "9" * 64
    the_verdict = identity_mod.verify_execution_identity(the_body)
    assert the_verdict["the_pass"] is False


def test_a_record_bound_to_another_artefact_is_detected():
    the_record = an_identity()
    the_verdict = identity_mod.verify_execution_identity(
        the_record, expected_receipt_digest="0" * 64)
    assert the_verdict["the_pass"] is False
    assert any("not bound to this artefact" in failure for failure in the_verdict["the_failures"])


def test_a_record_from_another_configuration_is_detected():
    the_record = an_identity()
    the_verdict = identity_mod.verify_execution_identity(
        the_record, expected_config_digest="1" * 64)
    assert the_verdict["the_pass"] is False
    assert any("config digest" in failure for failure in the_verdict["the_failures"])


def test_a_missing_field_is_detected():
    the_body = an_identity().as_record()
    del the_body["the_record_digest"]
    the_verdict = identity_mod.verify_execution_identity(the_body)
    assert the_verdict["the_pass"] is False
    assert any("missing" in failure for failure in the_verdict["the_failures"])


def test_an_identity_that_does_not_match_the_intention_is_flagged_and_rejected():
    """**THE HISTORICAL GAP, PROSPECTIVELY: IF THE CONFIGURATION INTENDED ONE
    BACKEND AND A DIFFERENT ONE RAN, THE IDENTITY IS ESTABLISHED (WE KNOW WHAT
    RAN) BUT THE UNIT IS REJECTED.**"""
    the_record = an_identity(backend_probe=lambda: a_valid_probe(the_backend_id="icarus_compiled"))
    assert the_record.the_backend_id == "icarus_compiled"
    assert the_record.the_identity_matches_intent is False
    the_verdict = identity_mod.verify_execution_identity(the_record)
    assert the_verdict["the_pass"] is False
    assert any("not the intended backend" in failure for failure in the_verdict["the_failures"])


def test_the_record_digest_covers_every_field():
    """**A MUTATION IN ANY FIELD MUST CHANGE THE DIGEST - **SO THE RECORD CANNOT
    BE EDITED AFTER THE FACT WITHOUT DETECTION.**"""
    the_body = an_identity().as_record()
    the_original = the_body["the_record_digest"]
    for the_key, the_value in (
            ("the_backend_id", "something_else"),
            ("the_implementation_version", "v2"),
            ("the_equivalence_contract", identity_mod.E2_BEHAVIOURAL_AND_PARAMETER_HASH),
            ("the_receipt_digest", "2" * 64),
            ("the_config_digest", "3" * 64)):
        the_mutated = copy.deepcopy(the_body)
        the_mutated[the_key] = the_value
        assert identity_mod.compute_record_digest(the_mutated) != the_original, the_key


def test_the_record_round_trips_through_json():
    the_record = an_identity()
    the_text = json.dumps(the_record.as_record(), sort_keys=True)
    the_reloaded = json.loads(the_text)
    the_verdict = identity_mod.verify_execution_identity(the_reloaded)
    assert the_verdict["the_pass"] is True, the_verdict["the_failures"]


def test_the_digest_helpers_are_stable():
    the_value = {"b": 1, "a": [3, 2, 1]}
    assert identity_mod.digest_of(the_value) == identity_mod.digest_of(
        {"a": [3, 2, 1], "b": 1})
    assert hashlib.sha256(identity_mod.canonical(the_value).encode("utf-8")).hexdigest() == \
        identity_mod.digest_of(the_value)
