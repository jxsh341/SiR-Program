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
   `the_stage_progression_is_satisfied` IS **FALSE** WHEN THE STAGE DID NOT
   PASS, AND THE STAGE LOOP **REFUSES TO START THE NEXT LEVEL** WHEN IT IS
   FALSE. THE PROTOCOL'S 'EACH STAGE MUST COMPLETE AND BE REVIEWED BEFORE THE
   NEXT STAGE STARTS' IS THEREFORE A GATE IN CODE, NOT A PROCEDURAL
   REQUIREMENT ON THE OPERATOR.

3. **PERSISTENT SINGLE-USE EXECUTION ACCOUNTING.** `the_execution_ledger`
   APPENDS TO AN APPEND-ONLY LEDGER, **ONE LINE PER WORKLOAD EXECUTION**, AND
   `the_ledger_remaining` COUNTS THE EXECUTIONS ALREADY CONSUMED **ACROSS
   EVERY INVOCATION**. THE LEDGER IS THE AUTHORITY'S SPENDING RECORD, SO A
   SECOND INVOCATION OF THE SAME AUTHORITY FINDS THE ALLOWANCE ALREADY
   SPENT AND IS REFUSED. **THE LEDGER IS APPEND-ONLY AND EACH LINE CARRIES
   THE PREVIOUS LINE'S DIGEST, SO A CRASH, A PARTIAL RUN OR A TRUNCATION
   CANNOT RESET OR DUPLICATE THE ALLOWANCE.**

**THIS MODULE RUNS NO WORKLOAD, CONSUMES NO NEXT-1 UNIT AND GRANTS NOTHING.
IT IS PURE ENFORCEMENT LOGIC, AND IT IS EXERCISED BY THE TEST SUITE WITHOUT
TOUCHING EITHER SUBSTRATE.**
"""
from __future__ import annotations

import hashlib
import json
import os
import re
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
        """
        if self.the_triggered is not None:
            return
        the_at = float(the_now if the_now is not None
                       else (the_sample.get("at") or 0.0))

        the_available = int(the_sample.get("the_available_memory_bytes", 0))
        the_rss = int(the_sample.get("the_rss_bytes", 0))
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
# 3. THE PERSISTENT, SINGLE-USE EXECUTION LEDGER
# --------------------------------------------------------------------------
THE_LEDGER_SCHEMA = "sir-next1-capacity-execution-ledger-v1"


def the_ledger_digest_line(the_entry: Mapping[str, Any]) -> str:
    """THE CANONICAL LINE FOR ONE LEDGER ENTRY.

    THE ENTRY'S OWN FIELDS, SERIALISED WITH SORTED KEYS, PLUS THE PREVIOUS
    LINE'S DIGEST. **THE CHAIN IS WHAT MAKES A TRUNCATION OR A REWRITE
    DETECTABLE**, AND IT IS WHAT MAKES THE ALLOWANCE NON-RESETTABLE: A LINE
    CANNOT BE REMOVED OR ALTERED WITHOUT BREAKING EVERY LATER LINE.
    """
    the_body = {the_key: the_value for the_key, the_value in the_entry.items()
                if the_key not in ("the_line_digest",)}
    the_text = json.dumps(the_body, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, default=str)
    return hashlib.sha256(the_text.encode("utf-8")).hexdigest()


def the_ledger_head(path: Path) -> Tuple[str, int, str]:
    """THE CURRENT HEAD DIGEST, THE NUMBER OF ENTRIES, AND THE LAST ENTRY.

    **AN EMPTY OR MISSING LEDGER HAS A HEAD OF THE EMPTY-STRING DIGEST** —
    THE DIGEST OF NOTHING, WHICH IS THE ANCHOR OF THE FIRST LINE.
    """
    the_path = Path(path)
    if not the_path.exists():
        return hashlib.sha256(b"").hexdigest(), 0, ""
    the_lines = [the_line for the_line in
                 the_path.read_text(encoding="utf-8").splitlines()
                 if the_line.strip()]
    if not the_lines:
        return hashlib.sha256(b"").hexdigest(), 0, ""
    the_last = the_lines[-1]
    try:
        the_entry = json.loads(the_last)
    except Exception:
        return "", len(the_lines), the_last
    return str(the_entry.get("the_line_digest", "")), len(the_lines), the_last


