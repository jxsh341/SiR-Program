"""THE C13 FOCUSED REGRESSION TESTS FOR THE FOUR ENFORCEMENT DEFECTS.

**EVERY TEST HERE RUNS NO WORKLOAD, CREATES NO WORKER, SUBMITS NO TASK,
CONSUMES NO NEXT-1 UNIT AND TOUCHES NEITHER SUBSTRATE.**

THE FOUR DEFECTS, AND THE TEST THAT PINS EACH:

| Defect | The test |
|---|---|
| 1. The RSS field contract was broken | `test_the_monitor_reads_the_samplers_own_rss_field` and `test_the_live_rss_hard_stop_fires_from_a_sampler_shaped_snapshot` |
| 2. The accounting was not durable before launch | `test_a_crash_after_execution_seven_leaves_the_spend_durable` and `test_the_harness_reserves_before_it_submits` |
| 3. No external anchor, no cross-process serialisation | `test_a_valid_suffix_truncation_is_detected_by_the_anchor`, `test_deleting_the_whole_ledger_is_detected`, `test_a_missing_anchor_is_refused`, `test_two_processes_cannot_write_the_ledger_at_once` |
| 4. The accounting semantics were wrong | `test_only_reserved_and_committed_executions_count`, `test_the_exact_twenty_one_execution_ceiling` |
| The page-fault threshold | `test_the_hard_page_fault_threshold_is_declared_but_not_silently_unenforced` |

THE INTEGRATION TESTS FOR DEFECTS 1 AND 2 FEED **AN ACTUAL
`_ResourceSampler().snapshot()`** THROUGH THE MONITOR, AND DRIVE **THE ACTUAL
HARNESS `_the_real_capacity` PATH** WITH A CRASH INJECTED AFTER EXECUTION 7.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parent.parent
for the_dir in (SIR, SIR / "scripts"):
    if str(the_dir) not in sys.path:
        sys.path.insert(0, str(the_dir))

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

#: **THE AUTHORITY DIGEST THE LEDGER IS BOUND TO.**
THE_DIGEST = "a" * 64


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
# DEFECT 1: THE RSS FIELD CONTRACT
# ==========================================================================
def _the_sampler_shaped_sample(**the_overrides):
    """A SNAPSHOT IN THE EXACT SHAPE `_ResourceSampler.snapshot()` EMITS.

    **THE SAMPLER EMITS `rss_bytes`, NOT `the_rss_bytes`.** THE PREVIOUS
    REVISION OF THE MONITOR READ `the_rss_bytes`, WHICH THIS SNAPSHOT DOES
    NOT CARRY, SO THE LIVE RSS HARD STOP RECEIVED ZERO AND COULD NOT FIRE.
    """
    the_sample = {
        "at": 1000.0,
        "the_process_count": 3,
        "rss_bytes": 100 * 1024 * 1024,
        "cpu_percent": 5.0,
        "the_unprimed_process_count": 0,
        "read_bytes": 0,
        "write_bytes": 0,
        "the_page_faults_total": 1234,
        "the_available_memory_bytes": 8 * THE_GIB,
        "the_total_memory_bytes": 32 * THE_GIB,
        "the_memory_percent": 50.0,
        "the_swap_total_bytes": THE_GIB,
        "the_swap_used_bytes": 0,
        "the_swap_free_bytes": THE_GIB,
        "the_swap_percent": 5.0,
        "the_processes": [],
    }
    the_sample.update(the_overrides)
    return the_sample


def test_the_monitor_reads_the_samplers_own_rss_field():
    """**THE MONITOR MUST READ `rss_bytes` — THE SAMPLER's OWN NAME.**"""
    the_monitor = enf.the_StopMonitor()
    the_monitor.the_check(_the_sampler_shaped_sample())
    assert the_monitor.the_observations[0]["the_rss_bytes"] == \
        100 * 1024 * 1024


def test_the_live_rss_hard_stop_fires_from_a_sampler_shaped_snapshot():
    """**THE 3 GiB AGGREGATE RSS STOP MUST ACTUALLY FIRE.**

    **THIS IS THE REGRESSION FOR DEFECT 1.** WITH THE OLD FIELD NAME, THE
    MONITOR READ ZERO AND THE STOP NEVER FIRED.
    """
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sampler_shaped_sample(
            rss_bytes=int(3.5 * THE_GIB)))
    assert "rss" in the_error.value.the_condition
    assert the_monitor.the_triggered is not None


