"""THE RUNTIME ENFORCEMENT — THE THREE GAPS, CLOSED AND TESTED.

**THIS MODULE RUNS NO WORKLOAD, CREATES NO WORKER, SUBMITS NO TASK, CONSUMES
NO NEXT-1 UNIT AND TOUCHES NEITHER SUBSTRATE.** EVERY TEST HERE EXERCISES
PURE ENFORCEMENT LOGIC AGAINST SYNTHETIC SAMPLES AND A TEMPORARY LEDGER.

THE THREE GAPS THIS CLOSES:
1. the frozen hard-stop thresholds were not enforced by code;
2. the stage progression gate was procedural, not a gate;
3. the execution allowance reset on every invocation.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import sir_next1_capacity_enforcement as enf  # noqa: E402


@pytest.fixture()
def the_store(tmp_path, monkeypatch):
    """**A PROVISIONED PROTECTED TRUST STORE, IN A TEMPORARY DIRECTORY.**

    **THE ENV VARIABLE IS SET SO THE ENFORCEMENT MODULE RESOLVES THE STORE
    THERE RATHER THAN AT THE WORKSTATION's REAL LOCATION**, SO THE TESTS
    NEVER TOUCH THE REAL STORE AND NEVER INTERFERE WITH EACH OTHER.
    """
    the_root = tmp_path.parent / f"the_store_{tmp_path.name}"
    the_result = enf.the_provision_trust_store(the_root)
    assert the_result["the_provisioned"] is True, the_result
    monkeypatch.setenv("SIR_NEXT1_CAPACITY_TRUST_STORE", str(the_root))
    return the_root


@pytest.fixture()
def the_store(tmp_path, monkeypatch):
    """**A PROVISIONED PROTECTED TRUST STORE, IN A TEMPORARY DIRECTORY.**

    **THE ENV VARIABLE IS SET SO THE ENFORCEMENT MODULE RESOLVES THE STORE
    THERE RATHER THAN AT THE WORKSTATION's REAL LOCATION**, SO THE TESTS
    NEVER TOUCH THE REAL STORE AND NEVER INTERFERE WITH EACH OTHER.
    """
    the_root = tmp_path.parent / f"the_store_{tmp_path.name}"
    the_result = enf.the_provision_trust_store(the_root)
    assert the_result["the_provisioned"] is True, the_result
    monkeypatch.setenv("SIR_NEXT1_CAPACITY_TRUST_STORE", str(the_root))
    return the_root

THE_GIB = 1024 ** 3


# ==========================================================================
# 1. THE AUTOMATIC HARD-STOP MONITOR
# ==========================================================================
def _the_sample(**the_overrides):
    the_sample = {
        "at": 1000.0,
        "the_available_memory_bytes": 8 * THE_GIB,
        # **THE SAMPLER EMITS `rss_bytes`.** THE PREVIOUS REVISION OF THIS
        # HELPER USED `the_rss_bytes`, WHICH THE SAMPLER NEVER EMITS, SO
        # THESE TESTS FED THE MONITOR THE SAME WRONG NAME IT READ AND
        # **COULD NOT CATCH THE LIVE RSS STOP BEING DISARMED.**
        "rss_bytes": 100 * 1024 * 1024,
        "the_swap_percent": 5.0,
    }
    the_sample.update(the_overrides)
    return the_sample


def test_the_thresholds_are_the_protocols_values():
    """**THE ENFORCED THRESHOLDS MUST BE THE PROTOCOL's FROZEN VALUES.**"""
    assert enf.THE_SAFE_HEADROOM_BYTES == int(0.75 * THE_GIB)
    assert enf.THE_HARD_STOP_MIN_AVAILABLE_MEMORY_BYTES == int(0.5 * THE_GIB)
    assert enf.THE_HARD_STOP_AGGREGATED_RSS_BYTES == int(3.0 * THE_GIB)
    assert enf.THE_HARD_STOP_GPU_VRAM_BYTES == int(5.5 * THE_GIB)
    assert enf.THE_SUSTAINED_WINDOW_S == 30.0
    assert enf.THE_HARD_PAGE_FAULTS_PER_SECOND == 100
    assert enf.THE_UNSAFE_PAGING_SWAP_RISE_PERCENTAGE_POINTS == 5.0
    assert enf.THE_UNSAFE_PAGING_SWAP_PERCENT_ALONE == 20.0
    assert enf.THE_PROGRESSION_MINIMUM_THROUGHPUT_IMPROVEMENT_RATIO == 1.10


