"""NON-WORKLOAD regression tests for the C6 capacity-characterisation corrections.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.**

C6 closes the ONE gap the independent C5 review left open:

**THE TRUST ANCHOR's LOCATION WAS DOCUMENTED BUT NOT ENFORCED.** C5 made the
approved-binding record cryptographically verifiable, and it put the approver's
private key outside the repository. But the CODE never checked that the
trusted **public** key resolved outside the repository: the locator accepted
any path, from the environment variable or from the identity paths. An
attacker able to replace a key stored *inside* the repository could recreate
the original self-approval problem.

C6 therefore:

1. **ENFORCES THE LOCATION.** The trusted public key's **RESOLVED** path is
   checked against the repository root and against the repository the gate is
   enforcing. A key inside either is REFUSED, **whichever source named it**,
   and the refusal **names the resolved path and the reason**.
2. **ENFORCES THE SAME RULE IN THE SIGNING UTILITY**, so the approver's tool
   cannot produce a key the gate would refuse.
3. **CHECKS THE PUBLISHED FINGERPRINT** against the provisioned key, so the
   fingerprint is an asserted identity rather than an unchecked annotation.
4. **TESTS THE SYMLINK CASE.** Windows symlinks need elevation here, but
   **directory junctions do not**, and `Path.resolve()` follows them. A
   junction pointing into the repository is the same attack as a symlink.

The C5 tests are preserved unchanged: the signature-tampering, the
digest-at-revision and the pin-parser tests.
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import sir_next1_capacity_authority as gate  # noqa: E402
import sir_next1_real_capacity_characterisation as harness  # noqa: E402


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _an_approver_keypair(tmp_path):
    """AN Ed25519 KEYPAIR. THE PRIVATE HALF STAYS IN THE TEMPORARY DIRECTORY."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey)
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat, PrivateFormat, NoEncryption)

    the_key = Ed25519PrivateKey.generate()
    the_private = the_key.private_bytes(
        Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    the_public = the_key.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    the_private_path = Path(tmp_path) / "the_private_key.pem"
    the_public_path = Path(tmp_path) / "the_public_key.pem"
    the_private_path.write_bytes(the_private)
    the_public_path.write_bytes(the_public)
    return the_key, the_private_path, the_public_path, the_public


def _a_signed_record(the_key, **fields):
    """A BINDING RECORD WITH A VALID APPROVER SIGNATURE AND FINGERPRINT."""
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat)
    the_public = the_key.public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    the_der = the_key.public_key().public_bytes(
        Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    the_payload = {
        "the_schema": "sir-next1-capacity-approved-binding-v1",
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
        "the_approval_key_fingerprint": hashlib.sha256(the_der).hexdigest(),
    }
    the_payload.update(fields)
    the_payload["the_approval_signature"] = base64.b64encode(
        the_key.sign(gate.the_approved_binding_signed_bytes(the_payload))
    ).decode("ascii")
    return the_payload


def _a_junction_into_the_repository(tmp_path, the_name="the_junction"):
    """A WINDOWS DIRECTORY JUNCTION POINTING **INTO** THE REPOSITORY.

    WINDOWS SYMLINKS REQUIRE ELEVATION, BUT **DIRECTORY JUNCTIONS DO NOT**,
    AND `Path.resolve()` FOLLOWS THEM. A JUNCTION POINTING INTO THE REPOSITORY
    IS THE SAME ATTACK AS A SYMLINK: THE PATH SITS OUTSIDE THE REPOSITORY
    WHILE THE BYTES IT REACHES ARE INSIDE IT.

    **THIS FAILS IF THE JUNCTION CANNOT BE MADE. IT NEVER SKIPS.** THE C6
    VERSION SKIPPED, WHICH MEANT THE SUITE COULD REPORT SUCCESS WITHOUT
    EXERCISING THE REQUIRED SECURITY CASE. A MISSING JUNCTION IS A MISSING
    VERIFICATION, NOT A PASS.
    """
    the_root = Path(tmp_path)
    the_junction = the_root / the_name
    if the_junction.exists():
        return the_junction
    the_bat = the_root / "the_mklink.bat"
    the_bat.write_text(
        "@echo off\r\n"
        f'mklink /J "{the_junction}" "{ROOT}"\r\n',
        encoding="utf-8", newline="")
    the_result = subprocess.run(
        ["cmd.exe", "/c", str(the_bat)],
        capture_output=True, text=True, timeout=120)
    if not the_junction.exists():
        pytest.fail(
            "A DIRECTORY JUNCTION COULD NOT BE CREATED, SO THE REQUIRED "
            "SECURITY CASE -- A TRUSTED KEY PATH THAT RESOLVES INTO THE "
            "REPOSITORY THROUGH A JUNCTION -- WAS **NOT VERIFIED**. THIS "
            "TEST FAILS RATHER THAN SKIPS, BECAUSE A SUITE THAT COUNTS AN "
            "UNEXERCISED SECURITY CASE AS A PASS REPORTS SUCCESS IT DID NOT "
            "ESTABLISH. "
            f"mklink output: {the_result.stdout} {the_result.stderr}")
    return the_junction


# ==========================================================================
# 1. THE TRUSTED PUBLIC KEY MUST RESOLVE OUTSIDE THE REPOSITORY
# ==========================================================================
def test_a_key_inside_the_repository_is_refused(tmp_path):
    """**THE C5 DEFECT.** A TRUSTED KEY INSIDE THE REPOSITORY IS REFUSED."""
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_key = the_repository / "the_public_key.pem"
    the_key.write_bytes(b"a key")
    the_paths = {"approved_binding_public_key": the_key,
                 "repository": the_repository}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "INSIDE the repository" in the_error
    # THE REFUSAL MUST NAME THE RESOLVED PATH AND THE REASON.
    assert str(the_key.resolve()) in the_error


def test_a_key_inside_the_enforcing_repository_is_refused(tmp_path):
    """THE KEY IS REFUSED IF IT IS INSIDE **THE REPOSITORY THE GATE IS
    ENFORCING**, EVEN IF IT IS OUTSIDE THE MODULE's OWN REPOSITORY."""
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_key = the_repository / "the_public_key.pem"
    the_key.write_bytes(b"a key")
    the_paths = {"approved_binding_public_key": the_key,
                 "repository": the_repository}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "INSIDE the repository" in the_error


def test_a_key_outside_the_repository_is_accepted(tmp_path):
    """THE CONTROL: A KEY OUTSIDE THE REPOSITORY IS STILL ACCEPTED."""
    _the_key, _the_private, the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_paths = {"approved_binding_public_key": the_public_path,
                 "repository": the_repository}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_error == ""
    assert the_read == the_public


def test_a_junction_resolving_into_the_repository_is_refused(tmp_path):
    """**THE SYMLINK CASE.** A PATH OUTSIDE THE REPOSITORY THAT RESOLVES
    INTO IT IS REFUSED. THE PATH IS RESOLVED BEFORE THE LOCATION IS JUDGED."""
    the_junction = _a_junction_into_the_repository(tmp_path)
    the_key = the_junction / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    assert not str(key := the_key.resolve()).startswith(str(tmp_path))
    the_paths = {"approved_binding_public_key": the_key,
                 "repository": tmp_path / "the_repository"}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "INSIDE the repository" in the_error
    assert str(key) in the_error


def test_the_environment_variable_cannot_smuggle_an_in_repository_key(
        tmp_path, monkeypatch):
    """**THE ENVIRONMENT VARIABLE IS NOT A LOOPHOLE.** C5 GAVE IT PRECEDENCE
    OVER THE CONFIGURED IDENTITY PATH; C6 GIVES IT NO ADVANTAGE IN ESCAPING
    THE LOCATION CHECK."""
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_inside = the_repository / "the_public_key.pem"
    the_inside.write_bytes(b"a key")
    monkeypatch.setenv(gate.THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT,
                        str(the_inside))
    # EVEN WITH A LEGITIMATE KEY ALSO CONFIGURED, THE IN-REPOSITORY ONE IS
    # REFUSED. THE LOCATOR DOES NOT FALL THROUGH FOR THIS REASON.
    _the_key, _the_private, the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_paths = {"approved_binding_public_key": the_public_path,
                 "repository": the_repository}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "INSIDE the repository" in the_error


def test_the_location_check_itself_reports_the_repository(tmp_path):
    """THE LOCATION CHECK IS A FUNCTION IN ITS OWN RIGHT, AND IT ANSWERS
    ABOUT A RESOLVED PATH."""
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_inside = the_repository / "the_key.pem"
    the_inside.write_bytes(b"a key")
    the_paths = {"repository": the_repository}
    the_inside_answer, the_inside_reason = \
        gate.the_path_is_inside_repository(the_inside, the_paths)
    assert the_inside_answer is True
    assert "INSIDE the repository" in the_inside_reason
    the_outside = tmp_path / "the_key.pem"
    the_outside.write_bytes(b"a key")
    the_outside_answer, _the_outside_reason = \
        gate.the_path_is_inside_repository(the_outside, the_paths)
    assert the_outside_answer is False


def test_the_repository_root_itself_is_refused(tmp_path):
    """A KEY PATH THAT IS THE REPOSITORY ROOT IS INSIDE IT."""
    the_repository = tmp_path / "the_repository"
    the_repository.mkdir()
    the_paths = {"approved_binding_public_key": the_repository,
                 "repository": the_repository}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "INSIDE the repository" in the_error or "IS the repository root" \
        in the_error


def test_a_missing_key_is_still_refused(tmp_path):
    """THE PRE-EXISTING FAIL-CLOSED BEHAVIOUR IS PRESERVED."""
    the_paths = {"approved_binding_public_key":
                 Path(tmp_path) / "not_there.pem"}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "does not exist" in the_error


def test_an_empty_key_is_still_refused(tmp_path):
    the_empty = Path(tmp_path) / "the_empty.pem"
    the_empty.write_bytes(b"")
    the_paths = {"approved_binding_public_key": the_empty}
    the_read, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_read is None
    assert "is empty" in the_error


# ==========================================================================
# 2. THE PUBLISHED FINGERPRINT IS CHECKED, NOT MERELY PUBLISHED
# ==========================================================================
def test_the_fingerprint_is_the_ders_canonical_form(tmp_path):
    """THE FINGERPRINT IS OF THE KEY's DER `SubjectPublicKeyInfo`, SO IT DOES
    NOT DEPEND ON THE PEM WRAPPING."""
    _the_key, _the_private, the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_first, the_error = gate.the_public_key_fingerprint(
        the_public_path.read_bytes())
    assert the_error == ""
    assert len(the_first) == 64
    # RE-ENCODING THE SAME KEY AS PEM MUST GIVE THE SAME FINGERPRINT.
    from cryptography.hazmat.primitives.serialization import (
        load_pem_public_key, Encoding, PublicFormat)
    the_reencoded = load_pem_public_key(
        the_public_path.read_bytes()).public_bytes(
            Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    the_second, _the_second_error = gate.the_public_key_fingerprint(
        the_reencoded)
    assert the_second == the_first


def test_the_fingerprint_must_match_the_provisioned_key(tmp_path):
    """A RECORD SIGNED BY ONE KEY, VERIFIED AGAINST A DIFFERENT KEY, IS
    REFUSED — AND THE REFUSAL NAMES BOTH FINGERPRINTS."""
    the_key, _the_private, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    _the_other_key, _the_other_private, _the_other_public_path, \
        the_other_public = _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_other_public)
    assert the_ok is False
    assert "PROVISIONED KEY IS NOT THE KEY THE APPROVER NAMED" in the_error
    # BOTH FINGERPRINTS ARE NAMED.
    assert the_payload["the_approval_key_fingerprint"] in the_error


def test_a_record_with_no_fingerprint_is_refused(tmp_path):
    """A FINGERPRINT THAT IS ABSENT CANNOT BE CHECKED, SO IT IS REFUSED."""
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    del the_payload["the_approval_key_fingerprint"]
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public)
    assert the_ok is False
    assert "the_approval_key_fingerprint" in the_error