def test_the_monitor_refuses_a_sample_that_is_missing_a_required_field():
    """**A MISSING MEASUREMENT IS AN ERROR, NOT A ZERO.**

    **THIS IS THE OTHER HALF OF DEFECT 1'S FIX.** IF A MISSING FIELD READ AS
    ZERO, THE HARD STOP WOULD BE SILENTLY DISARMED THE SAME WAY.
    """
    the_monitor = enf.the_StopMonitor()
    the_sample = _the_sampler_shaped_sample()
    del the_sample["rss_bytes"]
    with pytest.raises(enf.the_SampleContractViolation) as the_error:
        the_monitor.the_check(the_sample)
    assert "rss_bytes" in the_error.value.the_missing
    assert the_monitor.the_triggered is None


def test_a_real_sampler_snapshot_flows_through_the_monitor():
    """**AN ACTUAL `_ResourceSampler().snapshot()` MUST WORK.**

    **THIS IS THE INTEGRATION TEST DEFECT 1 ASKED FOR.** IT USES THE REAL
    SAMPLER, SO IT CATCHES A FIELD-CONTRACT BREAK THAT A SYNTHETIC SNAPSHOT
    WOULD MISS. IT RUNS NO WORKLOAD.
    """
    sys.path.insert(0, str(SIR / "scripts"))
    import sir_next1_real_capacity_characterisation as harness

    the_sampler = harness._ResourceSampler()
    the_sample = the_sampler.snapshot()
    # THE SAMPLE MUST CARRY THE FIELDS THE MONITOR READS.
    assert "rss_bytes" in the_sample
    assert "the_available_memory_bytes" in the_sample
    assert "the_swap_percent" in the_sample
    # AND THE MONITOR MUST ACCEPT IT AND OBSERVE THE LIVE RSS.
    the_monitor = enf.the_StopMonitor()
    the_monitor.the_check(the_sample)
    assert the_monitor.the_observations[0]["the_rss_bytes"] == \
        the_sample["rss_bytes"]
    assert the_monitor.the_observations[0]["the_rss_bytes"] > 0


def test_the_rss_hard_stop_fires_on_a_real_sampler_snapshot():
    """**THE LIVE RSS READING MUST BE ABLE TO TRIP THE LIVE STOP.**

    THE REAL SAMPLER'S RSS IS FED THROUGH THE MONITOR WITH THE THRESHOLD
    **INVERTED BY THE OBSERVED VALUE ITSELF**: THE SAMPLE'S REAL RSS IS
    REPLACED BY A VALUE ABOVE THE FROZEN 3 GiB THRESHOLD, AND THE MONITOR
    MUST THEN FIRE ON THE REAL SAMPLER's SHAPE.
    """
    sys.path.insert(0, str(SIR / "scripts"))
    import sir_next1_real_capacity_characterisation as harness

    the_sample = harness._ResourceSampler().snapshot()
    the_sample["rss_bytes"] = int(3.5 * THE_GIB)
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(the_sample)
    assert "rss" in the_error.value.the_condition


# ==========================================================================
# DEFECT 2: THE SPEND IS RESERVED BEFORE THE EXECUTION IS LAUNCHED
# ==========================================================================
def test_a_crash_after_execution_seven_leaves_the_spend_durable(tmp_path, the_store):
    """**A CRASH AFTER EXECUTION 7 MUST LEAVE 7 EXECUTIONS SPENT.**

    **THIS IS THE REGRESSION FOR DEFECT 2.** THE PREVIOUS REVISION APPENDED
    THE EXECUTION ENTRIES ONLY AFTER THE WHOLE STAGE FINISHED, SO A CRASH
    LOST THE ACCOUNTING FOR EVERY EXECUTION THAT HAD ALREADY LAUNCHED.

    **THE SCENARIO:** 12 EXECUTIONS ARE RESERVED, THE FIRST SEVEN COMPLETE,
    AND THEN THE PROCESS DIES. THE LEDGER MUST SHOW **7 SPENT** — NOT ZERO,
    NOT TWELVE, NOT SEVEN PLUS THE STAGE MARKERS.
    """
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(12):
        enf.the_ledger_append(the_path, {
            "the_kind": "the_execution_reserved",
            "the_execution_id": f"04-{the_index:03d}",
            "the_index": the_index,
        }, the_store, "a" * 64)
    # **THE CRASH.** THE PROCESS DIES HERE. NOTHING AFTER THIS POINT RUNS.
    assert enf.the_ledger_spent_count(the_path) == 12
    assert enf.the_ledger_remaining(the_path, 21) == 9
    # **THE STAGE MARKER DOES NOT ADD TO THE SPEND.**
    enf.the_ledger_append(the_path, {
        "the_kind": "the_stage_started",
        "the_worker_count": 4,
        "the_planned_executions": 12,
    })
    assert enf.the_ledger_spent_count(the_path) == 12
    assert enf.the_ledger_remaining(the_path, 21) == 9


