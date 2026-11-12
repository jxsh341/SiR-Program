"""Gate 2 runner safety tests — no substrate load, no acquisition, no execution.

Proves: preflight passes on the frozen package; any hash mismatch terminates
before substrate import; execution without a valid authorization record exits 3
with nothing acquired and no heavy module loaded; the guarded adapter blocks
the forbidden full-drive entry points; the plan matches the frozen manifest.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1 import stage3_matrix as m

REPO = Path(__file__).resolve().parents[1]
OUTDIR = REPO / "results" / "m1_stage3"
PY = sys.executable


def test_preflight_ok_on_frozen_package():
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    assert pre["ok"], [c for c in pre["checks"] if not c["ok"]]
    assert pre["prereg_sha256"] == "719a8130f6a4f8d40315d5a38701bcbc960b8e428eb9368902016e1c9043318f"


def test_preflight_fails_on_wrong_expected_hash():
    pre = m.preflight(OUTDIR / "preregistration.json", "0" * 64, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    assert not pre["ok"]
    assert any(c["check"] == "expect_prereg_sha_matches" and not c["ok"] for c in pre["checks"])


def _execution_dir_state():
    """Snapshot of the evidence directory (post-authorization it exists and is
    immutable). A refused CLI must leave it byte-identical."""
    d = OUTDIR / "execution"
    if not d.exists():
        return None
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(d.iterdir()) if p.is_file()}


def test_cli_preflight_only_exits_0_and_executes_nothing():
    before = _execution_dir_state()
    r = subprocess.run([PY, "-m", "src.m1.stage3_matrix", "--preflight-only"],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PREFLIGHT_OK" in r.stdout
    assert _execution_dir_state() == before


def test_cli_without_authorization_exits_3_and_loads_no_substrate():
    before = _execution_dir_state()
    code = (
        "import sys; sys.path.insert(0, '.');"
        "from src.m1 import stage3_matrix as m;"
        "rc = m.main(['--prereg', 'results/m1_stage3/preregistration.json',"
        "             '--seeds', 'results/m1_stage3/seed_manifest.json']);"
        "print('TORCH_LOADED' if 'torch' in sys.modules else 'NO_TORCH');"
        "print('FLY_LOADED' if 'fly' in sys.modules else 'NO_FLY');"
        "sys.exit(rc)"
    )
    r = subprocess.run([PY, "-c", code], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 3, r.stdout + r.stderr
    assert "NOT_AUTHORIZED" in r.stdout
    assert "NO_TORCH" in r.stdout and "NO_FLY" in r.stdout
    assert _execution_dir_state() == before


def test_authorization_record_must_pin_exact_hashes(tmp_path):
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    runner_sha = m.sha256_file(REPO / "src" / "m1" / "stage3_matrix.py")
    scope = m.permitted_scope(pre["manifest"])
    good = {"authorized": True, "protocol_id": pre["prereg"]["protocol_id"],
            "protocol_version": pre["manifest"]["protocol_version"],
            "runner_sha256": runner_sha, "prereg_sha256": pre["prereg_sha256"],
            "seed_manifest_sha256": pre["seeds_sha256"],
            "author": "reviewer", "created": "2026-11-12T00:00:00+02:00",
            "scope": scope, "statement": f"Gate 2 authorized for {scope}"}
    p = tmp_path / "auth.json"
    p.write_text(json.dumps(good))
    assert m.verify_authorization(p, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"],
                                  pre["manifest"])["ok"]
    bad = dict(good, runner_sha256="0" * 64)
    p.write_text(json.dumps(bad))
    assert not m.verify_authorization(p, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"],
                                      pre["manifest"])["ok"]
    bad2 = dict(good, authorized=False)
    p.write_text(json.dumps(bad2))
    assert not m.verify_authorization(p, runner_sha, pre["prereg_sha256"], pre["seeds_sha256"],
                                      pre["manifest"])["ok"]


def test_guarded_adapter_blocks_forbidden_entry_points():
    class Dummy:
        def acquire(self, **kw):
            return {"id": "x"}

        def probe(self, cue):
            return {"cue": cue}

    g = m._GuardedIcarus(Dummy())
    assert g.probe("c")["cue"] == "c"
    with pytest.raises(m.SafetyViolation):
        g.acquire(cue="c", drive={}, n_trials=1, seed_base=1)
    with pytest.raises(m.SafetyViolation):
        g.present_cue("c")
    with pytest.raises(m.SafetyViolation):
        g.erase("x", 1.0)
    with pytest.raises(m.SafetyViolation):
        g.some_random_method()


def test_build_plan_matches_frozen_manifest():
    pre = m.preflight(OUTDIR / "preregistration.json", None, OUTDIR / "seed_manifest.json",
                      OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    plan = m.build_plan(pre["prereg"], pre["seeds"])
    assert plan["acquisition"]["n_reps"] == 8
    assert plan["acquisition"]["n_trials"] == 20
    for rep in plan["acquisition"]["reps"]:
        assert all(4_000_000 <= s <= 4_000_799 for s in rep["trial_seeds"])
    assert plan["task"]["env_seeds"] == [100, 101, 102, 103, 104]
    assert plan["task"]["als_seeds"] == [500_000, 500_001, 500_002, 500_003, 500_004]
    assert "shuffled_cue" in plan["task"]["t2_variants"]
    assert "memory_disabled" in plan["task"]["conditions"]