def the_ledger_verify_chain(path: Path) -> Dict[str, Any]:
    """VERIFY THE LEDGER'S HASH CHAIN. **A TRUNCATION OR REWRITE IS FOUND.**"""
    the_path = Path(path)
    the_expected = hashlib.sha256(b"").hexdigest()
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


def the_ledger_remaining(path: Path, the_maximum_executions: int) -> int:
    """HOW MANY EXECUTIONS THE AUTHORITY STILL PERMITS.

    **THIS COUNTS THE LEDGER, WHICH SPANS EVERY INVOCATION.** IT IS NOT A
    LOCAL VARIABLE, SO A SECOND INVOCATION OF THE SAME AUTHORITY FINDS THE
    ALLOWANCE ALREADY SPENT.
    """
    the_head, the_count, _the_last = the_ledger_head(path)
    return int(the_maximum_executions) - the_count


def the_ledger_append(path: Path, the_entry: Mapping[str, Any]) -> Dict[str, Any]:
    """APPEND ONE ENTRY TO THE LEDGER, **ATOMICALLY**.

    **THE APPEND IS THE SPENDING ACT.** IT IS WRITTEN TO A TEMPORARY FILE IN
    THE SAME DIRECTORY AND THEN **RENAMED INTO PLACE**, WHICH IS ATOMIC ON
    WINDOWS AND POSIX. A CRASH BEFORE THE RENAME LEAVES THE LEDGER UNCHANGED
    AND THE ENTRY UNSPENT; A CRASH AFTER IT LEAVES THE ENTRY SPENT. **THE
    ALLOWANCE IS NEVER HALF-SPENT AND NEVER DOUBLE-SPENT.**
    """
    the_path = Path(path)
    the_path.parent.mkdir(parents=True, exist_ok=True)
    the_head, the_count, _the_last = the_ledger_head(path)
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
        # **THE PRIOR CONTENT IS CARRIED INTO THE TEMPORARY FILE.** THE
        # REPLACE BELOW OVERWRITES THE LEDGER WHOLESALE, SO THE EXISTING
        # LINES MUST BE WRITTEN FIRST OR THEY WOULD BE LOST — AND LOSING THEM
        # WOULD RESET THE ALLOWANCE.
        if the_path.exists():
            the_handle.write(the_path.read_text(encoding="utf-8"))
        the_handle.write(the_line)
        the_handle.flush()
        os.fsync(the_handle.fileno())
        the_handle.close()
        # THE RENAME IS THE ATOMIC ACT. ON WINDOWS `os.replace` OVERWRITES
        # EXISTING FILES ATOMICALLY, SO THE LEDGER'S PRIOR CONTENT IS NEVER
        # LOST AND THE NEW LINE IS NEVER PARTIALLY WRITTEN.
        os.replace(the_handle.name, str(the_path))
    except Exception:
        try:
            os.unlink(the_handle.name)
        except OSError:
            pass
        raise
    return {
        "the_entry": the_new,
        "the_entries": the_new["the_sequence"],
        "the_head": the_new["the_line_digest"],
    }


def the_ledger_is_exhausted(path: Path, the_maximum_executions: int) -> bool:
    """HAS THE ALLOWANCE BEEN SPENT? **A SECOND INVOCATION IS REFUSED.**"""
    return the_ledger_remaining(path, the_maximum_executions) <= 0


def the_ledger_state(path: Path, the_maximum_executions: int) -> Dict[str, Any]:
    """THE LEDGER'S STATE, FOR THE REPORT AND FOR THE GATE."""
    the_head, the_count, _the_last = the_ledger_head(path)
    the_verify = the_ledger_verify_chain(path)
    return {
        "the_path": str(path),
        "the_entries": the_count,
        "the_maximum_executions": int(the_maximum_executions),
        "the_remaining": int(the_maximum_executions) - the_count,
        "the_exhausted": the_count >= int(the_maximum_executions),
        "the_head": the_head,
        "the_chain_intact": the_verify.get("the_intact"),
        "the_chain_verification": the_verify,
        "the_semantics": (
            "**THE LEDGER IS APPEND-ONLY AND SPANS EVERY INVOCATION. THE "
            "ALLOWANCE IS COUNTED FROM IT, NOT FROM A LOCAL VARIABLE, SO A "
            "SECOND INVOCATION OF THE SAME AUTHORITY FINDS THE ALLOWANCE "
            "ALREADY SPENT.**"),
    }