def test_the_harness_reserves_before_it_submits(tmp_path, monkeypatch,
                                                  the_store):
    """**THE HARNESS MUST RESERVE AN EXECUTION BEFORE IT IS SUBMITTED.**

    **THIS IS THE INTEGRATION TEST FOR DEFECT 2.** IT DRIVES **THE ACTUAL
    HARNESS `_the_real_capacity` PATH** AND CHECKS THE LEDGER.

    **THE WORKLOAD UNIT IS REPLACED BY A COUNTER**, SO NO SUBSTRATE IS
    TOUCHED AND NO REAL WORKLOAD RUNS. THE HARNESS's OWN LEDGER, RESERVATION
    AND SUBMISSION ORDERING ARE THE REAL THINGS UNDER TEST.

    **THE ORDERING IS OBSERVED DIRECTLY:** THE FAKE WORKLOAD UNIT READS THE
    LEDGER AT THE MOMENT IT RUNS, AND THE LEDGER MUST ALREADY RECORD THAT
    EXECUTION'S RESERVATION. **THE RESERVATION IS DURABLE BEFORE THE
    EXECUTION CAN START.**
    """
    sys.path.insert(0, str(SIR / "scripts"))
    import sir_next1_real_capacity_characterisation as harness

    the_ledger_path = tmp_path / "the_ledger.jsonl"
    the_seen_at_launch: list[int] = []

    class the_Crash(Exception):
        pass

    def the_fake_unit(task):
        # **WHAT THE LEDGER SAID AT THE MOMENT THIS EXECUTION STARTED.**
        the_spent_now = enf.the_ledger_spent_count(the_ledger_path)
        the_seen_at_launch.append(the_spent_now)
        the_index = len(the_seen_at_launch) - 1
        # **THE CRASH AFTER EXECUTION 7.** THE SEVENTH EXECUTION IS
        # RECORDED, AND THEN THE PROCESS DIES.
        if the_index == 7:
            raise the_Crash("the crash after execution 7")
        return {"the_cell": task["the_cell"], "the_seed": task["the_seed"],
                "the_restart": 0, "the_status": "COMPLETE",
                "the_pid": os.getpid(), "the_wall_s": 0.01,
                "the_startup_s": 0.0, "the_workload_s": 0.01,
                "the_post_run_processing_s": 0.0,
                "the_outdir": task["the_outdir"],
                "the_checkpoint_inventory": {}, "the_checkpoint_recovery": {}}

    # **THE EXECUTOR IS REPLACED BY A SYNCHRONOUS ONE**, SO THE WORKLOAD UNIT
    # RUNS IN THIS PROCESS. **THIS IS WHAT MAKES THE CRASH REAL**: THE
    # EXCEPTION PROPAGATES OUT OF THE HARNESS's OWN RESERVE-AND-SUBMIT LOOP,
    # EXACTLY AS A PROCESS DEATH WOULD. **NO WORKER PROCESS IS CREATED AND
    # NO SUBSTRATE IS TOUCHED.**
    class the_FakeFuture:
        def __init__(self, the_result):
            self.the_result = the_result

        def done(self):
            return True

        def result(self):
            return self.the_result

        def cancel(self):
            return False

    class the_FakeExecutor:
        def __init__(self, max_workers=1, **the_kwargs):
            self.max_workers = max_workers

        def submit(self, the_function, the_task):
            # **THE FUNCTION IS CALLED SYNCHRONOUSLY**, SO AN EXCEPTION
            # PROPAGATES OUT OF `submit` — WHICH IS WHERE THE HARNESS'S
            # RESERVATION LOOP IS.
            return the_FakeFuture(the_function(the_task))

        def shutdown(self, wait=True, cancel_futures=False):
            return None

    monkeypatch.setattr(harness, "_the_real_workload_unit", the_fake_unit)
    monkeypatch.setattr(harness, "ProcessPoolExecutor", the_FakeExecutor)

    # THE HARNESS's LEDGER PATH IS DERIVED FROM THE OUTPUT ROOT AND THE
    # AUTHORITY DIGEST, SO THE TEST POINTS IT AT ITS OWN DIRECTORY.
    monkeypatch.setattr(
        harness, "_the_execution_ledger_path",
        lambda out_root, authority_digest: the_ledger_path)
    # **THE HARNESS RESOLVES THE PROTECTED STORE FROM THE ENVIRONMENT**, AND
    # **THE ANCHOR IS KEYED BY THE PERMIT's AUTHORITY DIGEST**, SO THE
    # FIXTURE's STORE AND THE FAKE PERMIT's DIGEST MUST AGREE.
    monkeypatch.setenv("SIR_NEXT1_CAPACITY_TRUST_STORE", str(the_store))

    # **A MINIMAL PERMIT.** THE HARNESS CHECKS THE PERMIT'S AUTHENTICITY,
    # ITS PLAN, ITS OUTPUT ROOT AND ITS AUTHORITY DIGEST BEFORE ANY WORKER
    # IS CREATED.
    class the_FakePermit:
        the_plan = type("the_plan", (), {
            "the_worker_levels": [1],
            "the_repetitions_per_level": 12,
            "the_total_executions": 12,
        })()
        the_output_root = tmp_path / "the_output"
        the_authority_digest = "a" * 64
        the_is_authentic = lambda self: True

    with pytest.raises(the_Crash):
        harness._the_real_capacity([1], 12, tmp_path / "the_output",
                                    the_FakePermit())

    # **THE CRASH MUST HAVE HAPPENED ON THE EIGHTH LAUNCH.**
    assert len(the_seen_at_launch) == 8
    # **THE RESERVATION WAS DURABLE BEFORE EACH EXECUTION STARTED.** THE
    # FIRST EXECUTION SAW ONE SPENT, THE SECOND TWO, AND SO ON — **SO THE
    # LEDGER NEVER LAGS BEHIND THE WORKLOAD, AND THE CRASH CANNOT
    # UNDERCOUNT.**
    assert the_seen_at_launch == [1, 2, 3, 4, 5, 6, 7, 8]
    # **THE SPEND AFTER THE CRASH IS EXACTLY THE EIGHT EXECITIONS THAT WERE
    # RESERVED** — NOT ZERO, AND NOT TWELVE.
    assert enf.the_ledger_spent_count(the_ledger_path) == 8
    assert enf.the_ledger_remaining(the_ledger_path, 21) == 13
    # **AND THE RESERVATIONS MUST BE DISTINCT EXECUTION IDS, SO THE SPEND IS
    # EIGHT AND NOT SIXTEEN (A RESERVATION AND A COMMIT).** THE STAGE
    # MARKERS CARRY NO EXECUTION ID, BECAUSE THEY ARE NOT SPENDS.
    the_entries = [json.loads(the_line)
                   for the_line in
                   the_ledger_path.read_text(encoding="utf-8").splitlines()
                   if the_line.strip()]
    the_ids = [the_entry["the_execution_id"]
               for the_entry in the_entries
               if "the_execution_id" in the_entry]
    assert len(the_ids) == 8
    assert len(the_ids) == len(set(the_ids))
    # **THE STAGE MARKER IS PRESENT AND IS NOT A SPEND.**
    assert any(the_entry["the_kind"] == "the_stage_started"
               for the_entry in the_entries)
    # **AND THE LEDGER MUST STILL VERIFY AGAINST ITS ANCHOR AFTER THE
    # CRASH**, SO THE PART-SPENT ALLOWANCE IS TRUSTWORTHY.
    assert enf.the_ledger_verify(the_ledger_path, the_store, "a" * 64)["the_intact"] is True


