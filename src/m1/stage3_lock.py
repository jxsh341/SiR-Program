"""D1 — exclusive cross-process execution lock for one Stage 3 namespace.

Guarantees
----------
* **Mutual exclusion across processes.** The lock is an OS-level advisory lock
  (``fcntl.flock`` on POSIX, ``msvcrt.locking`` on Windows), so acquisition is
  atomic — there is no check-then-create window. Exactly one process can hold
  the lock for a namespace at a time.
* **Namespace scoping, not path scoping.** The lock identity is derived from the
  frozen protocol identity (protocol id + preregistration sha256 + seed
  manifest sha256), NOT from the output directory or the authorization file.
  Two runners using different ``--out`` paths, different authorization files,
  or different working copies of the same protocol therefore contend for the
  same lock: the namespace cannot be bypassed by choosing another path.
* **Kernel-released, never timestamp-guessed.** The OS drops the lock when the
  owning process exits (including SIGKILL). A leftover lock *file* is therefore
  never assumed stale by age: staleness is decided by the kernel, not by a
  clock. The file only ever carries owner metadata for diagnostics.
* **Ownership verification.** After acquiring, the owner writes its identity
  (pid, host, timestamp, runner sha256) and reads it back. If the read-back
  does not match, ownership cannot be established and the caller must stop.
* **Fail closed.** If the lock cannot be acquired or ownership cannot be
  verified, :meth:`ExecutionLock.acquire` returns ``False`` and the runner
  refuses to execute. Nothing is acquired and no substrate is imported.

Limitations
-----------
* Advisory locks are honoured by processes that use this module; a foreign
  process that ignores the lock file could still write to the evidence
  directory. The evidence directory is therefore written atomically and the
  attempt ledger rejects duplicate/conflicting attempt identifiers.
* The lock protects one namespace per process. Nested acquisition of the same
  namespace inside one process is refused (``LOCK_NB`` semantics).
* On Windows the lock is a byte-range lock on the lock file; the file must
  remain open for the duration of the hold, which this module guarantees by
  keeping the descriptor open until :meth:`release`.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

LOCK_DIRNAME = ".m1_stage3_locks"


def namespace_id(protocol_id: str, prereg_sha256: str, seed_manifest_sha256: str) -> str:
    """Stable identity of one experimental namespace.

    Deliberately excludes the runner hash and any filesystem path: the runner
    is replaced between reviews, and the namespace is the *experiment*, not the
    code or the output location.
    """
    raw = f"{protocol_id}|{prereg_sha256}|{seed_manifest_sha256}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class ExecutionLock:
    """Exclusive, cross-process lock over one experimental namespace."""

    def __init__(self, lock_dir: Path, ns: str):
        self.lock_dir = Path(lock_dir)
        self.ns = ns
        self.path = self.lock_dir / f"{ns}.lock"
        # The owner record lives in its OWN file: on Windows the byte-range
        # lock on the lock file makes that file unreadable through any other
        # handle, so diagnostics must not depend on reading it.
        self.owner_path = self.lock_dir / f"{ns}.owner.json"
        self.events_path = self.lock_dir / f"{ns}.lock_events.jsonl"
        self._fd: Optional[int] = None
        self.events: List[Dict[str, Any]] = []
        self.owner: Dict[str, Any] = {}
        #: why the last acquire() failed: None | "held_by_other_process" |
        #: "ownership_unverifiable" | "os_lock_error" | "lock_dir_unavailable"
        self.last_error: Optional[str] = None

    # ------------------------------------------------------------------ util
    def _record(self, event: str, **detail: Any) -> Dict[str, Any]:
        rec = {"event": event, "ns": self.ns, "at": time.time(),
               "pid": os.getpid(), "host": socket.gethostname()}
        rec.update(detail)
        self.events.append(rec)
        return rec

    def _append_event_log(self, rec: Dict[str, Any]) -> None:
        try:
            self.lock_dir.mkdir(parents=True, exist_ok=True)
            with open(self.events_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
        except OSError:
            pass  # event log is diagnostic only; never blocks the lock itself

    # --------------------------------------------------------------- locking
    def acquire(self, runner_sha256: str = "") -> bool:
        """Try to take the lock. Returns True only if ownership is established."""
        self.last_error = None
        rec = self._record("acquire_attempt", runner_sha256=runner_sha256)
        self._append_event_log(rec)
        try:
            self.lock_dir.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT, 0o644)
        except OSError as exc:
            self.last_error = "lock_dir_unavailable"
            rec = self._record("acquire_failed", reason=type(exc).__name__)
            self._append_event_log(rec)
            return False
        try:
            if not self._lock_fd(fd):
                os.close(fd)
                self.last_error = "held_by_other_process"
                rec = self._record("refused", reason="held_by_other_process")
                self._append_event_log(rec)
                return False
        except OSError:
            try:
                os.close(fd)
            except OSError:
                pass
            self.last_error = "os_lock_error"
            rec = self._record("acquire_failed", reason="os_lock_error")
            self._append_event_log(rec)
            return False

        self._fd = fd
        owner = {
            "ns": self.ns, "pid": os.getpid(), "host": socket.gethostname(),
            "acquired_at": time.time(), "runner_sha256": runner_sha256,
        }
        self.owner = owner
        try:
            payload = json.dumps(owner, sort_keys=True).encode("utf-8")
            tmp = self.owner_path.with_suffix(".owner.json.tmp")
            with open(tmp, "wb") as fh:
                written = 0
                while written < len(payload):
                    n = fh.write(payload[written:])
                    if n is None or n <= 0:
                        raise OSError("short write to lock owner record")
                    written += n
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.owner_path)
            back = self.owner_path.read_bytes()
            if back[: len(payload)] != payload:
                raise OSError("lock owner read-back mismatch")
        except OSError as exc:
            self.release()
            self.last_error = "ownership_unverifiable"
            rec = self._record("ownership_unverifiable", reason=type(exc).__name__)
            self._append_event_log(rec)
            return False
        rec = self._record("acquired", owner=dict(owner))
        self._append_event_log(rec)
        return True

    def _lock_fd(self, fd: int) -> bool:
        """Atomically take an exclusive OS lock on ``fd``. False if held."""
        if os.name == "nt":
            import msvcrt
            # The lock file holds exactly one reserved byte, which is the
            # locked range. No other content is stored there (the owner record
            # lives in its own file) so the lock file is never truncated and
            # the byte-range lock is never invalidated.
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\x00")
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            except OSError:
                return False
            return True
        import fcntl
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def _unlock_fd(self, fd: int) -> None:
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass

    def release(self) -> None:
        if self._fd is None:
            return
        try:
            self._unlock_fd(self._fd)
        finally:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None
        rec = self._record("released", owner=dict(self.owner))
        self._append_event_log(rec)

    # ------------------------------------------------------------- accessors
    def held(self) -> bool:
        return self._fd is not None

    def evidence(self) -> Dict[str, Any]:
        """Lock evidence to embed in the execution record."""
        return {"namespace": self.ns, "lock_path": str(self.path),
                "owner": dict(self.owner), "events": list(self.events)}


def default_lock_dir(repo_root: Path) -> Path:
    return Path(repo_root) / "results" / LOCK_DIRNAME
