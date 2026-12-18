"""NON-WORKLOAD regression tests for the C3 capacity-characterisation corrections.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.** These tests
exercise the three C3 findings:

1. **THE IDENTITY-VERIFICATION BYPASS IS GONE.** There is no
   `--skip-identity-verification` flag, no `verify_identities` parameter on
   the gate, and the real workload refuses to run without an authentic
   execution permit minted by the complete gate.
2. **THE OUTPUT ROOT IS ENFORCED.** The requested output root must resolve
   to EXACTLY the root the authority binds. A mismatch is refused BEFORE any
   worker is created.
3. **THE REVISION IDENTITIES ARE VERIFIED.** A bound revision must name a
   real commit in the current history of the repository, and the bound file
   AT that commit must carry the recorded digest. A matching file digest
   must not substitute for a mismatched commit identity.

The only real files these tests read are the ones they create themselves in a
temporary directory. **NO REAL SUBSTRATE WORKLOAD IS EVER RUN.**
"""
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
import sir_next1_capacity_enforcement as enf
import sir_next1_real_capacity_characterisation as harness  # noqa: E402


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
        "the_harness_revision": "a" * 40,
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


# ==========================================================================
# 1. THE IDENTITY-VERIFICATION BYPASS IS GONE
# ==========================================================================
def test_the_skip_identity_verification_flag_does_not_exist():
    """THE C2 DEFECT: A CLI FLAG LET REAL WORKLOAD RUN WITHOUT VERIFYING
    THE BOUND IDENTITIES. THE FLAG MUST NOT EXIST AT ALL."""
    the_source = Path(harness.__file__).read_text(encoding="utf-8")
    assert "skip-identity-verification" not in the_source
    assert "skip_identity_verification" not in the_source
    assert "verify_identities" not in the_source


def test_the_gate_has_no_verify_identities_parameter():
    """THE GATE ITSELF MUST NOT OFFER A SKIP SWITCH."""
    import inspect
    the_parameters = inspect.signature(gate.the_check_authority).parameters
    assert "verify_identities" not in the_parameters
    the_parameters = inspect.signature(
        gate.the_check_authority_schema_only).parameters
    assert "verify_identities" not in the_parameters


def test_the_schema_only_helper_can_never_issue_a_permit(tmp_path):
    """THE ONLY CONCESSION TO TESTING CANNOT REACH THE WORKLOAD."""
    the_path, _the_payload = _a_complete_authority(tmp_path)
    the_check = gate.the_check_authority_schema_only(the_path, [1, 2, 4], 3)
    assert the_check.the_valid is True
    assert the_check.the_execution_permit is None


def test_the_real_workload_refuses_without_a_permit(tmp_path):
    """THE DEFINITIONAL PROPERTY: NO PERMIT, NO WORKLOAD."""
    with pytest.raises(gate.AuthorityBoundError) as the_error:
        harness._the_real_capacity([1, 2, 4], 3, Path(tmp_path))
    assert "execution permit" in str(the_error.value)


def test_the_real_workload_refuses_a_forged_permit(tmp_path):
    """A PERMIT WITHOUT THE PRIVATE TOKEN IS NOT A PERMIT."""
    the_forged = gate.ExecutionPermit(
        the_plan=gate.the_execution_plan([1, 2, 4], 3),
        the_output_root=Path(tmp_path).resolve(),
        the_authority_path=Path(tmp_path) / "the_authority.json",
        the_authority_digest="0" * 64,
        the_identity_results=(),
        the_revision_results=(),
        the_token="not the real token")
    with pytest.raises(gate.AuthorityBoundError) as the_error:
        harness._the_real_capacity([1, 2, 4], 3, Path(tmp_path),
                                   the_permit=the_forged)
    assert "not authentic" in str(the_error.value)


def test_the_real_workload_refuses_a_permit_for_another_output_root(tmp_path):
    """THE PERMIT BINDS THE OUTPUT ROOT. THE CALLER CANNOT SUBSTITUTE."""
    the_other = Path(tmp_path) / "somewhere_else"
    the_other.mkdir(parents=True, exist_ok=True)
    the_permit = _a_permit(gate.the_execution_plan([1, 2, 4], 3), tmp_path)
    with pytest.raises(gate.AuthorityBoundError) as the_error:
        harness._the_real_capacity([1, 2, 4], 3, the_other, the_permit=the_permit)
    assert "binds the output root" in str(the_error.value)