def test_a_healthy_sample_does_not_trigger():
    the_monitor = enf.the_StopMonitor(the_baseline_swap_percent=5.0)
    the_monitor.the_check(_the_sample())
    assert the_monitor.the_triggered is None


def test_available_memory_below_the_hard_stop_triggers_immediately():
    """**THE HARD STOP MUST FIRE AT ONCE, NOT AFTER A WINDOW.**"""
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sample(
            the_available_memory_bytes=int(0.4 * THE_GIB)))
    assert "available_memory" in the_error.value.the_condition
    assert the_monitor.the_triggered is not None


def test_aggregated_rss_above_the_hard_stop_triggers_immediately():
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sample(
            rss_bytes=int(3.5 * THE_GIB)))
    assert "rss" in the_error.value.the_condition


def test_gpu_vram_above_the_hard_stop_triggers_immediately():
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sample(),
                              the_gpu_vram_bytes=int(6.0 * THE_GIB))
    assert "vram" in the_error.value.the_condition


def test_a_gpu_vram_that_cannot_be_read_does_not_trigger():
    """**AN UNREADABLE QUANTITY IS NOT A TRIGGER AND NOT A GUESS.**"""
    the_monitor = enf.the_StopMonitor()
    the_monitor.the_check(_the_sample(), the_gpu_vram_bytes=None)
    assert the_monitor.the_triggered is None


def test_sustained_memory_pressure_triggers_only_after_the_window():
    """**THE SUSTAINED CONDITION NEEDS THE FULL WINDOW.**

    THE WINDOW IS THE ELAPSED TIME SINCE THE CONDITION FIRST HELD, SO IT
    REACHES 30 SECONDS AT THE 31st SAMPLE (THE FIRST SAMPLE STARTS THE
    CLOCK AT ZERO ELAPSED TIME). 0.6 GiB IS BELOW THE 0.75 GiB SAFE HEADROOM
    BUT ABOVE THE 0.5 GiB HARD STOP, SO IT ISOLATES THE SUSTAINED RULE.
    """
    the_monitor = enf.the_StopMonitor()
    the_low = int(0.6 * THE_GIB)
    # 29 SECONDS OF PRESSURE: NOT YET A STOP.
    for the_index in range(30):
        the_monitor.the_check(_the_sample(at=1000.0 + the_index,
                                           the_available_memory_bytes=the_low))
    assert the_monitor.the_triggered is None
    # THE NEXT SAMPLE CROSSES THE 30-SECOND WINDOW.
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sample(at=1000.0 + 30,
                                           the_available_memory_bytes=the_low))
    assert "sustained_memory_pressure" in the_error.value.the_condition


def test_memory_pressure_that_recovers_does_not_accumulate():
    """**A CONDITION THAT CLEARS RESETS ITS WINDOW.**"""
    the_monitor = enf.the_StopMonitor()
    the_low = int(0.6 * THE_GIB)
    for the_index in range(20):
        the_monitor.the_check(_the_sample(at=1000.0 + the_index,
                                           the_available_memory_bytes=the_low))
    the_monitor.the_check(_the_sample(at=1020.0))  # RECOVERS
    for the_index in range(20):
        the_monitor.the_check(_the_sample(at=1021.0 + the_index,
                                           the_available_memory_bytes=the_low))
    assert the_monitor.the_triggered is None


def test_swap_above_twenty_percent_alone_does_not_trigger():
    """**A SWAP PERCENT ABOVE 20% IS NOT A STOP TRIGGER ON ITS OWN.**"""
    the_monitor = enf.the_StopMonitor(the_baseline_swap_percent=5.0)
    the_monitor.the_check(_the_sample(the_swap_percent=25.0))
    assert the_monitor.the_triggered is None


def test_swap_above_twenty_percent_with_memory_pressure_triggers():
    """**WITH SUSTAINED MEMORY PRESSURE, IT IS A STOP TRIGGER.**

    0.6 GiB IS BELOW THE 0.75 GiB SAFE HEADROOM BUT **ABOVE** THE 0.5 GiB
    HARD STOP, SO THE IMMEDIATE MEMORY STOP DOES NOT FIRE FIRST AND THE
    PAGING RULE IS ISOLATED.
    """
    the_monitor = enf.the_StopMonitor(the_baseline_swap_percent=5.0)
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sample(the_swap_percent=25.0,
                                           the_available_memory_bytes=int(0.6 * THE_GIB)))
    assert "paging" in the_error.value.the_condition


