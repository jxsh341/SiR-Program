"""D3/R3 — append-only attempt history and verifiable journal evidence.

Model
-----
The **authoritative** record of experimental attempts is an append-only
JSONL ledger (``attempts.jsonl``) inside the execution output directory.
Every line is an immutable event:

``attempt_begin``
    an attempt is about to start: unit id, attempt id, attempt index, the
    unit's frozen seeds, the adapter instance id, the provenance hashes and
    (for a resumed attempt) the attempt it resumes.

``attempt_end``
    the attempt finished: terminal status, outcome, timestamps and the
    journal evidence collected for it.

Nothing is ever rewritten or deleted. A unit's status is **derived** from the
complete history of its attempts, never from a mutable per-unit record.

``units.json`` remains as a *derived view* (same field names as before, for
inspection and backward compatibility) but it is never authoritative: it is
rebuilt from the ledger on every write.

Integrity properties
--------------------
* Duplicate attempt identifiers, conflicting terminal records, mismatched
  seeds for one unit, or a torn (partially written) trailing line all raise
  :class:`CorruptAttemptHistory` — the runner then fails closed rather than
  silently reconstructing history.
* Journal evidence is stored as the actual ordered entries plus the chain
  head hash and the entry count. Entries are re-verified against the hash
  chain on load, so a modified, reordered, missing or truncated entry is
  detected. Evidence is never regenerated from a bare hash.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .journal import ExecutionJournal

#: statuses that end a unit for good (no further attempt may be made)
FINAL_STATUSES = ("COMPLETED", "GUARD_FIRED", "FAILED", "EXCLUDED")
#: statuses that leave a unit open (an explicit resume is required)
OPEN_STATUSES = ("RUNNING", "INTERRUPTED")
#: statuses an ``attempt_end`` event may carry (EXCLUDED is its own event type)
ATTEMPT_END_STATUSES = ("COMPLETED", "GUARD_FIRED", "FAILED", "INTERRUPTED")


class CorruptAttemptHistory(RuntimeError):
    """Raised when the attempt ledger cannot be trusted — fail closed."""


def _write_all(fd: int, payload: bytes) -> None:
    """R1 / C-T1: write-all loop — a short or interrupted write must never
    leave a partial ledger record behind."""
    view = memoryview(payload)
    while view:
        n = os.write(fd, view)
        if n <= 0:
            raise OSError("short write on ledger append")
        view = view[n:]


# --------------------------------------------------------------------- journal
def journal_block(entries: List[Dict[str, Any]], expected_hash: Optional[str] = None,
                  complete: bool = True) -> Dict[str, Any]:
    """Build a verifiable journal evidence block from ordered entries."""
    rows = [dict(e) for e in entries]
    if expected_hash is not None:
        head = expected_hash
    else:
        head = ExecutionJournal.from_dicts(rows).head_hash() if rows else ExecutionJournal.GENESIS
    return {"entries": rows, "hash": head, "entry_count": len(rows),
            "complete": bool(complete)}


def verify_journal_block(block: Any, attempt_id: Optional[str] = None) -> bool:
    """Verify a journal evidence block against its own hash chain.

    Detects altered, reordered, missing, truncated and inconsistent entries.
    """
    if not isinstance(block, dict):
        return False
    entries = block.get("entries")
    head = block.get("hash")
    count = block.get("entry_count")
    if not isinstance(entries, list) or not isinstance(head, str):
        return False
    if not isinstance(count, int) or count != len(entries):
        return False
    for e in entries:
        if not isinstance(e, dict):
            return False
        for k in ("seq", "actor", "kind", "payload", "prev_hash", "hash"):
            if k not in e:
                return False
        if not isinstance(e["seq"], int) or not isinstance(e["payload"], dict):
            return False
    try:
        j = ExecutionJournal.from_dicts(entries)
    except Exception:
        return False
    if not j.verify_chain():
        return False
    if j.head_hash() != head:
        return False
    if attempt_id is not None:
        for e in entries:
            payload = e.get("payload") or {}
            if payload.get("attempt_id") not in (None, attempt_id):
                return False
    return True


# ---------------------------------------------------------------------- ledger
class AttemptLedger:
    """Append-only ledger of experimental attempts."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._events: List[Dict[str, Any]] = []
        self._loaded = False

    # -- io ----------------------------------------------------------------
    def load(self) -> None:
        self._events = []
        self._loaded = True
        if not self.path.exists():
            return
        try:
            raw = self.path.read_bytes()
            if raw and not raw.endswith(b"\n"):
                raise CorruptAttemptHistory("attempt ledger ends with a torn record")
            text = raw.decode("utf-8", errors="replace")
            for i, line in enumerate(text.splitlines()):
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line)
                except Exception as exc:
                    raise CorruptAttemptHistory(f"attempt ledger line {i + 1} is not valid JSON") from exc
                if not isinstance(ev, dict):
                    raise CorruptAttemptHistory(f"attempt ledger line {i + 1} is not an object")
                self._events.append(ev)
            self._validate_events(self._events)
        except CorruptAttemptHistory:
            self._quarantine()
            raise

    def _quarantine(self) -> None:
        """R1: a corrupt ledger is copied verbatim aside and refused — never
        repaired, never rewritten in place. The quarantine copy's directory
        entry is fsynced so it survives power loss."""
        try:
            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            q = self.path.with_name(self.path.name + f".corrupt-{ts}")
            shutil.copyfile(self.path, q)
            dfd = os.open(str(self.path.parent), os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except OSError:
            pass

    def append(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Append one immutable event. The file is never rewritten.

        R1 transactional write: the candidate history is fully validated BEFORE
        anything is durable; the durable write is write-all + fsync; a failed
        write rolls the tail back with ftruncate + fsync. An invalid record can
        therefore never reach disk.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self._loaded:
            self.load()
        payload = (json.dumps(event, sort_keys=True, default=str) + "\n").encode("utf-8")
        candidate = self._events + [event]
        self._validate_events(candidate)          # raises before any durable write
        fd = os.open(str(self.path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            offset = os.lseek(fd, 0, os.SEEK_END)
            try:
                _write_all(fd, payload)
                os.fsync(fd)
            except BaseException:
                try:
                    os.ftruncate(fd, offset)      # roll back the failed/partial tail
                    os.fsync(fd)                  # the rollback itself must be durable
                except OSError:
                    pass
                raise
        finally:
            os.close(fd)
        self._events = candidate
        return event

    # -- validation --------------------------------------------------------
    def _validate(self) -> None:
        self._validate_events(self._events)

    def _validate_events(self, events: List[Dict[str, Any]]) -> None:
        begins: Dict[str, Dict[str, Any]] = {}
        ends: Dict[str, Dict[str, Any]] = {}
        excluded: Dict[str, Dict[str, Any]] = {}
        unit_index: Dict[str, str] = {}
        seeds_by_unit: Dict[str, Any] = {}
        final_status: Dict[str, str] = {}
        for ev in events:
            kind = ev.get("event")
            if kind not in ("attempt_begin", "attempt_end", "attempt_excluded"):
                raise CorruptAttemptHistory(f"unknown ledger event {kind!r}")
            aid = ev.get("attempt_id")
            uid = ev.get("unit_id")
            if not isinstance(aid, str) or not isinstance(uid, str):
                raise CorruptAttemptHistory("ledger event missing attempt_id/unit_id")
            if kind == "attempt_begin":
                if aid in begins:
                    raise CorruptAttemptHistory(f"duplicate attempt identifier {aid}")
                if uid in excluded:
                    raise CorruptAttemptHistory(f"attempt begun after unit {uid} was excluded")
                if uid in final_status:
                    raise CorruptAttemptHistory(
                        f"attempt begun after unit {uid} was already {final_status[uid]}")
                idx = ev.get("attempt_index")
                if not isinstance(idx, int) or idx < 0:
                    raise CorruptAttemptHistory(f"attempt {aid} has invalid attempt_index")
                key = f"{uid}#{idx}"
                if key in unit_index:
                    raise CorruptAttemptHistory(f"duplicate attempt index for unit {uid}")
                unit_index[key] = aid
                begins[aid] = ev
                seeds = ev.get("seeds")
                if uid in seeds_by_unit:
                    if seeds_by_unit[uid] != seeds:
                        raise CorruptAttemptHistory(
                            f"seed assignment changed across attempts of {uid}")
                else:
                    seeds_by_unit[uid] = seeds
                if ev.get("status") not in (None, "RUNNING"):
                    raise CorruptAttemptHistory(
                        f"attempt {aid} begins with status {ev.get('status')!r}")
            elif kind == "attempt_end":
                if aid not in begins:
                    raise CorruptAttemptHistory(f"attempt_end without attempt_begin for {aid}")
                if aid in ends:
                    raise CorruptAttemptHistory(f"conflicting terminal records for attempt {aid}")
                if ev.get("status") not in ATTEMPT_END_STATUSES:
                    raise CorruptAttemptHistory(f"attempt {aid} ends with invalid status")
                if ev.get("unit_id") != begins[aid].get("unit_id"):
                    raise CorruptAttemptHistory(f"attempt {aid} end unit mismatch")
                jb = ev.get("journal")
                if not verify_journal_block(jb, attempt_id=aid):
                    raise CorruptAttemptHistory(
                        f"journal evidence for attempt {aid} failed verification")
                sj = ev.get("subsystem_journal")
                if sj is not None and not verify_journal_block(sj):
                    raise CorruptAttemptHistory(
                        f"subsystem journal evidence for attempt {aid} failed verification")
                ends[aid] = ev
                if ev["status"] in ("COMPLETED", "GUARD_FIRED", "FAILED"):
                    final_status[uid] = ev["status"]
            else:  # attempt_excluded — references, never rewrites, an attempt
                if uid in excluded:
                    raise CorruptAttemptHistory(f"duplicate exclusion for unit {uid}")
                if aid not in begins:
                    raise CorruptAttemptHistory(f"exclusion references unknown attempt {aid}")
                if begins[aid].get("unit_id") != uid:
                    raise CorruptAttemptHistory(f"exclusion unit mismatch for {aid}")
                if not ev.get("reason"):
                    raise CorruptAttemptHistory(f"exclusion for {uid} has no reason")
                excluded[uid] = ev

    # -- reads -------------------------------------------------------------
    @property
    def events(self) -> List[Dict[str, Any]]:
        return list(self._events)

    def unit_ids(self) -> List[str]:
        seen: List[str] = []
        for ev in self._events:
            uid = ev["unit_id"]
            if uid not in seen:
                seen.append(uid)
        return seen

    def attempt_ids(self, unit_id: str) -> List[str]:
        return [ev["attempt_id"] for ev in self._events
                if ev["unit_id"] == unit_id and ev["event"] == "attempt_begin"]

    def exclusion(self, unit_id: str) -> Optional[Dict[str, Any]]:
        for ev in self._events:
            if ev["event"] == "attempt_excluded" and ev["unit_id"] == unit_id:
                return ev
        return None

    def attempts(self, unit_id: str) -> List[Dict[str, Any]]:
        """Merged per-attempt records (begin + end), ordered by attempt index."""
        merged: Dict[str, Dict[str, Any]] = {}
        for ev in self._events:
            if ev["unit_id"] != unit_id or ev["event"] == "attempt_excluded":
                continue
            aid = ev["attempt_id"]
            rec = merged.setdefault(aid, {})
            if ev["event"] == "attempt_begin":
                rec.update({k: v for k, v in ev.items() if k != "event"})
                rec["status"] = "RUNNING"
                rec["outcome"] = {}
                rec["journal"] = None
                rec["subsystem_journal"] = None
                rec["finished"] = False
            else:
                rec["status"] = ev["status"]
                rec["outcome"] = ev.get("outcome", {})
                rec["journal"] = ev.get("journal")
                rec["subsystem_journal"] = ev.get("subsystem_journal")
                rec["finished_at"] = ev.get("finished_at")
                rec["finished"] = True
        return sorted(merged.values(), key=lambda r: r.get("attempt_index", 0))

    def unit_status(self, unit_id: str) -> Optional[str]:
        """Status derived from the COMPLETE attempt history of the unit."""
        if self.exclusion(unit_id) is not None:
            return "EXCLUDED"
        recs = self.attempts(unit_id)
        if not recs:
            return None
        for r in recs:
            if r["status"] in ("COMPLETED", "GUARD_FIRED", "FAILED"):
                return r["status"]
        return recs[-1]["status"]

    def latest(self, unit_id: str) -> Optional[Dict[str, Any]]:
        recs = self.attempts(unit_id)
        return recs[-1] if recs else None

    def derived_units(self) -> Dict[str, Any]:
        """Derived per-unit view (never authoritative)."""
        units: Dict[str, Any] = {}
        for uid in self.unit_ids():
            recs = self.attempts(uid)
            last = recs[-1]
            excl = self.exclusion(uid)
            status = self.unit_status(uid)
            outcome = last.get("outcome", {}) if last else {}
            if excl is not None:
                outcome = {"reason": excl.get("reason")}
            units[uid] = {
                "unit_id": uid,
                "attempt_id": last["attempt_id"],
                "attempt_index": last.get("attempt_index"),
                "attempts": [r["attempt_id"] for r in recs],
                "attempt_count": len(recs),
                "kind": last.get("kind"),
                "seeds": last.get("seeds"),
                "adapter_instance_id": last.get("adapter_instance_id"),
                "status": status,
                "outcome": outcome,
                "journal_hash": (last.get("journal") or {}).get("hash"),
                "protocol_id": last.get("protocol_id"),
                "protocol_sha256": last.get("protocol_sha256"),
                "seed_manifest_sha256": last.get("seed_manifest_sha256"),
                "runner_sha256": last.get("runner_sha256"),
                "resumes_attempt_id": last.get("resumes_attempt_id"),
                "started_at": last.get("started_at"),
                "finished_at": last.get("finished_at"),
                "finished": last.get("finished", False),
            }
        return units