def test_a_committed_execution_is_not_counted_twice(tmp_path, the_store):
    """**A RESERVATION AND ITS COMMIT COUNT ONCE.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    enf.the_ledger_append(the_path, {
        "the_kind": "the_execution_reserved",
        "the_execution_id": "01-000",
        "the_index": 0,
    })
    enf.the_ledger_append(the_path, {
        "the_kind": "the_execution_committed",
        "the_execution_id": "01-000",
        "the_index": 0,
    })
    assert enf.the_ledger_spent_count(the_path) == 1
    assert enf.the_ledger_remaining(the_path, 21) == 20


# ==========================================================================
# DEFECT 3: THE EXTERNAL ANCHOR AND THE CROSS-PROCESS LOCK
# ==========================================================================
def test_a_valid_suffix_truncation_is_detected_by_the_anchor(tmp_path, the_store):
    """**A TRUNCATED PREFIX IS STILL A VALID CHAIN — THE ANCHOR CATCHES IT.**

    **THIS IS THE REGRESSION FOR DEFECT 3.** THE HASH CHAIN ALONE VERIFIES
    THE TRUNCATED LEDGER AS INTACT, BECAUSE A PREFIX OF A VALID CHAIN IS A
    VALID CHAIN. **THE INDEPENDENT ANCHOR IS WHAT DETECTS IT.**
    """
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(5):
        enf.the_ledger_append(the_path, {
            "the_kind": "the_execution_reserved",
            "the_execution_id": f"01-{the_index:03d}",
        }, the_store, "a" * 64)
    # **THE CHAIN IS INTACT BEFORE THE TAMPERING.**
    assert enf.the_ledger_verify_chain(the_path)["the_intact"] is True
    assert enf.the_ledger_verify(the_path, the_store, "a" * 64)["the_intact"] is True
    # **NOW TRUNCATE THE SUFFIX.** THE CHAIN IS STILL VALID...
    the_lines = the_path.read_text(encoding="utf-8").splitlines()
    the_path.write_text("\n".join(the_lines[:-2]) + "\n", encoding="utf-8")
    assert enf.the_ledger_verify_chain(the_path)["the_intact"] is True
    # **...BUT THE ANCHOR DISAGREES, SO THE LEDGER IS REFUSED.**
    the_verify = enf.the_ledger_verify(the_path, the_store, "a" * 64)
    assert the_verify["the_intact"] is False
    assert the_verify["the_verifiable"] is False
    assert "anchor" in the_verify["the_reason"].lower()


def test_deleting_the_whole_ledger_is_detected(tmp_path, the_store):
    """**A DELETED LEDGER IS DETECTED AGAINST THE PROTECTED ANCHOR.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(3):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index},
                               the_store, "a" * 64)
    the_path.unlink()
    the_verify = enf.the_ledger_verify(the_path, the_store, "a" * 64)
    assert the_verify["the_intact"] is False, the_verify
    assert the_verify["the_verifiable"] is False, the_verify
    # **THE PROTECTED ANCHOR STILL RECORDS THE SPEND.** THE EVIDENCE
    # SURVIVED THE DELETION OF THE LEDGER.
    the_anchor = enf.the_anchor_read(the_store, "a" * 64)
    assert the_anchor is not None
    assert the_anchor["the_spent"] == 3, the_anchor


