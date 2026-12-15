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
        "the_approved_binding_digest": "f" * 64,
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
    the_paths["approved_binding"] = the_paths["harness"]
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
def _the_synthetic_specs():
    return (
        ("the_protocol_revision", "the_protocol_digest", "the_protocol.md"),
        ("the_harness_revision", "the_harness_digest", "the_harness.py"),
        ("the_harness_revision", "the_authority_module_digest",
         "the_authority_module.py"),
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
    assert len(the_results) == 3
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
    assert "more than one pinned implementation commit" in the_error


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
    the_binding, the_error = gate.the_load_approved_binding(the_path)
    assert the_binding is None
    assert "EXACT 40-character approved protocol revision" in the_error


def test_a_missing_approved_binding_record_is_refused(tmp_path):
    the_binding, the_error = gate.the_load_approved_binding(
        Path(tmp_path) / "not_there.json")
    assert the_binding is None
    assert "does not exist" in the_error


def test_the_real_approved_binding_record_is_valid():
    """THE RECORD IN THIS REPOSITORY MUST ITSELF BE VALID."""
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_binding, the_error = gate.the_load_approved_binding(the_path)
    assert the_error == ""
    assert the_binding is not None
    assert len(the_binding.the_protocol_revision) == 40
    assert len(the_binding.the_protocol_digest) == 64


def test_the_real_approved_binding_names_the_approved_r5_commit():
    """THE RECORD MUST NAME THE APPROVED R5 PROTOCOL COMMIT EXACTLY."""
    the_path = ROOT / "docs" / "SIR_NEXT1_CAPACITY_APPROVED_BINDING.json"
    the_binding, _the_error = gate.the_load_approved_binding(the_path)
    assert the_binding.the_protocol_revision == \
        "759cdc09f6140bdcd3a05137ade1679327f9dfab"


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


def test_the_output_directory_is_created_after_the_gate_passes(tmp_path,
                                                                monkeypatch,
                                                                the_live_authority):
    """THE CONTROL: THE DIRECTORY IS CREATED WHEN THE GATE PASSES."""
    the_out = Path(tmp_path) / "the_out"
    the_seen = {}

    def the_fake(workers, runs, out_root, the_permit=None):
        the_seen["the_root"] = Path(out_root)
        the_seen["the_permit_authentic"] = the_permit.the_is_authentic()
        return {int(w): {"throughput_units_per_hour": 0.0,
                         "wall_s_mean": 0.0,
                         "pids": []} for w in workers}

    monkeypatch.setattr(harness, "_the_real_capacity", the_fake)
    the_bound = json.loads(the_live_authority.read_text(
        encoding="utf-8"))["the_output_root"]
    the_code = harness.main([
        "--performance-characterisation-authority", str(the_live_authority),
        "--out", the_bound])
    assert the_code == 0
    assert Path(the_bound).exists()
    assert the_seen["the_permit_authentic"] is True
    assert str(the_seen["the_root"]) == str(Path(the_bound).resolve())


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

    IT BINDS THIS REPOSITORY'S APPROVED REVISIONS AND EVERY LIVE IDENTITY.
    IT IS A FILE IN A TEMPORARY DIRECTORY: **NO AUTHORITY IS COMMITTED TO
    THE REPOSITORY AND NONE IS ISSUED.**
    """
    the_directory = tmp_path_factory.mktemp("the_live_authority")
    the_path, the_error = _the_build_live_authority(the_directory)
    assert the_error == "", the_error
    return the_path


def _the_build_live_authority(the_directory):
    """Build a live authority bound to THIS repository's approved revisions."""
    the_paths = harness._the_identity_paths()
    the_repository = the_paths["repository"]
    the_binding, the_error = gate.the_load_approved_binding(
        the_paths["approved_binding"])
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
        "the_approved_binding_digest": gate.the_sha256_file(
            the_paths["approved_binding"]),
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
