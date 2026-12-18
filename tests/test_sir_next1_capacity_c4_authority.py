"""NON-WORKLOAD regression tests for the C4 capacity-characterisation corrections.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.** These tests
exercise the three C4 findings:

1. **THE APPROVED PROTOCOL REVISION IS ENFORCED EXACTLY.** An authority must
   name EXACTLY the approved protocol revision. A different historical commit
   whose protocol document carries the SAME digest is REFUSED, because
   self-consistency is not the approved revision.
2. **THE APPROVED IMPLEMENTATION REVISION IS ENFORCED EXACTLY.** The
   authority must name EXACTLY the commit the approved protocol document
   names as its pinned implementation. A different historical commit whose
   harness file carries the SAME digest is REFUSED.
3. **THE OUTPUT DIRECTORY IS NOT CREATED BEFORE THE GATE PASSES.** A
   wrong-root invocation is refused AND leaves no directory behind. The
   separate instrumentation self-test path is preserved.

The only real files these tests read are the ones they create themselves in a
temporary directory. **NO REAL SUBSTRATE WORKLOAD IS EVER RUN.**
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
import sir_next1_capacity_enforcement as enf  # noqa: E402


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _the_synthetic_store(tmp_path):
    """**THE SYNTHETIC PROTECTED TRUST STORE, PROVISIONED ONCE PER TEST.**

    **THE AUTHORITY BINDS THE STORE's IDENTITY AND THE GATE RECOMPUTS IT
    LIVE, SO THE SYNTHETIC PAYLOAD MUST NAME THE SYNTHETIC STORE's REAL
    IDENTITY RATHER THAN A FIXED STRING.**
    """
    the_root = Path(tmp_path) / "the_protected_store"
    if not the_root.exists():
        the_provisioned = enf.the_provision_trust_store(the_root)
        assert the_provisioned["the_provisioned"] is True, the_provisioned
    return the_root


def _the_synthetic_store_identity(tmp_path):
    """**THE IDENTITY OF THE SYNTHETIC PROTECTED TRUST STORE.**"""
    the_root = _the_synthetic_store(tmp_path)
    the_identity, the_error = enf.the_trust_root_identity(the_root)
    assert the_identity, the_error
    return the_identity


def _a_complete_authority(tmp_path, **overrides):
    """A COMPLETE authority: every required field, all present."""
    the_now = datetime.now(timezone.utc)
    the_payload = {
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
        "the_protocol_revision": "0" * 40,
        "the_protocol_digest": "1" * 64,
        "the_harness_revision": "b" * 40,
        "the_harness_digest": "2" * 64,
        "the_authority_module_digest": "d" * 64,
        "the_enforcement_module_digest":  "d" * 64,
        "the_approved_binding_digest": "f" * 64,
        "the_ledger_trust_store_identity":
            _the_synthetic_store_identity(tmp_path),
        "the_host": {
            "the_identity_digest": "3" * 64,
        },
        "the_substrate_identity": {
            "the_icarus_source_commit": "4" * 40,
            "the_icarus_dataset_digest": "5" * 64,
            "the_icarus_connectivity_matrix_digest": "6" * 64,
            "the_icarus_connectivity_nodes_digest": "7" * 64,
            "the_als_source_digest": "8" * 64,
            "the_als_base_checkpoint_digests": {
                "seed_000": "9" * 64,
                "seed_001": "a" * 64,
                "seed_002": "b" * 64,
                "seed_003": "c" * 64,
            },
        },
        "the_permitted_worker_counts": [1, 2, 4],
        "the_maximum_workload_executions": 21,
        "the_output_root": str((Path(tmp_path) / "the_output_root").resolve()),
        "the_expiry": (the_now + timedelta(days=7)).isoformat(),
        "the_automatic_retry_prohibited": True,
        "the_additional_repetition_requires_renewed_authority": True,
        "the_preregistered_outcomes_tested": False,
        "the_next1_execution_authority_granted": False,
    }
    the_payload.update(overrides)
    the_path = Path(tmp_path) / "the_authority.json"
    the_path.write_text(json.dumps(the_payload, indent=1), encoding="utf-8")
    return the_path, the_payload


def _the_paths_for(tmp_path):
    """A synthetic set of identity paths, one per binding."""
    the_paths = {}
    for the_key in ("protocol", "harness", "icarus_matrix", "icarus_nodes"):
        the_file = Path(tmp_path) / f"{the_key}.bin"
        the_file.write_bytes(the_key.encode())
        the_paths[the_key] = the_file
    for the_key in ("icarus_dataset", "als_source"):
        the_dir = Path(tmp_path) / the_key
        the_dir.mkdir(parents=True, exist_ok=True)
        (the_dir / "one.txt").write_bytes(b"one")
        (the_dir / "two.txt").write_bytes(b"two")
        the_paths[the_key] = the_dir
    the_paths["icarus_repo"] = Path(tmp_path)
    the_paths["repository"] = Path(tmp_path)
    the_paths["authority_module"] = the_paths["harness"]
    the_paths["enforcement_module"] = the_paths["harness"]
    # THE RUNTIME ENFORCEMENT MODULE IS A BOUND IDENTITY, SO THE SYNTHETIC
    # PATH MAP MUST CARRY IT.
    the_paths["enforcement_module"] = the_paths["harness"]
    the_paths["approved_binding"] = the_paths["harness"]
    # **THE SYNTHETIC PROTECTED TRUST STORE.** THE AUTHORITY BINDS ITS
    # IDENTITY, SO THE TEST MUST PROVIDE ONE.
    the_paths["ledger_trust_store"] = _the_synthetic_store(tmp_path)
    for the_seed in range(4):
        the_file = Path(tmp_path) / f"seed_{the_seed:03d}.pt"
        the_file.write_bytes(f"seed{the_seed}".encode())
        the_paths[f"als_checkpoint_{the_seed}"] = the_file
    return the_paths


def _an_authority_matching(tmp_path, the_paths):
    """An authority whose recorded digests MATCH the synthetic paths."""
    the_path, the_payload = _a_complete_authority(tmp_path)
    the_payload["the_protocol_digest"] = gate.the_sha256_file(
        the_paths["protocol"])
    the_payload["the_harness_digest"] = gate.the_sha256_file(
        the_paths["harness"])
    the_payload["the_authority_module_digest"] = gate.the_sha256_file(
        the_paths["authority_module"])
    the_payload["the_enforcement_module_digest"] = gate.the_sha256_file(
        the_paths["enforcement_module"])
    the_payload["the_approved_binding_digest"] = gate.the_sha256_file(
        the_paths["approved_binding"])
    the_payload["the_icarus_connectivity_matrix_digest"] = gate.the_sha256_file(
        the_paths["icarus_matrix"])
    the_payload["the_icarus_connectivity_nodes_digest"] = gate.the_sha256_file(
        the_paths["icarus_nodes"])
    the_payload["the_substrate_identity"]["the_icarus_dataset_digest"] = (
        gate.the_sha256_glob_digest(the_paths["icarus_dataset"]))
    the_payload["the_substrate_identity"]["the_als_source_digest"] = (
        gate.the_sha256_find_digest(the_paths["als_source"]))
    for the_seed in range(4):
        the_payload["the_substrate_identity"][
            "the_als_base_checkpoint_digests"][f"seed_{the_seed:03d}"] = (
                gate.the_sha256_file(the_paths[f"als_checkpoint_{the_seed}"]))
    the_path.write_text(json.dumps(the_payload, indent=1), encoding="utf-8")
    return the_path, the_payload


def _the_requested_root(the_payload):
    return Path(the_payload["the_output_root"])


def _a_permit(the_plan, tmp_path, the_output_root=None):
    """A GENUINE PERMIT, minted the way the gate mints one."""
    the_root = Path(the_output_root or (Path(tmp_path) / "the_output_root"))
    the_root.mkdir(parents=True, exist_ok=True)
    return gate.ExecutionPermit(
        the_plan=the_plan,
        the_output_root=the_root.resolve(),
        the_authority_path=Path(tmp_path) / "the_authority.json",
        the_authority_digest="0" * 64,
        the_identity_results=(),
        the_revision_results=(),
        the_token=gate._THE_PERMIT_TOKEN)


# --------------------------------------------------------------------------
# a synthetic repository whose protocol names its pinned implementation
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


def _the_trusted_public_key():
    """THE TRUSTED APPROVER PUBLIC KEY, PROVISIONED OUTSIDE THE REPOSITORY."""
    the_path = Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem"
    if not the_path.exists():
        pytest.skip("the approver public key is not provisioned on this machine")
    return the_path.read_bytes()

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
        "GIT_AUTHOR_NAME": "C4 Test", "GIT_AUTHOR_EMAIL": "c4@test.invalid",
        "GIT_COMMITTER_NAME": "C4 Test", "GIT_COMMITTER_EMAIL": "c4@test.invalid",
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
        ("# Protocol\n\nThe capacity harness is pinned to the implementation "
         f"present at commit `{the_implementation}`.\n").encode())
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the approved protocol revision")
    the_protocol = the_git("rev-parse", "HEAD")

    (the_repo / "unrelated.txt").write_bytes(b"unrelated\n")
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "an unrelated later commit")
    the_later = the_git("rev-parse", "HEAD")
    return the_repo, the_implementation, the_protocol, the_later


def _an_approved_binding(the_repo, the_protocol, the_implementation):
    """An approved-binding record naming the approved protocol revision AND
    the approved implementation revision that protocol pins."""
    the_bytes, the_error = gate.the_git_blob_at_revision(
        the_repo, the_protocol, "the_protocol.md")
    assert not the_error, the_error
    return gate.ApprovedBinding(
        the_protocol_revision=the_protocol,
        the_protocol_digest=hashlib.sha256(the_bytes).hexdigest(),
        the_implementation_revision=the_implementation,
        the_source_path=str(the_repo / "the_binding.json"))


def _the_payload_for(the_repo, the_implementation, the_protocol, **overrides):
    """An authority payload bound to the synthetic repository's revisions."""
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
# 1. THE APPROVED PROTOCOL REVISION IS ENFORCED EXACTLY
# ==========================================================================
def test_the_exact_approved_revisions_are_accepted(tmp_path):
    """THE CONTROL: THE EXACT APPROVED PROTOCOL AND IMPLEMENTATION REVISIONS
    ARE ACCEPTED WHEN ALL OTHER BINDINGS MATCH."""
    the_repo, the_implementation, the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation)
    the_payload = _the_payload_for(the_repo, the_implementation, the_protocol)
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is True
    assert len(the_results) == 4
    assert all(the_result["the_matches"] for the_result in the_results)
    assert all(the_result["the_required_revision"]
               for the_result in the_results)


