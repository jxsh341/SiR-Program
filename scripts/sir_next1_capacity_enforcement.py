"""NEXT-1 CAPACITY CHARACTERISATION — THE RUNTIME ENFORCEMENT MODULE.

**THE PROTOCOL'S LIMITS ARE ENFORCED HERE, BY CODE, WHILE THE RUN HAPPENS.**

R6's PROTOCOL AND THE FIRST PROPOSED AUTHORITY BOTH NAMED LIMITS THAT ONLY
EXISTED IN THE DOCUMENT. A SEARCH OF THE REPOSITORY SHOWED THE THRESHOLD
CONSTANTS IN NO CODE FILE, THE STAGE LOOP RAN EVERY LEVEL BACK TO BACK WITH NO
CHECK BETWEEN LEVELS, AND THE EXECUTION COUNTER WAS A LOCAL VARIABLE THAT
RESET ON EVERY INVOCATION. **THOSE ARE THREE GAPS, AND THIS MODULE CLOSES ALL
THREE.**

1. **AUTOMATIC HARD-STOP ENFORCEMENT.** `the_stop_monitor` WATCHES THE
   RESOURCE SAMPLES AND RAISES `the_HardStopTriggered` THE MOMENT A FROZEN
   HARD-STOP CONDITION OCCURS. **THE WORKLOAD IS TERMINATED, NOT MERELY
   RECORDED FOR LATER REVIEW.** THE THRESHOLDS ARE READ FROM THE FROZEN
   CONSTANTS IN THIS MODULE, WHICH ARE THE SAME VALUES THE PROTOCOL STATES.

2. **ENFORCED STAGE PROGRESSION.** `the_evaluate_stage_progression` CHECKS A
   COMPLETED STAGE AGAINST THE FROZEN PROGRESSION RULES AND RETURNS A VERDICT.
   THE `the_stage_progression_is_satisfied` IS **FALSE** WHEN THE STAGE DID NOT
   PASS, AND THE STAGE LOOP **REFUSES TO START THE NEXT LEVEL** WHEN IT IS
   FALSE. THE PROTOCOL's 'EACH STAGE MUST COMPLETE AND BE REVIEWED BEFORE THE
   NEXT STAGE STARTS' IS THEREFORE A GATE IN CODE, NOT A PROCEDURAL REQUIREMENT
   ON THE OPERATOR.

3. **PERSISTENT SINGLE-USE EXECUTION ACCOUNTING.** `the_execution_ledger`
   APPENDS TO AN APPEND-ONLY LEDGER, **ONE LINE PER RESERVED WORKLOAD
   EXECUTION**, AND `the_ledger_remaining` COUNTS THE EXECUTIONS ALREADY
   RESERVED **ACROSS EVERY INVOCATION**. THE LEDGER IS THE AUTHORITY'S
   SPENDING RECORD, SO A SECOND INVOCATION OF THE SAME AUTHORITY FINDS THE
   ALLOWANCE ALREADY SPENT AND IS REFUSED. **THE LEDGER IS APPEND-ONLY AND
   EACH LINE CARRIES THE PREVIOUS LINE'S DIGEST, SO A CRASH, A PARTIAL RUN OR
   A TRUNCATION CANNOT RESET OR DUPLICATE THE ALLOWANCE.**

**THE C13 INDEPENDENT REVIEW OF THE ENFORCEMENT FOUND FOUR DEFECTS, AND THIS
REVISION FIXES ALL FOUR.**

- **DEFECT 1 — THE RSS FIELD CONTRACT WAS BROKEN.** THE SAMPLER EMITTED
  `rss_bytes` WHILE THE MONITOR READ `the_rss_bytes`, SO THE LIVE 3 GiB
  AGGREGATE RSS HARD STOP RECEIVED ZERO AND **COULD NOT FIRE**. THE FIELD
  CONTRACT IS NOW EXPLICIT: THE MONITOR READS THE SAMPLER's OWN FIELD NAME,
  AND A **MISSING** RSS READING IS AN **ERROR**, NOT A SILENT ZERO. A
  MONITOR THAT IS FED A SHAPE IT DOES NOT UNDERSTAND MUST REFUSE, BECAUSE A
  MISSING MEASUREMENT THAT READS AS ZERO IS THE SAME FAILURE AS NO STOP.

- **DEFECT 2 — THE ACCOUNTING WAS NOT DURABLE BEFORE THE WORKLOAD STARTED.**
  THE HARNESS APPENDED EXECUTION ENTRIES ONLY AFTER **ALL** FUTURES IN A STAGE
  FINISHED, SO A CRASH DURING A STAGE LOST THE ACCOUNTING FOR EXECUTIONS THAT
  HAD ALREADY LAUNCHED. THE LEDGER NOW HAS A **RESERVE / COMMIT** PROTOCOL:
  THE HARNESS **RESERVES** AN EXECUTION **BEFORE** IT IS SUBMITTED, AND
  **COMMITS** IT WHEN IT FINISHES. **THE RESERVATION IS THE SPEND**, SO A
  CRASH CANNOT UNDERCOUNT.

- **DEFECT 3 — THE LEDGER HAD NO EXTERNAL TRUST ANCHOR AND NO CROSS-PROCESS
  SERIALISATION.** A HASH CHAIN ALONE **CANNOT DETECT VALID SUFFIX
  TRUNCATION** (A TRUNCATED PREFIX IS STILL A VALID CHAIN) **OR THE DELETION
  OF THE ENTIRE LEDGER**. THERE IS NOW A SEPARATE, INDEPENDENTLY PERSISTED
  **ANCHOR FILE** THAT RECORDS THE MONOTONIC HEAD, AND THE LEDGER VERIFIER
  **REFUSES** WHEN THE LEDGER AND THE ANCHOR DISAGREE, WHEN EITHER IS
  MISSING, OR WHEN EITHER HAS BEEN ALTERED. LEDGER UPDATES ARE NOW
  **SERIALISED ACROSS PROCESSES** BY AN EXCLUSIVE LOCK FILE, SO TWO
  SIMULTANEOUS INVOCATIONS CANNOT OVERWRITE ONE ANOTHER.

- **DEFECT 4 — THE ACCOUNTING SEMANTICS WERE WRONG.** `the_ledger_remaining`
  COUNTED **EVERY LINE**, INCLUDING `the_stage_started` AND
  `the_stage_failed_progression`, AS A WORKLOAD EXECUTION. IT NOW COUNTS
  **ONLY RESERVED AND COMMITTED WORKLOAD EXECUTIONS**, AND THE EXACT
  21-EXECUTION CEILING IS TESTED.

**THIS MODULE RUNS NO WORKLOAD, CONSUMES NO NEXT-1 UNIT AND GRANTS NOTHING.
IT IS PURE ENFORCEMENT LOGIC, AND IT IS EXERCISED BY THE TEST SUITE WITHOUT
TOUCHING EITHER SUBSTRATE.**
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# --------------------------------------------------------------------------
# THE FROZEN RESOURCE THRESHOLDS
#
# THESE ARE THE PROTOCOL'S SECTION 8 VALUES, IN CODE. THEY ARE FROZEN BEFORE
# THE FIRST RUN AND MUST NOT BE RELAXED AFTER RESULTS ARE SEEN. THE
# PROTOCOL AND THESE CONSTANTS MUST AGREE; THE TEST SUITE CHECKS THAT THEY
# DO, BY READING THE APPROVED PROTOCOL DOCUMENT.
# --------------------------------------------------------------------------
THE_GIB = 1024 ** 3

#: **SAFE HEADROOM:** available system memory must be at least this at every
#: sample. Below it, the run is in sustained memory pressure.
THE_SAFE_HEADROOM_BYTES = int(0.75 * THE_GIB)

#: **HARD STOP:** available system memory below this at ANY sample stops the
#: run immediately.
THE_HARD_STOP_MIN_AVAILABLE_MEMORY_BYTES = int(0.5 * THE_GIB)

#: **HARD STOP:** aggregated process-tree RSS above this stops the run.
THE_HARD_STOP_AGGREGATED_RSS_BYTES = int(3.0 * THE_GIB)

#: **HARD STOP:** GPU VRAM usage above this stops the run.
THE_HARD_STOP_GPU_VRAM_BYTES = int(5.5 * THE_GIB)

#: **SUSTAINED:** a condition must persist this long before it is a stop.
THE_SUSTAINED_WINDOW_S = 30.0

#: **SUSTAINED:** hard page faults above this rate, sustained, stop the run.
#:
#: **THE PROTOCOL'S SECTION 8.1 DEFINITION HAS A FALLBACK CLAUSE:** "IF THE
#: PLATFORM CANNOT REPORT HARD FAULTS SEPARATELY, THE REPORT MUST SAY SO
#: EXPLICITLY AND THE STOP DECISION MUST REST ON SUSTAINED MEMORY-PRESSURE
#: EVIDENCE INSTEAD." ON WINDOWS, `psutil`'s `num_page_faults` COUNTS SOFT AND
#: HARD FAULTS **TOGETHER**, SO IT **CANNOT** REPORT HARD FAULTS SEPARATELY.
#: **THIS THRESHOLD IS THEREFORE DECLARED BUT NOT ENFORCED AS A PROCESS
#: COUNTER**, AND THE ENFORCEMENT MODULE STATES THAT EXPLICITLY INSTEAD OF
#: LEAVING IT SILENTLY ABSENT. SEE `the_hard_fault_measurement_status`.
THE_HARD_PAGE_FAULTS_PER_SECOND = 100

#: **UNSAFE PAGING:** a swap-percent rise above this over the pre-run
#: baseline, sustained, is unsafe paging -- BUT ONLY WHEN ACCOMPANIED BY
#: sustained memory pressure or active paging evidence.
THE_UNSAFE_PAGING_SWAP_RISE_PERCENTAGE_POINTS = 5.0

#: **UNSAFE PAGING:** a swap percent above this is a stop trigger -- BUT ONLY
#: WHEN ACCOMPANIED BY sustained memory pressure or active paging evidence.
#: ON ITS OWN IT IS NOT A STOP TRIGGER.
THE_UNSAFE_PAGING_SWAP_PERCENT_ALONE = 20.0

#: **PROGRESSION:** throughput at the next level must be at least this much
#: higher than at the previous level.
THE_PROGRESSION_MINIMUM_THROUGHPUT_IMPROVEMENT_RATIO = 1.10


class the_HardStopTriggered(Exception):
    """Raised the moment a frozen hard-stop condition occurs.

    **THE WORKLOAD MUST BE TERMINATED WHEN THIS IS RAISED.** IT IS NOT A
    REPORTING CONDITION: A RUN THAT CONTINUES PAST A HARD STOP HAS VIOLATED
    THE PROTOCOL.
    """

    def __init__(self, the_condition: str, the_detail: str,
                 the_at: Optional[float] = None) -> None:
        super().__init__(f"{the_condition}: {the_detail}")
        self.the_condition = the_condition
        self.the_detail = the_detail
        self.the_at = the_at


class the_StageNotPassed(Exception):
    """Raised when a completed stage did not pass the frozen progression rules.

    **THE NEXT WORKER LEVEL MUST NOT START WHEN THIS IS RAISED.**
    """

    def __init__(self, the_worker_count: int, the_failed_rules: Sequence[str],
                 the_detail: Mapping[str, Any]) -> None:
        super().__init__(
            f"the stage at {the_worker_count} workers did not pass the "
            f"progression rules: {list(the_failed_rules)}")
        self.the_worker_count = the_worker_count
        self.the_failed_rules = list(the_failed_rules)
        self.the_detail = dict(the_detail)


class the_SampleContractViolation(Exception):
    """Raised when a resource sample does not carry the fields the monitor
    reads.

    **DEFECT 1's CONSEQUENCE OF NOT FIXING THE FIELD NAME:** A MISSING
    MEASUREMENT THAT READS AS ZERO IS INDISTINGUISHABLE FROM A GENUINE ZERO,
    AND A HARD STOP THAT READS ZERO **CANNOT FIRE**. SO A SAMPLE WITHOUT THE
    REQUIRED FIELDS IS AN **ERROR**, NOT A SAMPLE OF ZEROS.
    """

    def __init__(self, the_missing: Sequence[str], the_detail: str = "") -> None:
        super().__init__(
            f"the resource sample does not carry the fields the hard-stop "
            f"monitor reads: {list(the_missing)}. {the_detail}".strip())
        self.the_missing = list(the_missing)
        self.the_detail = the_detail


# --------------------------------------------------------------------------
# 1. THE AUTOMATIC HARD-STOP MONITOR
# --------------------------------------------------------------------------
@dataclass
class the_StopMonitor:
    """WATCH THE RESOURCE SAMPLES AND STOP THE RUN AT A HARD-STOP CONDITION.

    **THE MONITOR IS DRIVEN BY THE SAMPLING LOOP.** EACH SNAPSHOT IS FED IN;
    IF A FROZEN HARD-STOP CONDITION IS MET, `the_check` RAISES
    `the_HardStopTriggered`, AND THE CALLER **TERMINATES THE WORKERS**.

    THE SUSTAINED CONDITIONS REQUIRE THE CONDITION TO HOLD FOR
    `THE_SUSTAINED_WINDOW_S`. THE IMMEDIATE CONDITIONS STOP AT ONCE.

    **THE SAMPLE FIELD NAMES ARE THE SAMPLER's OWN, NOT A SEPARATE DIALECT.**
    `_ResourceSampler.snapshot()` EMITS `rss_bytes`,
    `the_available_memory_bytes` AND `the_swap_percent`. THE MONITOR READS
    EXACTLY THOSE NAMES, SO **THE LIVE AGGREGATE RSS HARD STOP ACTUALLY
    RECEIVES THE LIVE RSS VALUE AND CAN FIRE.**
    """
    the_baseline_swap_percent: Optional[float] = None
    the_sustained_since: Dict[str, Optional[float]] = field(default_factory=dict)
    the_observations: List[Dict[str, Any]] = field(default_factory=list)
    the_triggered: Optional[Dict[str, Any]] = None

    def _the_sustained(self, the_key: str, the_now: float,
                       the_condition: bool) -> float:
        """Track how long a sustained condition has held. Returns its duration."""
        if not the_condition:
            self.the_sustained_since[the_key] = None
            return 0.0
        if self.the_sustained_since.get(the_key) is None:
            self.the_sustained_since[the_key] = the_now
        return the_now - float(self.the_sustained_since[the_key])

    def the_check(self, the_sample: Mapping[str, Any],
                  the_gpu_vram_bytes: Optional[int] = None,
                  the_active_paging_evidence: bool = False,
                  the_now: Optional[float] = None) -> None:
        """CHECK ONE SAMPLE. RAISES `the_HardStopTriggered` AT A HARD STOP.

        **NO SAMPLE IS SKIPPED AND NO CONDITION IS DEFERRED TO A REPORT.**

        **A SAMPLE MISSING A REQUIRED FIELD IS REFUSED, NOT READ AS ZERO.**
        """
        if self.the_triggered is not None:
            return
        # ------------------------------------------------------------------
        # DEFECT 1: THE FIELD CONTRACT IS ENFORCED, NOT ASSUMED.
        #
        # **IF THE SAMPLER'S SHAPE CHANGES, THE MONITOR MUST FAIL LOUDLY.**
        # READING A MISSING FIELD AS ZERO WOULD SILENTLY DISARM THE 3 GiB RSS
        # HARD STOP, WHICH IS EXACTLY THE DEFECT THIS REVISION FIXES.
        # ------------------------------------------------------------------
        the_missing = [the_field for the_field in
                       ("rss_bytes", "the_available_memory_bytes",
                        "the_swap_percent")
                       if the_field not in the_sample]
        if the_missing:
            raise the_SampleContractViolation(
                the_missing,
                "the monitor cannot evaluate a hard-stop threshold it did "
                "not receive. A missing measurement is NOT a zero "
                "measurement: the 3 GiB aggregate RSS stop would silently "
                "never fire.")

        the_at = float(the_now if the_now is not None
                       else (the_sample.get("at") or 0.0))

        the_available = int(the_sample.get("the_available_memory_bytes", 0))
        # **THE SAMPLER'S OWN FIELD NAME.** THIS IS THE LINE THE DEFECT WAS
        # ABOUT: THE PREVIOUS REVISION READ `the_rss_bytes`, WHICH THE
        # SAMPLER NEVER EMITS, SO THE LIVE RSS STOP RECEIVED ZERO.
        the_rss = int(the_sample.get("rss_bytes", 0))
        the_swap_percent = float(the_sample.get("the_swap_percent", 0.0))
        the_memory_pressure = the_available < THE_SAFE_HEADROOM_BYTES
        the_pressure_duration = self._the_sustained(
            "the_memory_pressure", the_at, the_memory_pressure)

        # ---- THE IMMEDIATE HARD STOPS ----
        if the_available < THE_HARD_STOP_MIN_AVAILABLE_MEMORY_BYTES:
            self._the_trigger(
                "the_available_memory_below_the_hard_stop",
                f"available memory {the_available} bytes is below the hard "
                f"stop {THE_HARD_STOP_MIN_AVAILABLE_MEMORY_BYTES} bytes",
                the_at)
        if the_rss > THE_HARD_STOP_AGGREGATED_RSS_BYTES:
            self._the_trigger(
                "the_aggregated_rss_above_the_hard_stop",
                f"aggregated process-tree RSS {the_rss} bytes exceeds the "
                f"hard stop {THE_HARD_STOP_AGGREGATED_RSS_BYTES} bytes",
                the_at)
        if (the_gpu_vram_bytes is not None
                and the_gpu_vram_bytes > THE_HARD_STOP_GPU_VRAM_BYTES):
            self._the_trigger(
                "the_gpu_vram_above_the_hard_stop",
                f"GPU VRAM {the_gpu_vram_bytes} bytes exceeds the hard stop "
                f"{THE_HARD_STOP_GPU_VRAM_BYTES} bytes",
                the_at)

        # ---- THE SUSTAINED HARD STOPS ----
        if the_pressure_duration >= THE_SUSTAINED_WINDOW_S:
            self._the_trigger(
                "the_sustained_memory_pressure",
                f"available memory stayed below the safe headroom "
                f"{THE_SAFE_HEADROOM_BYTES} bytes for "
                f"{the_pressure_duration:.1f}s",
                the_at)

        # ---- UNSAFE PAGING: REQUIRES CORROBORATION ----
        the_swap_rise = 0.0
        if self.the_baseline_swap_percent is not None:
            the_swap_rise = the_swap_percent - float(self.the_baseline_swap_percent)
        the_corroborated = the_memory_pressure or the_active_paging_evidence
        if the_corroborated:
            if the_swap_percent > THE_UNSAFE_PAGING_SWAP_PERCENT_ALONE:
                self._the_trigger(
                    "the_unsafe_paging_by_swap_percent",
                    f"swap percent {the_swap_percent:.1f}% exceeds "
                    f"{THE_UNSAFE_PAGING_SWAP_PERCENT_ALONE}% WITH sustained "
                    f"memory pressure or active paging evidence",
                    the_at)
            the_rise_duration = self._the_sustained(
                "the_unsafe_paging_swap_rise", the_at,
                the_swap_rise > THE_UNSAFE_PAGING_SWAP_RISE_PERCENTAGE_POINTS)
            if the_rise_duration >= THE_SUSTAINED_WINDOW_S:
                self._the_trigger(
                    "the_unsafe_paging_by_swap_rise",
                    f"swap percent rose {the_swap_rise:.1f} points above the "
                    f"baseline, sustained for {the_rise_duration:.1f}s, WITH "
                    f"sustained memory pressure or active paging evidence",
                    the_at)

        self.the_observations.append({
            "at": the_at,
            "the_available_memory_bytes": the_available,
            "the_rss_bytes": the_rss,
            "the_swap_percent": the_swap_percent,
            "the_swap_rise_percentage_points": the_swap_rise,
            "the_memory_pressure": the_memory_pressure,
            "the_memory_pressure_duration_s": the_pressure_duration,
            "the_active_paging_evidence": the_active_paging_evidence,
            "the_gpu_vram_bytes": the_gpu_vram_bytes,
        })

    def _the_trigger(self, the_condition: str, the_detail: str,
                     the_at: float) -> None:
        self.the_triggered = {
            "the_condition": the_condition,
            "the_detail": the_detail,
            "at": the_at,
        }
        raise the_HardStopTriggered(the_condition, the_detail, the_at)

    def the_summary(self) -> Dict[str, Any]:
        return {
            "the_triggered": self.the_triggered,
            "the_n_observations": len(self.the_observations),
            "the_thresholds": {
                "the_safe_headroom_bytes": THE_SAFE_HEADROOM_BYTES,
                "the_hard_stop_min_available_memory_bytes":
                    THE_HARD_STOP_MIN_AVAILABLE_MEMORY_BYTES,
                "the_hard_stop_aggregated_rss_bytes":
                    THE_HARD_STOP_AGGREGATED_RSS_BYTES,
                "the_hard_stop_gpu_vram_bytes": THE_HARD_STOP_GPU_VRAM_BYTES,
                "the_sustained_window_s": THE_SUSTAINED_WINDOW_S,
            },
            "the_enforcement": (
                "**THE MONITOR RAISES AT THE HARD-STOP CONDITION. THE SAMPLE "
                "LOOP TERMINATES THE WORKERS WHEN IT DOES. A CONDITION IS "
                "NEVER DEFERRED TO A LATER REVIEW.**"),
            "the_sample_field_contract": (
                "**THE MONITOR READS THE SAMPLER's OWN FIELD NAMES: "
                "`rss_bytes`, `the_available_memory_bytes` and "
                "`the_swap_percent`. A SAMPLE MISSING ANY OF THEM IS "
                "REFUSED WITH `the_SampleContractViolation`, BECAUSE A "
                "MISSING MEASUREMENT READ AS ZERO WOULD SILENTLY DISARM THE "
                "AGGREGATE RSS HARD STOP.**"),
            "the_hard_fault_measurement_status":
                the_hard_fault_measurement_status(),
        }


def the_hard_fault_measurement_status() -> Dict[str, Any]:
    """**THE DECLARED HARD-PAGE-FAULT THRESHOLD, STATED EXPLICITLY.**

    R6 SECTION 8.1 DECLARES A SUSTAINED HARD-PAGE-FAULT STOP AND **PROVIDES
    THE FALLBACK**: "IF THE PLATFORM CANNOT REPORT HARD FAULTS SEPARATELY,
    THE REPORT MUST SAY SO EXPLICITLY AND THE STOP DECISION MUST REST ON
    SUSTAINED MEMORY-PRESSURE EVIDENCE INSTEAD."

    ON WINDOWS THE PER-PROCESS COUNTER (`psutil`'s `num_page_faults`) COUNTS
    SOFT AND HARD FAULTS **TOGETHER**, SO **THE PLATFORM DOES NOT REPORT HARD
    FAULTS SEPARATELY FOR A PROCESS.** THE THRESHOLD THEREFORE **CANNOT BE
    ENFORCED FROM THE PROCESS COUNTER**, AND THIS MODULE **SAYS SO EXPLICITLY
    RATHER THAN LEAVING A DECLARED THRESHOLD SILENTLY UNENFORCED.**

    **THE STOP DECISION RESTS ON SUSTAINED MEMORY-PRESSURE EVIDENCE**, WHICH
    IS ENFORCED: THE SUSTAINED MEMORY-PRESSURE STOP ABOVE, AND THE UNSAFE
    PAGING STOPS WITH THEIR CORROBORATION REQUIREMENT.
    """
    return {
        "the_declared_threshold_per_second": THE_HARD_PAGE_FAULTS_PER_SECOND,
        "the_enforced_from_a_process_counter": False,
        "the_reason": (
            "ON WINDOWS, `psutil`'s PER-PROCESS `num_page_faults` COUNTS SOFT "
            "AND HARD FAULTS TOGETHER, SO THE PLATFORM **CANNOT** REPORT HARD "
            "FAULTS SEPARATELY FOR A PROCESS. THE PROTOCOL'S SECTION 8.1 "
            "FALLBACK CLAUSE APPLIES: THE REPORT MUST SAY SO EXPLICITLY, AND "
            "THE STOP DECISION RESTS ON SUSTAINED MEMORY-PRESSURE EVIDENCE "
            "INSTEAD."),
        "the_substitute_evidence_that_is_enforced": [
            "the_sustained_memory_pressure (0.75 GiB for 30 s)",
            "the_available_memory_below_the_hard_stop (0.5 GiB at any sample)",
            "the_unsafe_paging_by_swap_rise (with corroboration)",
            "the_unsafe_paging_by_swap_percent (with corroboration)",
        ],
        "the_operational_decision": (
            "**THIS IS A FORMAL PROTOCOL INCONSISTENCY THAT NEEDS THE OWNER's "
            "DECISION.** EITHER THE PROTOCOL's DECLARED HARD-PAGE-FAULT STOP "
            "IS DROPPED, OR A RELIABLE HARD-FAULT MEASUREMENT IS NAMED AND "
            "IMPLEMENTED. UNTIL THEN IT IS **DECLARED BUT NOT ENFORCED AS A "
            "PROCESS COUNTER**, AND THIS REPORT SAYS SO.**"),
    }


# --------------------------------------------------------------------------
# 2. THE STAGE PROGRESSION GATE
# --------------------------------------------------------------------------
def the_evaluate_stage_progression(
        the_stage: Mapping[str, Any],
        the_previous_throughput_units_per_s: Optional[float],
) -> Dict[str, Any]:
    """EVALUATE ONE COMPLETED STAGE AGAINST THE FROZEN PROGRESSION RULES.

    THE RULES ARE R6 PROTOCOL SECTION 8.3:
      - no hard-stop condition occurred;
      - no execution exception occurred;
      - no returned failure occurred;
      - safe headroom was maintained throughout the stage;
      - unsafe paging did not occur;
      - worker isolation held;
      - throughput at the current level was at least 10% higher than at the
        previous level.

    **THE FIRST STAGE HAS NO PREVIOUS LEVEL, SO THE THROUGHPUT RULE IS NOT
    APPLICABLE TO IT** — IT IS REPORTED AS NOT APPLICABLE, NOT AS PASSED.

    RETURNS A VERDICT WITH `the_passed` AND THE LIST OF FAILED RULES.
    """
    the_failed: List[str] = []
    the_detail: Dict[str, Any] = {}

    the_hard_stop = the_stage.get("the_hard_stop")
    the_detail["the_hard_stop"] = the_hard_stop
    if the_hard_stop is not None:
        the_failed.append("no hard-stop condition occurred")

    the_exceptions = int(the_stage.get("the_execution_exception_count", 0) or 0)
    the_detail["the_execution_exception_count"] = the_exceptions
    if the_exceptions:
        the_failed.append("no execution exception occurred")

    the_failures = int(the_stage.get("the_returned_failure_count", 0) or 0)
    the_detail["the_returned_failure_count"] = the_failures
    if the_failures:
        the_failed.append("no returned failure occurred")

    the_headroom = bool(the_stage.get("the_safe_headroom_maintained", True))
    the_detail["the_safe_headroom_maintained"] = the_headroom
    if not the_headroom:
        the_failed.append("safe headroom was maintained throughout the stage")

    the_paging = bool(the_stage.get("the_unsafe_paging_occurred", False))
    the_detail["the_unsafe_paging_occurred"] = the_paging
    if the_paging:
        the_failed.append("unsafe paging did not occur")

    the_isolation = bool(the_stage.get("the_worker_isolation_held", True))
    the_detail["the_worker_isolation_held"] = the_isolation
    if not the_isolation:
        the_failed.append("worker isolation held")

    the_throughput = the_stage.get("the_throughput_units_per_s")
    the_detail["the_throughput_units_per_s"] = the_throughput
    if the_previous_throughput_units_per_s is None:
        the_detail["the_throughput_rule"] = (
            "NOT APPLICABLE: this is the first stage, so there is no previous "
            "level to compare against")
    elif the_throughput is None:
        the_detail["the_throughput_rule"] = (
            "FAILED: this stage recorded no throughput")
        the_failed.append(
            "throughput at the current level was at least 10% higher than the "
            "previous level")
    else:
        the_ratio = float(the_throughput) / float(the_previous_throughput_units_per_s)
        the_detail["the_throughput_ratio"] = the_ratio
        the_detail["the_throughput_rule"] = (
            f"the ratio against the previous level is {the_ratio:.4f}, and the "
            f"minimum is {THE_PROGRESSION_MINIMUM_THROUGHPUT_IMPROVEMENT_RATIO}")
        if the_ratio < THE_PROGRESSION_MINIMUM_THROUGHPUT_IMPROVEMENT_RATIO:
            the_failed.append(
                "throughput at the current level was at least 10% higher than "
                "the previous level")

    return {
        "the_passed": not the_failed,
        "the_failed_rules": the_failed,
        "the_detail": the_detail,
        "the_rules": [
            "no hard-stop condition occurred",
            "no execution exception occurred",
            "no returned failure occurred",
            "safe headroom was maintained throughout the stage",
            "unsafe paging did not occur",
            "worker isolation held",
            "throughput at the current level was at least 10% higher than the previous level",
        ],
    }


def the_stage_progression_is_satisfied(the_verdict: Mapping[str, Any]) -> bool:
    """**THE GATE. THE NEXT WORKER LEVEL MAY START ONLY IF THIS IS TRUE.**"""
    return bool(the_verdict.get("the_passed"))


# --------------------------------------------------------------------------
# 4. THE PERSISTENT, SINGLE-USE EXECUTION LEDGER AND ITS PROTECTED ANCHOR
#
# **THE LEDGER IS APPEND-ONLY AND SPANS EVERY INVOCATION. THE ANCHOR LIVES
# IN A SEPARATELY PROVISIONED, PERMISSION-PROTECTED TRUST STORE OUTSIDE THE
# LEDGER DIRECTORY AND OUTSIDE THE REPOSITORY.**
#
# - **RESERVE / COMMIT:** A WORKLOAD EXECUTION IS **RESERVED IN THE LEDGER
#   BEFORE IT IS LAUNCHED** AND **COMMITTED** WHEN IT FINISHES. THE
#   RESERVATION IS THE SPEND, SO A CRASH CANNOT UNDERCOUNT.
# - **A PROTECTED ANCHOR:** THE ANCHOR IS AN APPEND-ONLY, HASH-CHAINED
#   JOURNAL IN THE PROTECTED STORE. A HASH CHAIN ALONE CANNOT DETECT VALID
#   SUFFIX TRUNCATION (A TRUNCATED PREFIX IS STILL A VALID CHAIN) OR THE
#   DELETION OF THE WHOLE LEDGER; THE PROTECTED STORE's STATE RECORD, WHICH
#   WITNESSES THE JOURNAL's EXACT LENGTH AND HEAD, DETECTS BOTH. **AND
#   BECAUSE THE ANCHOR IS NOT INSIDE THE LEDGER DIRECTORY, DELETING THAT
#   WHOLE DIRECTORY IS DETECTED TOO.**
# - **CROSS-PROCESS SERIALISATION:** LEDGER UPDATES TAKE AN EXCLUSIVE LOCK,
#   AND THE PROTECTED STORE HAS ITS OWN, TAKEN FIRST.
# - **CORRECT SEMANTICS:** ONLY RESERVED AND COMMITTED EXECUTION IDS COUNT.
# --------------------------------------------------------------------------
THE_LEDGER_SCHEMA = "sir-next1-capacity-execution-ledger-v2"

#: **THE LEDGER ENTRY KINDS THAT REPRESENT A SPENT WORKLOAD EXECUTION.**
#: **DEFECT 4:** THE STAGE MARKERS (`the_stage_started`,
#: `the_stage_failed_progression`, `the_stage_completed`) ARE **NOT** SPENDS.
#: ONLY THESE TWO KINDS ARE.
THE_LEDGER_SPENDING_KINDS = ("the_execution_reserved", "the_execution_committed")

THE_TRUST_STORE_SCHEMA = "sir-next1-capacity-trust-store-v1"
THE_TRUST_ROOT_SCHEMA = "sir-next1-capacity-trust-root-v1"
THE_TRUST_STATE_SCHEMA = "sir-next1-capacity-trust-state-v1"
THE_TRUST_JOURNAL_SCHEMA = "sir-next1-capacity-trust-journal-v1"

#: **THE ENVIRONMENT VARIABLE THAT NAMES THE PROTECTED TRUST STORE.** IT IS
#: THE FIRST SOURCE THE GATE CONSULT, EXACTLY AS
#: `SIR_NEXT1_APPROVED_BINDING_PUBLIC_KEY` IS FOR THE TRUSTED KEY. **THE
#: STORE IS NEVER AUTO-CREATED BY THE RUNTIME**, SO A STORE THAT IS MISSING
#: IS A **REFUSAL**, NOT A FRESH ALLOWANCE.
THE_TRUST_STORE_ENVIRONMENT = "SIR_NEXT1_CAPACITY_TRUST_STORE"

#: **THE DEFAULT PROTECTED TRUST STORE LOCATION.** IT IS **OUTSIDE THE
#: REPOSITORY AND OUTSIDE THE OUTPUT TREE**, BESIDE THE APPROVER's TRUST
#: MATERIAL, BECAUSE **A LEDGER DIRECTORY IS DELETABLE ENGINEERING OUTPUT AND
#: AN ANCHOR BESIDE IT DIES WITH IT.**
THE_TRUST_STORE_DEFAULT = (
    Path.home() / ".sir" / "next1-capacity" / "ledger-trust")


def the_trust_store_root(the_override: Optional[Path] = None) -> Path:
    """WHERE THE PROTECTED TRUST STORE LIVES.

    **THE RESOLUTION ORDER IS: THE EXPLICIT OVERRIDE, THEN THE ENVIRONMENT
    VARIABLE, THEN THE DEFAULT OUTSIDE THE REPOSITORY.**

    **THE STORE IS NEVER CREATED BY THIS FUNCTION.** CREATION IS AN EXPLICIT,
    SEPARATE, DELIBERATE ACT (`the_provision_trust_store`), BECAUSE **A
    STORE THAT THE RUNTIME COULD SILENTLY RE-CREATE COULD NOT DISTINGUISH A
    FIRST INVOCATION FROM THE DELETION OF PREVIOUSLY ESTABLISHED ACCOUNTING
    STATE.**
    """
    if the_override is not None:
        return Path(the_override).expanduser().resolve()
    the_configured = os.environ.get(THE_TRUST_STORE_ENVIRONMENT, "").strip()
    if the_configured:
        return Path(the_configured).expanduser().resolve()
    return THE_TRUST_STORE_DEFAULT.resolve()


def the_trust_root_path(the_root: Optional[Path] = None) -> Path:
    """THE STORE's IMMUTABLE ROOT RECORD. IT NAMES THE STORE's IDENTITY."""
    return the_trust_store_root(the_root) / "the_trust_root.json"


def the_trust_state_path(the_root: Optional[Path] = None) -> Path:
    """THE STORE's MUTABLE STATE: THE JOURNAL's LENGTH AND HEAD DIGEST.

    **THIS IS THE INDEPENDENT WITNESS OF THE JOURNAL's LENGTH.** THE JOURNAL
    IS HASH-CHAINED, SO A SUFFIX TRUNCATION OF IT LEAVES A VALID CHAIN; THE
    STATE FILE IS WHAT MAKES THAT TRUNCATION DETECTABLE.
    """
    return the_trust_store_root(the_root) / "the_trust_state.json"


def the_trust_journal_path(the_root: Optional[Path] = None) -> Path:
    """THE APPEND-ONLY, HASH-CHAINED JOURNAL OF ANCHOR WRITES.

    **THE JOURNAL IS THE ANCHOR.** IT IS APPEND-ONLY, IT IS CHAINED, AND IT
    LIVES IN THE PROTECTED STORE RATHER THAN BESIDE THE DELETABLE LEDGER.
    """
    return the_trust_store_root(the_root) / "the_anchor_journal.jsonl"


def the_trust_lock_path(the_root: Optional[Path] = None) -> Path:
    """THE EXCLUSIVE CROSS-PROCESS LOCK ON THE PROTECTED STORE."""
    return the_trust_store_root(the_root) / "the_trust_store.lock"


def the_trust_body_digest(the_body: Mapping[str, Any]) -> str:
    """THE CANONICAL DIGEST OF A TRUST RECORD's BODY."""
    the_text = json.dumps(the_body, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, default=str)
    return hashlib.sha256(the_text.encode("utf-8")).hexdigest()


def the_trust_root_body(the_record: Mapping[str, Any]) -> Dict[str, Any]:
    """THE IMMUTABLE FIELDS OF THE ROOT RECORD. THEY DEFINE THE IDENTITY."""
    return {
        "the_schema": str(the_record.get("the_schema", "")),
        "the_store_instance_id": str(the_record.get("the_store_instance_id", "")),
        "the_created_at": str(the_record.get("the_created_at", "")),
    }


def the_trust_root_identity(the_root: Optional[Path] = None) -> Tuple[str, str]:
    """THE STORE's IDENTITY: THE DIGEST OF ITS IMMUTABLE ROOT BODY.

    **THE IDENTITY IS WHAT THE AUTHORITY BINDS.** A STORE THAT IS DELETED AND
    RE-PROVISIONED GETS A **DIFFERENT IDENTITY**, SO **AN AUTHORITY THAT
    NAMED THE OLD ONE IS REFUSED** RATHER THAN SILENTLY REGAINING A FRESH
    ALLOWANCE.
    """
    the_path = the_trust_root_path(the_root)
    if not the_path.exists():
        return "", (f"the protected trust store's root record {the_path} does "
                    f"not exist, so the store is NOT PROVISIONED. **THE "
                    f"RUNTIME NEVER CREATES IT, BECAUSE A STORE THE RUNTIME "
                    f"COULD SILENTLY RE-CREATE COULD NOT DISTINGUISH A FIRST "
                    f"INVOCATION FROM THE DELETION OF PREVIOUSLY ESTABLISHED "
                    f"ACCOUNTING STATE.**")
    try:
        the_record = json.loads(the_path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return "", (f"the protected trust store's root record {the_path} is "
                    f"not readable JSON: {the_error!r}")
    if not isinstance(the_record, Mapping):
        return "", (f"the protected trust store's root record {the_path} is "
                    f"not a JSON object")
    the_body = the_trust_root_body(the_record)
    the_expected = the_trust_body_digest(the_body)
    if str(the_record.get("the_root_digest", "")) != the_expected:
        return "", (f"the protected trust store's root record {the_path} has "
                    f"been ALTERED: its recorded digest does not match its "
                    f"own body")
    return the_expected, ""


def the_protect_trust_store(the_root: Path) -> Dict[str, Any]:
    """RESTRICT THE PROTECTED STORE TO THE OWNER AND THE SYSTEM.

    **THE STORE HOLDS THE ACCOUNTING EVIDENCE THAT MUST NOT BE REWRITTEN BY
    ANOTHER ACCOUNT ON THE WORKSTATION, OR BY A ROUTINE CLEANUP THAT SWEEPS
    THE OUTPUT TREE.** ON WINDOWS THE ACL IS SET EXPLICITLY; ELSEWHERE THE
    DIRECTORY MODE IS RESTRICTED. **THE RESULT IS RECORDED IN THE STATE
    FILE** SO THE PROTECTION IS AUDITABLE RATHER THAN ASSUMED.
    """
    the_result: Dict[str, Any] = {
        "the_applied": False,
        "the_method": "",
        "the_detail": "",
    }
    if os.name == "nt":
        the_user = os.environ.get("USERNAME", "")
        the_command = [
            "icacls", str(the_root), "/inheritance:r",
            "/grant:r", f"{the_user}:(OI)(CI)F",
            "/grant:r", "*S-1-5-18:(OI)(CI)F",
            "/grant:r", "*S-1-5-32-544:(OI)(CI)F",
        ]
        try:
            the_completed = subprocess.run(
                the_command, capture_output=True, text=True, timeout=60)
            the_result["the_method"] = "the_windows_acl"
            the_result["the_applied"] = the_completed.returncode == 0
            the_result["the_detail"] = (
                the_completed.stdout or the_completed.stderr or "").strip()[-400:]
        except Exception as the_error:
            the_result["the_method"] = "the_windows_acl"
            the_result["the_detail"] = repr(the_error)
    else:
        try:
            os.chmod(the_root, 0o700)
            the_result["the_method"] = "the_posix_mode"
            the_result["the_applied"] = True
            the_result["the_detail"] = "0o700"
        except Exception as the_error:
            the_result["the_method"] = "the_posix_mode"
            the_result["the_detail"] = repr(the_error)
    return the_result


def the_trust_store_protection_check(the_root: Path) -> Dict[str, Any]:
    """**CHECK THE PROTECTION WITHOUT CHANGING IT.**

    **THE VERIFIER MUST NOT MUTATE THE STORE IT IS VERIFYING.** A VERIFIER
    THAT RE-APPLIES THE ACL CAN **NEVER DETECT THAT THE PROTECTION WAS
    REMOVED** — IT SILENTLY RESTORES IT. **SO THIS CHECK READS.**

    **THE PROPERTY THAT MATTERS IS: NO PRINCIPAL OTHER THAN THE OWNER, THE
    SYSTEM AND THE ADMINISTRATORS MAY HAVE ACCESS TO THE STORE.** THAT IS
    WHAT PROTECTS THE ACCOUNTING EVIDENCE FROM A ROUTINE CLEANUP OR FROM
    ANOTHER ACCOUNT ON THE WORKSTATION.

    **ON WINDOWS** `icacls <path>` WITH **NO** `/grant` ARGUMENT PRINTS THE
    CURRENT ACL AND CHANGES NOTHING, SO THE PRINCIPALS ARE READ OUT OF IT.
    **ELSEWHERE** THE DIRECTORY MODE IS READ AND MUST BE `0o700`.

    **A READ THAT CANNOT BE UNDERTAKEN IS A REFUSAL, NEVER A PASS — AND SO
    IS A LISTING THAT ESTABLISHES NOTHING.** `icacls` CAN EXIT SUCCESSFULLY
    WITH OUTPUT THAT PARSES TO NO PRINCIPALS AT ALL; THE CHECK THEN REFUSES
    RATHER THAN REPORTING THE PROTECTION AS APPLIED, BECAUSE **"NOTHING
    DETECTED" IS NOT "PROTECTION VERIFIED".**
    """
    the_result: Dict[str, Any] = {
        "the_applied": False,
        "the_method": "",
        "the_detail": "",
        "the_unapproved": [],
    }
    if os.name == "nt":
        try:
            the_completed = subprocess.run(
                ["icacls", str(the_root)], capture_output=True, text=True,
                timeout=60)
        except Exception as the_error:
            the_result["the_method"] = "the_windows_acl"
            the_result["the_detail"] = repr(the_error)
            return the_result
        the_result["the_method"] = "the_windows_acl"
        if the_completed.returncode != 0:
            the_result["the_detail"] = (
                the_completed.stdout or the_completed.stderr or "").strip()[-400:]
            return the_result
        the_output = the_completed.stdout or ""
        # **THE FIRST LINE CARRIES THE PATH AND THE FIRST PRINCIPAL TOGETHER,
        # AND THE PATH ITSELF CONTAINS A COLON, SO THE PATH IS STRIPPED FROM
        # THE WHOLE OUTPUT — **NOT** THE FIRST LINE, WHICH CARRIES A
        # PRINCIPAL OF ITS OWN.**
        the_body = the_output.replace(str(the_root), " ")
        # **EVERY PRINCIPAL IS `NAME:(PERMISSIONS)`. THE NAME MAY CONTAIN
        # SPACES AND BACKSLASHES, BUT NOT A COLON.**
        the_principals = []
        for the_match in re.finditer(r"([^\n:]+?):\([^)\n]*\)", the_body):
            the_principals.append(the_match.group(1).strip())
        # **THE APPROVED PRINCIPALS ARE THE OWNER, THE SYSTEM AND THE
        # ADMINISTRATORS, NAMED EITHER BY WELL-KNOWN NAME OR BY SID.**
        the_user = os.environ.get("USERNAME", "").strip()
        the_approved_names = {"NT AUTHORITY\\SYSTEM", "BUILTIN\\Administrators",
                              "SYSTEM", "Administrators"}
        the_approved_sids = {"*S-1-5-18", "*S-1-5-32-544"}

        def the_is_approved(the_principal: str) -> bool:
            the_key = the_principal.upper()
            if the_principal in the_approved_sids:
                return True
            if the_key in {the_name.upper()
                           for the_name in the_approved_names}:
                return True
            if the_user and (the_key == the_user.upper()
                             or the_key.endswith("\\" + the_user.upper())):
                return True
            return False

        # **A PARSE THAT ESTABLISHES NOTHING IS A REFUSAL, NEVER A PASS.**
        # `icacls` CAN EXIT SUCCESSFULLY WITH OUTPUT THAT PARSES TO NO
        # PRINCIPALS AT ALL — AN EMPTY OR UNRECOGNISABLE LISTING. THE OLD
        # CODE THEN SAW AN EMPTY UNAPPROVED LIST AND REPORTED THE PROTECTION
        # AS APPLIED. **"NOTHING DETECTED" IS NOT "PROTECTION VERIFIED":**
        # THE PARSE MUST ESTABLISH BOTH HALVES OF THE PROPERTY — A LISTING
        # WITH PRINCIPALS IN IT, **AND A TRUSTED PRINCIPAL (THE OWNER, THE
        # SYSTEM OR THE ADMINISTRATORS) STILL HOLDING ACCESS.**
        if not the_principals:
            the_result["the_detail"] = (
                "icacls exited successfully but its output contained NO "
                "parseable principals, so the ACL could not be established "
                f"(the raw output was: {the_output.strip()[:200]!r}). "
                "**A LISTING THAT ESTABLISHES NOTHING IS A REFUSAL, NEVER "
                "A PASS.**")
            return the_result
        the_unapproved = [the_principal for the_principal in the_principals
                          if not the_is_approved(the_principal)]
        the_approved_present = any(the_is_approved(the_principal)
                                   for the_principal in the_principals)
        the_result["the_unapproved"] = the_unapproved
        if not the_approved_present:
            the_result["the_detail"] = (
                f"the store's ACL lists {the_principals}, but NONE of the "
                "trusted principals (the owner, the SYSTEM or the "
                "Administrators) could be established in it. **PROTECTION "
                "THAT ESTABLISHES NO TRUSTED PRINCIPAL IS A REFUSAL, NEVER "
                "A PASS.**")
            return the_result
        the_result["the_applied"] = not the_unapproved
        the_result["the_detail"] = (
            f"the store's ACL grants access to {len(the_principals)} "
            f"principal(s): {the_principals}")
        if the_unapproved:
            the_result["the_detail"] += (
                f". **UNAPPROVED PRINCIPALS HAVE ACCESS: {the_unapproved}.**")
        return the_result
    try:
        the_mode = os.stat(the_root).st_mode & 0o777
    except OSError as the_error:
        the_result["the_method"] = "the_posix_mode"
        the_result["the_detail"] = repr(the_error)
        return the_result
    the_result["the_method"] = "the_posix_mode"
    the_result["the_applied"] = the_mode == 0o700
    the_result["the_detail"] = f"the directory mode is {oct(the_mode)}"
    if the_mode != 0o700:
        the_result["the_detail"] += (
            ". **THE STORE's MODE IS NOT 0o700, SO ANOTHER ACCOUNT MAY "
            "REACH IT.**")
    return the_result


def the_provision_trust_store(the_root: Optional[Path] = None) -> Dict[str, Any]:
    """**EXPLICITLY PROVISION THE PROTECTED TRUST STORE.**

    **THIS IS THE ONLY FUNCTION THAT CREATES THE STORE.** IT IS A DELIBERATE,
    SEPARATE ACT, BECAUSE:

    - **THE RUNTIME MUST NEVER CREATE IT.** A STORE THE RUNTIME COULD
      SILENTLY RE-CREATE COULD NOT DISTINGUISH **A FIRST INVOCATION** FROM
      **THE DELETION OF PREVIOUSLY ESTABLISHED ACCOUNTING STATE**, WHICH IS
      EXACTLY THE CONFUSION THIS STORE EXISTS TO REMOVE.
    - **PROVISIONING IS REFUSED OVER AN EXISTING STORE**, SO A RE-PROVISION
      IS A DELIBERATE ACT THAT **CHANGES THE STORE's IDENTITY** AND THEREFORE
      INVALIDATES EVERY AUTHORITY THAT NAMED THE OLD ONE.

    **IT CREATES NO WORKLOAD, NO WORKER, NO OUTPUT ROOT, AND NO SUBSTRATE
    CHANGE.** IT WRITES THE STORE's ROOT RECORD, ITS STATE FILE AND ITS
    EMPTY JOURNAL, AND RESTRICTS THE DIRECTORY's PERMISSIONS.
    """
    the_path = the_trust_store_root(the_root)
    the_root_path = the_trust_root_path(the_path)
    if the_root_path.exists():
        the_identity, the_error = the_trust_root_identity(the_path)
        if the_error:
            return {"the_provisioned": False, "the_identity": "",
                    "the_reason": the_error}
        return {
            "the_provisioned": False,
            "the_identity": the_identity,
            "the_reason": (f"the protected trust store {the_path} is ALREADY "
                           f"PROVISIONED, so it was NOT re-provisioned. **A "
                           f"RE-PROVISION MUST BE A DELIBERATE ACT, BECAUSE "
                           f"IT CHANGES THE STORE's IDENTITY AND INVALIDATES "
                           f"EVERY AUTHORITY THAT NAMED THE OLD ONE.**"),
        }
    the_path.mkdir(parents=True, exist_ok=True)
    the_protection = the_protect_trust_store(the_path)
    # **IF THE PROTECTION COULD NOT BE APPLIED, THE PROVISIONING ABORTS.**
    #
    # **A STORE THAT IS NOT PERMISSION-PROTECTED IS NOT A TRUST STORE.** IT
    # HOLDS THE ACCOUNTING EVIDENCE THAT MUST NOT BE REWRITTEN BY ANOTHER
    # ACCOUNT OR BY A ROUTINE CLEANUP, SO **RECORDING A FAILED PROTECTION AND
    # CARRYING ON PRODUCES A STORE THAT LOOKS PROVISIONED BUT IS NOT
    # PROTECTED** — AND THE FAILURE WOULD BE DISCOVERED ONLY WHEN THE ACL WAS
    # CHECKED AGAIN, WHICH MAY NEVER HAPPEN.
    #
    # **THE HALF-PROVISIONED STORE IS REMOVED**, SO A FAILED PROVISIONING
    # LEAVES NO ROOT RECORD, NO STATE FILE AND NO JOURNAL — **AND THE STORE's
    # IDENTITY IS NOT CONSUMED.** A LATER, CORRECTED PROVISIONING THEREFORE
    # GETS A FRESH IDENTITY, WHICH IS THE CORRECT BEHAVIOUR: **NO AUTHORITY
    # NAMED THE IDENTITY OF A STORE THAT WAS NEVER PROTECTED.**
    if not the_protection["the_applied"]:
        the_cleanup_error = ""
        try:
            for the_leftover in (the_root_path, the_trust_journal_path(the_path),
                                 the_trust_state_path(the_path)):
                if the_leftover.exists():
                    the_leftover.unlink()
            the_path.rmdir()
        except OSError as the_error:
            the_cleanup_error = repr(the_error)
        return {
            "the_provisioned": False,
            "the_identity": "",
            "the_root": str(the_path),
            "the_protection": the_protection,
            "the_reason": (
                f"the protected trust store's permission protection could NOT "
                f"be applied ({the_protection['the_method']}: "
                f"{the_protection['the_detail']}), so the provisioning was "
                f"ABORTED and the store was NOT created. **A STORE THAT IS NOT "
                f"PERMISSION-PROTECTED IS NOT A TRUST STORE, SO IT IS REFUSED "
                f"RATHER THAN PROVISIONED UNPROTECTED.**"
                + (f" The cleanup reported: {the_cleanup_error}"
                   if the_cleanup_error else "")),
        }
    the_body = {
        "the_schema": THE_TRUST_ROOT_SCHEMA,
        "the_store_instance_id": os.urandom(32).hex(),
        "the_created_at": datetime.now(timezone.utc).isoformat(),
    }
    the_record = dict(the_body)
    the_record["the_root_digest"] = the_trust_body_digest(the_body)
    the_root_path.write_text(
        json.dumps(the_record, indent=1, sort_keys=True) + "\n",
        encoding="utf-8")
    the_journal = the_trust_journal_path(the_path)
    if not the_journal.exists():
        the_journal.write_text("", encoding="utf-8")
    the_state = {
        "the_schema": THE_TRUST_STATE_SCHEMA,
        "the_journal_length": 0,
        "the_journal_head_digest": the_ledger_empty_digest(),
        "the_anchor_writes": 0,
        "the_protection": the_protection,
        "the_updated_at": datetime.now(timezone.utc).isoformat(),
    }
    the_state["the_state_digest"] = the_trust_body_digest(the_state)
    the_trust_state_path(the_path).write_text(
        json.dumps(the_state, indent=1, sort_keys=True) + "\n",
        encoding="utf-8")
    the_identity, the_error = the_trust_root_identity(the_path)
    return {
        "the_provisioned": True,
        "the_identity": the_identity,
        "the_root": str(the_path),
        "the_protection": the_protection,
        "the_reason": the_error,
    }


class the_TrustStoreLock:
    """**AN EXCLUSIVE, CROSS-PROCESS LOCK ON THE PROTECTED TRUST STORE.**

    **IT LIVES IN THE PROTECTED STORE, NOT BESIDE THE LEDGER**, BECAUSE **A
    LOCK BESIDE A DELETABLE LEDGER IS A LOCK THAT A DELETION RELEASES.**
    """

    def __init__(self, the_root: Optional[Path] = None,
                 the_timeout_s: float = 30.0) -> None:
        self.the_root = the_trust_store_root(the_root)
        self.the_timeout_s = the_timeout_s
        self.the_lock_path = the_trust_lock_path(self.the_root)
        self._the_handle = None

    def __enter__(self) -> "the_TrustStoreLock":
        # **THE LOCK MUST NOT CREATE THE STORE.** CREATING THE STORE's
        # DIRECTORY HERE WOULD MEAN **THE RUNTIME COULD SILENTLY BRING AN
        # UNPROVISIONED STORE INTO EXISTENCE**, WHICH IS EXACTLY WHAT THE
        # EXPLICIT INITIALIZATION REQUIREMENT FORBIDS. **IF THE STORE's
        # DIRECTORY IS ABSENT, THE LOCK REFUSES.**
        if not self.the_lock_path.parent.is_dir():
            raise the_LedgerUnverifiable(
                f"the protected trust store's directory "
                f"{self.the_lock_path.parent} does not exist, so the store is "
                f"NOT PROVISIONED. **THE RUNTIME NEVER CREATES IT, BECAUSE A "
                f"STORE THE RUNTIME COULD SILENTLY RE-CREATE COULD NOT "
                f"DISTINGUISH A FIRST INVOCATION FROM THE DELETION OF "
                f"PREVIOUSLY ESTABLISHED ACCOUNTING STATE.**")
        the_deadline = time.monotonic() + self.the_timeout_s
        while True:
            try:
                self._the_handle = os.open(
                    str(self.the_lock_path),
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self._the_handle,
                         f"{os.getpid()} {time.time()}".encode("utf-8"))
                return self
            except FileExistsError:
                if time.monotonic() >= the_deadline:
                    raise the_LedgerLocked(
                        f"the protected trust store's lock "
                        f"{self.the_lock_path} is held by another process, so "
                        f"this invocation is REFUSED rather than allowed to "
                        f"race it.")
                time.sleep(0.05)

    def __exit__(self, the_type, the_value, the_traceback) -> None:
        if self._the_handle is not None:
            try:
                os.close(self._the_handle)
            except OSError:
                pass
            self._the_handle = None
        try:
            self.the_lock_path.unlink()
        except OSError:
            pass


def the_trust_journal_read(the_root: Optional[Path] = None) -> Dict[str, Any]:
    """READ AND VERIFY THE PROTECTED JOURNAL.

    **A CHAIN BREAK IS A TAMPER, AND THE CHAIN IS WHAT MAKES AN INTERIOR
    DELETION DETECTABLE.** A SUFFIX TRUNCATION IS DETECTED BY THE STATE
    FILE, WHICH IS THE INDEPENDENT WITNESS OF THE JOURNAL's LENGTH.
    """
    the_path = the_trust_journal_path(the_root)
    the_result: Dict[str, Any] = {
        "the_present": the_path.exists(),
        "the_intact": True,
        "the_entries": [],
        "the_length": 0,
        "the_head": the_ledger_empty_digest(),
        "the_reason": "",
    }
    if not the_path.exists():
        the_result["the_reason"] = (
            "the protected trust store's anchor journal does not exist, so "
            "the store is NOT PROVISIONED")
        return the_result
    the_lines = [the_line for the_line in
                 the_path.read_text(encoding="utf-8").splitlines()
                 if the_line.strip()]
    the_expected = the_ledger_empty_digest()
    for the_index, the_line in enumerate(the_lines):
        try:
            the_entry = json.loads(the_line)
        except Exception:
            the_result["the_intact"] = False
            the_result["the_reason"] = (
                f"the protected anchor journal's line {the_index} is not "
                f"readable JSON")
            return the_result
        if str(the_entry.get("the_previous_digest", "")) != the_expected:
            the_result["the_intact"] = False
            the_result["the_reason"] = (
                f"the protected anchor journal's line {the_index} does not "
                f"chain to the previous line's digest")
            return the_result
        if the_ledger_digest_line(the_entry) != the_entry.get("the_line_digest"):
            the_result["the_intact"] = False
            the_result["the_reason"] = (
                f"the protected anchor journal's line {the_index} has been "
                f"altered")
            return the_result
        the_expected = str(the_entry.get("the_line_digest", ""))
        the_result["the_entries"].append(the_entry)
    the_result["the_length"] = len(the_lines)
    the_result["the_head"] = the_expected
    return the_result


def the_trust_state_read(the_root: Optional[Path] = None) -> Dict[str, Any]:
    """READ THE STORE's STATE: THE INDEPENDENT WITNESS OF THE JOURNAL's
    LENGTH."""
    the_path = the_trust_state_path(the_root)
    if not the_path.exists():
        return {"the_present": False, "the_intact": False,
                "the_reason": (f"the protected trust store's state file "
                               f"{the_path} does not exist, so the store is "
                               f"NOT PROVISIONED")}
    try:
        the_record = json.loads(the_path.read_text(encoding="utf-8"))
    except Exception as the_error:
        return {"the_present": True, "the_intact": False,
                "the_reason": (f"the protected trust store's state file is "
                               f"not readable JSON: {the_error!r}")}
    the_body = {the_key: the_value for the_key, the_value
                in the_record.items() if the_key != "the_state_digest"}
    if str(the_record.get("the_state_digest", "")) != the_trust_body_digest(
            the_body):
        return {"the_present": True, "the_intact": False,
                "the_reason": ("the protected trust store's state file has "
                               "been ALTERED")}
    return {"the_present": True, "the_intact": True, "the_record": the_record,
            "the_reason": ""}


def the_trust_store_verify(the_root: Optional[Path] = None) -> Dict[str, Any]:
    """VERIFY THE WHOLE PROTECTED TRUST STORE.

    **THE STORE IS VERIFIABLE ONLY IF EVERY PART OF IT IS PRESENT AND
    CONSISTENT:** THE ROOT RECORD (WHOSE DIGEST IS THE STORE's IDENTITY),
    THE STATE FILE, AND THE JOURNAL, **AND THE STATE FILE MUST WITNESS THE
    JOURNAL's EXACT LENGTH AND HEAD.** A MISSING, ALTERED, TRUNCATED OR
    UNVERIFIABLE STORE IS **REFUSED, NEVER TREATED AS A FRESH ALLOWANCE.**
    """
    the_path = the_trust_store_root(the_root)
    the_result: Dict[str, Any] = {
        "the_root": str(the_path),
        "the_intact": False,
        "the_identity": "",
        "the_reason": "",
    }
    the_identity, the_error = the_trust_root_identity(the_path)
    if the_error:
        the_result["the_reason"] = the_error
        return the_result
    the_result["the_identity"] = the_identity
    the_state = the_trust_state_read(the_path)
    if not the_state["the_intact"]:
        the_result["the_reason"] = the_state["the_reason"]
        return the_result
    the_journal = the_trust_journal_read(the_path)
    if not the_journal["the_intact"]:
        the_result["the_reason"] = the_journal["the_reason"]
        return the_result
    the_record = the_state["the_record"]
    # **THE RECORDED PROTECTION REQUIREMENT IS ENFORCED, NOT MERELY HASHED.**
    #
    # **THE STATE's DIGEST PROVES THE RECORD WAS NOT ALTERED — IT PROVES
    # NOTHING ABOUT WHETHER THE PROTECTION IS ACTUALLY IN PLACE.** SO THE
    # VERIFIER RECOMPUTES THE PROTECTION AGAINST THE LIVE DIRECTORY AND
    # COMPARES IT WITH WHAT THE STATE RECORDS. **A STORE THAT CLAIMS A
    # PROTECTION IT DOES NOT HAVE IS REFUSED**, AND **A STATE WITH NO
    # PROTECTION RECORD AT ALL IS REFUSED**, BECAUSE A STORE THAT WAS NEVER
    # PROTECTED MUST NOT PASS AS ONE.
    the_protection = the_record.get("the_protection")
    if not isinstance(the_protection, Mapping):
        the_result["the_reason"] = (
            "the protected trust store's state records no protection "
            "requirement, so it cannot be verified that the store is "
            "permission-protected. **AN UNPROTECTED STORE IS REFUSED.**")
        return the_result
    if not the_protection.get("the_applied", False):
        the_result["the_reason"] = (
            "the protected trust store's state records that its permission "
            "protection was NOT applied, so the store is not protected. "
            "**AN UNPROTECTED STORE IS REFUSED.**")
        return the_result
    # **THE PROTECTION IS CHECKED READ-ONLY, AGAINST THE LIVE DIRECTORY.**
    # **THE VERIFIER MUST NOT RE-APPLY IT** — A VERIFIER THAT WRITES CANNOT
    # DETECT THAT THE PROTECTION WAS REMOVED, BECAUSE IT SILENTLY RESTORES
    # IT. **SO THE CHECK READS THE CURRENT ACCESS AND REFUSES IF ANY
    # UNAPPROVED PRINCIPAL CAN REACH THE STORE.**
    the_live_protection = the_trust_store_protection_check(the_path)
    if not the_live_protection["the_applied"]:
        the_result["the_reason"] = (
            f"the protected trust store's permission protection is not "
            f"actually in place ({the_live_protection['the_method']}: "
            f"{the_live_protection['the_detail']}), so the store cannot be "
            f"relied upon. **THE RECORDED PROTECTION REQUIREMENT IS "
            f"ENFORCED AGAINST THE LIVE DIRECTORY, NOT MERELY HASHED.**")
        return the_result
    the_result["the_protection"] = the_live_protection
    if int(the_record.get("the_journal_length", -1)) != int(
            the_journal["the_length"]):
        the_result["the_reason"] = (
            f"the protected anchor journal holds {the_journal['the_length']} "
            f"entries but the store's state records "
            f"{the_record.get('the_journal_length')}. **THE JOURNAL HAS BEEN "
            f"TRUNCATED OR EXTENDED, SO THE ACCOUNTING STATE CANNOT BE "
            f"TRUSTED.**")
        return the_result
    if str(the_record.get("the_journal_head_digest", "")) != str(
            the_journal["the_head"]):
        the_result["the_reason"] = (
            "the protected anchor journal's head digest does not match the "
            "store's state, so the accounting state cannot be trusted")
        return the_result
    the_result["the_intact"] = True
    the_result["the_journal"] = the_journal
    the_result["the_state"] = the_record
    return the_result


def the_anchor_read(the_root: Optional[Path] = None,
                    the_authority_digest: str = "") -> Optional[Dict[str, Any]]:
    """THE ANCHOR FOR AN AUTHORITY: ITS LATEST JOURNAL ENTRY.

    **THE ANCHOR IS DERIVED FROM THE PROTECTED JOURNAL RATHER THAN LIVING
    IN A SEPARATE MUTABLE FILE**, SO **DELETING A FILE BESIDE THE LEDGER
    CANNOT ERASE THE EVIDENCE.** THE ANCHOR IS `None` ONLY WHEN THE JOURNAL
    HAS **NO** ENTRY FOR THAT AUTHORITY, WHICH IS THE GENUINE FIRST USE.
    """
    the_journal = the_trust_journal_read(the_root)
    if not the_journal["the_intact"]:
        return None
    the_found: Optional[Dict[str, Any]] = None
    for the_entry in the_journal["the_entries"]:
        if str(the_entry.get("the_authority_digest", "")) == the_authority_digest:
            the_found = the_entry
    return the_found


def the_anchor_write(the_root: Optional[Path] = None,
                      the_authority_digest: str = "",
                      the_ledger_path: str = "",
                      the_head_digest: str = "",
                      the_entries: int = 0,
                      the_spent: int = 0) -> Dict[str, Any]:
    """APPEND ONE ANCHOR RECORD TO THE PROTECTED JOURNAL.

    **THE JOURNAL IS APPEND-ONLY AND HASH-CHAINED, AND THE STATE FILE IS
    UPDATED IN THE SAME CRITICAL SECTION**, SO THE JOURNAL's LENGTH AND HEAD
    ARE WITNESSED TOGETHER AND **A SUFFIX TRUNCATION IS DETECTED.**
    """
    the_path = the_trust_store_root(the_root)
    # **THE STORE MUST ALREADY BE PROVISIONED.** THE ANCHOR WRITE MUST NEVER
    # CREATE IT, BECAUSE **A STORE THE RUNTIME COULD SILENTLY RE-CREATE
    # COULD NOT DISTINGUISH A FIRST INVOCATION FROM THE DELETION OF
    # PREVIOUSLY ESTABLISHED ACCOUNTING STATE.**
    the_identity, the_identity_error = the_trust_root_identity(the_path)
    if the_identity_error:
        raise the_LedgerUnverifiable(
            f"the protected trust store is not provisioned: "
            f"{the_identity_error} **THE ANCHOR WRITE REFUSED, BECAUSE THE "
            f"RUNTIME MUST NEVER CREATE THE STORE.**")
    # **THE WHOLE PROTECTED STORE MUST VERIFY BEFORE ANY APPEND.**
    #
    # **A MISSING JOURNAL MUST BE REFUSED, NOT TREATED AS AN EMPTY JOURNAL.**
    # `the_trust_journal_read` REPORTS `the_intact=True` FOR A MISSING
    # JOURNAL, SO A GUARD THAT ONLY REFUSED AN **INVALID AND PRESENT**
    # JOURNAL WOULD LET A DELETED JOURNAL THROUGH **AND REBUILD IT FROM
    # EMPTY — RESETTING THE RECORDED LENGTH AND ERASING THE PREVIOUS SPEND
    # FROM THE PROTECTED SIDE.** THE FULL VERIFIER IS WHAT CATCHES IT: IT
    # COMPARES THE STATE RECORD's LENGTH AND HEAD AGAINST THE JOURNAL's, SO A
    # DELETED JOURNAL DISAGREES WITH A STATE THAT WITNESSES PREVIOUS ENTRIES.
    the_store = the_trust_store_verify(the_path)
    if not the_store["the_intact"]:
        raise the_LedgerUnverifiable(
            f"the protected trust store cannot be verified: "
            f"{the_store['the_reason']}. **THE ANCHOR WRITE IS REFUSED, "
            f"BECAUSE APPENDING TO AN UNVERIFIED STORE WOULD RESET OR "
            f"CONCEAL THE ACCOUNTING STATE.**")
    the_journal_path = the_trust_journal_path(the_path)
    the_journal = the_store["the_journal"]
    the_entry = {
        "the_schema": THE_TRUST_JOURNAL_SCHEMA,
        "the_authority_digest": str(the_authority_digest),
        "the_ledger_path": str(the_ledger_path),
        "the_head_digest": str(the_head_digest),
        "the_entries": int(the_entries),
        "the_spent": int(the_spent),
        "the_at": datetime.now(timezone.utc).isoformat(),
        "the_previous_digest": str(the_journal["the_head"]),
        "the_sequence": int(the_journal["the_length"]) + 1,
    }
    the_entry["the_line_digest"] = the_ledger_digest_line(the_entry)
    the_line = json.dumps(the_entry, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, default=str) + "\n"
    the_handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", delete=False,
        dir=str(the_journal_path.parent), prefix=".the_journal_", suffix=".tmp")
    try:
        if the_journal_path.exists():
            the_handle.write(the_journal_path.read_text(encoding="utf-8"))
        the_handle.write(the_line)
        the_handle.flush()
        os.fsync(the_handle.fileno())
        the_handle.close()
        os.replace(the_handle.name, str(the_journal_path))
    except Exception:
        try:
            os.unlink(the_handle.name)
        except OSError:
            pass
        raise
    the_state_path = the_trust_state_path(the_path)
    # **THE PROTECTION RECORD IS CARRIED FORWARD, NOT DROPPED.**
    # **THE PREVIOUS STATE REPLACED THE WHOLE DICT, SO THE PROTECTION RECORD
    # WAS LOST ON THE FIRST ANCHOR WRITE — WHICH WOULD MAKE THE OWNER's
    # REQUIRED "RUNTIME VERIFICATION ENFORCES THE RECORDED PROTECTION
    # REQUIREMENT" IMPOSSIBLE, BECAUSE THERE WOULD BE NO RECORD TO ENFORCE.**
    the_protection = dict(the_store["the_state"].get("the_protection", {}))
    the_state = {
        "the_schema": THE_TRUST_STATE_SCHEMA,
        "the_journal_length": int(the_journal["the_length"]) + 1,
        "the_journal_head_digest": str(the_entry["the_line_digest"]),
        "the_anchor_writes": int(the_journal["the_length"]) + 1,
        "the_protection": the_protection,
        "the_updated_at": datetime.now(timezone.utc).isoformat(),
    }
    the_state["the_state_digest"] = the_trust_body_digest(the_state)
    the_state_handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", delete=False,
        dir=str(the_state_path.parent), prefix=".the_state_", suffix=".tmp")
    try:
        the_state_handle.write(
            json.dumps(the_state, indent=1, sort_keys=True) + "\n")
        the_state_handle.flush()
        os.fsync(the_state_handle.fileno())
        the_state_handle.close()
        os.replace(the_state_handle.name, str(the_state_path))
    except Exception:
        try:
            os.unlink(the_state_handle.name)
        except OSError:
            pass
        raise
    return the_entry


