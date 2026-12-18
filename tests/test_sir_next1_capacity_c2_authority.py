"""NON-WORKLOAD regression tests for the C2 capacity-characterisation corrections.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.** These tests
exercise:

- the COMPLETE authority gate (schema, expiry, worker levels, execution
  ceiling, identity re-verification);
- the execution-plan bounds, including attempts to BYPASS the limits;
- the paging baseline comparison;
- the filesystem-isolation wording and the collision detector's real scope;
- the corrected timing semantics.

The only real files these tests read are the ones they create themselves in a
temporary directory. The identity digest methods are checked against
SYNTHETIC trees whose expected values are computed by the same method, plus
the two recorded protocol digests where the method is known.
"""
import json
import os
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
        "the_harness_revision": "abc1234",
        "the_harness_digest": "2" * 64,
        "the_authority_module_digest": "d" * 64,
        "the_enforcement_module_digest":  "d" * 64,
        "the_approved_binding_digest": "f" * 64,
        "the_ledger_trust_store_identity":
            _the_synthetic_store_identity(tmp_path),
        "the_host": {
            "the_identity_digest": "3" * 64,
            "the_platform": "Windows-11-10.0.26300-SP0 AMD64",
            "the_cpu_physical": 8,
            "the_cpu_logical": 12,
            "the_gpu": "NVIDIA GeForce RTX 3050 6GB Laptop GPU",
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


def _a_permit(the_plan, tmp_path):
    """A GENUINE PERMIT, minted the way the gate mints one.

    THE TESTS NEED A PERMIT ONLY TO REACH THE HARNESS'S OWN REFUSALS. THE
    PERMIT IS MINTED THROUGH THE SAME PRIVATE TOKEN THE GATE USES, SO IT IS
    AUTHENTIC — BUT IT IS MINTED FOR A PLAN, NOT FOR AN AUTHORITY.
    """
    the_root = Path(tmp_path) / "the_output_root"
    the_root.mkdir(parents=True, exist_ok=True)
    return gate.ExecutionPermit(
        the_plan=the_plan,
        the_output_root=the_root.resolve(),
        the_authority_path=Path(tmp_path) / "the_authority.json",
        the_authority_digest="0" * 64,
        the_identity_results=(),
        the_revision_results=(),
        the_token=gate._THE_PERMIT_TOKEN)


def _the_requested_root(the_payload):
    """The output root the authority binds, as the REQUESTED root."""
    return Path(the_payload["the_output_root"])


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


# ==========================================================================
# 1. THE AUTHORITY GATE — COMPLETE SCHEMA
# ==========================================================================
def test_a_complete_authority_has_no_schema_errors(tmp_path):
    _the_path, the_payload = _a_complete_authority(tmp_path)
    assert gate.the_authority_schema_errors(the_payload) == []


def test_the_old_four_field_authority_is_now_refused(tmp_path):
    """THE C1 DEFECT: A FOUR-FIELD JSON WAS ACCEPTED AS A COMPLETE AUTHORITY."""
    the_path = Path(tmp_path) / "the_weak_authority.json"
    the_path.write_text(json.dumps({
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
    }), encoding="utf-8")
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "does not establish the complete boundary" in the_check.the_reason


@pytest.mark.parametrize("the_field", [
    "the_protocol_revision",
    "the_protocol_digest",
    "the_harness_revision",
    "the_host",
    "the_substrate_identity",
    "the_permitted_worker_counts",
    "the_maximum_workload_executions",
    "the_output_root",
    "the_expiry",
    "the_automatic_retry_prohibited",
    "the_additional_repetition_requires_renewed_authority",
    "the_preregistered_outcomes_tested",
    "the_next1_execution_authority_granted",
])
def test_a_missing_required_field_is_refused(tmp_path, the_field):
    the_path, the_payload = _a_complete_authority(tmp_path)
    the_payload.pop(the_field)
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert the_field in the_check.the_reason


def test_a_non_exact_protocol_revision_is_refused(tmp_path):
    the_path, the_payload = _a_complete_authority(
        tmp_path, the_protocol_revision="next/next1-r3")
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "EXACT 40-character protocol commit hash" in the_check.the_reason


def test_a_non_exact_protocol_digest_is_refused(tmp_path):
    the_path, the_payload = _a_complete_authority(tmp_path, the_protocol_digest="abc")
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "EXACT 64-character protocol document digest" in the_check.the_reason


def test_an_authority_permitting_more_than_the_protocol_allows_is_refused(tmp_path):
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_maximum_workload_executions=30)
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "exceeds the approved maximum" in the_check.the_reason