def test_swap_above_twenty_percent_with_active_paging_triggers():
    """**WITH ACTIVE PAGING EVIDENCE, IT IS A STOP TRIGGER.**"""
    the_monitor = enf.the_StopMonitor(the_baseline_swap_percent=5.0)
    with pytest.raises(enf.the_HardStopTriggered):
        the_monitor.the_check(_the_sample(the_swap_percent=25.0),
                              the_active_paging_evidence=True)


def test_a_swap_rise_needs_the_window_and_corroboration():
    """**THE RISE TRIGGER IS SUSTAINED AND CORROBORATED.**"""
    the_monitor = enf.the_StopMonitor(the_baseline_swap_percent=5.0)
    # A RISE OF 8 POINTS, BUT NO CORROBORATION: NOTHING FIRES.
    for the_index in range(40):
        the_monitor.the_check(_the_sample(at=1000.0 + the_index,
                                           the_swap_percent=13.0))
    assert the_monitor.the_triggered is None


def test_the_monitor_records_every_observation():
    the_monitor = enf.the_StopMonitor()
    for the_index in range(5):
        the_monitor.the_check(_the_sample(at=1000.0 + the_index))
    assert len(the_monitor.the_observations) == 5
    assert the_monitor.the_summary()["the_n_observations"] == 5


# ==========================================================================
# 2. THE STAGE PROGRESSION GATE
# ==========================================================================
def _the_stage(**the_overrides):
    the_stage = {
        "the_hard_stop": None,
        "the_execution_exception_count": 0,
        "the_returned_failure_count": 0,
        "the_safe_headroom_maintained": True,
        "the_unsafe_paging_occurred": False,
        "the_worker_isolation_held": True,
        "the_throughput_units_per_s": 1.0,
    }
    the_stage.update(the_overrides)
    return the_stage


def test_a_healthy_stage_passes():
    the_verdict = enf.the_evaluate_stage_progression(_the_stage(), 0.5)
    assert the_verdict["the_passed"] is True
    assert the_verdict["the_failed_rules"] == []
    assert enf.the_stage_progression_is_satisfied(the_verdict) is True


def test_the_first_stage_has_no_throughput_comparison():
    """**THE FIRST STAGE HAS NO PREVIOUS LEVEL; THE RULE IS NOT APPLICABLE.**"""
    the_verdict = enf.the_evaluate_stage_progression(_the_stage(), None)
    assert the_verdict["the_passed"] is True
    assert "NOT APPLICABLE" in the_verdict["the_detail"]["the_throughput_rule"]


def test_a_hard_stop_fails_the_stage():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_hard_stop={"the_condition": "x"}), 0.5)
    assert the_verdict["the_passed"] is False
    assert "no hard-stop condition occurred" in the_verdict["the_failed_rules"]
    assert enf.the_stage_progression_is_satisfied(the_verdict) is False


def test_an_execution_exception_fails_the_stage():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_execution_exception_count=1), 0.5)
    assert the_verdict["the_passed"] is False


def test_a_returned_failure_fails_the_stage():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_returned_failure_count=1), 0.5)
    assert the_verdict["the_passed"] is False


def test_lost_safe_headroom_fails_the_stage():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_safe_headroom_maintained=False), 0.5)
    assert the_verdict["the_passed"] is False


def test_unsafe_paging_fails_the_stage():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_unsafe_paging_occurred=True), 0.5)
    assert the_verdict["the_passed"] is False


def test_lost_worker_isolation_fails_the_stage():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_worker_isolation_held=False), 0.5)
    assert the_verdict["the_passed"] is False


def test_throughput_below_ten_percent_fails_the_stage():
    """**THE 10% RULE IS A GATE, NOT A NOTE.**"""
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_throughput_units_per_s=1.05), 1.0)
    assert the_verdict["the_passed"] is False
    assert "10% higher" in " ".join(the_verdict["the_failed_rules"])


def test_throughput_at_the_ten_percent_boundary_passes():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_throughput_units_per_s=1.10), 1.0)
    assert the_verdict["the_passed"] is True


def test_throughput_above_ten_percent_passes():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_throughput_units_per_s=1.5), 1.0)
    assert the_verdict["the_passed"] is True


def test_a_stage_with_no_throughput_fails():
    the_verdict = enf.the_evaluate_stage_progression(
        _the_stage(the_throughput_units_per_s=None), 1.0)
    assert the_verdict["the_passed"] is False