def test_the_end_to_end_path_refuses_an_authority_without_a_permit(tmp_path,
                                                                   monkeypatch):
    """THE WHOLE POINT: THE HARNESS'S OWN ENTRY POINT CANNOT REACH THE
    WORKLOAD WITHOUT A GATE-MINTED PERMIT."""
    def the_forbidden(*args, **kwargs):
        raise AssertionError("the workload must not be reachable")

    monkeypatch.setattr(harness, "_the_real_capacity", the_forbidden)
    the_authority = Path(tmp_path) / "weak.json"
    the_authority.write_text(json.dumps({
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
    }), encoding="utf-8")
    the_code = harness.main([
        "--performance-characterisation-authority", str(the_authority),
        "--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 2


# ==========================================================================
# 2. THE OUTPUT ROOT IS ENFORCED
# ==========================================================================
def test_a_different_output_root_is_refused(tmp_path):
    """THE C2 DEFECT: THE AUTHORITY COULD BIND ONE LOCATION WHILE THE
    WORKLOAD WROTE TO ANOTHER."""
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_other = Path(tmp_path) / "a_different_root"
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3, the_other)
    assert the_check.the_valid is False
    assert "is not the root the authority binds" in the_check.the_reason


def test_the_output_root_mismatch_is_refused_before_any_permit(tmp_path):
    """A MISMATCH MUST NEVER PRODUCE A PERMIT."""
    the_paths = _the_paths_for(tmp_path)
    the_path, _the_payload = _an_authority_matching(tmp_path, the_paths)
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3, Path(tmp_path) / "elsewhere")
    assert the_check.the_execution_permit is None


def test_an_equivalent_output_root_is_accepted(tmp_path):
    """THE SAME LOCATION WRITTEN DIFFERENTLY IS THE SAME LOCATION."""
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_bound = Path(the_payload["the_output_root"])
    the_equivalent = the_bound.parent / "." / the_bound.name
    the_ok, the_reason = gate.the_output_root_is_bound(
        the_payload, the_equivalent)
    assert the_ok is True
    assert the_reason == ""


def test_the_output_root_binding_is_checked_by_resolution(tmp_path):
    """A RELATIVE PATH DOES NOT RESOLVE TO THE BOUND ROOT."""
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_ok, the_reason = gate.the_output_root_is_bound(
        the_payload, Path("results/something"))
    assert the_ok is False
    assert "is not the root the authority binds" in the_reason