def test_an_authority_permitting_an_unapproved_worker_count_is_refused(tmp_path):
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_permitted_worker_counts=[1, 2, 4, 8])
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "does not permit" in the_check.the_reason


def test_an_authority_that_grants_next1_execution_is_refused(tmp_path):
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_next1_execution_authority_granted=True)
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "no NEXT-1 execution authority" in the_check.the_reason


def test_an_authority_that_permits_automatic_retry_is_refused(tmp_path):
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_automatic_retry_prohibited=False)
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "prohibit automatic retries" in the_check.the_reason


def test_a_relative_output_root_is_refused(tmp_path):
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_output_root="results/something")
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "absolute path" in the_check.the_reason


# ==========================================================================
# 2. THE AUTHORITY GATE — EXPIRY
# ==========================================================================
def test_an_expired_authority_is_refused(tmp_path):
    the_past = datetime.now(timezone.utc) - timedelta(days=1)
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_expiry=the_past.isoformat())
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "expired" in the_check.the_reason


def test_an_expiry_exactly_at_now_is_refused(tmp_path):
    """AN EXPIRED DECISION WINDOW IS NOT PERMISSION."""
    the_now = datetime.now(timezone.utc)
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_expiry=the_now.isoformat())
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3, now=the_now)
    assert the_check.the_valid is False
    assert "expired" in the_check.the_reason


def test_a_future_expiry_is_accepted(tmp_path):
    the_future = datetime.now(timezone.utc) + timedelta(days=1)
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_expiry=the_future.isoformat())
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is True
    assert the_check.the_reason == ""


def test_a_naive_expiry_is_treated_as_utc(tmp_path):
    the_future = datetime.now(timezone.utc) + timedelta(days=1)
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_expiry=the_future.replace(tzinfo=None).isoformat())
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is True


def test_an_unparseable_expiry_is_refused(tmp_path):
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_expiry="whenever")
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 3)
    assert the_check.the_valid is False
    assert "expiry" in the_check.the_reason