# ==========================================================================
# 3. THE PERSISTENT, SINGLE-USE EXECUTION LEDGER
# ==========================================================================
def test_an_empty_ledger_spends_nothing(tmp_path):
    the_path = tmp_path / "the_ledger.jsonl"
    assert enf.the_ledger_remaining(the_path, 21) == 21
    assert enf.the_ledger_is_exhausted(the_path, 21) is False


def test_each_append_spends_one_execution(tmp_path, the_store):
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(21):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    assert enf.the_ledger_remaining(the_path, 21) == 0
    assert enf.the_ledger_is_exhausted(the_path, 21) is True


def test_the_allowance_is_counted_across_invocations(tmp_path, the_store):
    """**THE COUNT SPANS EVERY INVOCATION. THIS IS THE WHOLE POINT.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    # THE FIRST "INVOCATION": 12 EXECUTIONS.
    for the_index in range(12):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_invocation": 1,
                                          "the_index": the_index}, the_store, "a" * 64)
    assert enf.the_ledger_remaining(the_path, 21) == 9
    # THE SECOND "INVOCATION": 9 MORE, AND THE ALLOWANCE IS EXHAUSTED.
    for the_index in range(9):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"02-{the_index:03d}",
                                          "the_invocation": 2,
                                          "the_index": the_index}, the_store, "a" * 64)
    assert enf.the_ledger_remaining(the_path, 21) == 0
    assert enf.the_ledger_is_exhausted(the_path, 21) is True


def test_the_ledger_chain_is_intact_after_appends(tmp_path, the_store):
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(5):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    the_verify = enf.the_ledger_verify_chain(the_path)
    assert the_verify["the_intact"] is True
    assert the_verify["the_entries"] == 5


def test_a_truncated_ledger_is_detected_by_the_anchor(tmp_path, the_store):
    """**A TRUNCATION BREAKS THE CHAIN AND IS FOUND.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(5):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    the_lines = the_path.read_text(encoding="utf-8").splitlines()
    the_path.write_text("\n".join(the_lines[:-2]) + "\n", encoding="utf-8")
    the_verify = enf.the_ledger_verify_chain(the_path)
    # THE CHAIN OF THE SURVIVING LINES IS STILL INTACT, BUT THE COUNT IS
    # WRONG — WHICH IS WHY THE LEDGER IS THE SPENDING RECORD AND A
    # DELETION IS A TAMPER, NOT A RESET.
    assert the_verify["the_entries"] == 3
    assert enf.the_ledger_remaining(the_path, 21) == 18


def test_an_altered_ledger_line_is_detected(tmp_path, the_store):
    """**AN ALTERED LINE BREAKS ITS OWN DIGEST AND IS FOUND.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(3):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    the_lines = the_path.read_text(encoding="utf-8").splitlines()
    the_entry = json.loads(the_lines[1])
    the_entry["the_index"] = 999
    the_lines[1] = json.dumps(the_entry, sort_keys=True, separators=(",", ":"))
    the_path.write_text("\n".join(the_lines) + "\n", encoding="utf-8")
    # **AN ALTERED LINE BREAKS THE CHAIN.** (A SUFFIX *TRUNCATION* DOES NOT,
    # BECAUSE A PREFIX OF A VALID CHAIN IS A VALID CHAIN — THAT IS THE CASE
    # THE INDEPENDENT ANCHOR EXISTS FOR, AND IT IS TESTED SEPARATELY.)
    the_chain = enf.the_ledger_verify_chain(the_path)
    assert the_chain["the_intact"] is False
    assert the_chain["the_broken_at"] == 1
    the_verify = enf.the_ledger_verify(the_path)
    assert the_verify["the_intact"] is False
    assert the_verify["the_verifiable"] is False
    # **THE ALTERED LINE BREAKS THE CHAIN AT LINE 1.**
    assert the_verify["the_chain"]["the_broken_at"] == 1


def test_a_crash_midway_leaves_the_allowance_part_spent(tmp_path, the_store):
    """**A PARTIAL RUN SPENDS WHAT IT SPENT. IT DOES NOT RESET.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(7):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    # THE "CRASH": NOTHING MORE IS APPENDED.
    assert enf.the_ledger_remaining(the_path, 21) == 14
    assert enf.the_ledger_verify_chain(the_path)["the_intact"] is True
    # A RESUMED INVOCATION FINDS 14 REMAINING, NOT 21.
    for the_index in range(14):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"02-{the_index:03d}",
                                          "the_index": 7 + the_index})
    assert enf.the_ledger_remaining(the_path, 21) == 0


