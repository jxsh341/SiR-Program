"""Adversarial tests for the Gate 2 remediation (D1, D2, D3, R1, R3).

Everything here is substrate-free: unit runners are monkeypatched or replaced
by test doubles, adapters are injected dummies, and no torch/ALS/Icarus module
is ever imported. No experimental execution, no acquisition, no authorization
record is created — the authorization records below are *validation fixtures*
written to pytest tmp dirs and are never used to authorize a run.

D1  exclusive cross-process execution lock
D2  absolute authorization-path enforcement
D3  append-only attempt history
R1  machine-checked authorization scope
R3  persisted, verifiable journal evidence
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1 import attempt_ledger as al
from src.m1 import stage3_lock as sl
from src.m1 import stage3_matrix as m

REPO = Path(__file__).resolve().parents[1]
OUTDIR = REPO / "results" / "m1_stage3"
PY = sys.executable


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _plan(n_reps: int = 2) -> dict:
    return {
        "acquisition": {"n_reps": n_reps, "location_id": "L_A", "n_trials": 20,
                        "reps": [{"rep": i, "trial_seeds": [4_000_000 + i, 4_000_100 + i]}
                                 for i in range(n_reps)],
                        "retention_blank_reps": []},
        "task": {"env_seeds": [], "als_seeds": [], "conditions": [], "t2_variants": [],
                 "resume": {}, "perturbation": False, "impossible": False},
        "retrieval_probe_seeds": [4_200_000],
        "wrongcue_innate_probe_seeds": [4_300_000],
    }


PROV = {"protocol_id": "M1-STAGE3-GATE1",
        "protocol_sha256": "719a8130" + "0" * 56,
        "seed_manifest_sha256": "7c735b91" + "0" * 56,
        "runner_sha256": "ae77b43f" + "0" * 56}


def _factories(counter=None):
    def icarus():
        if counter is not None:
            counter.append(object())
        return object()
    return {"icarus": icarus, "als": lambda seed: ("als", seed)}


def _ledger_events(outdir: Path) -> list:
    path = outdir / "attempts.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _runner_script(tmp_path: Path) -> Path:
    """A substrate-free 'runner process' used for the cross-process tests.

    It calls execute() with injected dummy factories and a monkeypatched unit
    runner, so it performs no acquisition of any real substrate. It waits on a
    barrier file before starting, so all contenders race for the lock at the
    same moment.
    """
    script = tmp_path / "fake_runner.py"
    script.write_text(
        "import json, os, sys, time\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(REPO)!r})\n"
        "from src.m1 import stage3_matrix as m\n"
        "outdir, lock_dir, marker, barrier = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]\n"
        "sleep_s = float(os.environ.get('UNIT_SLEEP', '0.6'))\n"
        "deadline = time.time() + 60\n"
        "while not Path(barrier).exists():\n"
        "    if time.time() > deadline:\n"
        "        raise SystemExit('barrier timeout')\n"
        "    time.sleep(0.01)\n"
        "def fake_run(unit, adapter, plan):\n"
        "    time.sleep(sleep_s)\n"
        "    with open(marker, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(unit['unit_id'] + '\\n')\n"
        "    return 'COMPLETED', {'post_readout_hz': 84.0}\n"
        "m.run_acquisition_unit = fake_run\n"
        "plan = {'acquisition': {'n_reps': 2, 'location_id': 'L_A', 'n_trials': 20,\n"
        "        'reps': [{'rep': 0, 'trial_seeds': [4000000]}, {'rep': 1, 'trial_seeds': [4000100]}],\n"
        "        'retention_blank_reps': []},\n"
        "    'task': {'env_seeds': [], 'als_seeds': [], 'conditions': [], 't2_variants': [],\n"
        "             'resume': {}, 'perturbation': False, 'impossible': False},\n"
        "    'retrieval_probe_seeds': [4200000], 'wrongcue_innate_probe_seeds': [4300000]}\n"
        "prov = {'protocol_id': 'M1-STAGE3-GATE1', 'protocol_sha256': '719a8130' + '0'*56,\n"
        "        'seed_manifest_sha256': '7c735b91' + '0'*56, 'runner_sha256': 'ae77b43f' + '0'*56}\n"
        "rc = m.execute(plan, {'protocol_id': 'x'}, Path(outdir), prov,\n"
        "               factories={'icarus': lambda: object(), 'als': lambda seed: ('als', seed)},\n"
        "               lock_dir=Path(lock_dir))\n"
        "print(json.dumps({'rc': rc, 'torch': 'torch' in sys.modules, 'fly': 'fly' in sys.modules,\n"
        "                  'als': 'artificial_cns' in sys.modules}))\n"
        "sys.exit(rc)\n"
    )
    return script


def _spawn_contenders(script: Path, lock_dir: Path, marker: Path, barrier: Path,
                      outs, sleep_s: str = "0.8"):
    env = dict(os.environ, UNIT_SLEEP=sleep_s)
    procs = []
    for o in outs:
        procs.append(subprocess.Popen(
            [PY, str(script), str(o), str(lock_dir), str(marker), str(barrier)],
            cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env))
    time.sleep(1.0)  # let every contender reach the barrier
    barrier.write_text("go")
    results = []
    for p in procs:
        out, err = p.communicate(timeout=180)
        rc = p.returncode
        # the runner prints its logical rc as a JSON line; prefer it, fall back
        # to the process exit code
        for line in reversed(out.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    rc = int(json.loads(line)["rc"])
                    break
                except (ValueError, KeyError, TypeError):
                    pass
        results.append((rc, out, err))
    return results


# --------------------------------------------------------------------------
# D1 — exclusive cross-process execution lock
# --------------------------------------------------------------------------
def test_d1_two_processes_compete_for_one_namespace(tmp_path):
    """Exactly one of two independent processes may execute the namespace."""
    script = _runner_script(tmp_path)
    lock_dir = tmp_path / "locks"
    marker = tmp_path / "acquired_units.txt"
    barrier = tmp_path / "go"
    outs = [tmp_path / "outA", tmp_path / "outB"]
    results = _spawn_contenders(script, lock_dir, marker, barrier, outs, sleep_s="1.0")
    rcs = [r[0] for r in results]
    assert sorted(rcs) == [0, 6], results  # one executes, one is refused

    # the refused process never acquired a unit and never imported a substrate
    loser = outs[rcs.index(6)]
    assert not (loser / "attempts.jsonl").exists()
    for rc, out, err in results:
        assert '"torch": false' in out, out
        assert '"fly": false' in out, out
        assert '"als": false' in out, out

    # no duplicate acquisition: each unit appears exactly once in the marker
    acquired = marker.read_text().split()
    assert sorted(acquired) == ["acq-rep0", "acq-rep1"], acquired
    winner = outs[rcs.index(0)]
    begins = [e for e in _ledger_events(winner) if e["event"] == "attempt_begin"]
    assert [e["unit_id"] for e in begins] == ["acq-rep0", "acq-rep1"]


def test_d1_alternative_output_path_cannot_bypass_namespace(tmp_path):
    """A different --out path does not create a different namespace."""
    script = _runner_script(tmp_path)
    lock_dir = tmp_path / "locks"
    marker = tmp_path / "acquired_units.txt"
    barrier = tmp_path / "go"
    outs = [tmp_path / "out1", tmp_path / "out2", tmp_path / "out3"]
    results = _spawn_contenders(script, lock_dir, marker, barrier, outs, sleep_s="1.2")
    rcs = [r[0] for r in results]
    assert sorted(rcs) == [0, 6, 6], rcs
    assert sorted(marker.read_text().split()) == ["acq-rep0", "acq-rep1"]
    # every process contended for the SAME namespace (same lock file)
    locks = list(lock_dir.glob("*.lock"))
    assert len(locks) == 1, locks


def test_d1_lock_is_released_after_normal_completion(tmp_path):
    lock = sl.ExecutionLock(tmp_path / "locks", "ns-release")
    assert lock.acquire("sha")
    lock.release()
    again = sl.ExecutionLock(tmp_path / "locks", "ns-release")
    assert again.acquire("sha2"), "lock must be acquirable again after release"
    again.release()


def test_d1_lock_is_released_after_handled_interruption(tmp_path, monkeypatch):
    """A KeyboardInterrupt inside a unit must still release the lock."""
    def boom(unit, adapter, plan):
        raise KeyboardInterrupt
    monkeypatch.setattr(m, "run_acquisition_unit", boom)
    lock_dir = tmp_path / "locks"
    rc = m.execute(_plan(1), {"protocol_id": "x"}, tmp_path / "out", PROV,
                   factories=_factories(), lock_dir=lock_dir)
    assert rc == 130
    again = sl.ExecutionLock(lock_dir, m.namespace_id(PROV["protocol_id"],
                                                      PROV["protocol_sha256"],
                                                      PROV["seed_manifest_sha256"]))
    assert again.acquire("sha"), "lock must be released after a handled interruption"
    again.release()


def test_d1_stale_or_malformed_lock_state_is_handled_conservatively(tmp_path):
    """A leftover lock FILE is never treated as a held lock, and its content is
    never trusted as proof of ownership."""
    lock_dir = tmp_path / "locks"
    lock_dir.mkdir(parents=True)
    lock = sl.ExecutionLock(lock_dir, "ns-stale")
    stale = lock.path
    stale.write_bytes(b"\x00")
    os.utime(stale, (0, 0))  # ancient timestamp: must NOT be used to judge staleness
    assert lock.acquire("sha"), "a stale file without a held OS lock is acquirable"
    assert lock.owner["pid"] == os.getpid()
    assert lock.owner["runner_sha256"] == "sha"
    assert json.loads(lock.owner_path.read_text())["pid"] == os.getpid()
    lock.release()

    # a malformed owner record is overwritten and re-verified, never trusted
    lock2 = sl.ExecutionLock(lock_dir, "ns-stale")
    lock2.owner_path.write_text("not-json-at-all")
    assert lock2.acquire("sha3")
    assert json.loads(lock2.owner_path.read_text())["pid"] == os.getpid()
    assert json.loads(lock2.owner_path.read_text())["runner_sha256"] == "sha3"
    lock2.release()


def test_d1_process_that_cannot_establish_ownership_fails_closed(tmp_path):
    """If the lock cannot be taken, execution stops with no acquisition."""
    lock_dir = tmp_path / "locks"
    lock_dir.mkdir(parents=True)
    ns = m.namespace_id(PROV["protocol_id"], PROV["protocol_sha256"],
                        PROV["seed_manifest_sha256"])
    # make the lock path unusable: a directory cannot be opened as a file
    blocker = sl.ExecutionLock(lock_dir, ns)
    blocker.path.mkdir(parents=True)
    rc = m.execute(_plan(1), {"protocol_id": "x"}, tmp_path / "out", PROV,
                   factories=_factories(), lock_dir=lock_dir)
    assert rc == 6
    assert not (tmp_path / "out" / "attempts.jsonl").exists()


def test_d1_lock_evidence_records_acquisition_and_release(tmp_path):
    lock = sl.ExecutionLock(tmp_path / "locks", "ns-evidence")
    assert lock.acquire("sha")
    lock.release()
    ev = lock.evidence()
    kinds = [e["event"] for e in ev["events"]]
    assert "acquire_attempt" in kinds and "acquired" in kinds and "released" in kinds
    assert ev["owner"]["pid"] == os.getpid()
    # the namespace-scoped event log is durable evidence of the refusal/acquire
    log = (tmp_path / "locks" / "ns-evidence.lock_events.jsonl").read_text().splitlines()
    assert any(json.loads(line)["event"] == "released" for line in log)


def test_d1_namespace_is_independent_of_paths(tmp_path):
    ns_a = m.namespace_id("M1-STAGE3-GATE1", "a" * 64, "b" * 64)
    ns_b = m.namespace_id("M1-STAGE3-GATE1", "a" * 64, "b" * 64)
    ns_c = m.namespace_id("M1-STAGE3-GATE1", "a" * 64, "c" * 64)
    assert ns_a == ns_b
    assert ns_a != ns_c


# --------------------------------------------------------------------------
# D2 — absolute authorization paths
# --------------------------------------------------------------------------
def _auth_record(tmp_path: Path, **overrides) -> Path:
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    runner_sha = m.sha256_file(REPO / "src" / "m1" / "stage3_matrix.py")
    scope = m.permitted_scope(pre["manifest"])
    rec = {"authorized": True, "protocol_id": pre["prereg"]["protocol_id"],
           "protocol_version": pre["manifest"]["protocol_version"],
           "runner_sha256": runner_sha, "prereg_sha256": pre["prereg_sha256"],
           "seed_manifest_sha256": pre["seeds_sha256"],
           "author": "fixture", "created": "2026-11-12T00:00:00+02:00",
           "scope": scope, "statement": f"Gate 2 authorized for {scope}"}
    rec.update(overrides)
    p = tmp_path / "auth_fixture.json"
    p.write_text(json.dumps(rec))
    return p


def _verify(p: Path):
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    runner_sha = m.sha256_file(REPO / "src" / "m1" / "stage3_matrix.py")
    return m.verify_authorization(p, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"],
                                  pre["manifest"])


def test_d2_absolute_valid_path_accepted(tmp_path):
    r = _verify(_auth_record(tmp_path))
    assert r["ok"], r["checks"]
    assert any(c["check"] == "path_is_absolute" and c["ok"] for c in r["checks"])


def test_d2_relative_path_rejected_before_resolve(tmp_path, monkeypatch):
    """A relative path must be rejected outright, never absolutized."""
    monkeypatch.chdir(tmp_path)
    _auth_record(tmp_path)
    r = _verify(Path("auth_fixture.json"))
    assert not r["ok"]
    assert r["checks"] == [{"check": "path_is_absolute", "ok": False}]
    # and the check happened before any filesystem resolution of the record
    assert not any(c["check"] == "record_exists" for c in r["checks"])


def test_d2_symlink_into_frozen_outdir_rejected(tmp_path):
    p = _auth_record(tmp_path)
    link = tmp_path / "link_into_frozen.json"
    try:
        os.symlink(OUTDIR / "preregistration.json", link)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unavailable on this host: {exc}")
    r = _verify(link)
    assert not r["ok"]
    assert any(c["check"] == "record_not_a_pinned_file" and not c["ok"] for c in r["checks"])


def test_d2_symlink_outside_frozen_outdir_accepted_when_other_checks_pass(tmp_path):
    p = _auth_record(tmp_path)
    link = tmp_path / "link_outside.json"
    try:
        os.symlink(p, link)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unavailable on this host: {exc}")
    r = _verify(link)
    assert r["ok"], r["checks"]


def test_d2_missing_and_unreadable_records_rejected(tmp_path):
    r = _verify(tmp_path / "does_not_exist.json")
    assert not r["ok"]
    assert any(c["check"] == "record_exists" and not c["ok"] for c in r["checks"])
    bad = tmp_path / "malformed.json"
    bad.write_text("{not json")
    r = _verify(bad)
    assert not r["ok"]
    assert any(c["check"] == "record_exists" and not c["ok"] for c in r["checks"])


def test_d2_invalid_path_fails_closed_before_substrate_or_output(tmp_path):
    """CLI with a relative authorization path: exit 3, no substrate, and the
    evidence directory untouched (it exists since the authorised 2026-11-12
    execution, so the invariant is 'unchanged', not 'absent')."""
    def execution_state():
        d = OUTDIR / "execution"
        if not d.exists():
            return None
        return {p.name: (p.stat().st_size, p.stat().st_mtime_ns)
                for p in sorted(d.iterdir()) if p.is_file()}

    before = execution_state()
    lock_log = REPO / "results" / ".m1_stage3_locks"
    ns = m.namespace_id(pre_protocol_id(), pre_prereg_sha(), pre_seed_sha())
    log_path = lock_log / f"{ns}.lock_events.jsonl"

    def lock_events():
        if not log_path.exists():
            return []
        return [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    locks_before = lock_events()
    code = (
        "import sys; sys.path.insert(0, '.');"
        "from src.m1 import stage3_matrix as m;"
        "rc = m.main(['--prereg', 'results/m1_stage3/preregistration.json',"
        "             '--seeds', 'results/m1_stage3/seed_manifest.json',"
        "             '--authorization', 'relative_auth.json']);"
        "print('TORCH_LOADED' if 'torch' in sys.modules else 'NO_TORCH');"
        "print('FLY_LOADED' if 'fly' in sys.modules else 'NO_FLY');"
        "sys.exit(rc)"
    )
    r = subprocess.run([PY, "-c", code], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 3, r.stdout + r.stderr
    assert "NO_TORCH" in r.stdout and "NO_FLY" in r.stdout
    assert "path_is_absolute" in r.stdout
    assert execution_state() == before
    # the run stopped BEFORE acquiring the namespace lock: no new lock event
    # (the lock FILE persists as runtime state after a released lock)
    assert lock_events() == locks_before
    assert not any(json.loads(l).get("event") == "acquired" for l in lock_events()[len(locks_before):])


def pre_protocol_id() -> str:
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    return pre["prereg"]["protocol_id"]


def pre_prereg_sha() -> str:
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    return pre["prereg_sha256"]


def pre_seed_sha() -> str:
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    return pre["seeds_sha256"]