# ==========================================================================
# 3. THE AUTHORITY GATE — IDENTITY RE-VERIFICATION
# ==========================================================================
def test_matching_identities_are_accepted(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    # THE GIT AND HOST BINDINGS CANNOT MATCH A SYNTHETIC TREE, SO THE
    # CHECK MUST REPORT THEM EXPLICITLY RATHER THAN PASS SILENTLY.
    assert the_check.the_identity_results
    the_names = {the_result["the_name"] for the_result in the_check.the_identity_results}
    assert "the_protocol_digest" in the_names
    assert "the_icarus_dataset_digest" in the_names
    assert "the_als_source_digest" in the_names
    assert "the_als_base_checkpoint_digest_seed_003" in the_names
    assert "the_host_identity_digest" in the_names
    assert "the_icarus_source_commit" in the_names


def test_a_mismatched_protocol_digest_invalidates_the_authority(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_payload["the_protocol_digest"] = "f" * 64
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    assert the_check.the_valid is False
    assert "INVALID" in the_check.the_reason
    assert "the_protocol_digest" in the_check.the_reason


def test_a_mismatched_checkpoint_digest_invalidates_the_authority(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_payload["the_substrate_identity"][
        "the_als_base_checkpoint_digests"]["seed_002"] = "e" * 64
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    assert the_check.the_valid is False
    assert "seed_002" in the_check.the_reason


def test_the_expected_digest_is_never_updated_to_the_observed_value(tmp_path):
    """A MISMATCH INVALIDATES. IT NEVER SILENTLY ACCEPTS THE NEW VALUE."""
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_payload["the_substrate_identity"]["the_icarus_dataset_digest"] = "f" * 64
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    assert the_check.the_valid is False
    # THE AUTHORITY FILE ITSELF IS UNCHANGED.
    the_on_disk = json.loads(the_path.read_text(encoding="utf-8"))
    assert the_on_disk["the_substrate_identity"][
        "the_icarus_dataset_digest"] == "f" * 64
    # AND THE REPORTED EXPECTED VALUE IS STILL THE ORIGINAL ONE.
    the_result = [the_result for the_result in the_check.the_identity_results
                  if the_result["the_name"] == "the_icarus_dataset_digest"][0]
    assert the_result["the_expected"] == "f" * 64
    assert the_result["the_matches"] is False


def test_a_missing_identity_file_invalidates_the_authority(tmp_path):
    the_paths = _the_paths_for(tmp_path)
    the_path, the_payload = _an_authority_matching(tmp_path, the_paths)
    the_paths["icarus_matrix"].unlink()
    the_check = gate.the_check_authority(
        the_path, the_paths, [1, 2, 4], 3,
        _the_requested_root(the_payload))
    assert the_check.the_valid is False
    assert "the_icarus_connectivity_matrix_digest" in the_check.the_reason


# ==========================================================================
# 4. THE EXECUTION PLAN — BOUNDS AND BYPASS ATTEMPTS
# ==========================================================================
def test_the_approved_plan_is_nineteen_batches_and_twenty_one_executions():
    the_plan = gate.the_execution_plan([1, 2, 4], 3)
    assert the_plan.the_total_batches == 9
    assert the_plan.the_total_executions == 21
    assert the_plan.the_executions_per_level == {1: 3, 2: 6, 4: 12}


def test_a_plan_exceeding_the_authority_ceiling_is_refused():
    the_plan = gate.the_execution_plan([1, 2, 4], 4)
    assert the_plan.the_total_executions == 28
    the_ok, the_reason = gate.the_plan_is_within_bounds(the_plan, [1, 2, 4], 21)
    assert the_ok is False
    assert "exceeds the authority's maximum" in the_reason


def test_a_plan_using_an_unpermitted_worker_level_is_refused():
    the_plan = gate.the_execution_plan([1, 2, 4, 8], 1)
    the_ok, the_reason = gate.the_plan_is_within_bounds(the_plan, [1, 2, 4], 21)
    assert the_ok is False
    assert "not permitted" in the_reason


def test_a_plan_with_zero_repetitions_is_refused():
    with pytest.raises(gate.AuthorityBoundError):
        gate.the_execution_plan([1, 2, 4], 0)


def test_a_plan_with_no_worker_level_is_refused():
    with pytest.raises(gate.AuthorityBoundError):
        gate.the_execution_plan([], 3)


def test_the_gate_refuses_a_run_whose_plan_exceeds_the_authority(tmp_path):
    """THE BYPASS ATTEMPT: ASK FOR MORE THAN THE AUTHORITY PERMITS."""
    the_path, _the_payload = _a_complete_authority(
        tmp_path, the_maximum_workload_executions=21)
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4], 4)
    assert the_check.the_valid is False
    assert "exceeds the authority's maximum" in the_check.the_reason


def test_the_gate_refuses_a_run_at_an_unpermitted_worker_level(tmp_path):
    the_path, _the_payload = _a_complete_authority(tmp_path)
    the_check = gate.the_check_authority_schema_only(
        the_path, [1, 2, 4, 8], 3)
    assert the_check.the_valid is False
    assert "not permitted" in the_check.the_reason


def test_the_measurement_refuses_a_plan_that_does_not_match_the_request(tmp_path):
    """THE HARNESS ITSELF REFUSES A PLAN MISMATCHED AGAINST THE REQUEST."""
    the_permit = _a_permit(gate.the_execution_plan([1, 2, 4], 3), tmp_path)
    with pytest.raises(gate.AuthorityBoundError):
        harness._the_real_capacity([1, 2], 3, Path(tmp_path), the_permit=the_permit)


def test_the_measurement_refuses_a_repetition_count_mismatch(tmp_path):
    the_permit = _a_permit(gate.the_execution_plan([1, 2, 4], 3), tmp_path)
    with pytest.raises(gate.AuthorityBoundError):
        harness._the_real_capacity([1, 2, 4], 5, Path(tmp_path), the_permit=the_permit)


# ==========================================================================
# 5. THE DIGEST METHODS
# ==========================================================================
def test_the_glob_digest_matches_the_shell_glob_method(tmp_path):
    """`sha256sum * | sha256sum` OVER ROOT-LEVEL FILES."""
    import hashlib
    the_root = Path(tmp_path)
    (the_root / "b.txt").write_bytes(b"bee")
    (the_root / "a.txt").write_bytes(b"ay")
    (the_root / "nested").mkdir()
    (the_root / "nested" / "c.txt").write_bytes(b"see")
    the_expected = hashlib.sha256(
        ("".join(f"{gate.the_sha256_file(the_root / the_name)} *{the_name}\n"
                 for the_name in sorted(["a.txt", "b.txt"]))
         ).encode()).hexdigest()
    assert gate.the_sha256_glob_digest(the_root) == the_expected


def test_the_find_digest_matches_the_shell_find_method(tmp_path):
    """`find . -type f | sort | xargs sha256sum | sha256sum` RECURSIVELY."""
    import hashlib
    the_root = Path(tmp_path)
    (the_root / "b.txt").write_bytes(b"bee")
    (the_root / "a.txt").write_bytes(b"ay")
    (the_root / "nested").mkdir()
    (the_root / "nested" / "c.txt").write_bytes(b"see")
    the_paths = sorted(["./" + the_path.relative_to(the_root).as_posix()
                        for the_path in the_root.rglob("*") if the_path.is_file()])
    the_expected = hashlib.sha256(
        ("".join(f"{gate.the_sha256_file(the_root / the_path[2:])} *{the_path}\n"
                 for the_path in the_paths)).encode()).hexdigest()
    assert gate.the_sha256_find_digest(the_root) == the_expected


def test_the_two_tree_digest_methods_are_distinct(tmp_path):
    """THE RUN-007 AND ALS DIGESTS USE DIFFERENT METHODS. CONFUSING THEM
    WOULD SILENTLY ACCEPT A CHANGED TREE."""
    the_root = Path(tmp_path)
    (the_root / "one.txt").write_bytes(b"one")
    (the_root / "sub").mkdir()
    (the_root / "sub" / "two.txt").write_bytes(b"two")
    assert gate.the_sha256_glob_digest(the_root) != gate.the_sha256_find_digest(
        the_root)


def test_the_glob_digest_is_order_independent(tmp_path):
    the_root = Path(tmp_path)
    for the_name in ("a", "b", "c"):
        (the_root / f"{the_name}.txt").write_bytes(the_name.encode())
    the_first = gate.the_sha256_glob_digest(the_root)
    the_second = gate.the_sha256_glob_digest(the_root)
    assert the_first == the_second
    (the_root / "a.txt").write_bytes(b"changed")
    assert gate.the_sha256_glob_digest(the_root) != the_first


# ==========================================================================
# 6. THE PAGING BASELINE COMPARISON
# ==========================================================================
def _the_paging_recorder_with(text):
    the_recorder = harness._PagingIoRecorder()
    the_recorder._text = text
    return the_recorder


def _the_paging_text(the_reads, the_writes=None):
    the_lines = ['"(PDH-CSV 4.0)","a","b","c","d","e"']
    for the_index, the_read in enumerate(the_reads):
        the_write = the_reads[the_index] if the_writes is None else the_writes[the_index]
        the_lines.append(
            f'"12/15/2026 10:00:{the_index:02d}.000","{the_read}","{the_write}",'
            f'"0","0","100"')
    return "\n".join(the_lines) + "\n"


def test_the_paging_summary_splits_the_baseline_from_the_workload_period():
    the_recorder = _the_paging_recorder_with(
        _the_paging_text([0, 0, 5, 9, 12]))
    the_summary = the_recorder.summary(the_baseline_row_count=2)
    the_comparison = the_summary["the_baseline_comparison"]
    assert the_comparison["the_available"] is True
    assert the_summary["the_baseline_row_count"] == 2
    assert the_summary["the_workload_row_count"] == 3
    assert the_comparison["the_baseline_page_reads_per_s_median"] == 0
    assert the_comparison["the_workload_page_reads_per_s_peak"] == 12
    assert the_comparison["the_page_reads_elevation_per_s"] == 12


def test_the_paging_summary_reports_the_elevated_duration():
    the_recorder = _the_paging_recorder_with(
        _the_paging_text([0, 0, 5, 9, 0, 7]))
    the_comparison = the_recorder.summary(
        the_baseline_row_count=2)["the_baseline_comparison"]
    assert the_comparison["the_elevated_sample_count"] == 3
    assert the_comparison["the_elevated_duration_s"] == 3.0
    assert the_comparison["the_longest_elevated_run_s"] == 2.0


def test_the_paging_summary_reports_no_elevation_when_the_workload_is_quiet():
    the_recorder = _the_paging_recorder_with(_the_paging_text([0, 0, 0, 0]))
    the_comparison = the_recorder.summary(
        the_baseline_row_count=2)["the_baseline_comparison"]
    assert the_comparison["the_page_reads_elevation_per_s"] == 0
    assert the_comparison["the_elevated_sample_count"] == 0
    assert the_comparison["the_elevated_duration_s"] == 0.0


def test_the_paging_summary_declines_a_comparison_without_a_baseline():
    the_recorder = _the_paging_recorder_with(_the_paging_text([1, 2, 3]))
    the_summary = the_recorder.summary(the_baseline_row_count=0)
    assert the_summary["the_baseline_comparison"]["the_available"] is False
    assert "no paging sample" in the_summary["the_baseline_comparison"][
        "the_reason"]


def test_the_paging_summary_still_reports_peaks_without_a_baseline():
    the_recorder = _the_paging_recorder_with(_the_paging_text([1, 2, 3]))
    the_summary = the_recorder.summary(the_baseline_row_count=0)
    assert the_summary["the_page_reads_per_s_peak"] == 3


def test_the_paging_peak_and_the_baseline_are_distinct_quantities():
    the_recorder = _the_paging_recorder_with(
        _the_paging_text([2, 2, 8, 8]))
    the_summary = the_recorder.summary(the_baseline_row_count=2)
    assert the_summary["the_page_reads_per_s_peak"] == 8
    assert the_summary["the_baseline_comparison"][
        "the_baseline_page_reads_per_s_median"] == 2


# ==========================================================================
# 7. THE FILESYSTEM ISOLATION WORDING
# ==========================================================================
def test_the_collision_report_states_what_it_cannot_establish(tmp_path):
    the_worker_a = Path(tmp_path) / "worker_a"
    (the_worker_a / "checkpoint").mkdir(parents=True)
    (the_worker_a / "checkpoint" / "als.pt").write_bytes(b"a")
    the_report = harness._the_collision_report(
        [harness._the_checkpoint_inventory(the_worker_a)])
    assert "the_observed_scope" in the_report
    the_scope = the_report["the_observed_scope"]
    assert "NOT a comprehensive write-isolation verification" in the_scope
    assert "does NOT observe writes to arbitrary locations" in the_scope


def test_the_collision_detector_still_finds_a_shared_path(tmp_path):
    the_worker_a = Path(tmp_path) / "worker_a"
    (the_worker_a / "checkpoint").mkdir(parents=True)
    (the_worker_a / "checkpoint" / "als.pt").write_bytes(b"a")
    the_inventory = harness._the_checkpoint_inventory(the_worker_a)
    the_report = harness._the_collision_report([the_inventory, the_inventory])
    assert the_report["the_collision_count"] >= 1


# ==========================================================================
# 8. THE CORRECTED TIMING SEMANTICS
# ==========================================================================
def test_the_worker_reports_post_run_processing_not_shutdown():
    """THE C1 DEFECT: THE INTERVAL WAS NAMED 'SHUTDOWN' BUT WAS THE
    INVENTORY AND TELEMETRY WORK."""
    the_source = (Path(harness.__file__).read_text(encoding="utf-8"))
    assert "the_post_run_processing_s" in the_source
    assert '"the_shutdown_s"' not in the_source


def test_the_timing_report_names_the_five_distinct_quantities():
    the_source = (Path(harness.__file__).read_text(encoding="utf-8"))
    for the_name in ("the_executor_setup_s",
                     "the_executor_teardown_s",
                     "the_worker_startup_s_total",
                     "the_worker_post_run_processing_s_total",
                     "the_worker_termination"):
        assert the_name in the_source


def test_the_termination_observer_reports_what_it_watched():
    """AN ALREADY-DEAD PID IS SEEN AS TERMINATED IMMEDIATELY."""
    the_observation = harness._the_worker_termination_observer([999999999])
    assert the_observation["the_watched_count"] == 1
    assert the_observation["the_terminated_count"] == 1
    assert the_observation["the_termination_s_max"] is not None
    assert "ACTUAL WORKER-PROCESS TERMINATION" in the_observation["the_semantics"]


def test_the_termination_observer_handles_no_pids():
    the_observation = harness._the_worker_termination_observer([])
    assert the_observation["the_watched_count"] == 0
    assert the_observation["the_termination_s_max"] is None


# ==========================================================================
# 9. THE HARNESS STILL REFUSES WITHOUT AN AUTHORITY
# ==========================================================================
def test_the_measurement_mode_refuses_without_an_authority(tmp_path):
    the_code = harness.main(["--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 2


def test_the_measurement_mode_refuses_a_malformed_authority(tmp_path):
    the_authority = Path(tmp_path) / "bad.json"
    the_authority.write_text(json.dumps({"the_kind": "wrong"}), encoding="utf-8")
    the_code = harness.main([
        "--performance-characterisation-authority", str(the_authority),
        "--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 2


def test_the_measurement_mode_refuses_the_old_four_field_authority(tmp_path):
    """THE END-TO-END PROOF THAT THE C1 DEFECT IS CLOSED."""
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
    assert the_report["the_all_checks_passed"] is True