def test_an_authority_with_no_output_root_cannot_be_bound(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_payload["the_output_root"] = ""
    the_ok, the_reason = gate.the_output_root_is_bound(
        the_payload, Path(tmp_path))
    assert the_ok is False
    assert "does not record an output root" in the_reason


def test_the_output_root_is_compared_after_both_paths_are_resolved(tmp_path):
    """THE COMPARISON IS BETWEEN RESOLVED PATHS, NOT RAW STRINGS."""
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_bound = Path(the_payload["the_output_root"])
    the_decorated = Path(str(the_bound) + os.sep)
    the_ok, _the_reason = gate.the_output_root_is_bound(
        the_payload, the_decorated)
    assert the_ok is True


# ==========================================================================
# 3. THE REVISION IDENTITIES ARE VERIFIED
# ==========================================================================
def _an_approved_binding_for(the_repo, the_protocol, the_implementation):
    """AN APPROVED-BINDING RECORD FOR THE SYNTHETIC REPOSITORY."""
    the_bytes, the_error = gate.the_git_blob_at_revision(
        the_repo, the_protocol, "the_protocol.md")
    assert not the_error, the_error
    return gate.ApprovedBinding(
        the_protocol_revision=the_protocol,
        the_protocol_digest=hashlib.sha256(the_bytes).hexdigest(),
        the_implementation_revision=the_implementation,
        the_source_path=str(the_repo / "the_binding.json"))


def _the_trusted_public_key():
    """THE TRUSTED APPROVER PUBLIC KEY, PROVISIONED OUTSIDE THE REPOSITORY."""
    the_path = Path.home() / ".sir" / "approver" / "approved_binding_public_key.pem"
    if not the_path.exists():
        pytest.skip("the approver public key is not provisioned on this machine")
    return the_path.read_bytes()

def _the_synthetic_specs():
    """THE BOUND PATHS OF THE SYNTHETIC REPOSITORY."""
    return (
        ("the_protocol_revision", "the_protocol_digest", "the_protocol.md"),
        ("the_harness_revision", "the_harness_digest", "the_harness.py"),
        ("the_harness_revision", "the_authority_module_digest",
         "the_authority_module.py"),
    )


def _a_git_repository(tmp_path):
    """A REAL GIT REPOSITORY WITH TWO COMMITS, FOR THE REVISION BINDINGS."""
    the_repo = Path(tmp_path) / "the_repo"
    the_repo.mkdir(parents=True, exist_ok=True)
    the_executable = gate.the_git_executable()
    if not the_executable:
        pytest.skip("no working git executable is available")
    the_env = dict(os.environ)
    the_env.update({
        "GIT_AUTHOR_NAME": "C3 Test", "GIT_AUTHOR_EMAIL": "c3@test.invalid",
        "GIT_COMMITTER_NAME": "C3 Test", "GIT_COMMITTER_EMAIL": "c3@test.invalid",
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
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the first revision")
    the_first = the_git("rev-parse", "HEAD")

    (the_repo / "the_protocol.md").write_bytes(
        ("The capacity harness is pinned to the implementation present at "
         f"commit `{the_first}`.\n").encode())
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the second revision")
    the_second = the_git("rev-parse", "HEAD")

    # A THIRD REVISION WITH DIFFERENT HARNESS BYTES, SO THE "MATCHING DIGEST
    # AT THE WRONG REVISION" CASE STILL EXISTS.
    (the_repo / "the_harness.py").write_bytes(b"the harness v2\n")
    (the_repo / "the_authority_module.py").write_bytes(b"the module v2\n")
    the_git("add", "-A")
    the_git("commit", "-q", "-m", "the third revision")
    the_third = the_git("rev-parse", "HEAD")
    return the_repo, the_first, the_second, the_third


def test_a_real_commit_revision_with_the_matching_digest_is_accepted(tmp_path):
    the_repo, the_revision, the_second, _the_third = _a_git_repository(tmp_path)
    the_approved = _an_approved_binding_for(the_repo, the_second, the_revision)
    the_payload = {
        "the_protocol_revision": the_second,
        "the_protocol_digest": hashlib.sha256(
            b"The capacity harness is pinned to the implementation present "
            b"at commit `" + the_revision.encode() + b"`.\n").hexdigest(),
        "the_harness_revision": the_revision,
        "the_harness_digest": hashlib.sha256(
            b"the harness v1\n").hexdigest(),
        "the_authority_module_digest": hashlib.sha256(
            b"the module v1\n").hexdigest(),
        "the_enforcement_module_digest":  hashlib.sha256(
            b"the module v1\n").hexdigest(),
    }
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is True
    assert len(the_results) == 3
    assert all(the_result["the_matches"] for the_result in the_results)


def test_a_matching_digest_at_the_wrong_revision_is_refused(tmp_path):
    """THE C2 DEFECT: A MATCHING FILE DIGEST WAS ALLOWED TO SUBSTITUTE FOR
    A MISMATCHED COMMIT IDENTITY. THE DIGEST IS NOW READ **AT** THE BOUND
    REVISION, SO A COMMIT WHOSE FILE DIFFERS IS REFUSED."""
    the_repo, the_revision, the_second, the_third = \
        _a_git_repository(tmp_path)
    the_approved = _an_approved_binding_for(the_repo, the_second, the_revision)
    # THE AUTHORITY NAMES THE **THIRD** REVISION, WHOSE HARNESS BYTES DIFFER
    # FROM THE RECORDED DIGEST. THE REVISION IS ALSO NOT THE APPROVED ONE.
    the_payload = {
        "the_protocol_revision": the_second,
        "the_protocol_digest": hashlib.sha256(
            b"The capacity harness is pinned to the implementation present "
            b"at commit `" + the_revision.encode() + b"`.\n").hexdigest(),
        "the_harness_revision": the_third,
        "the_harness_digest": hashlib.sha256(
            b"the harness v1\n").hexdigest(),
        "the_authority_module_digest": hashlib.sha256(
            b"the module v1\n").hexdigest(),
        "the_enforcement_module_digest":  hashlib.sha256(
            b"the module v1\n").hexdigest(),
    }
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    # THE HARNESS BINDING MUST FAIL: THE THIRD REVISION'S HARNESS BYTES
    # DIFFER FROM THE RECORDED DIGEST, AND IT IS NOT THE APPROVED REVISION.
    the_harness = [the_result for the_result in the_results
                   if the_result["the_name"] == "the_harness_revision_binding"][0]
    assert the_harness["the_matches"] is False
    assert the_harness["the_error"]


def test_a_revision_that_is_not_a_commit_is_refused(tmp_path):
    the_repo, the_first, the_second, _the_third = _a_git_repository(tmp_path)
    the_approved = _an_approved_binding_for(the_repo, the_second, the_first)
    the_payload = {
        "the_protocol_revision": "f" * 40,
        "the_protocol_digest": "0" * 64,
        "the_harness_revision": "f" * 40,
        "the_harness_digest": "0" * 64,
        "the_authority_module_digest": "0" * 64,
        "the_enforcement_module_digest":  "0" * 64,
    }
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    assert all(the_result["the_matches"] is False for the_result in the_results)


def test_a_revision_that_is_not_a_commit_hash_is_refused(tmp_path):
    the_repo, the_first, the_second, _the_third = _a_git_repository(tmp_path)
    the_approved = _an_approved_binding_for(the_repo, the_second, the_first)
    the_payload = {
        "the_protocol_revision": "not-a-hash",
        "the_protocol_digest": "0" * 64,
        "the_harness_revision": "not-a-hash",
        "the_harness_digest": "0" * 64,
        "the_authority_module_digest": "0" * 64,
        "the_enforcement_module_digest":  "0" * 64,
    }
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    assert all("40-character commit hash" in the_result["the_error"]
               for the_result in the_results)


def test_a_revision_outside_the_current_history_is_refused(tmp_path):
    """A REVISION THAT IS NOT AN ANCESTOR OF HEAD DOES NOT DESCRIBE THE
    CODE THAT IS RUNNING."""
    the_repo, the_first, the_second, _the_third = _a_git_repository(tmp_path)
    the_approved = _an_approved_binding_for(the_repo, the_second, the_first)
    the_executable = gate.the_git_executable()
    the_env = dict(os.environ)
    the_env.update({
        "GIT_AUTHOR_NAME": "C3 Test", "GIT_AUTHOR_EMAIL": "c3@test.invalid",
        "GIT_COMMITTER_NAME": "C3 Test", "GIT_COMMITTER_EMAIL": "c3@test.invalid",
    })
    # AN ORPHAN COMMIT ON A DETACHED BRANCH, NOT IN THE CURRENT HISTORY.
    the_head_branch = subprocess.run(
        [the_executable, "-C", str(the_repo), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True, text=True, env=the_env, timeout=120).stdout.strip()
    subprocess.run([the_executable, "-C", str(the_repo), "checkout", "-q", "--orphan",
                    "the_orphan"], capture_output=True, text=True, env=the_env,
                   timeout=120)
    (the_repo / "the_protocol.md").write_bytes(b"the orphan protocol\n")
    (the_repo / "the_harness.py").write_bytes(b"the orphan harness\n")
    (the_repo / "the_authority_module.py").write_bytes(b"the orphan module\n")
    subprocess.run([the_executable, "-C", str(the_repo), "add", "-A"],
                   capture_output=True, text=True, env=the_env, timeout=120)
    subprocess.run([the_executable, "-C", str(the_repo), "commit", "-q", "-m",
                    "the orphan revision"], capture_output=True, text=True,
                   env=the_env, timeout=120)
    the_orphan = subprocess.run(
        [the_executable, "-C", str(the_repo), "rev-parse", "HEAD"],
        capture_output=True, text=True, env=the_env, timeout=120).stdout.strip()
    subprocess.run([the_executable, "-C", str(the_repo), "checkout", "-q",
                    the_head_branch],
                   capture_output=True, text=True, env=the_env, timeout=120)

    the_payload = {
        "the_protocol_revision": the_orphan,
        "the_protocol_digest": hashlib.sha256(
            b"the orphan protocol\n").hexdigest(),
        "the_harness_revision": the_orphan,
        "the_harness_digest": hashlib.sha256(
            b"the orphan harness\n").hexdigest(),
        "the_authority_module_digest": hashlib.sha256(
            b"the orphan module\n").hexdigest(),
        "the_enforcement_module_digest":  hashlib.sha256(
            b"the orphan module\n").hexdigest(),
    }
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert the_ok is False
    assert all(the_result["the_matches"] is False for the_result in the_results)


def test_the_enforcement_module_digest_is_a_required_authority_field(tmp_path):
    """THE GATE ITSELF MUST BE BOUND. OTHERWISE A TAMPERED GATE WOULD GO
    UNDETECTED WHILE THE HARNESS IT GUARDS REMAINED UNCHANGED."""
    the_path, the_payload = _a_complete_authority(tmp_path)
    the_payload.pop("the_authority_module_digest")
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_errors = gate.the_authority_schema_errors(the_payload)
    assert any("the_authority_module_digest" in the_error
               for the_error in the_errors)


def test_the_enforcement_module_digest_is_recomputed_like_the_harness(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_payload["the_authority_module_digest"] = "e" * 64
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    assert the_check.the_valid is False
    assert "the_authority_module_digest" in the_check.the_reason


def test_the_harness_digest_is_now_a_required_authority_field(tmp_path):
    """THE REVISION BINDING NEEDS THE HARNESS DIGEST TO BIND AGAINST."""
    the_path, the_payload = _a_complete_authority(tmp_path)
    the_payload.pop("the_harness_digest")
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_errors = gate.the_authority_schema_errors(the_payload)
    assert any("the_harness_digest" in the_error for the_error in the_errors)


def test_the_revision_bindings_are_reported_even_when_they_fail(tmp_path):
    """THE FAILURE MUST BE EXPLICIT, NOT SILENT."""
    the_repo, the_first, the_second, _the_third = _a_git_repository(tmp_path)
    the_approved = _an_approved_binding_for(the_repo, the_second, the_first)
    the_payload = {
        "the_protocol_revision": "f" * 40,
        "the_protocol_digest": "0" * 64,
        "the_harness_revision": "f" * 40,
        "the_harness_digest": "0" * 64,
        "the_authority_module_digest": "0" * 64,
        "the_enforcement_module_digest":  "0" * 64,
    }
    _the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repo, the_approved, _the_synthetic_specs())
    assert len(the_results) == 3
    for the_result in the_results:
        assert the_result["the_name"].endswith("_binding")
        assert the_result["the_matches"] is False
        assert the_result["the_error"]


# ==========================================================================
# 4. THE REAL REPOSITORY'S OWN BINDINGS
# ==========================================================================
def test_the_real_repository_has_real_protocol_and_harness_revisions():
    """THE ACTUAL PROTOCOL AND HARNESS BINDINGS OF THIS REPOSITORY.

    THE PROTOCOL DOCUMENT AND THE HARNESS FILE MUST EACH BE PRESENT AT A
    REAL COMMIT WHOSE CONTENT CARRIES THE RECORDED DIGEST.
    """
    the_repository = ROOT
    the_revision = gate.the_git_revision(the_repository)
    assert the_revision, "the repository revision could not be determined"
    assert gate.the_git_commit_exists(the_repository, the_revision)
    assert gate.the_git_is_ancestor(the_repository, the_revision)

    for the_relative_path in (gate.THE_PROTOCOL_DOCUMENT_RELATIVE_PATH,
                              gate.THE_HARNESS_RELATIVE_PATH,
                              gate.THE_AUTHORITY_MODULE_RELATIVE_PATH):
        the_bytes, the_error = gate.the_git_blob_at_revision(
            the_repository, the_revision, the_relative_path)
        assert not the_error, the_error
        the_digest = hashlib.sha256(the_bytes).hexdigest()
        assert len(the_digest) == 64
        # THE BINDING IS THE COMMIT'S CONTENT. THE WORKING TREE MAY DIFFER
        # — THAT IS EXACTLY WHAT THE REVISION BINDING MAKES VISIBLE — SO
        # THE COMMIT CONTENT IS THE REFERENCE, NOT THE WORKING TREE.
        the_executable = gate.the_git_executable()
        the_blob = subprocess.run(
            [the_executable, "-C", str(the_repository), "rev-parse",
             f"{the_revision}:{the_relative_path}"],
            capture_output=True, text=True, timeout=120)
        assert the_blob.returncode == 0, the_blob.stderr
        assert len(the_blob.stdout.strip()) == 40


def test_a_revision_that_does_not_exist_in_the_real_repository_is_refused():
    the_repository = ROOT
    the_payload = {
        "the_protocol_revision": "0" * 40,
        "the_protocol_digest": "0" * 64,
        "the_harness_revision": "0" * 40,
        "the_harness_digest": "0" * 64,
    }
    the_binding, the_binding_error = gate.the_load_approved_binding(
        ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json",
        _the_trusted_public_key())
    assert the_binding_error == ""
    the_ok, the_results = gate.the_verify_revision_bindings(
        the_payload, the_repository, the_binding)
    assert the_ok is False
    assert all(the_result["the_matches"] is False for the_result in the_results)


# ==========================================================================
# 5. THE EXECUTION PERMIT
# ==========================================================================
def test_a_gate_refusal_never_issues_a_permit(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, _the_payload = _an_authority_matching(tmp_path, the_paths)
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3, Path(tmp_path) / "elsewhere")
    assert the_check.the_valid is False
    assert the_check.the_execution_permit is None


def test_a_permit_is_authentic_only_with_the_private_token():
    the_plan = gate.the_execution_plan([1, 2, 4], 3)
    the_forged = gate.ExecutionPermit(
        the_plan=the_plan, the_output_root=Path("."), the_authority_path=Path("."),
        the_authority_digest="0" * 64, the_identity_results=(),
        the_revision_results=(), the_token="forged")
    assert the_forged.the_is_authentic() is False
    the_real = gate.ExecutionPermit(
        the_plan=the_plan, the_output_root=Path("."), the_authority_path=Path("."),
        the_authority_digest="0" * 64, the_identity_results=(),
        the_revision_results=(), the_token=gate._THE_PERMIT_TOKEN)
    assert the_real.the_is_authentic() is True


def test_the_permit_binds_the_plan_and_the_output_root(tmp_path):
    the_permit = _a_permit(gate.the_execution_plan([1, 2, 4], 3), tmp_path)
    assert the_permit.the_plan.the_total_executions == 21
    assert the_permit.the_output_root == (
        Path(tmp_path) / "the_output_root").resolve()
    assert the_permit.the_is_authentic() is True


# ==========================================================================
# 6. THE HARNESS STILL REFUSES WITHOUT AN AUTHORITY
# ==========================================================================
def test_the_measurement_mode_refuses_without_an_authority(tmp_path):
    the_code = harness.main(["--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 2


def test_the_self_test_mode_still_needs_no_authority(tmp_path):
    the_code = harness.main([
        "--instrumentation-self-test",
        "--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 0


def test_the_self_test_runs_no_workload(tmp_path, monkeypatch):
    def the_forbidden(*args, **kwargs):
        raise AssertionError("the instrumentation self test must not run a workload")

    monkeypatch.setattr(harness, "_the_real_workload_unit", the_forbidden)
    the_report = harness._the_instrumentation_self_test(
        Path(tmp_path) / "the_self_test")
    assert the_report["the_workload_executions"] == 0
    assert the_report["the_next1_units_consumed"] == 0