def test_the_fingerprint_is_covered_by_the_signature(tmp_path):
    """THE FINGERPRINT IS A **SIGNED FIELD**, SO IT CANNOT BE SWAPPED
    WITHOUT INVALIDATING THE SIGNATURE.

    THE PROOF: A RECORD WHOSE SIGNATURE WAS COMPUTED OVER A **DIFFERENT**
    FINGERPRINT, BUT WHICH CARRIES THE CORRECT ONE, PASSES THE FINGERPRINT
    CHECK AND MUST THEN BE REFUSED **BY THE SIGNATURE**. THAT IS WHAT
    "COVERED BY THE SIGNATURE" MEANS.
    """
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat)
    the_correct = hashlib.sha256(the_key.public_key().public_bytes(
        Encoding.DER, PublicFormat.SubjectPublicKeyInfo)).hexdigest()

    # THE SIGNATURE IS COMPUTED OVER A **DIFFERENT** FINGERPRINT.
    the_payload = {
        "the_schema": "sir-next1-capacity-approved-binding-v1",
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
        "the_approval_key_fingerprint": "0" * 64,
    }
    the_payload["the_approval_signature"] = base64.b64encode(
        the_key.sign(gate.the_approved_binding_signed_bytes(the_payload))
    ).decode("ascii")
    # NOW THE RECORD CARRIES THE **CORRECT** FINGERPRINT, SO THE FINGERPRINT
    # CHECK PASSES AND THE SIGNATURE IS THE ONLY THING LEFT.
    the_payload["the_approval_key_fingerprint"] = the_correct
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public)
    assert the_ok is False
    assert "does not verify" in the_error