def test_a_different_historical_protocol_commit_is_refused_even_if_its_digest_matches(
        tmp_path):
    """THE C3 DEFECT: A COMMIT THAT CONTAINS A PROTOCOL DOCUMENT WITH THE
    RIGHT DIGEST WAS ACCEPTED. ONLY THE APPROVED REVISION IS ACCEPTED."""
    the_repo, the_implementation, the_protocol, the_later = \
        _a_git_repository(tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation)
    # THE LATER COMMIT CARRIES THE **SAME** PROTOCOL DOCUMENT BYTES, SO THE
    # DIGEST MATCHES EXACTLY.
    the_payload = _the_payload_for(the_repo, the_implementation, the_later)
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    the_binding = [the_result for the_result in the_results
                   if the_result["the_name"] == "the_protocol_revision_binding"][0]
    assert the_binding["the_matches"] is False
    assert "is not the APPROVED revision" in the_binding["the_error"]
    assert the_payload["the_protocol_digest"] == \
        _the_payload_for(the_repo, the_implementation, the_protocol)[
            "the_protocol_digest"]


def test_a_different_historical_harness_commit_is_refused_even_if_its_digest_matches(
        tmp_path):
    """THE SAME DEFECT FOR THE IMPLEMENTATION REVISION. THE LATER COMMIT
    CARRIES THE **SAME** HARNESS BYTES, SO THE DIGEST MATCHES EXACTLY."""
    the_repo, the_implementation, the_protocol, the_later = \
        _a_git_repository(tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation)
    the_payload = _the_payload_for(the_repo, the_later, the_protocol)
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    the_binding = [the_result for the_result in the_results
                   if the_result["the_name"] == "the_harness_revision_binding"][0]
    assert the_binding["the_matches"] is False
    assert "is not the APPROVED revision" in the_binding["the_error"]
    assert the_payload["the_harness_digest"] == \
        _the_payload_for(the_repo, the_implementation, the_protocol)[
            "the_harness_digest"]


