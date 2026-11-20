"""R1 integrity tests — NON-EXPERIMENTAL: no acquisition, no substrate, no guard.

Covers the R1 plan test matrix: status routing, transactional writes, crash
recovery/quarantine, exclusion ordering (C-T3), short-write rollback (C-T1),
torn-tail quarantine (C-T2), tamper detection, mixed-ledger replay, infra faults.
"""
import json
import os
import re
from pathlib import Path

import pytest

from src.m1 import stage3_matrix_v2 as v2
from src.m1.attempt_ledger import (ATTEMPT_END_STATUSES, AttemptLedger,
                                   CorruptAttemptHistory, journal_block,
                                   verify_journal_block)
from src.m1.journal import ExecutionJournal

RUNNER_SRC = Path(v2.__file__)


def _begin(aid="a.r0", uid="u", idx=0):
    return {"event": "attempt_begin", "attempt_id": aid, "unit_id": uid, "kind": "task",
            "attempt_index": idx, "seeds": [1, 2, 3], "adapter_instance_id": "icarus#1@1",
            "resumes_attempt_id": None, "started_at": "2026-11-14T00:00:00+00:00",
            "status": "RUNNING", "protocol_id": "P", "protocol_sha256": "x",
            "seed_manifest_sha256": "y", "runner_sha256": "z"}


def _end(aid="a.r0", uid="u", status="COMPLETED"):
    return {"event": "attempt_end", "attempt_id": aid, "unit_id": uid, "status": status,
            "outcome": {"ok": True}, "journal": journal_block([]),
            "finished_at": "2026-11-14T00:01:00+00:00"}


def _excl(aid="a.r0", uid="u", idx=0, reason="test exclusion"):
    return {"event": "attempt_excluded", "attempt_id": aid, "unit_id": uid, "status": "EXCLUDED",
            "attempt_index": idx, "reason": reason, "journal": journal_block([])}


def _ledger(tmp_path, name="attempts.jsonl"):
    return AttemptLedger(tmp_path / name)


# --- S1 / status routing ----------------------------------------------------

def test_status_literals_static():
    src = RUNNER_SRC.read_text()
    lits = set(re.findall(r'return "([A-Z_]{3,})"', src))
    assert lits <= set(ATTEMPT_END_STATUSES) | {"EXCLUDED"}, lits
    assert 'if status == "EXCLUDED"' in src            # R1 routing present in the loop
    assert "attempt_excluded" in src


def test_valid_statuses_append_and_replay(tmp_path):
    for st in ATTEMPT_END_STATUSES:
        led = _ledger(tmp_path / st)
        led.append(_begin())
        led.append(_end(status=st))
        led2 = AttemptLedger(led.path)
        led2.load()
        assert led2.unit_status("u") == st


def test_excluded_as_end_status_never_durable(tmp_path):
    led = _ledger(tmp_path)
    led.append(_begin())
    before = led.path.read_bytes()
    with pytest.raises(CorruptAttemptHistory):
        led.append(_end(status="EXCLUDED"))
    assert led.path.read_bytes() == before             # no invalid durable record
    AttemptLedger(led.path).load()                     # ledger still loadable


def test_exclusion_routing_sequence(tmp_path):
    led = _ledger(tmp_path)
    led.append(_begin())
    led.append(_end(status="FAILED"))                  # schema-valid end first
    led.append(_excl())
    led2 = AttemptLedger(led.path)
    led2.load()
    assert led2.unit_status("u") == "EXCLUDED"


def test_crash_between_end_and_excluded_is_failed(tmp_path):
    # C-T3: only the end record survived a crash -> FAILED, never silent EXCLUDED
    led = _ledger(tmp_path)
    led.append(_begin())
    led.append(_end(status="FAILED"))
    led2 = AttemptLedger(led.path)
    led2.load()
    assert led2.unit_status("u") == "FAILED"


# --- S2 / transactional writes (C-T1, rollback durability) -------------------