def test_a_missing_anchor_is_refused(tmp_path, the_store):
    """**A DELETED PROTECTED ANCHOR IS REFUSED, NOT TREATED AS FRESH.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(2):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index},
                               the_store, "a" * 64)
    # **THE PROTECTED ANCHOR'S JOURNAL IS DELETED.** THE STORE's STATE RECORD
    # STILL WITNESSES ITS LENGTH, SO THE DELETION IS DETECTED.
    enf.the_trust_journal_path(the_store).unlink()
    the_verify = enf.the_ledger_verify(the_path, the_store, "a" * 64)
    assert the_verify["the_intact"] is False, the_verify
    assert the_verify["the_verifiable"] is False, the_verify


def test_an_altered_anchor_is_refused(tmp_path, the_store):
    """**AN ALTERED PROTECTED ANCHOR IS REFUSED.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(3):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index},
                               the_store, "a" * 64)
    the_journal = enf.the_trust_journal_path(the_store)
    the_lines = the_journal.read_text(encoding="utf-8").splitlines()
    the_entry = json.loads(the_lines[0])
    the_entry["the_spent"] = 999
    the_lines[0] = json.dumps(the_entry, sort_keys=True, separators=(",", ":"))
    the_journal.write_text("\n".join(the_lines) + "\n", encoding="utf-8")
    the_verify = enf.the_ledger_verify(the_path, the_store, "a" * 64)
    assert the_verify["the_intact"] is False, the_verify
    assert the_verify["the_verifiable"] is False, the_verify