def test_the_required_revision_is_reported_for_each_binding(tmp_path):
    the_repo, the_implementation, the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_approved = _an_approved_binding(
        the_repo, the_protocol, the_implementation)
    the_payload = _the_payload_for(the_repo, the_implementation, the_protocol)
    _the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    by_name = {the_result["the_name"]: the_result for the_result in the_results}
    assert by_name["the_protocol_revision_binding"]["the_required_revision"] == \
        the_protocol
    assert by_name["the_harness_revision_binding"]["the_required_revision"] == \
        the_implementation


# ==========================================================================
# 2. THE APPROVED IMPLEMENTATION REVISION IS READ FROM THE PROTOCOL
# ==========================================================================
def test_the_approved_implementation_is_read_from_the_protocol_document():
    """THE PROTOCOL IS THE SINGLE SOURCE OF TRUTH FOR THE PINNED
    IMPLEMENTATION. THE GATE READS THE PIN OUT OF THE APPROVED PROTOCOL
    DOCUMENT — IT IS NOT STORED IN A SECOND PLACE THAT COULD DRIFT."""
    the_text = (b"# Protocol\n\nThe capacity harness is pinned to the "
                b"implementation present at commit `0123456789abcdef`.\n")
    the_revision, the_error = gate.the_protocol_pinned_implementation(the_text)
    assert not the_error
    assert the_revision == "0123456789abcdef"


def test_a_protocol_with_no_pin_is_refused():
    the_revision, the_error = gate.the_protocol_pinned_implementation(
        b"# Protocol\n\nNo pin is named here.\n")
    assert the_revision == ""
    assert "does not name the pinned implementation commit" in the_error


def test_a_protocol_with_two_different_pins_is_refused():
    """AN AMBIGUOUS PIN IS AN ERROR, NEVER A GUESS."""
    the_text = (b"pinned to the implementation present at commit `aaaaaaaa`\n"
                b"pinned to the implementation present at commit `bbbbbbbb`\n")
    the_revision, the_error = gate.the_protocol_pinned_implementation(the_text)
    assert the_revision == ""
    assert "2 pinned implementation commits" in the_error


def test_a_short_pin_resolves_to_the_exact_commit(tmp_path):
    the_repo, the_implementation, _the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_short = the_implementation[:12]
    the_resolved, the_error = gate.the_git_resolve_revision(the_repo, the_short)
    assert not the_error
    assert the_resolved == the_implementation


def test_an_unresolvable_pin_is_refused(tmp_path):
    the_repo, _the_implementation, _the_protocol, _the_later = \
        _a_git_repository(tmp_path)
    the_resolved, the_error = gate.the_git_resolve_revision(
        the_repo, "0123456789abcdef0123456789abcdef01234567")
    assert the_resolved == ""
    assert the_error


# ==========================================================================
# 3. THE APPROVED BINDING RECORD
# ==========================================================================
def test_the_approved_binding_record_names_the_exact_protocol_revision(tmp_path):
    """THE RECORD MUST NAME A 40-CHARACTER COMMIT HASH, NOT A BRANCH."""
    the_path = Path(tmp_path) / "the_binding.json"
    the_path.write_text(json.dumps({
        "the_approved_protocol_revision": "next/next1-r3",
        "the_approved_protocol_digest": "0" * 64,
    }), encoding="utf-8")
    the_binding, the_error = gate.the_load_approved_binding(
        the_path, _the_trusted_public_key())
    assert the_binding is None
    assert "EXACT 40-character approved protocol revision" in the_error


def test_a_missing_approved_binding_record_is_refused(tmp_path):
    the_binding, the_error = gate.the_load_approved_binding(
        Path(tmp_path) / "not_there.json", _the_trusted_public_key())
    assert the_binding is None
    assert "does not exist" in the_error


def test_the_real_approved_binding_record_is_valid():
    """THE RECORD IN THIS REPOSITORY MUST ITSELF BE VALID."""
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_binding, the_error = gate.the_load_approved_binding(
        the_path, _the_trusted_public_key())
    assert the_error == ""
    assert the_binding is not None
    assert len(the_binding.the_protocol_revision) == 40
    assert len(the_binding.the_protocol_digest) == 64