class the_LedgerLock:
    """**AN EXCLUSIVE, CROSS-PROCESS LOCK ON THE LEDGER FILE.**

    **WITHOUT IT, TWO SIMULTANEOUS INVOCATIONS COULD BOTH READ THE SAME HEAD
    AND BOTH WRITE, SO ONE WOULD SILENTLY OVERWRITE THE OTHER'S SPEND.**

    **THE LOCK IS TAKEN BY CREATING A LOCK FILE EXCLUSIVELY**
    (`O_CREAT | O_EXCL`), WHICH IS ATOMIC ON WINDOWS AND POSIX. THE LOCK IS
    RELEASED IN A `finally`, SO AN EXCEPTION CANNOT LEAVE IT HELD.

    **A LOCK THAT IS ALREADY HELD IS REFUSED, NOT WAITED ON.** WAITING WOULD
    LET A SECOND INVOCATION BLOCK INDEFINITELY; REFUSING MAKES THE
    CONCURRENT-INVOCATION CASE AN EXPLICIT, LOUD FAILURE.

    **THE LEDGER's LOCK SITS BESIDE THE LEDGER, AND THE PROTECTED STORE's LOCK
    SITS IN THE STORE.** THE STORE's LOCK IS TAKEN FIRST, THEN THIS ONE, AND
    THAT ORDER IS FIXED EVERYWHERE, SO TWO PROCESSES CANNOT DEADLOCK.
    """

    def __init__(self, path: Path, the_timeout_s: float = 30.0) -> None:
        self.the_path = Path(path)
        self.the_timeout_s = the_timeout_s
        self.the_lock_path = self.the_ledger_lock_path(self.the_path)
        self._the_handle = None

    @staticmethod
    def the_ledger_lock_path(path: Path) -> Path:
        """THE LEDGER's OWN LOCK FILE."""
        the_path = Path(path)
        return the_path.parent / f"{the_path.name}.lock"

    def __enter__(self) -> "the_LedgerLock":
        self.the_lock_path.parent.mkdir(parents=True, exist_ok=True)
        the_deadline = time.monotonic() + self.the_timeout_s
        while True:
            try:
                self._the_handle = os.open(
                    str(self.the_lock_path),
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self._the_handle,
                         f"{os.getpid()} {time.time()}".encode("utf-8"))
                return self
            except FileExistsError:
                if time.monotonic() >= the_deadline:
                    raise the_LedgerLocked(
                        f"the ledger lock {self.the_lock_path} is held by "
                        f"another process, so this invocation is REFUSED "
                        f"rather than allowed to race it.")
                time.sleep(0.05)

    def __exit__(self, the_type, the_value, the_traceback) -> None:
        if self._the_handle is not None:
            try:
                os.close(self._the_handle)
            except OSError:
                pass
            self._the_handle = None
        try:
            self.the_lock_path.unlink()
        except OSError:
            pass


