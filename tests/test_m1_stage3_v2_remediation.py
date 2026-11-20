"""V2 remediation tests — V2-F1..V2-F8 (docs/M1_STAGE3_GATE2_V2_INDEPENDENT_REVIEW.md).

NO real substrate is loaded and NO acquisition runs: unit runners are injected
fakes and adapters are dummy factories. These prove the runner's lock / ledger /
authorization / containment / provenance / resume / loop-equivalence behaviour,
not runtime substrate behaviour (which requires the separately authorized
execution).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1 import stage3_matrix_v2 as v2
from src.m1.attempt_ledger import FINAL_STATUSES
from src.m1.stage3_lock import ExecutionLock, namespace_id
from src.m1.stage3_matrix import permitted_scope

REPO = Path(__file__).resolve().parents[1]
V2OUT = REPO / "results" / "m1_stage3_v2"

PROV = {"protocol_id": "M1-STAGE3-GATE2", "protocol_sha256": "aa" * 32,
        "seed_manifest_sha256": "bb" * 32, "runner_sha256": "cc" * 32}


class LifecycleError(RuntimeError):
    """Same class name as fly/api.py:50 so classify_exception matches."""


def _tiny_plan() -> dict:
    return {
        "protocol_id": "M1-STAGE3-GATE2", "protocol_version": "2.0.0",
        "acquired_location": "L_A", "n_trials": 20, "duration_ms": 1000.0,
        "threshold_hz": 41.5, "readout_body_id": 10331,
        "acquisition": {"reps": [
            {"rep": 0, "seed_base": 4_100_000, "trial_seeds": [4_100_000 + t for t in range(20)],
             "probe_pre": 4_400_100, "probe_post": 4_400_101, "wrong_seed": 4_500_100,
             "blanks": [4_600_000 + k for k in range(5)]},
            {"rep": 1, "seed_base": 4_100_100, "trial_seeds": [4_100_100 + t for t in range(20)],
             "probe_pre": 4_400_102, "probe_post": 4_400_103, "wrong_seed": 4_500_101,
             "blanks": [4_600_100 + k for k in range(5)]},
        ]},
        "task": {"env_seeds": [], "t2_env_seeds": [], "als_seeds": [], "task_acq": {},
                 "blanks": {}, "probe_seeds": [], "wrong_seeds": [], "families": [],
                 "interrupt_after": 6},
    }


def _factories():
    return {"icarus": lambda: object(), "als": lambda seed: ("als", seed)}


def _read_ledger(outdir: Path) -> list:
    p = outdir / "attempts.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def _read_units(outdir: Path) -> dict:
    return json.loads((outdir / "units.json").read_text())["units"]


# ---------------------------------------------------------------- F1 + F2
def test_f1_namespace_derived_from_protocol_prereg_seeds(tmp_path):
    ns = namespace_id(PROV["protocol_id"], PROV["protocol_sha256"], PROV["seed_manifest_sha256"])
    calls = []
    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec", PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks",
                       unit_runner=lambda u, f, p, o, a: (calls.append(u["unit_id"]) or ("COMPLETED", {"journal_hash": "h"})))
    assert rc == 0 and calls == ["acq-rep0", "acq-rep1"]
    assert (tmp_path / "locks" / f"{ns}.lock").exists()  # lock file named by the derived namespace


def test_f2_lock_released_on_all_exit_paths_and_contention_refuses(tmp_path):
    ns = namespace_id(PROV["protocol_id"], PROV["protocol_sha256"], PROV["seed_manifest_sha256"])
    lock_dir = tmp_path / "locks"
    # contention: hold the lock, runner must refuse (rc 6) and never run a unit
    holder = ExecutionLock(lock_dir, ns)
    assert holder.acquire("other-runner")
    called = []
    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec", PROV, factories=_factories(),
                       lock_dir=lock_dir,
                       unit_runner=lambda u, f, p, o, a: (called.append(1) or ("COMPLETED", {})))
    assert rc == 6 and called == []
    holder.release()
    # interruption path still releases: after rc 130 a new acquire must succeed
    def boom(u, f, p, o, a):
        raise KeyboardInterrupt
    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec2", PROV, factories=_factories(),
                       lock_dir=lock_dir, unit_runner=boom)
    assert rc == 130
    again = ExecutionLock(lock_dir, ns)
    assert again.acquire("next-runner")  # proves the previous lock was released
    again.release()


# --------------------------------------------------------------------- F3
def _preflight():
    return v2.preflight_v2(V2OUT / "preregistration.json", None, V2OUT / "seed_manifest.json",
                           V2OUT / "FROZEN_PROTOCOL_MANIFEST.json", root=REPO)


def test_f3_authorization_signature_and_mismatch(tmp_path):
    pf = _preflight()
    assert pf["ok"]
    runner_sha = v2.sha256_file(REPO / "src" / "m1" / "stage3_matrix_v2.py")
    scope = permitted_scope(pf["manifest"])
    good = {"authorized": True, "protocol_id": "M1-STAGE3-GATE2", "protocol_version": "2.0.0",
            "runner_sha256": runner_sha, "prereg_sha256": pf["prereg_sha256"],
            "seed_manifest_sha256": pf["seeds_sha256"], "author": "reviewer",
            "created": "2026-11-13T00:00:00+02:00", "scope": scope,
            "statement": f"Gate 2 v2 authorized for {scope}"}
    auth_path = tmp_path / "auth.json"
    auth_path.write_text(json.dumps(good))
    ran = []
    rep = v2.run_matrix_v2(outdir=tmp_path / "v2out", authorization_path=auth_path,
                           factories=_factories(), lock_dir=tmp_path / "locks",
                           unit_runner=lambda u, f, p, o, a: (ran.append(u["unit_id"]) or ("COMPLETED", {"journal_hash": "h"})))
    assert rep["stage"] == "executed" and rep["rc"] == 0 and len(ran) == 93
    # tampered runner hash -> authorization_failed (rc 3), nothing runs
    bad = dict(good, runner_sha256="0" * 64)
    auth_path.write_text(json.dumps(bad))
    ran.clear()
    rep = v2.run_matrix_v2(outdir=tmp_path / "v2out2", authorization_path=auth_path,
                           factories=_factories(), lock_dir=tmp_path / "locks",
                           unit_runner=lambda u, f, p, o, a: (ran.append(1) or ("COMPLETED", {})))
    assert rep["rc"] == 3 and rep["stage"] == "authorization_failed" and ran == []
    # no record -> not_authorized (rc 3)
    rep = v2.run_matrix_v2(outdir=tmp_path / "v2out3", factories=_factories(), lock_dir=tmp_path / "locks")
    assert rep["rc"] == 3 and rep["stage"] == "not_authorized"


# --------------------------------------------------------------------- F4
def test_f4_ledger_events_skip_finished_and_resume(tmp_path):
    outdir = tmp_path / "exec"
    calls = []

    def runner(u, f, p, o, a):
        calls.append(u["unit_id"])
        return "COMPLETED", {"journal_hash": "h"}

    rc = v2.execute_v2(_tiny_plan(), {}, outdir, PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 0 and calls == ["acq-rep0", "acq-rep1"]
    events = _read_ledger(outdir)
    kinds = [e["event"] for e in events]
    assert kinds == ["attempt_begin", "attempt_end", "attempt_begin", "attempt_end"]
    for e in events:
        if e["event"] == "attempt_begin":
            assert e["seeds"] and e["adapter_instance_id"]
            assert e["runner_sha256"] == PROV["runner_sha256"]  # F7 provenance on every begin
    # restart: finished units are skipped, nothing re-runs (no duplicate acquisition)
    calls.clear()
    rc = v2.execute_v2(_tiny_plan(), {}, outdir, PROV, resume=False, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 0 and calls == []
    # corrupt (torn) ledger -> fail closed rc 5
    with open(outdir / "attempts.jsonl", "a") as fh:
        fh.write('{"event": "attempt_be')  # torn line
    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec3", PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    # exec3 is fresh so no torn ledger; build torn case properly:
    torn = tmp_path / "execTorn"
    torn.mkdir()
    (torn / "attempts.jsonl").write_text('{"event": "attempt_be')
    rc = v2.execute_v2(_tiny_plan(), {}, torn, PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 5


def test_f4_open_unit_requires_resume_then_fresh_attempt(tmp_path):
    outdir = tmp_path / "exec"
    state = {"n": 0}

    def runner(u, f, p, o, a):
        state["n"] += 1
        if state["n"] == 2:
            raise KeyboardInterrupt
        return "COMPLETED", {"journal_hash": "h"}

    rc = v2.execute_v2(_tiny_plan(), {}, outdir, PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 130
    units = _read_units(outdir)
    assert units["acq-rep0"]["status"] == "COMPLETED"
    assert units["acq-rep1"]["status"] == "INTERRUPTED"
    n_events = len(_read_ledger(outdir))
    # restart WITHOUT --resume: refuse (rc 4), no new attempt appended
    rc = v2.execute_v2(_tiny_plan(), {}, outdir, PROV, resume=False, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 4 and len(_read_ledger(outdir)) == n_events
    # restart WITH --resume: a NEW attempt id, fresh adapter, INTERRUPTED -> COMPLETED
    created = []

    def fresh():
        created.append(object())
        return created[-1]

    f2 = _factories()
    f2["icarus"] = fresh

    def runner2(u, f, p, o, a):
        return "COMPLETED", {"journal_hash": "h2"}

    rc = v2.execute_v2(_tiny_plan(), {}, outdir, PROV, resume=True, factories=f2,
                       lock_dir=tmp_path / "locks", unit_runner=runner2)
    assert rc == 0
    units = _read_units(outdir)
    assert units["acq-rep1"]["status"] == "COMPLETED"
    assert units["acq-rep1"]["attempt_count"] == 2
    assert len(created) >= 1  # fresh adapter for the resumed attempt


# --------------------------------------------------------------------- F5
def test_f5_guard_exception_contained_and_matrix_continues(tmp_path):
    calls = []

    def runner(u, f, p, o, a):
        calls.append(u["unit_id"])
        if u["unit_id"] == "acq-rep0":
            raise LifecycleError("stability guard fired: max_spikes_per_trial exceeded: 163356 > 150000")
        return "COMPLETED", {"post_readout_hz": 84.0, "journal_hash": "h"}

    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec", PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 0 and calls == ["acq-rep0", "acq-rep1"]
    units = _read_units(tmp_path / "exec")
    assert units["acq-rep0"]["status"] == "GUARD_FIRED"      # guard precedence 1
    assert "stability guard fired" in units["acq-rep0"]["outcome"]["error"]
    assert units["acq-rep1"]["status"] == "COMPLETED"


def test_f5_generic_exception_recorded_as_failed_not_abort(tmp_path):
    def runner(u, f, p, o, a):
        if u["unit_id"] == "acq-rep0":
            raise ValueError("boom")
        return "COMPLETED", {"journal_hash": "h"}
    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec", PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks", unit_runner=runner)
    assert rc == 0
    units = _read_units(tmp_path / "exec")
    assert units["acq-rep0"]["status"] == "FAILED"
    assert units["acq-rep1"]["status"] == "COMPLETED"


# --------------------------------------------------------------------- F7
def test_f7_results_header_carries_full_provenance(tmp_path):
    rc = v2.execute_v2(_tiny_plan(), {}, tmp_path / "exec", PROV, factories=_factories(),
                       lock_dir=tmp_path / "locks",
                       unit_runner=lambda u, f, p, o, a: ("COMPLETED", {"journal_hash": "h"}))
    assert rc == 0
    res = json.loads((tmp_path / "exec" / "stage3_results_v2.json").read_text())
    for key in ("protocol_sha256", "seed_manifest_sha256", "runner_sha256"):
        assert res[key] == PROV[{"protocol_sha256": "protocol_sha256",
                                "seed_manifest_sha256": "seed_manifest_sha256",
                                "runner_sha256": "runner_sha256"}[key]]
    assert res["protocol_id"] == "M1-STAGE3-GATE2" and res["protocol_version"] == "2.0.0"
    assert res["lock"]["namespace"] == namespace_id(PROV["protocol_id"], PROV["protocol_sha256"],
                                                    PROV["seed_manifest_sha256"])


# --------------------------------------------------------------------- F6
def _ref_factories():
    from src.m1.environment import GridFetchEnv
    from src.m1.reference import ReferenceAssociativeMemory, ReferenceWorkingMemory
    return {
        "env": lambda seed, reveal, impossible=False, canonical=None: GridFetchEnv(
            seed=int(seed), reveal_resource_location=bool(reveal), impossible=bool(impossible),
            canonical_resource_location=canonical),
        "als": lambda seed: ReferenceWorkingMemory(),
        "icarus": lambda: ReferenceAssociativeMemory(),
    }


def test_f6_resume_worker_establishes_recovery_and_matches_twin():
    from src.m1.experiment import make_coordinator, _run_loop
    from src.m1.scenario import maybe_inject_obstacle
    from src.m1.stage3_resume_v2 import resume_from_checkpoint_v2
    seed = 4242
    twin = make_coordinator("full", seed, episode_id="t")
    _run_loop(twin, obstacle=True)
    c = make_coordinator("full", seed, episode_id="t")
    for _ in range(4):
        maybe_inject_obstacle(c)
        c.step_once()
    ckpt = c.checkpoint()
    ckpt["runner_meta"] = {"als_seed": None, "episode_id": "t", "canonical": None}
    res = resume_from_checkpoint_v2(ckpt, _ref_factories(), max_steps=200)
    assert res["recovery_established"] is True
    assert res["final_state_hash"] == twin.env.state_hash()
    assert res["journal_chain_valid"] is True


def test_f6_incomplete_checkpoint_is_not_recovery():
    from src.m1.experiment import make_coordinator
    from src.m1.stage3_resume_v2 import resume_from_checkpoint_v2
    c = make_coordinator("full", 99, episode_id="e")
    c.step_once()
    ckpt = c.checkpoint()
    ckpt["runner_meta"] = {"als_seed": None, "episode_id": "e", "canonical": None}
    # strip the adapter state: recovery cannot be established from this
    for k in ("working_memory", "associative_memory"):
        ckpt.pop(k, None)
    res = resume_from_checkpoint_v2(ckpt, _ref_factories(), max_steps=50)
    assert res["recovery_established"] is False  # runner classifies EXCLUDED, never COMPLETED


# --------------------------------------------------------------------- F8
def test_f8_episode_loop_equivalent_to_frozen_driver():
    from src.m1.environment import GridFetchEnv
    from src.m1.experiment import make_coordinator, _run_loop
    from src.m1.reference import ReferenceAssociativeMemory, ReferenceWorkingMemory
    seed = 777
    ref = make_coordinator("full", seed, episode_id="e")
    ref_hashes = _run_loop(ref, obstacle=True)
    coord, score = v2._run_episode(GridFetchEnv(seed=seed), ReferenceWorkingMemory(),
                                   ReferenceAssociativeMemory(), "e", True, obstacle=True)
    assert score["hashes"] == ref_hashes
    assert score["state_hash"] == ref.env.state_hash()


# ------------------------------------------------- frozen package untouched
def test_v2_preflight_still_28_of_28_and_frozen_hashes_unchanged():
    pf = _preflight()
    assert pf["ok"] and len(pf["checks"]) == 28 and all(c["ok"] for c in pf["checks"])
    man = json.loads((V2OUT / "FROZEN_PROTOCOL_MANIFEST.json").read_text())
    for rel, expected in man["pinned_file_sha256"].items():
        assert v2.sha256_file(REPO / rel) == expected, rel