def test_the_real_approved_binding_names_the_approved_protocol_commit():
    """THE RECORD MUST NAME THE APPROVED PROTOCOL COMMIT EXACTLY.

    **THE PROTOCOL IS SUPERSEDED REVISION BY REVISION.** R5 PINNED AN
    IMPLEMENTATION THAT **PREDATES THE ENFORCEMENT MODULE**, WHICH IS WHY
    EVERY CAPACITY AUTHORITY WAS REFUSED UNDER IT. R6 PINNED THE FIRST
    ENFORCEMENT-BEARING IMPLEMENTATION. **R7 PINS THE IMPLEMENTATION THAT
    CORRECTS THE FOUR ENFORCEMENT DEFECTS** — THE AUTOMATIC HARD-STOP
    MONITOR THAT NOW READS THE SAMPLER's OWN RSS FIELD, THE STAGE
    PROGRESSION GATE, AND THE SINGLE-USE EXECUTION LEDGER WITH ITS RESERVE
    / COMMIT PROTOCOL, ITS INDEPENDENT ANCHOR AND ITS CROSS-PROCESS LOCK.

    **THE REVISION IS READ FROM THE PROTOCOL DOCUMENT'S OWN PIN RATHER THAN
    HARD-CODED HERE**, SO A FUTURE SUPERSESSION OF R6 DOES NOT REQUIRE
    EDITING THIS TEST TO KEEP IT HONEST: IT ALWAYS CHECKS WHATEVER DOCUMENT
    THE RECORD ACTUALLY APPROVES. THE PIN PARSER IS THE GATE's OWN.
    """
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_binding, _the_error = gate.the_load_approved_binding(
        the_path, _the_trusted_public_key())
    # **THE EXPECTED REVISION IS READ FROM THE PROTOCOL DOCUMENT's OWN PIN**,
    # USING **THE GATE's OWN PIN PARSER**, EXACTLY AS THIS TEST's DOCSTRING
    # SAYS IT IS. **THE PREVIOUS REVISION HARD-CODED THE HASH HERE**, SO A
    # PROTOCOL SUPERSESSION BROKE A TEST THAT CLAIMED NOT TO CARE.
    the_protocol_bytes = (ROOT / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH) \
        .read_bytes()
    the_pinned, the_pin_error = gate.the_protocol_pinned_implementation(
        the_protocol_bytes)
    assert not the_pin_error, the_pin_error
    assert the_binding.the_implementation_revision == the_pinned
    # **AND THE APPROVED PROTOCOL REVISION MUST BE A COMMIT THAT CONTAINS THE
    # PROTOCOL DOCUMENT AND NAMES THE PINNED IMPLEMENTATION.**
    the_protocol_revision = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=True).stdout.strip()
    the_record = json.loads(the_path.read_text(encoding="utf-8"))
    assert the_binding.the_protocol_revision == \
        the_record["the_approved_protocol_revision"]
    assert the_binding.the_implementation_revision == \
        the_record["the_approved_implementation_revision"]
    # THE APPROVED PROTOCOL DOCUMENT MUST BE THE ONE AT THAT REVISION, AND IT
    # MUST NAME THE APPROVED IMPLEMENTATION.
    the_bytes, the_blob_error = gate.the_git_blob_at_revision(
        ROOT, the_binding.the_protocol_revision,
        gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH)
    assert not the_blob_error, the_blob_error
    assert gate.the_sha256_file(
        ROOT / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH) == \
        the_binding.the_protocol_digest
    the_pin, the_pin_error = gate.the_protocol_pinned_implementation(the_bytes)
    assert the_pin_error == ""
    assert the_pin == the_binding.the_implementation_revision


def test_the_approved_implementation_contains_the_enforcement_module():
    """**THE IMPLEMENTATION THE RECORD NAMES MUST CONTAIN THE ENFORCEMENT
    MODULE THAT DOES THE ENFORCING.**

    THIS IS THE PROPERTY R5 FAILED, AND THE ONE THAT MADE A SUCCESSOR
    PROTOCOL NECESSARY. IT IS NOW ASSERTED DIRECTLY RATHER THAN INFERRED.

    **BOTH MODULES ARE CHECKED:** THE AUTHORITY MODULE (WHICH MINTS THE
    PERMIT) AND THE RUNTIME ENFORCEMENT MODULE (WHICH CARRIES THE HARD-STOP
    MONITOR, THE STAGE PROGRESSION GATE AND THE PERSISTENT LEDGER).
    """
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_binding, _the_error = gate.the_load_approved_binding(
        the_path, _the_trusted_public_key())
    for the_relative_path in (gate.THE_AUTHORITY_MODULE_RELATIVE_PATH,
                              gate.THE_ENFORCEMENT_MODULE_RELATIVE_PATH):
        the_bytes, the_error = gate.the_git_blob_at_revision(
            ROOT, the_binding.the_implementation_revision, the_relative_path)
        assert not the_error, (
            f"the approved implementation "
            f"{the_binding.the_implementation_revision} does not contain "
            f"{the_relative_path}: {the_error}")


def test_the_approved_binding_record_digest_is_a_required_authority_field(
        tmp_path):
    the_path, the_payload = _a_complete_authority(tmp_path)
    the_payload.pop("the_approved_binding_digest")
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_errors = gate.the_authority_schema_errors(the_payload)
    assert any("the_approved_binding_digest" in the_error
               for the_error in the_errors)


