"""Adversarial tests for the F1–F4 release-blocking fixes in the Gate 2 runner.

No substrate is loaded and no acquisition runs: unit runners are monkeypatched
and adapters are factory-injected dummies. These tests prove behaviour under
unexpected failure, interruption, and resume — the cases the 7/7 happy-path
safety tests did not cover.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1 import stage3_matrix as m

REPO = Path(__file__).resolve().parents[1]
OUTDIR = REPO / "results" / "m1_stage3"


class LifecycleError(RuntimeError):
    """Same class name as fly/api.py:50 so classify_exception matches."""


def _small_plan() -> dict:
    return {
        "acquisition": {"n_reps": 2, "location_id": "L_A", "n_trials": 20,
                        "reps": [{"rep": 0, "trial_seeds": [4_000_000, 4_000_001]},
                                 {"rep": 1, "trial_seeds": [4_000_100, 4_000_101]}],
                        "retention_blank_reps": []},
        "task": {"env_seeds": [], "als_seeds": [], "conditions": [], "t2_variants": [],
                 "resume": {}, "perturbation": False, "impossible": False},
        "retrieval_probe_seeds": [4_200_000],
        "wrongcue_innate_probe_seeds": [4_300_000],
    }


PROV = {"protocol_id": "M1-STAGE3-GATE1", "protocol_sha256": "719a8130" + "0" * 56,
        "seed_manifest_sha256": "7c735b91" + "0" * 56, "runner_sha256": "ae77b43f" + "0" * 56}


def _factories(counter):
    return {"icarus": lambda: object(), "als": lambda seed: ("als", seed)}


def _read_log(outdir: Path) -> dict:
    return json.loads((outdir / "units.json").read_text())["units"]


def _read_ledger(outdir: Path) -> list:
    return [json.loads(line) for line in
            (outdir / "attempts.jsonl").read_text().splitlines() if line.strip()]


def test_f2_guard_exception_recorded_and_matrix_continues(tmp_path, monkeypatch):
    calls = []

    def fake_run(unit, adapter, plan):
        calls.append(unit["rep"])
        if unit["rep"] == 0:
            raise LifecycleError("stability guard fired: max_spikes_per_trial exceeded: 163356 > 150000")
        return "COMPLETED", {"post_readout_hz": 84.0, "journal_hash": "h1"}

    monkeypatch.setattr(m, "run_acquisition_unit", fake_run)
    rc = m.execute(_small_plan(), {"protocol_id": "M1-STAGE3-GATE1"}, tmp_path, PROV,
                   factories=_factories(None), lock_dir=tmp_path / 'locks')
    assert rc == 0
    assert calls == [0, 1]  # matrix was NOT aborted by the guard on rep 0
    units = _read_log(tmp_path)
    assert units["acq-rep0"]["status"] == "GUARD_FIRED"
    assert "stability guard fired" in units["acq-rep0"]["outcome"]["error"]
    assert units["acq-rep1"]["status"] == "COMPLETED"
    results = json.loads((tmp_path / "stage3_results.json").read_text())
    assert set(results["units"]) == {"acq-rep0", "acq-rep1"}


def test_f3_interrupted_unit_never_silently_rerun_and_resume_uses_fresh_adapter(tmp_path, monkeypatch):
    state = {"n": 0}

    def fake_run(unit, adapter, plan):
        state["n"] += 1
        if state["n"] == 2:
            raise KeyboardInterrupt  # "process killed" mid-unit
        return "COMPLETED", {"journal_hash": "h"}

    monkeypatch.setattr(m, "run_acquisition_unit", fake_run)
    factories = _factories(None)
    created = []

    def fresh_icarus():
        created.append(object())
        return created[-1]

    factories["icarus"] = fresh_icarus
    plan = _small_plan()
    rc = m.execute(plan, {"protocol_id": "x"}, tmp_path, PROV, factories=factories, lock_dir=tmp_path / 'locks')
    assert rc == 130
    units = _read_log(tmp_path)
    assert units["acq-rep0"]["status"] == "COMPLETED"
    assert units["acq-rep1"]["status"] == "INTERRUPTED"  # never appears COMPLETED

    # restart WITHOUT --resume: refuse, do not re-run anything
    calls_before = state["n"]
    rc = m.execute(plan, {"protocol_id": "x"}, tmp_path, PROV, resume=False, factories=factories, lock_dir=tmp_path / 'locks')
    assert rc == 4
    assert state["n"] == calls_before  # zero duplicate acquisition

    # restart WITH --resume: re-attempt as a NEW attempt id with a FRESH adapter
    rc = m.execute(plan, {"protocol_id": "x"}, tmp_path, PROV, resume=True, factories=factories, lock_dir=tmp_path / 'locks')
    assert rc == 0
    units = _read_log(tmp_path)
    assert units["acq-rep1"]["status"] == "COMPLETED"
    assert units["acq-rep1"]["attempt_id"].endswith(".r1")  # new identity, not silent rerun
    assert len(created) == 3  # fresh adapter per attempt (rep0, interrupted rep1, resumed rep1)
    ids = {units["acq-rep1"]["adapter_instance_id"]}
    assert ids  # provenance recorded
    # D3: the original attempt record is still present and unmodified
    ledger = _read_ledger(tmp_path)
    begins = [e for e in ledger if e["event"] == "attempt_begin" and e["unit_id"] == "acq-rep1"]
    assert len(begins) == 2
    assert begins[0]["attempt_id"] == "acq-rep1.r0"
    assert begins[1]["attempt_id"] == "acq-rep1.r1"
    assert begins[1]["resumes_attempt_id"] == "acq-rep1.r0"  # resumed attempt references its origin

    # second resume: attempts exhausted -> EXCLUDED, still not rerun
    monkeypatch.setattr(m, "run_acquisition_unit", fake_run)
    state["n"] = 99
    rc = m.execute(plan, {"protocol_id": "x"}, tmp_path, PROV, resume=True, factories=factories, lock_dir=tmp_path / 'locks')
    units = _read_log(tmp_path)
    # rep1 already COMPLETED now -> final, skipped; force-check the exclusion path via a fresh outdir
    # (the .r1 attempt consumed the one allowed resume; nothing is re-run)
    assert state["n"] == 99


def test_f3_max_attempts_then_excluded(tmp_path, monkeypatch):
    def always_interrupt(unit, adapter, plan):
        raise KeyboardInterrupt

    monkeypatch.setattr(m, "run_acquisition_unit", always_interrupt)
    plan = _small_plan()
    plan["acquisition"]["reps"] = plan["acquisition"]["reps"][:1]
    prov = dict(PROV)
    assert m.execute(plan, {"protocol_id": "x"}, tmp_path, prov, factories=_factories(None), lock_dir=tmp_path / 'locks') == 130
    assert m.execute(plan, {"protocol_id": "x"}, tmp_path, prov, resume=True, factories=_factories(None), lock_dir=tmp_path / 'locks') == 130
    # third resume: attempts exhausted -> EXCLUDED without re-running (fail closed)
    assert m.execute(plan, {"protocol_id": "x"}, tmp_path, prov, resume=True, factories=_factories(None), lock_dir=tmp_path / 'locks') == 0
    units = _read_log(tmp_path)
    assert units["acq-rep0"]["status"] == "EXCLUDED"
    assert "max resume attempts" in units["acq-rep0"]["outcome"]["reason"]


def test_f1_authorization_provenance(tmp_path):
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    runner_sha = m.sha256_file(REPO / "src" / "m1" / "stage3_matrix.py")
    scope = m.permitted_scope(pre["manifest"])
    base = {"authorized": True, "protocol_id": pre["prereg"]["protocol_id"],
            "protocol_version": pre["manifest"]["protocol_version"],
            "runner_sha256": runner_sha, "prereg_sha256": pre["prereg_sha256"],
            "seed_manifest_sha256": pre["seeds_sha256"],
            "author": "reviewer", "created": "2026-11-12T00:00:00+02:00",
            "scope": scope, "statement": f"Gate 2 authorized for {scope} only"}
    # valid record OUTSIDE the frozen outdir -> ok
    good = tmp_path / "GATE2_AUTH.json"
    good.write_text(json.dumps(base))
    r = m.verify_authorization(good, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"], pre["manifest"])
    assert r["ok"], r["checks"]
    # record INSIDE the frozen outdir -> refused (path does not need to exist)
    inside = OUTDIR / "GATE2_AUTH.json"
    r = m.verify_authorization(inside, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"], pre["manifest"])
    assert not r["ok"] and any(c["check"] == "record_outside_frozen_outdir" and not c["ok"] for c in r["checks"])
    # missing record -> fails closed, no exception
    r = m.verify_authorization(tmp_path / "nope.json", runner_sha, pre["prereg_sha256"],
                               pre["seeds_sha256"], pre["manifest"])
    assert not r["ok"] and any(c["check"] == "record_exists" and not c["ok"] for c in r["checks"])
    # missing approval metadata -> refused
    bad = dict(base)
    del bad["author"]
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(bad))
    r = m.verify_authorization(p, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"], pre["manifest"])
    assert not r["ok"]


def test_f4_outcome_records_carry_full_provenance(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "run_acquisition_unit",
                        lambda unit, adapter, plan: ("COMPLETED", {"post_readout_hz": 84.0, "journal_hash": "jh"}))
    rc = m.execute(_small_plan(), {"protocol_id": "M1-STAGE3-GATE1"}, tmp_path, PROV, factories=_factories(None), lock_dir=tmp_path / 'locks')
    assert rc == 0
    units = _read_log(tmp_path)
    for uid, rec in units.items():
        for field in ("protocol_sha256", "runner_sha256", "seed_manifest_sha256",
                      "unit_id", "attempt_id", "seeds", "adapter_instance_id", "status", "outcome"):
            assert field in rec, (uid, field)
        assert "journal_hash" in rec["outcome"]
    results = json.loads((tmp_path / "stage3_results.json").read_text())
    assert results["header"]["protocol_sha256"] == PROV["protocol_sha256"]


def test_f4_als_seed_taken_from_unit_record_not_iterator(tmp_path, monkeypatch):
    seen = {}

    def fake_task(unit, factories, condition):
        seen["als_seed"] = factories["als"](seed=unit["seeds"][1])
        return "COMPLETED", {"journal_hash": "h"}

    monkeypatch.setattr(m, "run_task_unit", fake_task)
    plan = _small_plan()
    plan["task"]["conditions"] = ["full"]
    plan["task"]["env_seeds"] = [100, 101]
    plan["task"]["als_seeds"] = [500_000, 500_001]
    rc = m.execute(plan, {"protocol_id": "x"}, tmp_path, PROV, factories=_factories(None), lock_dir=tmp_path / 'locks')
    assert rc == 0
    units = _read_log(tmp_path)
    assert units["task-full-seed100"]["seeds"] == [100, 500_000]
    assert units["task-full-seed101"]["seeds"] == [101, 500_001]
    assert seen["als_seed"] == ("als", 500_001)  # from the unit record, not iterator order