def test_a_correctly_signed_and_fingerprinted_record_is_accepted(tmp_path):
    """THE CONTROL: THE POSITIVE PATH STILL WORKS."""
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public)
    assert the_ok is True
    assert the_error == ""


def test_the_real_record_verifies_against_the_provisioned_key():
    """THE RECORD IN THIS REPOSITORY MUST VERIFY, INCLUDING ITS FINGERPRINT."""
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_payload = json.loads(the_path.read_text(encoding="utf-8"))
    assert the_payload.get("the_approval_key_fingerprint")
    the_public = (Path.home() / ".sir" / "approver" /
                  "approved_binding_public_key.pem")
    if not the_public.exists():
        pytest.skip("the approver public key is not provisioned on this machine")
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public.read_bytes())
    assert the_ok is True, the_error


# ==========================================================================
# 3. THE SIGNING UTILITY ENFORCES THE SAME RULE
# ==========================================================================
def _the_signer():
    import sir_next1_capacity_sign_approved_binding as signer
    return signer


def test_the_signer_refuses_a_private_key_inside_the_repository(tmp_path):
    """THE APPROVER's TOOL MUST NOT BE ABLE TO PRODUCE A KEY THE GATE WOULD
    REFUSE.

    THE SIGNER CHECKS AGAINST **THE REPOSITORY IT LIVES IN**, SO THE KEY
    MUST BE PLACED INSIDE THE REAL REPOSITORY. IT IS **REMOVED IN A
    `finally` BLOCK**, AND THE REPOSITORY IS ASSERTED CLEAN AFTERWARDS: A
    PRIVATE KEY MUST NEVER BE LEFT IN THE REPOSITORY, EVEN BY A TEST.
    """
    the_signer = _the_signer()
    _the_key, the_private_path, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_private = ROOT / "the_private_key_for_the_c6_test.pem"
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    try:
        the_private.write_bytes(the_private_path.read_bytes())
        the_code = the_signer.main([
            "--record", str(the_record),
            "--private-key", str(the_private)])
        assert the_code == 2
    finally:
        if the_private.exists():
            the_private.unlink()
    # **THE PRIVATE KEY IS GONE.** IT MUST NEVER REMAIN IN THE REPOSITORY.
    assert not the_private.exists()
    the_result = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain"],
        capture_output=True, text=True, timeout=120)
    assert "the_private_key_for_the_c6_test" not in the_result.stdout