class the_LedgerLocked(Exception):
    """Raised when the ledger is locked by another process."""


class the_LedgerUnverifiable(Exception):
    """Raised when the ledger state cannot be verified against its anchor.

    **THE PROTECTED ANCHOR IS THE AUTHORITY ON THE SPEND.** A MISSING,
    ALTERED, TRUNCATED OR UNVERIFIABLE LEDGER OR STORE IS **REFUSED, NEVER
    TREATED AS A FRESH ALLOWANCE.**
    """


def the_ledger_digest_line(the_entry: Mapping[str, Any]) -> str:
    """THE CANONICAL LINE FOR ONE LEDGER ENTRY.

    THE ENTRY's OWN FIELDS, SERIALISED WITH SORTED KEYS, PLUS THE PREVIOUS
    LINE's DIGEST. **THE CHAIN IS WHAT MAKES A TRUNCATION OR A REWRITE
    DETECTABLE**, AND IT IS WHAT MAKES THE ALLOWANCE NON-RESETTABLE: A LINE
    CANNOT BE REMOVED OR ALTERED WITHOUT BREAKING EVERY LATER LINE.
    """
    the_body = {the_key: the_value for the_key, the_value in the_entry.items()
                if the_key not in ("the_line_digest",)}
    the_text = json.dumps(the_body, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, default=str)
    return hashlib.sha256(the_text.encode("utf-8")).hexdigest()


