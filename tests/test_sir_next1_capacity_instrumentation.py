"""NON-WORKLOAD tests for the NEXT-1 capacity-characterisation instrumentation.

**NOTHING IN THIS FILE RUNS THE REAL ALS-Icarus WORKLOAD.** These tests
exercise the instrumentation channels only: the sampler, the baseline
capture, the GPU and paging-I/O recorders, the checkpoint inventory, the
collision detector, the status classifier and the authority gate.

The real workload is NEVER imported, loaded or executed here. The only
artefacts written are synthetic files in a temporary directory.
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import sir_next1_real_capacity_characterisation as harness  # noqa: E402


# --------------------------------------------------------------------------
# the authority gate
#
# C2 REPLACED THE C1 FOUR-FIELD GATE WITH THE COMPLETE GATE IN
# `scripts/sir_next1_capacity_authority.py`. THE C2 GATE IS TESTED IN FULL IN
# `tests/test_sir_next1_capacity_c2_authority.py`. THESE TESTS CONFIRM THE
# HARNESS USES THAT GATE AND NO LONGER ACCEPTS THE WEAK FOUR-FIELD FORM.
# --------------------------------------------------------------------------
def _a_four_field_authority(tmp_path, **overrides):
    """THE C1 FORM: ONLY FOUR FIELDS. IT IS NO LONGER AN AUTHORITY."""
    the_payload = {
        "the_kind": "sir-next1-performance-characterisation-authority-v1",
        "the_scope": "performance-characterisation",
        "the_real_substrate_workload": True,
        "the_next1_units_consumed": 0,
    }
    the_payload.update(overrides)
    the_path = Path(tmp_path) / "the_authority.json"
    the_path.write_text(json.dumps(the_payload), encoding="utf-8")
    return the_path


def test_the_harness_no_longer_exposes_the_weak_four_field_gate():
    """THE C1 GATE FUNCTION IS GONE. THE COMPLETE GATE IS THE ONLY PATH."""
    assert not hasattr(harness, "the_authority_is_valid")


@pytest.mark.parametrize("the_field,the_value", [
    ("the_kind", "something-else"),
    ("the_scope", "next1-experiment"),
    ("the_real_substrate_workload", False),
    ("the_next1_units_consumed", 1),
])
def test_the_measurement_refuses_a_four_field_authority(tmp_path, the_field, the_value):
    the_code = harness.main([
        "--performance-characterisation-authority",
        str(_a_four_field_authority(tmp_path, **{the_field: the_value})),
        "--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 2


def test_the_measurement_refuses_a_missing_authority(tmp_path):
    the_code = harness.main([
        "--performance-characterisation-authority",
        str(Path(tmp_path) / "not-there.json"),
        "--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 2


# --------------------------------------------------------------------------
# the status classifier
# --------------------------------------------------------------------------
def test_only_the_complete_status_counts_as_a_successful_completion():
    the_payloads = [
        {"the_status": "COMPLETE", "the_wall_s": 1.0},
        {"the_status": "STOPPED", "the_wall_s": 2.0},
        {"the_status": None, "the_wall_s": 3.0},
    ]
    the_classified = harness._the_classify_payloads(the_payloads, [])
    assert len(the_classified["the_successful_units"]) == 1
    assert the_classified["the_successful_units"][0]["the_status"] == "COMPLETE"
    assert len(the_classified["the_returned_failures"]) == 2
    assert the_classified["the_execution_exceptions"] == []


def test_an_execution_exception_is_never_a_successful_completion():
    the_classified = harness._the_classify_payloads(
        [], [{"the_error": "RuntimeError('boom')"}])
    assert the_classified["the_successful_units"] == []
    assert len(the_classified["the_execution_exceptions"]) == 1


# --------------------------------------------------------------------------
# the resource sampler
# --------------------------------------------------------------------------
def test_the_sampler_records_cpu_memory_swap_io_and_page_faults():
    the_sampler = harness._ResourceSampler()
    the_first = the_sampler.snapshot()
    the_second = the_sampler.snapshot()
    for the_sample in (the_first, the_second):
        assert the_sample["the_process_count"] >= 1
        assert the_sample["rss_bytes"] > 0
        assert the_sample["the_available_memory_bytes"] > 0
        assert the_sample["the_total_memory_bytes"] > 0
        assert the_sample["the_swap_total_bytes"] > 0
        assert "the_page_faults_total" in the_sample
        assert the_sample["the_processes"]
    # THE PER-PROCESS BREAKDOWN MUST SUM TO THE AGGREGATE.
    assert sum(entry["rss_bytes"] for entry in the_second["the_processes"]) \
        == the_second["rss_bytes"]
    # THE I/O COUNTERS ARE CUMULATIVE, SO THEY NEVER DECREASE.
    assert the_second["read_bytes"] >= the_first["read_bytes"]
    assert the_second["write_bytes"] >= the_first["write_bytes"]


def test_the_resource_summary_declares_its_measurement_semantics():
    the_sampler = harness._ResourceSampler()
    the_samples = [the_sampler.snapshot() for _ in range(3)]
    the_summary = harness._the_resource_summary(the_samples, 0.2)
    assert the_summary["the_n_samples"] == 3
    assert the_summary["the_sampling_interval_s"] == 0.2
    assert the_summary["the_rss_bytes_peak"] > 0
    assert the_summary["the_per_process_rss_peak"]
    assert the_summary["the_available_memory_bytes_min"] > 0
    assert "SOFT" in the_summary["the_page_fault_semantics"]
    assert "cumulative" in the_summary["the_io_rate_semantics"]


# --------------------------------------------------------------------------
# the baseline
# --------------------------------------------------------------------------
def test_the_baseline_captures_samples_with_no_workload_running():
    the_sampler = harness._ResourceSampler()
    the_baseline = harness._the_baseline(the_sampler, 3, 0.05)
    assert the_baseline["the_sample_count"] == 3
    assert the_baseline["the_workload_running"] is False
    assert the_baseline["the_available_memory_bytes_median"] > 0
    assert the_baseline["the_swap_percent_median"] >= 0
    assert len(the_baseline["the_samples"]) == 3


def test_the_default_baseline_is_ten_samples_over_two_seconds():
    assert harness.THE_BASELINE_SAMPLE_COUNT == 10
    assert harness.THE_BASELINE_INTERVAL_S == 0.2
    assert harness.THE_BASELINE_SAMPLE_COUNT * harness.THE_BASELINE_INTERVAL_S == 2.0


# --------------------------------------------------------------------------
# the GPU and paging recorders
# --------------------------------------------------------------------------
def test_the_gpu_recorder_parses_nvidia_smi_rows():
    the_rows = harness._the_gpu_rows(
        "0, NVIDIA GeForce RTX 3050 6GB Laptop GPU, 13, 512, 6144\n"
        "0, NVIDIA GeForce RTX 3050 6GB Laptop GPU, 41, 1024, 6144\n")
    assert len(the_rows) == 2
    assert the_rows[0]["the_utilisation_percent"] == 13.0
    assert the_rows[1]["the_memory_used_bytes"] == 1024 * 1024 * 1024
    assert the_rows[1]["the_memory_total_bytes"] == 6144 * 1024 * 1024


def test_the_gpu_recorder_ignores_malformed_rows():
    assert harness._the_gpu_rows("") == []
    assert harness._the_gpu_rows("garbage\n") == []


def test_the_paging_recorder_parses_typeperf_rows():
    the_text = (
        '"(PDH-CSV 4.0)","\\\\HOST\\\\Memory\\\\Page Reads/sec",'
        '"\\\\HOST\\\\Memory\\\\Page Writes/sec","\\\\HOST\\\\Memory\\\\Pages Input/sec",'
        '"\\\\HOST\\\\Memory\\\\Pages Output/sec","\\\\HOST\\\\Memory\\\\Page Faults/sec"\n'
        '"12/15/2026 10:00:00.000"," "," "," "," "," "\n'
        '"12/15/2026 10:00:01.000","1.5","2.5","3.5","4.5","5.5"\n')
    the_rows = harness._the_paging_rows(the_text)
    assert len(the_rows) == 1
    assert the_rows[0]["Page Reads/sec"] == 1.5
    assert the_rows[0]["Page Writes/sec"] == 2.5
    assert the_rows[0]["Page Faults/sec"] == 5.5


def test_the_paging_recorder_ignores_blank_and_malformed_rows():
    assert harness._the_paging_rows("") == []
    the_text = (
        '"(PDH-CSV 4.0)","a","b","c","d","e"\n'
        '"12/15/2026 10:00:00.000"," "," "," "," "," "\n'
        '"12/15/2026 10:00:01.000","x","y","z","w","v"\n')
    assert harness._the_paging_rows(the_text) == []


def test_the_paging_summary_separates_hard_paging_from_page_faults():
    the_recorder = harness._PagingIoRecorder()
    the_recorder._text = (
        '"(PDH-CSV 4.0)","a","b","c","d","e"\n'
        '"12/15/2026 10:00:00.000","1.0","2.0","3.0","4.0","5000.0"\n')
    the_summary = the_recorder.summary()
    assert the_summary["the_available"] is True
    assert the_summary["the_page_reads_per_s_peak"] == 1.0
    assert the_summary["the_page_writes_per_s_peak"] == 2.0
    assert the_summary["the_page_faults_per_s_peak"] == 5000.0
    assert "active-paging evidence" in the_summary["the_semantics"]
    assert "NOT, by itself, paging evidence" in the_summary["the_semantics"]


# --------------------------------------------------------------------------
# the checkpoint inventory and the collision detector
# --------------------------------------------------------------------------
def _a_synthetic_worker(root, the_name, the_content):
    the_worker = Path(root) / the_name
    (the_worker / "checkpoint").mkdir(parents=True, exist_ok=True)
    (the_worker / "checkpoint" / "als.pt").write_bytes(the_content)
    (the_worker / "cell_run.json").write_text("{}", encoding="utf-8")
    return the_worker


def test_the_checkpoint_inventory_records_sizes_and_digests(tmp_path):
    the_worker = _a_synthetic_worker(tmp_path, "worker_a", b"synthetic-a")
    the_inventory = harness._the_checkpoint_inventory(the_worker)
    assert the_inventory["the_checkpoint_file_count"] == 1
    assert the_inventory["the_file_count"] == 2
    assert the_inventory["the_checkpoint_bytes"] == len(b"synthetic-a")
    the_paths = {entry["the_relative_path"] for entry in the_inventory["the_files"]}
    assert "checkpoint/als.pt" in the_paths
    for the_entry in the_inventory["the_files"]:
        assert len(the_entry["the_sha256"]) == 64


def test_the_collision_detector_finds_no_collision_between_distinct_workers(tmp_path):
    the_a = _a_synthetic_worker(tmp_path, "worker_a", b"a")
    the_b = _a_synthetic_worker(tmp_path, "worker_b", b"b")
    the_report = harness._the_collision_report([
        harness._the_checkpoint_inventory(the_a),
        harness._the_checkpoint_inventory(the_b)])
    assert the_report["the_collision_count"] == 0
    assert the_report["the_out_of_bound_write_count"] == 0


def test_the_collision_detector_finds_a_shared_path(tmp_path):
    the_a = _a_synthetic_worker(tmp_path, "worker_a", b"a")
    the_inventory = harness._the_checkpoint_inventory(the_a)
    the_report = harness._the_collision_report([the_inventory, the_inventory])
    assert the_report["the_collision_count"] >= 1
    assert the_report["the_collisions"]


def test_the_collision_detector_finds_an_out_of_bound_write(tmp_path):
    the_worker = Path(tmp_path) / "worker_a"
    (the_worker / "checkpoint").mkdir(parents=True, exist_ok=True)
    (the_worker / "checkpoint" / "als.pt").write_bytes(b"a")
    the_inventory = harness._the_checkpoint_inventory(the_worker)
    the_tampered = dict(the_inventory)
    the_tampered["the_files"] = the_inventory["the_files"] + [{
        "the_relative_path": "../escaped.pt",
        "the_bytes": 1, "the_sha256": "0" * 64}]
    the_report = harness._the_collision_report([the_tampered])
    assert the_report["the_out_of_bound_write_count"] == 1


# --------------------------------------------------------------------------
# the checkpoint recovery observation
# --------------------------------------------------------------------------
def test_the_checkpoint_recovery_observation_reports_a_missing_telemetry_file(tmp_path):
    the_observation = harness._the_checkpoint_recovery_observation(tmp_path)
    assert the_observation["the_available"] is False


def test_the_checkpoint_recovery_observation_reads_the_restore_stage(tmp_path):
    the_telemetry = {
        "the_kind_of_evidence": "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE",
        "the_stages": {
            "checkpoint_serialise": {"n_calls": 2, "wall_s": 0.1, "cpu_s": 0.05,
                                     "bytes_written": 1024},
            "checkpoint_restore": {"n_calls": 2, "wall_s": 0.2, "cpu_s": 0.1,
                                   "bytes_written": 0},
        }}
    (Path(tmp_path) / "telemetry.json").write_text(json.dumps(the_telemetry),
                                                   encoding="utf-8")
    the_observation = harness._the_checkpoint_recovery_observation(tmp_path)
    assert the_observation["the_available"] is True
    assert the_observation["checkpoint_restore"]["the_ran"] is True
    assert the_observation["checkpoint_restore"]["the_n_calls"] == 2
    assert the_observation["the_recovery_path_ran"] is True
    assert the_observation["the_kind_of_evidence"] \
        == "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE"


# --------------------------------------------------------------------------
# the digests
# --------------------------------------------------------------------------
def test_the_tree_digest_is_stable_and_order_independent(tmp_path):
    the_root = Path(tmp_path) / "the_tree"
    (the_root / "b").mkdir(parents=True)
    (the_root / "a").mkdir(parents=True)
    (the_root / "a" / "one.txt").write_bytes(b"one")
    (the_root / "b" / "two.txt").write_bytes(b"two")
    the_first = harness._the_sha256_tree(the_root)
    the_second = harness._the_sha256_tree(the_root)
    assert the_first == the_second
    assert len(the_first) == 64
    (the_root / "a" / "one.txt").write_bytes(b"ONE")
    assert harness._the_sha256_tree(the_root) != the_first


# --------------------------------------------------------------------------
# the self test never runs a workload
# --------------------------------------------------------------------------
def test_the_instrumentation_self_test_runs_no_workload(tmp_path, monkeypatch):
    def the_forbidden(*args, **kwargs):
        raise AssertionError("the instrumentation self test must not run a workload")

    monkeypatch.setattr(harness, "_the_real_workload_unit", the_forbidden)
    the_report = harness._the_instrumentation_self_test(
        Path(tmp_path) / "the_self_test")
    assert the_report["the_workload_executions"] == 0
    assert the_report["the_next1_units_consumed"] == 0
    assert the_report["the_all_checks_passed"] is True
    for the_name, the_result in the_report["the_checks"].items():
        assert the_result is True, the_name


def test_the_self_test_mode_requires_no_authority(tmp_path):
    the_code = harness.main(["--instrumentation-self-test",
                              "--out", str(Path(tmp_path) / "the_out")])
    assert the_code == 0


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
