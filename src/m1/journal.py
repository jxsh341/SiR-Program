"""The execution journal — the authoritative, append-only, hash-chained record.

From `docs/SIR_M1_STATE_MODEL.md`: the journal records what the system
attempted, what actually happened, and what remains incomplete. It is
authoritative; the derived views in `CognitiveState` can be rebuilt from it.

Each entry carries the hash of its predecessor, so removing or editing an entry
breaks the chain and is detectable (`verify_chain`).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional


def _canonical(entry: Dict[str, Any]) -> str:
    return json.dumps(entry, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class JournalEntry:
    seq: int
    actor: str
    kind: str
    payload: Dict[str, Any]
    prev_hash: str
    hash: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "actor": self.actor,
            "kind": self.kind,
            "payload": self.payload,
            "prev_hash": self.prev_hash,
            "hash": self.hash,
        }


class ExecutionJournal:
    """Append-only, hash-chained journal."""

    GENESIS = "0" * 64

    def __init__(self, entries: Optional[Iterable[JournalEntry]] = None):
        self._entries: List[JournalEntry] = list(entries or [])

    # ------------------------------------------------------------------ writes

    def append(self, actor: str, kind: str, **payload: Any) -> JournalEntry:
        prev_hash = self._entries[-1].hash if self._entries else self.GENESIS
        body = {
            "seq": len(self._entries),
            "actor": actor,
            "kind": kind,
            "payload": payload,
            "prev_hash": prev_hash,
        }
        entry = JournalEntry(hash=hashlib.sha256(_canonical(body).encode()).hexdigest(), **body)
        self._entries.append(entry)
        return entry

    # ------------------------------------------------------------------- reads

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries)

    @property
    def entries(self) -> List[JournalEntry]:
        return list(self._entries)

    def head_hash(self) -> str:
        return self._entries[-1].hash if self._entries else self.GENESIS

    def of_kind(self, *kinds: str) -> List[JournalEntry]:
        wanted = set(kinds)
        return [e for e in self._entries if e.kind in wanted]

    def last(self, *kinds: str) -> Optional[JournalEntry]:
        found = self.of_kind(*kinds) if kinds else list(self._entries)
        return found[-1] if found else None

    def completed_actions(self) -> List[Dict[str, Any]]:
        """Actions the environment confirmed as successful (for no-repeat)."""
        out = []
        for e in self._entries:
            if e.kind == "action_result" and e.payload.get("ok"):
                out.append(e.payload.get("action", {}))
        return out

    # ------------------------------------------------------------- integrity

    def verify_chain(self) -> bool:
        prev = self.GENESIS
        for entry in self._entries:
            body = {
                "seq": entry.seq,
                "actor": entry.actor,
                "kind": entry.kind,
                "payload": entry.payload,
                "prev_hash": prev,
            }
            if entry.prev_hash != prev:
                return False
            if hashlib.sha256(_canonical(body).encode()).hexdigest() != entry.hash:
                return False
            prev = entry.hash
        return True

    # ----------------------------------------------------------- persistence

    def as_dicts(self) -> List[Dict[str, Any]]:
        return [e.as_dict() for e in self._entries]

    @classmethod
    def from_dicts(cls, rows: List[Dict[str, Any]]) -> "ExecutionJournal":
        entries = [
            JournalEntry(
                seq=int(r["seq"]),
                actor=str(r["actor"]),
                kind=str(r["kind"]),
                payload=dict(r.get("payload", {})),
                prev_hash=str(r["prev_hash"]),
                hash=str(r["hash"]),
            )
            for r in rows
        ]
        return cls(entries)