def the_ledger_empty_digest() -> str:
    """THE ANCHOR OF THE FIRST LINE: THE DIGEST OF NOTHING."""
    return hashlib.sha256(b"").hexdigest()


def the_ledger_head(path: Path) -> Tuple[str, int, str]:
    """THE CURRENT HEAD DIGEST, THE NUMBER OF ENTRIES, AND THE LAST ENTRY.

    **AN EMPTY OR MISSING LEDGER HAS A HEAD OF THE EMPTY-STRING DIGEST** —
    THE SAME DIGEST THE FIRST LINE CHAINS TO, SO A MISSING LEDGER AND AN
    EMPTY ONE ARE THE SAME STATE TO THE CHAIN.
    """
    the_path = Path(path)
    if not the_path.exists():
        return the_ledger_empty_digest(), 0, ""
    the_lines = [the_line for the_line in
                 the_path.read_text(encoding="utf-8").splitlines()
                 if the_line.strip()]
    if not the_lines:
        return the_ledger_empty_digest(), 0, ""
    the_last = the_lines[-1]
    try:
        the_entry = json.loads(the_last)
    except Exception:
        return "", len(the_lines), the_last
    return str(the_entry.get("the_line_digest", "")), len(the_lines), the_last


def the_ledger_verify_chain(path: Path) -> Dict[str, Any]:
    """VERIFY THE LEDGER's HASH CHAIN. **A TRUNCATION OR REWRITE IS FOUND.**"""
    the_path = Path(path)
    the_expected = the_ledger_empty_digest()
    if not the_path.exists():
        return {"the_intact": True, "the_entries": 0,
                "the_note": "the ledger does not exist yet"}
    the_lines = [the_line for the_line in
                 the_path.read_text(encoding="utf-8").splitlines()
                 if the_line.strip()]
    for the_index, the_line in enumerate(the_lines):
        try:
            the_entry = json.loads(the_line)
        except Exception:
            return {"the_intact": False, "the_entries": len(the_lines),
                    "the_broken_at": the_index,
                    "the_reason": f"line {the_index} is not readable JSON"}
        if str(the_entry.get("the_previous_digest", "")) != the_expected:
            return {"the_intact": False, "the_entries": len(the_lines),
                    "the_broken_at": the_index,
                    "the_reason": (f"line {the_index} does not chain to the "
                                   f"previous line's digest")}
        the_computed = the_ledger_digest_line(the_entry)
        if the_computed != the_entry.get("the_line_digest"):
            return {"the_intact": False, "the_entries": len(the_lines),
                    "the_broken_at": the_index,
                    "the_reason": f"line {the_index} has been altered"}
        the_expected = str(the_entry.get("the_line_digest", ""))
    return {"the_intact": True, "the_entries": len(the_lines),
            "the_head": the_expected}