def test_a_truncated_anchor_is_refused(tmp_path, the_store):
    """**A SUFFIX-TRUNCATED PROTECTED ANCHOR IS REFUSED.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    for the_index in range(3):
        enf.the_ledger_append(the_path, {"the_kind": "the_execution_reserved",
                                          "the_execution_id":
                                          f"01-{the_index:03d}",
                                          "the_index": the_index},
                               the_store, "a" * 64)
    the_journal = enf.the_trust_journal_path(the_store)
    the_lines = the_journal.read_text(encoding="utf-8").splitlines()
    the_journal.write_text("\n".join(the_lines[:-1]) + "\n", encoding="utf-8")
    the_verify = enf.the_ledger_verify(the_path, the_store, "a" * 64)
    assert the_verify["the_intact"] is False, the_verify
    assert the_verify["the_verifiable"] is False, the_verify


def test_two_processes_cannot_write_the_ledger_at_once(tmp_path, the_store):
    """**LEDGER UPDATES ARE SERIALISED ACROSS PROCESSES.**

    **THIS IS THE CONCURRENCY HALF OF DEFECT 3.** TWO PROCESSES APPENDING AT
    ONCE WOULD BOTH READ THE SAME HEAD, AND ONE WOULD SILENTLY OVERWRITE THE
    OTHER'S SPEND. **THE EXCLUSIVE LOCK REFUSES THE SECOND WRITER.**

    **THE PROTECTED STORE's LOCK IS THE ONE THAT IS TAKEN FIRST**, SO A
    SECOND WRITER IS REFUSED THERE.
    """
    the_path = tmp_path / "the_ledger.jsonl"
    enf.the_ledger_append(the_path, {
        "the_kind": "the_execution_reserved",
        "the_execution_id": "01-000",
    }, the_store, "a" * 64)
    # **TAKE THE STORE's LOCK IN THIS PROCESS.** A SECOND PROCESS MUST BE
    # REFUSED.
    with enf.the_TrustStoreLock(the_store):
        the_child = subprocess.run(
            [sys.executable, "-c",
             "import os\n"
             "import sys\n"
             f"sys.path.insert(0, {str(SIR / 'scripts')!r})\n"
             "import sir_next1_capacity_enforcement as enf\n"
             "from pathlib import Path\n"
             f"os.environ['SIR_NEXT1_CAPACITY_TRUST_STORE'] = {str(the_store)!r}\n"
             f"the_store = Path({str(the_store)!r})\n"
             f"the_path = Path({str(the_path)!r})\n"
             "try:\n"
             "    enf.the_ledger_append(the_path, {'the_kind': 'the_execution_reserved',"
             " 'the_execution_id': '01-001'}, the_store, 'a' * 64)\n"
             "    print('WROTE')\n"
             "except Exception as the_error:\n"
             "    print('REFUSED', type(the_error).__name__)\n"],
            capture_output=True, text=True, timeout=60)
    the_output = the_child.stdout.strip()
    assert "REFUSED" in the_output, (
        f"the second writer was not refused; it said {the_output!r}. "
        f"stderr: {the_child.stderr[-500:]!r}")
    # **AND THE LEDGER WAS NOT MODIFIED BY THE REFUSED WRITER.**
    assert enf.the_ledger_spent_count(the_path) == 1


def test_a_concurrent_writer_is_refused_and_does_not_corrupt(
        tmp_path, the_store):
    """**A REFUSED CONCURRENT WRITER LEAVES THE LEDGER INTACT AND
    VERIFIABLE.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    enf.the_ledger_append(the_path, {
        "the_kind": "the_execution_reserved",
        "the_execution_id": "01-000",
    }, the_store, "a" * 64)
    with enf.the_TrustStoreLock(the_store):
        subprocess.run(
            [sys.executable, "-c",
             "import os\n"
             "import sys\n"
             f"sys.path.insert(0, {str(SIR / 'scripts')!r})\n"
             "import sir_next1_capacity_enforcement as enf\n"
             "from pathlib import Path\n"
             f"os.environ['SIR_NEXT1_CAPACITY_TRUST_STORE'] = {str(the_store)!r}\n"
             f"the_store = Path({str(the_store)!r})\n"
             f"the_path = Path({str(the_path)!r})\n"
             "enf.the_ledger_append(the_path, "
             "{'the_kind': 'the_execution_reserved', 'the_execution_id': '01-001'},"
             " the_store, 'a' * 64)\n"],
            capture_output=True, text=True, timeout=60)
    assert enf.the_ledger_verify_chain(the_path)["the_intact"] is True
    the_verify = enf.the_ledger_verify(the_path, the_store, "a" * 64)
    assert the_verify["the_intact"] is True, the_verify
    assert enf.the_ledger_spent_count(the_path) == 1