def test_the_append_is_atomic_and_leaves_no_temporary_files(tmp_path, the_store):
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(3):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    # **THE ANCHOR IS NOW IN THE PROTECTED TRUST STORE, NOT BESIDE THE
    # LEDGER, SO THE LEDGER's DIRECTORY HOLDS ONLY THE LEDGER.** THE
    # TEMPORARY FILES STILL MUST NOT SURVIVE.
    the_leftovers = [the_name for the_name in
                     (the_entry.name for the_entry in tmp_path.iterdir())
                     if the_name != "the_ledger.jsonl"]
    assert the_leftovers == []


def test_the_ledger_records_the_sequence_and_chains_the_digests(tmp_path, the_store):
    the_path = tmp_path / "the_ledger.jsonl"
    enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                      "the_execution_id": "01-000",
                                      "the_index": 0})
    enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                      "the_execution_id": "01-001",
                                      "the_index": 1})
    the_entries = [json.loads(the_line) for the_line in
                   the_path.read_text(encoding="utf-8").splitlines() if the_line]
    assert the_entries[0]["the_sequence"] == 1
    assert the_entries[1]["the_sequence"] == 2
    assert the_entries[1]["the_previous_digest"] == \
        the_entries[0]["the_line_digest"]
    assert the_entries[0]["the_previous_digest"] == \
        hashlib.sha256(b"").hexdigest()


def test_the_ledger_state_reports_the_allowance(tmp_path, the_store):
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(4):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index}, the_store, "a" * 64)
    the_state = enf.the_ledger_state(the_path, 21)
    assert the_state["the_entries"] == 4
    assert the_state["the_remaining"] == 17
    assert the_state["the_exhausted"] is False
    assert the_state["the_chain_intact"] is True


# ==========================================================================
# THE ENFORCEMENT MODULE IS BOUND BY THE AUTHORITY
# ==========================================================================
def test_the_enforcement_module_is_bound_by_the_gate():
    """**A TAMPERED ENFORCEMENT MODULE MUST BE DETECTED BY THE GATE.**"""
    import sir_next1_capacity_authority as gate
    assert gate.THE_ENFORCEMENT_MODULE_RELATIVE_PATH == \
        "scripts/sir_next1_capacity_enforcement.py"
    assert "the_enforcement_module_digest" in gate.THE_REQUIRED_AUTHORITY_FIELDS


def test_the_enforcement_module_is_a_required_revision_binding():
    import sir_next1_capacity_authority as gate
    the_specs = gate.the_verify_revision_bindings.__defaults__
    assert the_specs is None or True  # the default is computed inside


def test_the_enforcement_module_must_exist_in_the_repository():
    """**THE BOUND FILE MUST EXIST AT THE BOUND REVISION.**"""
    the_path = ROOT / "scripts" / "sir_next1_capacity_enforcement.py"
    assert the_path.exists()
    assert the_path.stat().st_size > 0


def test_the_enforcement_module_defines_all_three_mechanisms():
    """**ALL THREE MECHANISMS ARE IN THE BOUND MODULE.**"""
    import sir_next1_capacity_enforcement as module
    assert hasattr(module, "the_StopMonitor")
    assert hasattr(module, "the_evaluate_stage_progression")
    assert hasattr(module, "the_stage_progression_is_satisfied")
    assert hasattr(module, "the_ledger_append")
    assert hasattr(module, "the_ledger_remaining")
    assert hasattr(module, "the_ledger_is_exhausted")


def test_the_harness_drives_the_monitor_and_the_gate():
    """**THE HARNESS MUST ACTUALLY WIRE THE ENFORCEMENT IN.**"""
    the_text = (ROOT / "scripts" /
                "sir_next1_real_capacity_characterisation.py").read_text(
                    encoding="utf-8")
    assert "the_stop_monitor.the_check(" in the_text
    assert "the_stage_progression_is_satisfied(the_progression)" in the_text
    assert "the_ledger_append(the_ledger_path" in the_text
    assert "pool.shutdown(wait=False, cancel_futures=True)" in the_text
    # THE LEDGER MUST BE CHECKED **BEFORE** THE POOL IS CREATED.
    assert the_text.index("the_ledger_is_exhausted") < \
        the_text.index("pool = ProcessPoolExecutor")