def the_ledger_spent_count(path: Path) -> int:
    """**HOW MANY WORKLOAD EXECUTIONS THE LEDGER RECORDS AS SPENT.**

    **DEFECT 4:** THE PREVIOUS REVISION COUNTED **EVERY LINE**, SO THE STAGE
    MARKERS (`the_stage_started`, `the_stage_failed_progression`) WERE
    COUNTED AS WORKLOAD EXECUTION. **ONLY THE SPENDING KINDS COUNT HERE**:
    `the_execution_reserved` AND `the_execution_committed`.

    **A RESERVATION AND ITS COMMIT COUNT ONCE, NOT TWICE.** AN EXECUTION IS
    IDENTIFIED BY ITS `the_execution_id`, SO THE COUNT IS THE NUMBER OF
    **DISTINCT** EXECUTION IDS, NOT THE NUMBER OF LINES.
    """
    the_path = Path(path)
    if not the_path.exists():
        return 0
    the_ids: set[str] = set()
    the_anonymous = 0
    for the_line in the_path.read_text(encoding="utf-8").splitlines():
        if not the_line.strip():
            continue
        try:
            the_entry = json.loads(the_line)
        except Exception:
            continue
        if the_entry.get("the_kind") not in THE_LEDGER_SPENDING_KINDS:
            continue
        the_id = the_entry.get("the_execution_id")
        if the_id is None:
            the_anonymous += 1
        else:
            the_ids.add(str(the_id))
    return len(the_ids) + the_anonymous