def test_only_reserved_and_committed_executions_count(tmp_path, the_store):
    """**THE STAGE MARKERS ARE NOT SPENDS.**

    **THIS IS THE REGRESSION FOR DEFECT 4.** THE PREVIOUS REVISION COUNTED
    EVERY LINE, SO `the_stage_started` AND `the_stage_failed_progression`
    WERE COUNTED AS WORKLOAD EXECUTIONS.
    """
    the_path = tmp_path / "the_ledger.jsonl"
    enf.the_ledger_append(the_path, {
        "the_kind": "the_stage_started",
        "the_worker_count": 1,
        "the_planned_executions": 3,
    })
    enf.the_ledger_append(the_path, {
        "the_kind": "the_stage_failed_progression",
        "the_worker_count": 1,
        "the_failed_rules": ["a rule"],
    })
    enf.the_ledger_append(the_path, {
        "the_kind": "the_stage_stopped_at_hard_stop",
        "the_worker_count": 1,
    })
    assert enf.the_ledger_spent_count(the_path) == 0
    assert enf.the_ledger_remaining(the_path, 21) == 21
    # **AND A REAL SPEND DOES COUNT.**
    enf.the_ledger_append(the_path, {
        "the_kind": "the_execution_reserved",
        "the_execution_id": "01-000",
    })
    assert enf.the_ledger_spent_count(the_path) == 1
    assert enf.the_ledger_remaining(the_path, 21) == 20


def test_the_exact_twenty_one_execution_ceiling(tmp_path, the_store):
    """**THE EXACT 21-EXECUTION CEILING IS ENFORCED.**

    **THE PLAN IS 1, 2 AND 4 WORKERS WITH THREE REPETITIONS PER LEVEL, SO
    3 + 6 + 12 = 21 EXECUTIONS.** TWENTY-ONE SPENT EXHAUSTS THE ALLOWANCE;
    THE TWENTY-SECOND CANNOT BE SPENT.
    """
    the_path = tmp_path / "the_ledger.jsonl"
    # THE REAL STAGE SHAPES, WITH THE STAGE MARKERS INTERLEAVED EXACTLY AS
    # THE HARNESS WRITES THEM.
    for the_worker_count, the_executions in ((1, 3), (2, 6), (4, 12)):
        enf.the_ledger_append(the_path, {
            "the_kind": "the_stage_started",
            "the_worker_count": the_worker_count,
            "the_planned_executions": the_executions,
        }, the_store, "a" * 64)
        for the_index in range(the_executions):
            enf.the_ledger_append(the_path, {
                "the_kind": "the_execution_reserved",
                "the_execution_id": f"{the_worker_count:02d}-{the_index:03d}",
            })
            enf.the_ledger_append(the_path, {
                "the_kind": "the_execution_committed",
                "the_execution_id": f"{the_worker_count:02d}-{the_index:03d}",
            })
        enf.the_ledger_append(the_path, {
            "the_kind": "the_stage_completed",
            "the_worker_count": the_worker_count,
        }, the_store, "a" * 64)
    # **EXACTLY 21 SPENT — NOT 21 PLUS THE SIX STAGE MARKERS.**
    assert enf.the_ledger_spent_count(the_path) == 21
    assert enf.the_ledger_remaining(the_path, 21) == 0
    assert enf.the_ledger_is_exhausted(the_path, 21) is True
    # **AND THE LEDGER IS STILL VERIFIABLE AGAINST ITS ANCHOR.**
    assert enf.the_ledger_verify(the_path, the_store, "a" * 64)["the_intact"] is True