def test_the_signer_refuses_a_junction_resolving_into_the_repository(
        tmp_path):
    """THE SIGNING UTILITY RESOLVES THE PRIVATE KEY's PATH TOO."""
    the_signer = _the_signer()
    the_junction = _a_junction_into_the_repository(tmp_path, "the_junction2")
    _the_key, the_private_path, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    the_code = the_signer.main([
        "--record", str(the_record),
        "--private-key", str(the_junction / "the_private_key.pem")])
    assert the_code == 2


def test_the_signer_accepts_a_private_key_outside_the_repository(tmp_path):
    """THE CONTROL: THE SIGNING UTILITY STILL WORKS FOR A LEGITIMATE KEY."""
    the_signer = _the_signer()
    _the_key, the_private_path, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_record = tmp_path / "the_binding.json"
    the_record.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    the_code = the_signer.main([
        "--record", str(the_record),
        "--private-key", str(the_private_path)])
    assert the_code == 0
    # THE RECORD IS NOW SIGNED, AND THE FINGERPRINT IS THE CANONICAL ONE.
    the_payload = json.loads(the_record.read_text(encoding="utf-8"))
    assert the_payload.get("the_approval_signature")
    the_fingerprint, the_error = gate.the_public_key_fingerprint(the_public)
    assert the_error == ""
    assert the_payload["the_approval_key_fingerprint"] == the_fingerprint


def test_the_real_approver_private_key_is_outside_the_repository():
    """THE TRUST ANCHOR MUST NOT LIVE INSIDE THE REPOSITORY."""
    the_private = (Path.home() / ".sir" / "approver" /
                   "approved_binding_private_key.pem")
    if not the_private.exists():
        pytest.skip("the approver private key is not provisioned on this machine")
    the_paths = {"repository": ROOT}
    the_inside, _the_reason = gate.the_path_is_inside_repository(
        the_private, the_paths)
    assert the_inside is False