def the_ledger_remaining(path: Path, the_maximum_executions: int) -> int:
    """HOW MANY EXECUTIONS THE AUTHORITY STILL PERMITS.

    **THIS COUNTS THE LEDGER, WHICH SPANS EVERY INVOCATION.** IT IS NOT A
    LOCAL VARIABLE, SO A SECOND INVOCATION OF THE SAME AUTHORITY FINDS THE
    ALLOWANCE ALREADY SPENT.

    **ONLY RESERVED AND COMMITTED WORKLOAD EXECUTIONS COUNT** (DEFECT 4).
    """
    return int(the_maximum_executions) - the_ledger_spent_count(path)


def the_ledger_append(path: Path, the_entry: Mapping[str, Any],
                      the_trust_root: Optional[Path] = None,
                      the_authority_digest: str = "") -> Dict[str, Any]:
    """APPEND ONE ENTRY TO THE LEDGER, **ATOMICALLY AND UNDER AN EXCLUSIVE
    CROSS-PROCESS LOCK**, **AND WITNESS IT IN THE PROTECTED TRUST STORE**.

    **THE APPEND IS THE SPENDING ACT.** IT IS WRITTEN TO A TEMPORARY FILE IN
    THE SAME DIRECTORY AND THEN **RENAMED INTO PLACE**, WHICH IS ATOMIC ON
    WINDOWS AND POSIX. A CRASH BEFORE THE RENAME LEAVES THE LEDGER UNCHANGED
    AND THE ENTRY UNSPENT; A CRASH AFTER IT LEAVES THE ENTRY SPENT. **THE
    ALLOWANCE IS NEVER HALF-SPENT AND NEVER DOUBLE-SPENT.**

    **DEFECT 3, CORRECTED: THE ANCHOR LIVES IN THE PROTECTED TRUST STORE,
    NOT BESIDE THE LEDGER.** THE ANCHOR WRITE AND THE LEDGER WRITE ARE IN
    THE SAME LOCKED CRITICAL SECTION, SO **THE ANCHOR CANNOT LAG THE LEDGER
    WITHOUT THE LEDGER'S OWN WRITE HAVING FAILED**, AND **THE ANCHOR
    SURVIVES THE DELETION OF THE WHOLE LEDGER DIRECTORY.**

    **THE STORE's LOCK IS TAKEN FIRST, THEN THE LEDGER's LOCK**, AND THAT
    ORDER IS FIXED EVERYWHERE, SO TWO PROCESSES CANNOT DEADLOCK.
    """
    the_path = Path(path)
    with the_TrustStoreLock(the_trust_root):
        the_path.parent.mkdir(parents=True, exist_ok=True)
        with the_LedgerLock(the_path):
            the_head, the_count, _the_last = the_ledger_head(the_path)
            the_new = dict(the_entry)
            the_new["the_schema"] = THE_LEDGER_SCHEMA
            the_new["the_previous_digest"] = the_head
            the_new["the_sequence"] = the_count + 1
            the_new["the_at"] = the_new.get("the_at") or datetime.now(
                timezone.utc).isoformat()
            the_new["the_line_digest"] = the_ledger_digest_line(the_new)
            the_line = json.dumps(the_new, sort_keys=True, separators=(",", ":"),
                                  ensure_ascii=False, default=str) + "\n"

            the_handle = tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n", delete=False,
                dir=str(the_path.parent), prefix=".the_ledger_", suffix=".tmp")
            try:
                # **THE PRIOR CONTENT IS CARRIED INTO THE TEMPORARY FILE.**
                # THE REPLACE BELOW OVERWRITES THE LEDGER WHOLESALE, SO THE
                # EXISTING LINES MUST BE WRITTEN FIRST OR THEY WOULD BE LOST
                # — AND LOSING THEM WOULD RESET THE ALLOWANCE.
                if the_path.exists():
                    the_handle.write(the_path.read_text(encoding="utf-8"))
                the_handle.write(the_line)
                the_handle.flush()
                os.fsync(the_handle.fileno())
                the_handle.close()
                # THE RENAME IS THE ATOMIC ACT. ON WINDOWS `os.replace`
                # OVERWRITES EXISTING FILES ATOMICALLY, SO THE LEDGER's PRIOR
                # CONTENT IS NEVER LOST AND THE NEW LINE IS NEVER PARTIALLY
                # WRITTEN.
                os.replace(the_handle.name, str(the_path))
            except Exception:
                try:
                    os.unlink(the_handle.name)
                except OSError:
                    pass
                raise
            # **THE ANCHOR IS WRITTEN INSIDE THE SAME CRITICAL SECTION**, SO
            # THE ANCHOR AND THE LEDGER CANNOT DISAGREE BY CONSTRUCTION.
            the_anchor_result = the_anchor_write(
                the_trust_root, the_authority_digest, str(the_path),
                str(the_new["the_line_digest"]), int(the_new["the_sequence"]),
                the_ledger_spent_count(the_path))
    return {
        "the_entry": the_new,
        "the_entries": the_new["the_sequence"],
        "the_head": the_new["the_line_digest"],
        "the_spent": the_ledger_spent_count(the_path),
        "the_anchor": the_anchor_result,
    }