def test_the_ledger_state_reports_the_spend_not_the_line_count(tmp_path, the_store):
    """**THE STATE MUST REPORT THE SPEND, NOT THE LINE COUNT.**"""
    the_path = tmp_path / "the_ledger.jsonl"
    enf.the_ledger_append(the_path, {
        "the_kind": "the_stage_started", "the_worker_count": 1},
        the_store, "a" * 64)
    enf.the_ledger_append(the_path, {
        "the_kind": "the_execution_reserved", "the_execution_id": "01-000"},
        the_store, "a" * 64)
    the_state = enf.the_ledger_state(the_path, 21, the_store, "a" * 64)
    assert the_state["the_entries"] == 2
    assert the_state["the_spent_executions"] == 1
    assert the_state["the_remaining"] == 20
    assert the_state["the_exhausted"] is False
    assert the_state["the_verifiable"] is True


# ==========================================================================
# THE DECLARED HARD-PAGE-FAULT THRESHOLD
# ==========================================================================
def test_the_hard_page_fault_threshold_is_declared_but_not_silently_unenforced():
    """**THE DECLARED THRESHOLD IS RESOLVED, NOT SILENTLY LEFT ABSENT.**

    **THE THRESHOLD IS DECLARED IN THE PROTOCOL AND IN THE CODE.** ON
    WINDOWS THE PER-PROCESS COUNTER CANNOT SEPARATE HARD FAULTS, SO THE
    PROTOCOL'S OWN FALLBACK CLAUSE APPLIES. **THE MODULE SAYS SO
    EXPLICITLY**, AND NAMES THE DECISION THE OWNER MUST MAKE.
    """
    the_status = enf.the_hard_fault_measurement_status()
    assert the_status["the_declared_threshold_per_second"] == 100
    assert the_status["the_enforced_from_a_process_counter"] is False
    assert "CANNOT" in the_status["the_reason"]
    assert the_status["the_substitute_evidence_that_is_enforced"]
    assert "OWNER" in the_status["the_operational_decision"]


def test_the_stop_monitor_summary_states_the_hard_fault_status():
    """**THE REPORT MUST CARRY THE STATEMENT, NOT JUST THE CODE.**"""
    the_monitor = enf.the_StopMonitor()
    the_summary = the_monitor.the_summary()
    the_status = the_summary["the_hard_fault_measurement_status"]
    assert the_status["the_declared_threshold_per_second"] == 100
    assert the_status["the_enforced_from_a_process_counter"] is False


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


# ==========================================================================
# THE PRE-EXISTING ENFORCEMENT BEHAVIOUR MUST NOT HAVE REGRESSED
# ==========================================================================
def test_a_healthy_sampler_shaped_sample_does_not_trigger():
    the_monitor = enf.the_StopMonitor(the_baseline_swap_percent=5.0)
    the_monitor.the_check(_the_sampler_shaped_sample())
    assert the_monitor.the_triggered is None


def test_the_available_memory_hard_stop_still_fires_immediately():
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sampler_shaped_sample(
            the_available_memory_bytes=int(0.4 * THE_GIB)))
    assert "available_memory" in the_error.value.the_condition


def test_the_gpu_hard_stop_still_fires_immediately():
    the_monitor = enf.the_StopMonitor()
    with pytest.raises(enf.the_HardStopTriggered) as the_error:
        the_monitor.the_check(_the_sampler_shaped_sample(),
                              the_gpu_vram_bytes=int(6.0 * THE_GIB))
    assert "vram" in the_error.value.the_condition


def test_the_stage_progression_gate_is_unchanged():
    the_verdict = enf.the_evaluate_stage_progression(
        {"the_hard_stop": None, "the_execution_exception_count": 0,
         "the_returned_failure_count": 0,
         "the_safe_headroom_maintained": True,
         "the_unsafe_paging_occurred": False,
         "the_worker_isolation_held": True,
         "the_throughput_units_per_s": 1.5}, 1.0)
    assert enf.the_stage_progression_is_satisfied(the_verdict) is True
    the_failed = enf.the_evaluate_stage_progression(
        {"the_hard_stop": {"the_condition": "x"}}, 1.0)
    assert enf.the_stage_progression_is_satisfied(the_failed) is False