def test_write_all_rolls_back_short_write(tmp_path, monkeypatch):
    led = _ledger(tmp_path)
    led.append(_begin())
    before = led.path.read_bytes()
    real_write = os.write
    calls = {"n": 0}

    def flaky(fd, data):
        calls["n"] += 1
        if calls["n"] == 1:
            return real_write(fd, bytes(data[: max(1, len(data) // 2)]))  # partial
        return 0                                                                # then fail

    monkeypatch.setattr(os, "write", flaky)
    with pytest.raises(OSError):
        led.append(_end())
    monkeypatch.setattr(os, "write", real_write)
    assert led.path.read_bytes() == before             # tail rolled back, fsynced
    AttemptLedger(led.path).load()


def test_validation_failure_leaves_no_durable_record(tmp_path):
    led = _ledger(tmp_path)
    led.append(_begin())
    before = led.path.read_bytes()
    with pytest.raises(CorruptAttemptHistory):
        led.append(_begin())                           # duplicate attempt index
    assert led.path.read_bytes() == before


# --- crash recovery / quarantine (C-T2) --------------------------------------

def test_torn_tail_quarantined_and_fail_closed(tmp_path):
    led = _ledger(tmp_path)
    led.append(_begin())
    led.append(_end())
    with open(led.path, "ab") as fh:
        fh.write(b'{"event": "attempt_b')             # torn: no trailing newline
    with pytest.raises(CorruptAttemptHistory):
        AttemptLedger(led.path).load()
    qs = list(tmp_path.glob("attempts.jsonl.corrupt-*"))
    assert len(qs) == 1
    assert qs[0].read_bytes() == led.path.read_bytes()  # verbatim quarantine copy


def test_invalid_json_quarantined(tmp_path):
    led = _ledger(tmp_path)
    led.append(_begin())
    with open(led.path, "a") as fh:
        fh.write("not json\n")
    with pytest.raises(CorruptAttemptHistory):
        AttemptLedger(led.path).load()
    assert list(tmp_path.glob("attempts.jsonl.corrupt-*"))


def test_journal_tamper_detected(tmp_path):
    j = ExecutionJournal()
    j.append("runner", "attempt_end", attempt_id="a.r0", unit_id="u", status="COMPLETED")
    end = _end()
    end["journal"] = journal_block(j.as_dicts())
    led = _ledger(tmp_path)
    led.append(_begin())
    led.append(end)
    raw = led.path.read_text().replace(end["journal"]["hash"], "0" * 64)
    led.path.write_text(raw)
    with pytest.raises(CorruptAttemptHistory):
        AttemptLedger(led.path).load()


# --- replay / views ----------------------------------------------------------

def test_mixed_ledger_derived_view(tmp_path):
    led = _ledger(tmp_path)
    for uid, st in [("acq-rep0", "COMPLETED"), ("t1t2-seed200", "FAILED")]:
        led.append(_begin(f"{uid}.r0", uid))
        led.append(_end(f"{uid}.r0", uid, status=st))
    led.append(_begin("resume-twin-seed200.r0", "resume-twin-seed200"))
    led.append(_end("resume-twin-seed200.r0", "resume-twin-seed200", status="FAILED"))
    led.append(_excl("resume-twin-seed200.r0", "resume-twin-seed200"))
    led2 = AttemptLedger(led.path)
    led2.load()
    assert led2.unit_status("acq-rep0") == "COMPLETED"
    assert led2.unit_status("t1t2-seed200") == "FAILED"
    assert led2.unit_status("resume-twin-seed200") == "EXCLUDED"
    assert all(verify_journal_block(e["journal"], e["attempt_id"])
               for e in led2.events if e["event"] == "attempt_end")


# --- S3 / infrastructure faults ----------------------------------------------

def test_infra_fault_guard_and_rc7_free(tmp_path, capsys):
    assert 7 not in (0, 4, 5, 6, 130)                   # rc 7 is unambiguous
    led = _ledger(tmp_path)
    led.append(_begin())
    before = led.path.read_bytes()
    with pytest.raises(v2._InfraFault):
        v2._append_guarded(led, _end(status="EXCLUDED"), tmp_path)
    faults = tmp_path / "infrastructure_faults.jsonl"
    assert faults.exists()
    rec = json.loads(faults.read_text().splitlines()[-1])
    assert rec["event"] == "attempt_end" and "CorruptAttemptHistory" in rec["error"]
    assert "INFRA_FAULT rc=7" in capsys.readouterr().err  # stderr reporting
    assert led.path.read_bytes() == before               # fault left nothing durable