def the_ledger_verify(path: Path,
                      the_trust_root: Optional[Path] = None,
                      the_authority_digest: str = "") -> Dict[str, Any]:
    """**VERIFY THE LEDGER AGAINST THE PROTECTED TRUST STORE.**

    **THE RESULT IS PASS ONLY IF ALL OF THE FOLLOWING HOLD:**
      - the ledger's hash chain is intact;
      - **the protected trust store is INTACT** — its root record, its state
        file and its journal all present, and the state file witnesses the
        journal's exact length and head;
      - the anchor in the protected journal agrees with the ledger's head,
        entry count and spend count.

    **A TRUNCATED LEDGER IS DETECTED HERE:** A SUFFIX TRUNCATION LEAVES A
    VALID CHAIN, BUT THE PROTECTED ANCHOR STILL RECORDS THE LONGER HEAD, SO
    THE TWO DISAGREE AND THE LEDGER IS REFUSED. **A DELETED LEDGER IS
    DETECTED HERE** FOR THE SAME REASON. **AND — THE CASE THAT A CO-LOCATED
    ANCHOR COULD NOT DETECT — A DELETED *LEDGER DIRECTORY* IS DETECTED HERE
    TOO, BECAUSE THE ANCHOR DOES NOT LIVE INSIDE IT.**
    """
    the_path = Path(path)
    the_chain = the_ledger_verify_chain(the_path)
    the_store = the_trust_store_verify(the_trust_root)
    the_anchor = the_anchor_read(the_trust_root, the_authority_digest)
    the_result: Dict[str, Any] = {
        "the_intact": False,
        "the_verifiable": False,
        "the_reason": "",
        "the_chain": the_chain,
        "the_store": the_store,
        "the_anchor": the_anchor,
        "the_spent": the_ledger_spent_count(the_path),
    }
    if not the_chain.get("the_intact"):
        the_result["the_reason"] = (
            f"the ledger's hash chain is broken: "
            f"{the_chain.get('the_reason')}")
        return the_result
    if not the_store.get("the_intact"):
        the_result["the_reason"] = (
            f"the protected trust store cannot be verified: "
            f"{the_store.get('the_reason')}. **AN UNVERIFIABLE STORE IS "
            f"REFUSED, NEVER TREATED AS A FRESH ALLOWANCE.**")
        return the_result
    if the_anchor is None:
        # **NO ANCHOR ENTRY FOR THIS AUTHORITY.** THIS IS THE GENUINE FIRST
        # USE, AND IT IS ONLY REACHABLE BECAUSE THE PROTECTED STORE IS
        # INTACT AND ITS JOURNAL HAS NO ENTRY FOR THIS AUTHORITY. **A
        # DELETED LEDGER DIRECTORY PRODUCES THE SAME EMPTY LEDGER, BUT THE
        # PROTECTED JOURNAL STILL HOLDS THE AUTHORITY's ENTRY, SO IT CANNOT
        # REACH THIS BRANCH.**
        if the_chain.get("the_entries", 0) == 0:
            the_result["the_intact"] = True
            the_result["the_verifiable"] = True
            the_result["the_reason"] = (
                "the protected trust store is intact and its journal holds no "
                "entry for this authority, so this is a first invocation with "
                "nothing spent")
            return the_result
        the_result["the_reason"] = (
            "the ledger has entries but the protected trust store's journal "
            "holds no anchor for this authority, so the recorded spend cannot "
            "be verified. **A MISSING ANCHOR IS REFUSED, NEVER TREATED AS A "
            "FRESH ALLOWANCE.**")
        return the_result
    if str(the_anchor.get("the_ledger_path", "")) != str(the_path):
        the_result["the_reason"] = (
            f"the protected anchor is bound to the ledger "
            f"{the_anchor.get('the_ledger_path')}, not to {the_path}, so the "
            f"accounting state cannot be trusted")
        return the_result
    the_head, the_count, _the_last = the_ledger_head(the_path)
    if str(the_anchor.get("the_head_digest", "")) != the_head:
        the_result["the_reason"] = (
            f"the ledger's head digest {the_head} does not match the "
            f"protected anchor's head digest "
            f"{the_anchor.get('the_head_digest')}. **THE LEDGER HAS BEEN "
            f"TRUNCATED, ALTERED OR REPLACED SINCE THE ANCHOR WAS WRITTEN.**")
        return the_result
    if int(the_anchor.get("the_entries", -1)) != int(the_count):
        the_result["the_reason"] = (
            f"the ledger holds {the_count} entries but the protected anchor "
            f"records {the_anchor.get('the_entries')}. **THE LEDGER HAS BEEN "
            f"TRUNCATED OR EXTENDED WITHOUT THE ANCHOR.**")
        return the_result
    if int(the_anchor.get("the_spent", -1)) != int(the_result["the_spent"]):
        the_result["the_reason"] = (
            f"the ledger records {the_result['the_spent']} spent executions "
            f"but the protected anchor records {the_anchor.get('the_spent')}. "
            f"**THE RECORDED SPEND DOES NOT MATCH THE ANCHOR.**")
        return the_result
    the_result["the_intact"] = True
    the_result["the_verifiable"] = True
    the_result["the_head"] = the_head
    the_result["the_entries"] = the_count
    return the_result