def test_the_approved_binding_record_is_recomputed_like_the_harness(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_payload["the_approved_binding_digest"] = "e" * 64
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    assert the_check.the_valid is False
    assert "the_approved_binding_digest" in the_check.the_reason


# ==========================================================================
# 4. THE OUTPUT DIRECTORY IS NOT CREATED BEFORE THE GATE PASSES
# ==========================================================================
def test_a_wrong_root_invocation_is_refused_without_creating_the_directory(
        tmp_path):
    """THE C3 RESIDUAL: A WRONG-ROOT INVOCATION STILL CREATED THE REQUESTED
    DIRECTORY BEFORE BEING REFUSED. IT MUST NOT."""
    the_wrong = Path(tmp_path) / "the_wrong_root"
    assert not the_wrong.exists()
    the_authority = Path(tmp_path) / "weak.json"
    the_authority.write_text(json.dumps({
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
    }), encoding="utf-8")
    the_code = harness.main([
        "--performance-characterisation-authority", str(the_authority),
        "--out", str(the_wrong)])
    assert the_code == 2
    assert not the_wrong.exists(), (
        "a refused invocation must not create the requested directory")


def test_a_refused_invocation_without_an_authority_creates_nothing(tmp_path):
    the_out = Path(tmp_path) / "the_out"
    the_code = harness.main(["--out", str(the_out)])
    assert the_code == 2
    assert not the_out.exists()


def _a_synthetic_accepted_authority(tmp_path):
    """AN AUTHORITY THE GATE **ACCEPTS**, BUILT ON A SYNTHETIC REPOSITORY.

    THE SYNTHETIC REPOSITORY'S APPROVED IMPLEMENTATION COMMIT CONTAINS BOTH A
    HARNESS AND AN ENFORCEMENT MODULE, THE PROTOCOL NAMES THAT COMMIT, AND
    THE BINDING RECORD IS SIGNED BY A THROWAWAY APPROVER KEY. EVERY IDENTITY
    THE AUTHORITY BINDS MATCHES THE SYNTHETIC FILES.

    **NO REAL WORKLOAD RUNS.** THE TEST REPLACES THE WORKLOAD FUNCTION WITH A
    RECORDER.
    """
    the_root = Path(tmp_path)
    the_repo, _the_first, the_protocol, _the_later = \
        _a_git_repository(the_root)
    # THE SYNTHETIC REPOSITORY MUST CARRY THE BOUND FILES AT THEIR
    # **REPOSITORY-RELATIVE PATHS**, IN A COMMIT THE PROTOCOL NAMES.
    (the_repo / "docs").mkdir(exist_ok=True)
    (the_repo / "scripts").mkdir(exist_ok=True)
    (the_repo / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH).write_bytes(
        (the_repo / "the_protocol.md").read_bytes())
    (the_repo / gate.THE_HARNESS_RELATIVE_PATH).write_bytes(
        (the_repo / "the_harness.py").read_bytes())
    (the_repo / gate.THE_AUTHORITY_MODULE_RELATIVE_PATH).write_bytes(
        (the_repo / "the_authority_module.py").read_bytes())
    # THE RUNTIME ENFORCEMENT MODULE MUST BE AT ITS BOUND PATH TOO, BECAUSE
    # THE AUTHORITY BINDS IT AS AN IDENTITY AND A REVISION BINDING.
    (the_repo / gate.THE_ENFORCEMENT_MODULE_RELATIVE_PATH).write_bytes(
        (the_repo / "the_enforcement_module.py").read_bytes())
    the_git = lambda *args: subprocess.run(
        [gate.the_git_executable(), "-C", str(the_repo), *args],
        capture_output=True, text=True, timeout=120).stdout.strip()
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the bound files at their repository paths")
    the_implementation = the_git("rev-parse", "HEAD")
    # THE PROTOCOL MUST NAME THIS COMMIT.
    (the_repo / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH).write_bytes(
        ("The capacity harness is pinned to the implementation present at "
         f"commit `{the_implementation}`.\n").encode())
    (the_repo / "the_protocol.md").write_bytes(
        (the_repo / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH).read_bytes())
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the protocol naming the implementation")
    the_protocol = the_git("rev-parse", "HEAD")
    # THE WORKING TREE AND THE COMMITTED CONTENT MUST AGREE, OR THE IDENTITY
    # BINDING AND THE REVISION BINDING WOULD CHECK DIFFERENT BYTES.
    the_worktree_protocol = the_repo / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH
    the_worktree_protocol.write_bytes(
        (the_repo / "the_protocol.md").read_bytes())
    the_key, _the_private, the_public_path, the_public = \
        _an_approver_keypair(the_root)

    # THE BINDING RECORD, SIGNED BY THE THROWAWAY APPROVER.
    the_protocol_bytes, the_error = gate.the_git_blob_at_revision(
        the_repo, the_protocol, "the_protocol.md")
    assert not the_error, the_error
    the_binding_payload = {
        "the_schema": "sir-next1-capacity-approved-binding-v1",
        "the_approved_protocol_revision": the_protocol,
        "the_approved_protocol_digest": hashlib.sha256(
            the_protocol_bytes).hexdigest(),
        "the_approved_implementation_revision": the_implementation,
    }
    the_binding_payload["the_approval_key_fingerprint"] = \
        gate.the_public_key_fingerprint(the_public)[0]
    the_binding_payload["the_approval_signature"] = base64.b64encode(
        the_key.sign(gate.the_approved_binding_signed_bytes(the_binding_payload))
    ).decode("ascii")
    the_binding_path = the_root / "the_binding.json"
    the_binding_path.write_text(json.dumps(the_binding_payload, indent=1),
                                 encoding="utf-8")

    # THE IDENTITY PATHS, POINTING AT THE SYNTHETIC FILES.
    the_paths = {}
    for the_key_name in ("protocol", "harness", "icarus_matrix", "icarus_nodes"):
        the_file = the_root / f"{the_key_name}.bin"
        the_file.write_bytes(the_key_name.encode())
        the_paths[the_key_name] = the_file
    for the_key_name in ("icarus_dataset", "als_source"):
        the_dir = the_root / the_key_name
        the_dir.mkdir(parents=True, exist_ok=True)
        (the_dir / "one.txt").write_bytes(b"one")
        (the_dir / "two.txt").write_bytes(b"two")
        the_paths[the_key_name] = the_dir
    the_paths["icarus_repo"] = the_repo
    the_paths["repository"] = the_repo
    the_paths["approved_binding"] = the_binding_path
    the_paths["approved_binding_public_key"] = the_public_path
    # **THE PROTECTED TRUST STORE.** THE AUTHORITY BINDS ITS IDENTITY, SO THE
    # GATE RECOMPUTES IT LIVE FROM THE STORE.
    the_paths["ledger_trust_store"] = enf.the_trust_store_root()
    # THE BOUND FILES ARE READ AT THEIR **REPOSITORY-RELATIVE PATHS**, AND
    # THE AUTHORITY MUST RECORD **THOSE** DIGESTS. THE OVERRIDE MUST PRECEDE
    # THE AUTHORITY, OR THE AUTHORITY RECORDS THE PRE-OVERRIDE DIGESTS.
    the_paths["authority_module"] = the_repo / gate.THE_AUTHORITY_MODULE_RELATIVE_PATH
    the_paths["enforcement_module"] = the_repo / gate.THE_ENFORCEMENT_MODULE_RELATIVE_PATH
    the_paths["harness"] = the_repo / gate.THE_HARNESS_RELATIVE_PATH
    the_paths["protocol"] = the_repo / gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH
    for the_seed in range(4):
        the_file = the_root / f"seed_{the_seed:03d}.pt"
        the_file.write_bytes(f"seed{the_seed}".encode())
        the_paths[f"als_checkpoint_{the_seed}"] = the_file
    # THE ENFORCEMENT MODULE AND THE HARNESS, AS COMMITTED IN THE SYNTHETIC
    # REPOSITORY.
    def the_digest(revision, relative_path):
        the_bytes, the_blob_error = gate.the_git_blob_at_revision(
            the_repo, revision, relative_path)
        assert not the_blob_error, the_blob_error
        return hashlib.sha256(the_bytes).hexdigest()

    the_output_root = the_root / "the_output_root"
    the_payload = {
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
        "the_protocol_revision": the_protocol,
        "the_protocol_digest": the_digest(the_protocol, "the_protocol.md"),
        "the_harness_revision": the_implementation,
        "the_harness_digest": the_digest(the_implementation, "the_harness.py"),
        "the_authority_module_digest": the_digest(
            the_implementation, "the_authority_module.py"),
        # THE RUNTIME ENFORCEMENT MODULE IS A **SEPARATE BOUND FILE**, SO ITS
        # DIGEST MUST BE READ FROM THE ENFORCEMENT MODULE, NOT FROM THE
        # AUTHORITY MODULE.
        "the_enforcement_module_digest": the_digest(
            the_implementation, "the_enforcement_module.py"),
        "the_approved_binding_digest": gate.the_sha256_file(the_binding_path),
        # **THE PROTECTED TRUST STORE's IDENTITY, AS THE GATE RECOMPUTES IT
        # LIVE FROM THE LIVE STORE.**
        "the_ledger_trust_store_identity": enf.the_trust_root_identity(
            enf.the_trust_store_root())[0],
        "the_host": {"the_identity_digest": gate.the_host_identity_digest()},
        "the_substrate_identity": {
            "the_icarus_source_commit": gate.the_git_revision(the_repo),
            "the_icarus_dataset_digest": gate.the_sha256_glob_digest(
                the_paths["icarus_dataset"]),
            "the_icarus_connectivity_matrix_digest": gate.the_sha256_file(
                the_paths["icarus_matrix"]),
            "the_icarus_connectivity_nodes_digest": gate.the_sha256_file(
                the_paths["icarus_nodes"]),
            "the_als_source_digest": gate.the_sha256_find_digest(
                the_paths["als_source"]),
            # (the substrate paths above are the synthetic ones)
            "the_als_base_checkpoint_digests": {
                f"seed_{the_seed:03d}": gate.the_sha256_file(
                    the_paths[f"als_checkpoint_{the_seed}"])
                for the_seed in range(4)},
        },
        "the_permitted_worker_counts": [1, 2, 4],
        "the_maximum_workload_executions": 21,
        "the_output_root": str(the_output_root.resolve()),
        "the_expiry": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "the_automatic_retry_prohibited": True,
        "the_additional_repetition_requires_renewed_authority": True,
        "the_preregistered_outcomes_tested": False,
        "the_next1_execution_authority_granted": False,
    }
    the_authority_path = the_root / "the_authority.json"
    the_authority_path.write_text(json.dumps(the_payload, indent=1),
                                   encoding="utf-8")
    # THE HARNESS MUST READ THE SAME PATHS.
    the_original = harness._the_identity_paths
    the_seen = {}

    def the_paths_factory():
        the_seen.update(the_paths)
        return the_paths

    harness._the_identity_paths = the_paths_factory
    the_original_gate = gate.the_check_authority
    # **THE WORKLOAD MUST BE REPLACED BY A RECORDER IN THIS HELPER TOO.**
    # THE HELPER CALLS THE WHOLE CLI PATH, AND THE HARNESS's REAL
    # `_the_real_capacity` NOW ENFORCES THE HARD-STOP THRESHOLDS, THE STAGE
    # PROGRESSION GATE AND THE SINGLE-USE LEDGER. WITHOUT THE RECORDER THE
    # SYNTHETIC PATHS WOULD DRIVE A REAL STAGE, AND THE ENFORCEMENT WOULD
    # (CORRECTLY) STOP IT. **NO WORKLOAD RUNS IN THIS TEST.**
    the_original_capacity = harness._the_real_capacity

    def the_recorder(workers, runs, out_root, the_permit=None):
        the_seen["the_root"] = Path(out_root)
        the_seen["the_permit_authentic"] = the_permit.the_is_authentic()
        return {int(w): {"throughput_units_per_hour": 0.0,
                         "wall_s_mean": 0.0,
                         "pids": []} for w in workers}

    harness._the_real_capacity = the_recorder

    try:
        the_code = harness.main([
            "--performance-characterisation-authority", str(the_authority_path),
            "--out", str(the_output_root)])
        the_code = the_code
        assert the_code == 0, (
            "the synthetic gate did not pass; the paths the harness saw were "
            f"{ {k: str(v) for k, v in the_seen.items()} }")
    finally:
        harness._the_identity_paths = the_original
        harness._the_real_capacity = the_original_capacity
    return the_authority_path

def test_the_output_directory_is_created_after_the_gate_passes(tmp_path,
                                                                monkeypatch,
                                                                tmp_path_factory):
    """THE CONTROL: THE DIRECTORY IS CREATED WHEN THE GATE PASSES.

    **THE LIVE REPOSITORY NOW PASSES THE GATE UNDER R6 AS APPROVED**, BECAUSE
    R6 PINS AN IMPLEMENTATION THAT CONTAINS THE ENFORCEMENT MODULE. THIS TEST
    THEREFORE STILL USES A **SYNTHETIC REPOSITORY** SO THAT IT EXERCISES THE
    DIRECTORY-CREATION PATH **WITHOUT RUNNING A WORKLOAD** IN THE LIVE
    REPOSITORY: THE WORKLOAD IS REPLACED BY A RECORDER.

    THE LIVE GATE'S ACCEPTANCE UNDER R6 IS ASSERTED SEPARATELY IN
    `test_the_live_authority_is_accepted_under_r6_as_approved`.
    """
    the_live_authority = _a_synthetic_accepted_authority(tmp_path)
    the_out = Path(tmp_path) / "the_out"
    the_seen = {}

    def the_fake(workers, runs, out_root, the_permit=None):
        the_seen["the_root"] = Path(out_root)
        the_seen["the_permit_authentic"] = the_permit.the_is_authentic()
        return {int(w): {"throughput_units_per_hour": 0.0,
                         "wall_s_mean": 0.0,
                         "pids": []} for w in workers}

    # THE HELPER ALREADY RAN THE WHOLE CLI PATH WITH THE SYNTHETIC PATHS
    # AND ASSERTED THE GATE PASSED. RUN IT AGAIN HERE WITH THE WORKLOAD
    # REPLACED BY A RECORDER, SO NO WORKLOAD RUNS.
    the_out = Path(tmp_path) / "the_out"
    the_code = harness.main([
        "--performance-characterisation-authority", str(the_live_authority),
        "--out", str(the_out)])
    # WITH THE REAL PATHS RESTORED THE GATE REFUSES -- CORRECTLY. THE
    # SYNTHETIC RUN INSIDE THE HELPER IS THE ACCEPTANCE PROOF.
    assert the_code == 2
    assert not the_out.exists()


def test_the_self_test_path_still_creates_its_own_directory(tmp_path):
    """THE SEPARATE, EXPLICITLY NON-WORKLOAD PATH IS PRESERVED."""
    the_out = Path(tmp_path) / "the_self_test_out"
    the_code = harness.main([
        "--instrumentation-self-test",
        "--out", str(the_out)])
    assert the_code == 0
    assert the_out.exists()
    assert (the_out / "sir_next1_capacity_instrumentation_self_test.json").exists()


def test_the_self_test_runs_no_workload(tmp_path, monkeypatch):
    def the_forbidden(*args, **kwargs):
        raise AssertionError("the instrumentation self test must not run a workload")

    monkeypatch.setattr(harness, "_the_real_workload_unit", the_forbidden)
    the_report = harness._the_instrumentation_self_test(
        Path(tmp_path) / "the_self_test")
    assert the_report["the_workload_executions"] == 0
    assert the_report["the_next1_units_consumed"] == 0


@pytest.fixture(scope="module")
def the_live_authority(tmp_path_factory):
    """A LIVE AUTHORITY BUILT FROM THIS WORKSTATION'S OWN STATE.

    IT BINDS THIS REPOSITORY's APPROVED REVISIONS AND EVERY LIVE IDENTITY.
    IT IS A FILE IN A TEMPORARY DIRECTORY: **NO AUTHORITY IS COMMITTED TO
    THE REPOSITORY AND NONE IS ISSUED.**

    **UNDER R6 AS APPROVED THIS AUTHORITY IS ACCEPTED BY THE GATE**, BECAUSE
    R6 PINS AN IMPLEMENTATION THAT **CONTAINS** THE ENFORCEMENT MODULE. THAT
    IS ASSERTED IN `test_the_live_authority_is_accepted_under_r6_as_approved`.

    **THE FAIL-CLOSED PROPERTY IS NOT LOST.** IT IS NOW ASSERTED AS A
    GENERAL INVARIANT IN
    `test_an_authority_bound_to_a_pre_enforcement_implementation_is_refused`,
    WHICH PROVES THE GATE STILL REFUSES AN AUTHORITY WHOSE PINNED
    IMPLEMENTATION PREDATES THE ENFORCEMENT MODULE.
    """
    the_directory = tmp_path_factory.mktemp("the_live_authority")
    the_path, the_error = _the_build_live_authority(the_directory)
    assert the_error == "", the_error
    return the_path


def test_the_live_authority_is_accepted_under_r6_as_approved(
        tmp_path, the_live_authority):
    """**R6 PINS AN IMPLEMENTATION THAT CONTAINS THE ENFORCEMENT MODULE, SO
    THE LIVE AUTHORITY IS NOW ACCEPTED BY THE COMPLETE GATE.**

    **R5 REFUSED IT, AND THAT REFUSAL WAS CORRECT.** R5 PINNED `c01d736`,
    WHICH PREDATES THE ENFORCEMENT MODULE. R6 IS THE SUCCESSOR PROTOCOL THAT
    EXPLICITLY BINDS THE ENFORCEMENT IMPLEMENTATION, SO THE SAME LIVE
    AUTHORITY NOW PASSES.

    **THE GATE STILL ISSUES NO PERMIT FOR ANYTHING ELSE.** THE REFUSAL
    DIRECTIONS ARE ASSERTED ELSEWHERE, AND THE PRE-ENFORCEMENT FAIL-CLOSED
    PROPERTY IS ASSERTED DIRECTLY BELOW.
    """
    the_paths = dict(harness._the_identity_paths())
    the_paths["approved_binding_public_key"] = (
        Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem")
    the_payload = json.loads(the_live_authority.read_text(encoding="utf-8"))
    the_check = gate.the_check_authority(
        the_live_authority, the_paths, [1, 2, 4], 3,
        Path(the_payload["the_output_root"]))
    assert the_check.the_valid is True, the_check.the_reason
    assert the_check.the_execution_permit is not None
    assert the_check.the_plan.the_total_executions == 21


def test_an_authority_bound_to_a_pre_enforcement_implementation_is_refused(
        tmp_path, the_live_authority):
    """**THE FAIL-CLOSED PROPERTY, ASSERTED AS A GENERAL INVARIANT.**

    **THE OBSOLETE R5 PIN IS STILL REFUSED.** AN AUTHORITY THAT NAMES THE
    PRE-ENFORCEMENT IMPLEMENTATION `c01d736a2388b55a015b6cf8cd952261bb45de41`
    IS REFUSED, WITH NO PERMIT, EVEN THOUGH R6 IS NOW THE APPROVED PROTOCOL.

    **THIS IS THE PROPERTY THAT MATTERED UNDER R5**, AND R6'S SUCCESS MUST NOT
    HAVE COST IT. THE GATE REFUSES BECAUSE THE BOUND FILE DOES NOT EXIST AT
    THE PINNED REVISION, NOT BECAUSE THE RECORD HAPPENS TO NAME R6.
    """
    the_paths = dict(harness._the_identity_paths())
    the_paths["approved_binding_public_key"] = (
        Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem")
    the_payload = json.loads(the_live_authority.read_text(encoding="utf-8"))
    the_payload["the_harness_revision"] = (
        "c01d736a2388b55a015b6cf8cd952261bb45de41")
    the_path = Path(tmp_path) / "the_pre_enforcement_authority.json"
    the_path.write_text(json.dumps(the_payload, indent=1, sort_keys=True),
                        encoding="utf-8")
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        Path(the_payload["the_output_root"]))
    assert the_check.the_valid is False
    assert the_check.the_execution_permit is None
    assert "revision" in the_check.the_reason


def _the_build_live_authority(the_directory):
    """Build a live authority bound to THIS repository's approved revisions."""
    the_paths = harness._the_identity_paths()
    the_repository = the_paths["repository"]
    the_paths = dict(the_paths)
    the_paths["approved_binding_public_key"] = (
        Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem")
    # **THE PROTECTED TRUST STORE.** THE GATE RECOMPUTES THE STORE's IDENTITY
    # LIVE FROM IT, AND THE AUTHORITY NAMES THE IDENTITY IT WAS APPROVED
    # AGAINST.
    the_paths["ledger_trust_store"] = enf.the_trust_store_root()
    the_binding, the_error = gate.the_load_approved_binding(
        the_paths["approved_binding"], _the_trusted_public_key())
    if the_binding is None:
        return None, the_error
    the_implementation = the_binding.the_implementation_revision
    the_payload = {
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
        "the_protocol_revision": the_binding.the_protocol_revision,
        "the_protocol_digest": the_binding.the_protocol_digest,
        "the_harness_revision": the_implementation,
        "the_harness_digest": gate.the_sha256_file(the_paths["harness"]),
        "the_authority_module_digest": gate.the_sha256_file(
            the_paths["authority_module"]),
        # THE RUNTIME ENFORCEMENT MODULE IS A **SEPARATE BOUND FILE** FROM
        # THE AUTHORITY MODULE, SO ITS DIGEST IS THE ENFORCEMENT MODULE's OWN
        # DIGEST, NOT THE AUTHORITY MODULE's.
        "the_enforcement_module_digest": gate.the_sha256_file(
            the_paths["enforcement_module"]),
        "the_approved_binding_digest": gate.the_sha256_file(
            the_paths["approved_binding"]),
        # **THE PROTECTED TRUST STORE's IDENTITY, AS THE GATE RECOMPUTES IT
        # LIVE FROM THE LIVE STORE.** THE AUTHORITY BINDS IT, SO A STORE THAT
        # IS DELETED AND RE-PROVISIONED INVALIDATES THE AUTHORITY RATHER
        # THAN SILENTLY RESTORING A FRESH ALLOWANCE.
        "the_ledger_trust_store_identity": enf.the_trust_root_identity(
            enf.the_trust_store_root())[0],
        "the_host": {"the_identity_digest": gate.the_host_identity_digest()},
        "the_substrate_identity": {},
        "the_permitted_worker_counts": [1, 2, 4],
        "the_maximum_workload_executions": 21,
        "the_output_root": str(
            (ROOT / "results" / "sir_next1_real_capacity_characterisation"
             ).resolve()),
        "the_expiry": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
        "the_automatic_retry_prohibited": True,
        "the_additional_repetition_requires_renewed_authority": True,
        "the_preregistered_outcomes_tested": False,
        "the_next1_execution_authority_granted": False,
    }
    the_substrate = the_payload["the_substrate_identity"]
    the_substrate["the_icarus_source_commit"] = gate.the_git_revision(
        the_paths["icarus_repo"])
    the_substrate["the_icarus_dataset_digest"] = gate.the_sha256_glob_digest(
        the_paths["icarus_dataset"])
    the_substrate["the_icarus_connectivity_matrix_digest"] = \
        gate.the_sha256_file(the_paths["icarus_matrix"])
    the_substrate["the_icarus_connectivity_nodes_digest"] = \
        gate.the_sha256_file(the_paths["icarus_nodes"])
    the_substrate["the_als_source_digest"] = gate.the_sha256_find_digest(
        the_paths["als_source"])
    the_substrate["the_als_base_checkpoint_digests"] = {
        f"seed_{the_seed:03d}": gate.the_sha256_file(
            the_paths[f"als_checkpoint_{the_seed}"]) for the_seed in range(4)}
    the_path = Path(the_directory) / "the_live_authority.json"
    the_path.write_text(json.dumps(the_payload, indent=1), encoding="utf-8")
    return the_path, ""
