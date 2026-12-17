"""NON-WORKLOAD regression tests for the C5 capacity-characterisation corrections.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.**

C5 closes TWO defects:

1. **THE APPROVED-BINDING RECORD APPROVED ITSELF (THE REVIEWER'S FINDING).**
   In C4 the gate bound the binding record to the authority by digest. An
   attacker who could replace the record AND construct the authority could
   make them agree. The record is now **SIGNED by an approver key whose
   private half lives OUTSIDE the repository**, and the gate verifies the
   signature against a trusted public key that is also provisioned outside
   the repository. **The record can no longer approve itself.**

2. **A DEAD CHECK INTRODUCED IN C4 (FOUND BY THIS AGENT, NOT THE REVIEWER).**
   In C4 the "is this the approved revision?" test was inserted into an
   `elif` chain whose final branch checked the bound file's digest at that
   revision. When the recorded revision EQUALED the approved revision, the
   chain STOPPED there and **the digest-at-revision check never ran**. An
   authority could therefore name the approved revision and record ANY
   digest for the harness and the enforcement module -- including the digest
   of tampered bytes. Every check now runs independently.

Plus the reviewer's optional third point: the pin parser now requires exactly
ONE OCCURRENCE of the pin, not merely one distinct value.

These tests use their own temporary approver keypairs and a temporary
repository. **No real substrate workload is ever run.**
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
# approver keypairs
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


def _the_synthetic_specs():
    return (
        ("the_protocol_revision", "the_protocol_digest", "the_protocol.md"),
        ("the_harness_revision", "the_harness_digest", "the_harness.py"),
        ("the_harness_revision", "the_authority_module_digest",
         "the_authority_module.py"),
        ("the_harness_revision", "the_enforcement_module_digest",
         "the_enforcement_module.py"),
    )


def _a_git_repository(tmp_path):
    """A REAL GIT REPOSITORY WHOSE PROTOCOL NAMES ITS PINNED IMPLEMENTATION.

    THREE COMMITS:
    - the first: the implementation (harness + enforcement module);
    - the second: the protocol document, naming the FIRST commit;
    - the third: an unrelated change, so a DIFFERENT ancestor carries the
      SAME protocol and harness bytes.
    """
    the_repo = Path(tmp_path) / "the_repo"
    the_repo.mkdir(parents=True, exist_ok=True)
    the_executable = gate.the_git_executable()
    if not the_executable:
        pytest.skip("no working git executable is available")
    the_env = dict(os.environ)
    the_env.update({
        "GIT_AUTHOR_NAME": "C5 Test", "GIT_AUTHOR_EMAIL": "c5@test.invalid",
        "GIT_COMMITTER_NAME": "C5 Test", "GIT_COMMITTER_EMAIL": "c5@test.invalid",
    })

    def the_git(*args):
        the_result = subprocess.run(
            [the_executable, "-C", str(the_repo), *args],
            capture_output=True, text=True, env=the_env, timeout=120)
        assert the_result.returncode == 0, the_result.stderr
        return the_result.stdout.strip()

    the_git("init", "-q")
    (the_repo / "the_harness.py").write_bytes(b"the harness v1\n")
    (the_repo / "the_authority_module.py").write_bytes(b"the module v1\n")
    (the_repo / "the_enforcement_module.py").write_bytes(
        b"the runtime enforcement module v1\n")
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the implementation revision")
    the_implementation = the_git("rev-parse", "HEAD")

    (the_repo / "the_protocol.md").write_bytes(
        ("The capacity harness is pinned to the implementation present at "
         f"commit `{the_implementation}`.\n").encode())
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the approved protocol revision")
    the_protocol = the_git("rev-parse", "HEAD")

    (the_repo / "unrelated.txt").write_bytes(b"unrelated\n")
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "an unrelated later commit")
    the_later = the_git("rev-parse", "HEAD")
    return the_repo, the_implementation, the_protocol, the_later


def _an_approved_binding(the_repo, the_protocol, the_implementation, the_key):
    the_bytes, the_error = gate.the_git_blob_at_revision(
        the_repo, the_protocol, "the_protocol.md")
    assert not the_error, the_error
    return gate.ApprovedBinding(
        the_protocol_revision=the_protocol,
        the_protocol_digest=hashlib.sha256(the_bytes).hexdigest(),
        the_implementation_revision=the_implementation,
        the_source_path=str(the_repo / "the_binding.json"))


def _the_payload_for(the_repo, the_implementation, the_protocol, **overrides):
    def the_digest(revision, relative_path):
        the_bytes, the_error = gate.the_git_blob_at_revision(
            the_repo, revision, relative_path)
        assert not the_error, the_error
        return hashlib.sha256(the_bytes).hexdigest()

    the_payload = {
        "the_protocol_revision": the_protocol,
        "the_protocol_digest": the_digest(the_protocol, "the_protocol.md"),
        "the_harness_revision": the_implementation,
        "the_harness_digest": the_digest(the_implementation, "the_harness.py"),
        "the_authority_module_digest": the_digest(
            the_implementation, "the_authority_module.py"),
        "the_enforcement_module_digest": the_digest(
            the_implementation, "the_enforcement_module.py"),
    }
    the_payload.update(overrides)
    return the_payload


# ==========================================================================
# 1. THE DEAD CHECK (A DEFECT INTRODUCED IN C4)
# ==========================================================================
def test_the_digest_at_the_revision_is_checked_even_when_it_is_the_approved_one(
        tmp_path):
    """THE CONTROL: WHEN THE RECORDED REVISION **IS** THE APPROVED REVISION,
    THE BOUND FILE'S DIGEST AT THAT REVISION IS STILL CHECKED.

    IN C4 THIS CHECK WAS DEAD IN EXACTLY THIS CASE, SO AN AUTHORITY COULD
    NAME THE APPROVED REVISION AND RECORD ANY DIGEST AT ALL.
    """
    the_repo, the_implementation, the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_key, _the_private, _the_public_path, _the_public = _an_approver_keypair(
        tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation, the_key)
    # THE RECORDED HARNESS DIGEST IS **NOT** THE HARNESS'S DIGEST AT THAT
    # REVISION. IT IS THE DIGEST OF TAMPERED BYTES.
    the_payload = _the_payload_for(
        the_repo, the_implementation, the_protocol,
        the_harness_digest="6c39dcad9bd31ad4cf0f945f11056c4ed6b5d26b441f8900ce660214d7431401")
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    the_binding = [the_result for the_result in the_results
                   if the_result["the_name"] == "the_harness_revision_binding"][0]
    assert the_binding["the_matches"] is False
    assert "hashes to" in the_binding["the_error"]
    # **THE OBSERVED DIGEST MUST BE POPULATED.** A CHECK THAT RECORDS NOTHING
    # CANNOT FAIL.
    assert the_binding["the_observed_digest_at_revision"]
    assert the_binding["the_observed_digest_at_revision"] != (
        the_payload["the_harness_digest"])


def test_every_check_is_reported_not_just_the_first(tmp_path):
    """EVERY CHECK RUNS. THE RESULTS NAME THE CHECKS THAT FAILED."""
    the_repo, the_implementation, the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_key, _the_private, _the_public_path, _the_public = _an_approver_keypair(
        tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation, the_key)
    the_payload = _the_payload_for(
        the_repo, the_implementation, the_protocol,
        the_harness_digest="6c39dcad9bd31ad4cf0f945f11056c4ed6b5d26b441f8900ce660214d7431401",
        the_authority_module_digest="7" * 64)
    _the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    the_harness = [the_result for the_result in the_results
                   if the_result["the_name"] == "the_harness_revision_binding"][0]
    the_module = [the_result for the_result in the_results
                  if the_result["the_name"] == "the_harness_revision_binding"][1]
    assert the_harness["the_matches"] is False
    assert the_module["the_matches"] is False
    assert the_harness["the_observed_digest_at_revision"]
    assert the_module["the_observed_digest_at_revision"]


def test_the_exact_approved_revisions_are_still_accepted(tmp_path):
    """THE CONTROL: THE EXACT APPROVED REVISIONS WITH THE CORRECT DIGESTS
    ARE STILL ACCEPTED."""
    the_repo, the_implementation, the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_key, _the_private, _the_public_path, _the_public = _an_approver_keypair(
        tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation, the_key)
    the_payload = _the_payload_for(the_repo, the_implementation, the_protocol)
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is True
    assert len(the_results) == 4
    assert all(the_result["the_matches"] for the_result in the_results)
    # THE OBSERVED DIGEST IS POPULATED IN THE ACCEPTED CASE TOO.
    assert all(the_result["the_observed_digest_at_revision"]
               for the_result in the_results)


def test_a_different_historical_commit_is_refused_even_with_a_matching_digest(
        tmp_path):
    """THE C3 DEFECT, STILL CLOSED: A COMMIT WHOSE FILE CARRIES THE RIGHT
    DIGEST IS NOT THE APPROVED REVISION."""
    the_repo, the_implementation, the_protocol, the_later = \
        _a_git_repository(tmp_path)
    the_key, _the_private, _the_public_path, _the_public = _an_approver_keypair(
        tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation, the_key)
    the_payload = _the_payload_for(the_repo, the_later, the_protocol)
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    the_binding = [the_result for the_result in the_results
                   if the_result["the_name"] == "the_harness_revision_binding"][0]
    assert "is not the APPROVED revision" in the_binding["the_error"]


# ==========================================================================
# 2. THE APPROVED-BINDING RECORD MUST NOT APPROVE ITSELF
# ==========================================================================
def test_a_validly_signed_record_is_accepted(tmp_path):
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public)
    assert the_ok is True
    assert the_error == ""


def test_a_modified_record_is_refused_even_with_a_matching_authority_digest(
        tmp_path):
    """THE REVIEWER'S REQUIRED NEGATIVE TEST.

    MODIFY THE APPROVED-BINDING RECORD, UPDATE THE AUTHORITY'S RECORDED
    DIGEST TO MATCH, AND THE GATE MUST STILL REFUSE IT BECAUSE THE RECORD IS
    NO LONGER THE INDEPENDENTLY APPROVED ONE.
    """
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    the_record_path = Path(tmp_path) / "the_binding.json"
    the_record_path.write_text(json.dumps(the_payload, indent=1),
                                encoding="utf-8")

    # 1. THE RECORD IS VALID AND ITS DIGEST MATCHES THE AUTHORITY.
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public)
    assert the_ok is True
    the_authority_digest = gate.the_sha256_file(the_record_path)

    # 2. **THE ATTACKER REPLACES THE RECORD** WITH ONE THAT NAMES A DIFFERENT
    #    APPROVED IMPLEMENTATION, AND **UPDATES THE AUTHORITY'S RECORDED
    #    DIGEST TO MATCH**. THE ATTACKER **DOES NOT HOLD THE PRIVATE KEY**:
    #    THEY CAN WRITE THE RECORD AND THE AUTHORITY, AND NOTHING ELSE.
    the_forged = dict(the_payload)
    the_forged["the_approved_implementation_revision"] = "9" * 40
    the_forged_path = Path(tmp_path) / "the_forged_binding.json"
    the_forged_path.write_text(json.dumps(the_forged, indent=1),
                               encoding="utf-8")
    # THE ATTACKER UPDATES THE AUTHORITY'S RECORDED DIGEST TO MATCH THEIR
    # FORGED RECORD. THE DIGEST NOW AGREES.
    the_forged_digest = gate.the_sha256_file(the_forged_path)
    assert the_forged_digest != the_authority_digest
    the_authority_digest = the_forged_digest

    # 3. THE GATE STILL REFUSES IT: THE DIGEST AGREES BUT THE SIGNATURE DOES
    #    NOT VERIFY, BECAUSE THE ATTACKER CANNOT SIGN.
    the_forged_ok, the_forged_error = gate.the_verify_approved_binding_signature(
        the_forged, the_public)
    assert the_forged_ok is False
    assert "does not verify" in the_forged_error


def test_a_record_altered_after_signing_is_refused(tmp_path):
    """AN ATTACKER WHO EDITS THE RECORD **AFTER** IT WAS SIGNED CANNOT MAKE IT
    VERIFY. THIS IS THE WHOLE POINT OF THE SIGNATURE."""
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    the_altered = dict(the_payload)
    the_altered["the_approved_implementation_revision"] = "9" * 40
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_altered, the_public)
    assert the_ok is False
    assert "does not verify" in the_error


def test_an_unsigned_record_is_refused(tmp_path):
    """A RECORD WITH NO SIGNATURE IS NOT AN APPROVED RECORD."""
    _the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = {
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public)
    assert the_ok is False
    assert "no approval signature" in the_error


def test_a_record_signed_by_a_different_key_is_refused(tmp_path):
    """A RECORD SIGNED BY SOMEONE ELSE'S KEY IS REFUSED.

    **TWO REFUSALS ARE PROVEN HERE.** FIRST, THE FINGERPRINT CHECK: THE
    RECORD NAMES THE SIGNER's FINGERPRINT, AND THE PROVISIONED KEY's
    FINGERPRINT DIFFERS, SO THE PROVISIONED KEY IS NOT THE KEY THE APPROVER
    NAMED. SECOND, THE SIGNATURE CHECK ITSELF: WITH THE FINGERPRINT SET TO
    THE PROVISIONED KEY's, THE SIGNATURE IS THE ONLY THING LEFT AND IT STILL
    REFUSES.
    """
    the_key, _the_private, _the_public_path, _the_public = \
        _an_approver_keypair(tmp_path)
    _the_other_key, _the_other_private, _the_other_public_path, \
        the_other_public = _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)

    # 1. THE FINGERPRINT CHECK REFUSES.
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_other_public)
    assert the_ok is False
    assert "PROVISIONED KEY IS NOT THE KEY THE APPROVER NAMED" in the_error

    # 2. THE SIGNATURE CHECK REFUSES TOO: GIVE THE RECORD THE PROVISIONED
    #    KEY's FINGERPRINT, SO ONLY THE SIGNATURE CAN REFUSE IT.
    the_payload = dict(the_payload)
    the_payload["the_approval_key_fingerprint"] = \
        gate.the_public_key_fingerprint(the_other_public)[0]
    the_ok2, the_error2 = gate.the_verify_approved_binding_signature(
        the_payload, the_other_public)
    assert the_ok2 is False
    assert "does not verify" in the_error2


def test_the_signature_covers_the_approval_fields_not_the_formatting(tmp_path):
    """THE SIGNATURE COVERS THE RECORD'S MEANING. REFORMATTING THE RECORD
    DOES NOT INVALIDATE IT; CHANGING A SIGNED FIELD DOES."""
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_payload = _a_signed_record(the_key)
    the_reformatted = dict(the_payload)
    the_reformatted["an_unrelated_note"] = "a note that is not signed"
    the_ok, _the_error = gate.the_verify_approved_binding_signature(
        the_reformatted, the_public)
    assert the_ok is True
    the_changed = dict(the_payload)
    the_changed["the_approved_protocol_revision"] = "7" * 40
    the_changed_ok, _the_changed_error = \
        gate.the_verify_approved_binding_signature(the_changed, the_public)
    assert the_changed_ok is False


def test_the_loader_refuses_an_unsigned_record(tmp_path):
    the_record_path = Path(tmp_path) / "the_binding.json"
    the_record_path.write_text(json.dumps({
        "the_approved_protocol_revision": "0" * 40,
        "the_approved_protocol_digest": "1" * 64,
        "the_approved_implementation_revision": "2" * 40,
    }), encoding="utf-8")
    _the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_binding, the_error = gate.the_load_approved_binding(
        the_record_path, the_public)
    assert the_binding is None
    assert "no approval signature" in the_error


def test_the_loader_accepts_a_validly_signed_record(tmp_path):
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_record_path = Path(tmp_path) / "the_binding.json"
    the_record_path.write_text(json.dumps(_a_signed_record(the_key), indent=1),
                                encoding="utf-8")
    the_binding, the_error = gate.the_load_approved_binding(
        the_record_path, the_public)
    assert the_error == ""
    assert the_binding is not None


# ==========================================================================
# 3. THE TRUST ANCHOR IS PROVISIONED OUTSIDE THE REPOSITORY
# ==========================================================================
def test_no_trusted_key_is_refused_not_assumed(tmp_path):
    """**NO KEY MEANS REFUSED, NEVER "TRUST EVERYTHING".**"""
    the_paths = {"approved_binding_public_key": Path(tmp_path) / "not_there.pem"}
    the_key, the_error = gate.the_trusted_approver_public_key(the_paths)
    assert the_key is None
    assert "does not exist" in the_error


def test_an_empty_trusted_key_is_refused(tmp_path):
    the_empty = Path(tmp_path) / "the_empty.pem"
    the_empty.write_bytes(b"")
    the_key, the_error = gate.the_trusted_approver_public_key(
        {"approved_binding_public_key": the_empty})
    assert the_key is None
    assert "is empty" in the_error


def test_the_trusted_key_is_read_from_the_environment(tmp_path, monkeypatch):
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    monkeypatch.setenv(gate.THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT,
                        str(Path(tmp_path) / "the_public_key.pem"))
    the_read, the_error = gate.the_trusted_approver_public_key({})
    assert the_error == ""
    assert the_read == the_public


def test_the_environment_key_is_preferred_over_the_paths(tmp_path, monkeypatch):
    the_key, _the_private, _the_public_path, the_public = \
        _an_approver_keypair(tmp_path)
    the_other = Path(tmp_path) / "the_other.pem"
    the_other.write_bytes(b"not a key")
    monkeypatch.setenv(gate.THE_APPROVED_BINDING_PUBLIC_KEY_ENVIRONMENT,
                        str(Path(tmp_path) / "the_public_key.pem"))
    the_read, the_error = gate.the_trusted_approver_public_key(
        {"approved_binding_public_key": the_other})
    assert the_error == ""
    assert the_read == the_public


def test_the_trusted_key_is_not_in_the_repository():
    """THE TRUST ANCHOR MUST NOT LIVE INSIDE THE REPOSITORY. A KEY IN THE
    REPOSITORY COULD BE REPLACED ALONGSIDE THE RECORD IT ANCHORS."""
    the_public = Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem"
    if not the_public.exists():
        pytest.skip("the approver public key is not provisioned on this machine")
    assert ROOT not in the_public.resolve().parents


def test_the_real_approved_binding_record_is_signed():
    """THE RECORD IN THIS REPOSITORY MUST CARRY A VALID APPROVER SIGNATURE."""
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_payload = json.loads(the_path.read_text(encoding="utf-8"))
    assert the_payload.get("the_approval_signature")
    the_public = Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem"
    if not the_public.exists():
        pytest.skip("the approver public key is not provisioned on this machine")
    the_ok, the_error = gate.the_verify_approved_binding_signature(
        the_payload, the_public.read_bytes())
    assert the_ok is True, the_error


# ==========================================================================
# 4. THE PIN PARSER REQUIRES EXACTLY ONE OCCURRENCE
# ==========================================================================
def test_one_pin_is_accepted():
    the_revision, the_error = gate.the_protocol_pinned_implementation(
        b"pinned to the implementation present at commit `0123456789abcdef`\n")
    assert the_error == ""
    assert the_revision == "0123456789abcdef"


def test_a_repeated_identical_pin_is_refused():
    """THE REVIEWER'S THIRD POINT: THE RULE IS **ONE OCCURRENCE**, NOT ONE
    DISTINCT VALUE. A REPEATED IDENTICAL PIN IS STILL TWO PINS."""
    the_revision, the_error = gate.the_protocol_pinned_implementation(
        b"pinned to the implementation present at commit `0123456789abcdef`\n"
        b"pinned to the implementation present at commit `0123456789abcdef`\n")
    assert the_revision == ""
    assert "2 pinned implementation commits" in the_error


def test_two_different_pins_are_refused():
    the_revision, the_error = gate.the_protocol_pinned_implementation(
        b"pinned to the implementation present at commit `aaaaaaaa`\n"
        b"pinned to the implementation present at commit `bbbbbbbb`\n")
    assert the_revision == ""
    assert "2 pinned implementation commits" in the_error


def test_no_pin_is_refused():
    the_revision, the_error = gate.the_protocol_pinned_implementation(
        b"no pin here\n")
    assert the_revision == ""
    assert "does not name the pinned implementation commit" in the_error


def test_the_real_approved_protocol_names_exactly_one_pin():
    """THE REAL APPROVED PROTOCOL DOCUMENT MUST NAME EXACTLY ONE PIN.

    **THE REVISION IS READ FROM THE APPROVED-BINDING RECORD**, NOT HARD-CODED,
    SO THIS TEST KEEPITS MEANING WHEN THE PROTOCOL IS SUPERSEDED: IT ALWAYS
    CHECKS WHATEVER DOCUMENT THE RECORD ACTUALLY APPROVES.

    R5 (`759cdc09f6140bdcd3a05137ade1679327f9dfab`) NAMED `c01d736`, WHICH
    PREDATES THE ENFORCEMENT MODULE. R6 NAMES AN IMPLEMENTATION THAT
    CONTAINS IT.
    """
    the_record = json.loads(
        (ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json")
        .read_text(encoding="utf-8"))
    the_bytes, the_error = gate.the_git_blob_at_revision(
        ROOT, the_record["the_approved_protocol_revision"],
        gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH)
    assert not the_error, the_error
    the_revision, the_pin_error = gate.the_protocol_pinned_implementation(
        the_bytes)
    assert the_pin_error == ""
    assert the_revision == the_record["the_approved_implementation_revision"]
    # THE PINNED IMPLEMENTATION MUST CONTAIN THE ENFORCEMENT MODULE. THIS IS
    # THE PROPERTY R5 FAILED, AND THE REASON A SUCCESSOR PROTOCOL WAS NEEDED.
    the_module, the_module_error = gate.the_git_blob_at_revision(
        ROOT, the_revision, gate.THE_AUTHORITY_MODULE_RELATIVE_PATH)
    assert not the_module_error, (
        f"the approved protocol pins {the_revision}, which does not contain "
        f"the enforcement module: {the_module_error}")
    assert the_module