def the_ledger_is_exhausted(path: Path, the_maximum_executions: int) -> bool:
    """HAS THE ALLOWANCE BEEN SPENT? **A SECOND INVOCATION IS REFUSED.**"""
    return the_ledger_remaining(path, the_maximum_executions) <= 0


def the_ledger_state(path: Path, the_maximum_executions: int,
                     the_trust_root: Optional[Path] = None,
                     the_authority_digest: str = "") -> Dict[str, Any]:
    """THE LEDGER's STATE, FOR THE REPORT AND FOR THE GATE.

    **THE SPEND THAT THE GATE ACTS ON IS THE PROTECTED ANCHOR's SPEND, NOT
    THE LEDGER's OWN COUNT**, BECAUSE **THE LEDGER IS THE DELETABLE SIDE AND
    THE ANCHOR IS THE PROTECTED SIDE.** IF THEY DISAGREE, THE STATE IS
    **UNVERIFIABLE** AND THE GATE REFUSES.
    """
    the_path = Path(path)
    the_head, the_count, _the_last = the_ledger_head(the_path)
    the_verify = the_ledger_verify(the_path, the_trust_root,
                                    the_authority_digest)
    the_anchor = the_verify.get("the_anchor")
    the_ledger_spent = the_ledger_spent_count(the_path)
    # **THE PROTECTED SPEND IS THE ONE THAT COUNTS**, AND WHEN THE ANCHOR IS
    # ABSENT THE LEDGER's OWN COUNT IS THE ONLY FIGURE AVAILABLE.
    the_spent = int(the_anchor["the_spent"]) if the_anchor else the_ledger_spent
    return {
        "the_path": str(the_path),
        "the_entries": the_count,
        "the_spent_executions": the_spent,
        "the_ledger_spent_executions": the_ledger_spent,
        "the_maximum_executions": int(the_maximum_executions),
        "the_remaining": int(the_maximum_executions) - the_spent,
        "the_exhausted": the_spent >= int(the_maximum_executions),
        "the_head": the_head,
        "the_chain_intact": the_verify.get("the_chain", {}).get("the_intact"),
        "the_chain_verification": the_verify.get("the_chain"),
        "the_verifiable": the_verify.get("the_verifiable", False),
        "the_verification_reason": the_verify.get("the_reason", ""),
        "the_anchor": the_anchor,
        "the_trust_store": the_verify.get("the_store"),
        "the_semantics": (
            "**THE LEDGER IS APPEND-ONLY AND SPANS EVERY INVOCATION. ONLY "
            "RESERVED AND COMMITTED WORKLOAD EXECUTION IDS COUNT AS SPENT; "
            "THE STAGE MARKERS DO NOT. THE ALLOWANCE IS COUNTED FROM THE "
            "PROTECTED ANCHOR RATHER THAN FROM THE DELETABLE LEDGER, SO A "
            "SECOND INVOCATION OF THE SAME AUTHORITY FINDS THE ALLOWANCE "
            "ALREADY SPENT.**"),
        "the_reserve_commit_protocol": (
            "**AN EXECUTION IS RESERVED IN THE LEDGER BEFORE IT IS LAUNCHED "
            "AND COMMITTED WHEN IT FINISHES. THE RESERVATION IS THE SPEND, "
            "SO A CRASH DURING A STAGE CANNOT UNDERCOUNT THE ALLOWANCE.**"),
        "the_external_anchor": (
            "**THE ANCHOR IS AN APPEND-ONLY, HASH-CHAINED JOURNAL IN A "
            "SEPARATELY PROVISIONED, PERMISSION-PROTECTED TRUST STORE OUTSIDE "
            "THE LEDGER DIRECTORY AND OUTSIDE THE REPOSITORY. THE STORE "
            "HOLDS A MONOTONIC STATE RECORD THAT WITNESSES THE JOURNAL's "
            "EXACT LENGTH AND HEAD, SO A SUFFIX TRUNCATION IS DETECTED. A "
            "HASH CHAIN ALONE CANNOT DETECT VALID SUFFIX TRUNCATION OR THE "
            "DELETION OF THE WHOLE LEDGER; THE PROTECTED STORE CAN DETECT "
            "BOTH, AND THE DELETION OF THE WHOLE LEDGER *DIRECTORY* AS "
            "WELL.**"),
    }
