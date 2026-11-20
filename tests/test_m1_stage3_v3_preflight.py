"""V3 preflight + authorization tests — fail-closed execution-safety path.

Reference/read-only only: the frozen v3 package is validated in place (never
modified); tampered copies live in tmp_path. NO experiment, NO real-substrate
acquisition, NO guarded trials.
"""
import json
from pathlib import Path

import pytest

from src.m1 import stage3_matrix_v2 as v2

REPO = Path(v2.__file__).resolve().parents[2]
V3 = REPO / "results" / "m1_stage3_v3"
PREREG = V3 / "preregistration.json"
SEEDS = V3 / "seed_manifest.json"
MANIFEST = V3 / "FROZEN_PROTOCOL_MANIFEST.json"


def _pf(**kw):
    return v2.preflight_v3(PREREG, kw.get("expect"), SEEDS, MANIFEST)


def _valid_auth_record(tmp_path, **overrides):
    pf = _pf()
    rec = {
        "protocol_id": "M1-STAGE3-V3",
        "protocol_version": "3.0.0",
        "authorized": True,
        "execution_authorized": True,
        "author": "test-reviewer",
        "created": "2026-11-14T00:00:00+00:00",
        "statement": "Authorize M1-STAGE3-V3 execution within the frozen scope only.",
        "manifest_sha256": pf["manifest_sha256"],
        "prereg_sha256": pf["prereg_sha256"],
        "seed_manifest_sha256": pf["seeds_sha256"],
        "runner_sha256": v2.sha256_file(Path(v2.__file__)),
        "coordinator_sha256": v2.sha256_file(REPO / "src/m1/coordinator.py"),
        "scope": {
            "outdir": str((V3 / "execution").resolve()),
            "fresh_resume_twin_seed200": True,
            "no_v2_evidence_reuse": True,
        },
    }
    rec.update(overrides)
    p = tmp_path / "v3_execution_auth.json"
    p.write_text(json.dumps(rec))
    return p


def test_preflight_v3_passes_on_frozen_package():
    pf = _pf(expect=_pf()["prereg_sha256"])
    assert pf["ok"], [c for c in pf["checks"] if not c["ok"]]
    assert pf["manifest_sha256"] == v2.sha256_file(MANIFEST)
    names = {c["check"] for c in pf["checks"]}
    assert {"pinned_files_present", "fresh_resume_twin_seed200_listed",
            "carried_30_units", "v1_package_immutable", "v2_package_immutable"} <= names


def test_preflight_v3_rejects_tampered_pin(tmp_path):
    man = json.loads(MANIFEST.read_text())
    man["pinned_file_sha256"]["src/m1/coordinator.py"] = "0" * 64
    bad = tmp_path / "FROZEN_PROTOCOL_MANIFEST.json"
    bad.write_text(json.dumps(man))
    pf = v2.preflight_v3(PREREG, None, SEEDS, bad)
    assert not pf["ok"]
    assert any(not c["ok"] and c["check"].startswith("pinned:src/m1/coordinator.py")
               for c in pf["checks"])


def test_preflight_v3_rejects_missing_pinned_file(tmp_path):
    man = json.loads(MANIFEST.read_text())
    man["pinned_file_sha256"]["src/m1/does_not_exist.py"] = "1" * 64
    bad = tmp_path / "FROZEN_PROTOCOL_MANIFEST.json"
    bad.write_text(json.dumps(man))
    pf = v2.preflight_v3(PREREG, None, SEEDS, bad)
    assert not pf["ok"]
    assert any(not c["ok"] and "does_not_exist" in c["check"] for c in pf["checks"])


def test_preflight_v3_rejects_malformed_prereg(tmp_path):
    bad = tmp_path / "preregistration.json"
    bad.write_text("{not json")
    pf = v2.preflight_v3(bad, None, SEEDS, MANIFEST)
    assert not pf["ok"]


def test_preflight_v3_rejects_wrong_expect_sha():
    pf = _pf(expect="0" * 64)
    assert not pf["ok"]
    assert any(not c["ok"] and c["check"] == "expect_prereg_sha_matches" for c in pf["checks"])


def test_verify_authorization_v3_accepts_valid_record(tmp_path):
    pf = _pf()
    auth = v2.verify_authorization_v3(_valid_auth_record(tmp_path),
                                      v2.sha256_file(Path(v2.__file__)), pf, v2.V3_OUTDIR)
    assert auth["ok"], [c for c in auth["checks"] if not c["ok"]]


def test_verify_authorization_v3_rejects_v2_record(tmp_path):
    pf = _pf()
    v2_auth = (REPO / "authorization" / "gate2_v2_authorization_2026-11-13.json").resolve()
    auth = v2.verify_authorization_v3(v2_auth, v2.sha256_file(Path(v2.__file__)), pf, v2.V3_OUTDIR)
    assert not auth["ok"]
    assert any(not c["ok"] and c["check"] == "rejects_v2_records" for c in auth["checks"])


def test_verify_authorization_v3_rejects_malformed_record(tmp_path):
    pf = _pf()
    bad = tmp_path / "auth.json"
    bad.write_text("not json at all")
    auth = v2.verify_authorization_v3(bad.resolve(), "x", pf, v2.V3_OUTDIR)
    assert not auth["ok"]
    assert any(not c["ok"] and c["check"] == "record_exists" for c in auth["checks"])


def test_verify_authorization_v3_rejects_hash_mismatch(tmp_path):
    pf = _pf()
    p = _valid_auth_record(tmp_path)
    rec = json.loads(p.read_text())
    rec["runner_sha256"] = "0" * 64  # tampered binding
    p.write_text(json.dumps(rec))
    auth = v2.verify_authorization_v3(p, v2.sha256_file(Path(v2.__file__)), pf, v2.V3_OUTDIR)
    assert not auth["ok"]
    assert any(not c["ok"] and c["check"] == "runner_sha256_bound" for c in auth["checks"])


def test_verify_authorization_v3_rejects_wrong_scope(tmp_path):
    pf = _pf()
    rec_path = _valid_auth_record(tmp_path)
    rec = json.loads(rec_path.read_text())
    rec["scope"]["outdir"] = str((REPO / "results" / "m1_stage3_v2" / "execution").resolve())
    rec["scope"]["no_v2_evidence_reuse"] = False
    rec_path.write_text(json.dumps(rec))
    auth = v2.verify_authorization_v3(rec_path, v2.sha256_file(Path(v2.__file__)), pf, v2.V3_OUTDIR)
    assert not auth["ok"]
    bad = {c["check"] for c in auth["checks"] if not c["ok"]}
    assert "scope_outdir_is_v3_execution" in bad and "scope_fresh_resume_twin_seed200" in bad


def test_run_matrix_v3_dispatch_fail_closed(tmp_path):
    # preflight-only on the v3 package: verifies hashes, never loads substrates
    r = v2.run_matrix_v2(prereg_path=PREREG, seeds_path=SEEDS, manifest_path=MANIFEST,
                         outdir=tmp_path, preflight_only=True)
    assert r["rc"] == 0 and r["stage"] == "preflight_only"
    assert r["preflight"]["ok"]
    # no authorization -> rc 3, never executes
    r = v2.run_matrix_v2(prereg_path=PREREG, seeds_path=SEEDS, manifest_path=MANIFEST,
                         outdir=tmp_path, authorization_path=None)
    assert r["rc"] == 3 and r["stage"] == "not_authorized"
    # a v2 authorization record is rejected on the v3 path
    v2_auth = (REPO / "authorization" / "gate2_v2_authorization_2026-11-13.json").resolve()
    r = v2.run_matrix_v2(prereg_path=PREREG, seeds_path=SEEDS, manifest_path=MANIFEST,
                         outdir=tmp_path, authorization_path=v2_auth)
    assert r["rc"] == 3 and r["stage"] == "authorization_failed"
    # A refused run must not CREATE an execution directory. The original
    # invariant was "the v3 execution dir does not exist", which was true
    # before the authorized V3 execution and became obsolete afterwards (the
    # dir now legitimately holds the completed 30-unit execution evidence).
    # The invariant is restated as: a refused run creates NO execution dir at
    # the path it was pointed at, and never writes into the real v3 execution
    # dir. (Same correction the v1 package made: 'execution dir absent' ->
    # 'evidence dir and lock log unchanged'.)
    assert not (tmp_path / "execution").exists(), \
        "a refused run must not create an execution dir at the requested path"
    if (V3 / "execution").exists():
        before = sorted(p.name for p in (V3 / "execution").rglob("*"))
        # re-run a refused path and prove the real execution evidence is untouched
        r2 = v2.run_matrix_v2(prereg_path=PREREG, seeds_path=SEEDS, manifest_path=MANIFEST,
                              outdir=tmp_path, authorization_path=v2_auth)
        assert r2["rc"] == 3 and r2["stage"] == "authorization_failed"
        after = sorted(p.name for p in (V3 / "execution").rglob("*"))
        assert before == after, "a refused run modified the v3 execution evidence"


def test_v2_path_still_uses_v2_preflight():
    r = v2.run_matrix_v2(preflight_only=True)  # defaults are the v2 package
    assert r["rc"] == 0 and r["stage"] == "preflight_only"
    assert any(c["check"] == "manifest_is_v2_frozen_record" for c in r["preflight"]["checks"])


def test_v3_acceptance_criteria_identical_to_frozen_v2():
    """No criterion weakening: the v3 acceptance strings and statistics are the
    frozen v2 ones, unchanged (the owner's explicit constraint)."""
    v2_pre = json.loads((REPO / "results" / "m1_stage3_v2" / "preregistration.json").read_text())
    v3_pre = json.loads(PREREG.read_text())
    assert v3_pre["criteria"] == v2_pre["criteria"], "v3 criteria differ from the frozen v2 criteria"
    assert v3_pre["statistics"] == v2_pre["statistics"], "v3 statistics differ from the frozen v2 statistics"
    assert v3_pre["end_to_end"]["acceptance"] == v2_pre["end_to_end"]["acceptance"]
    assert v3_pre["execution_restrictions"] == v2_pre["execution_restrictions"]


def test_v3_seed_manifest_allocation_schema_is_complete():
    seeds = json.loads(SEEDS.read_text())
    alloc = seeds["stage3_allocations"]
    assert set(v2.V3_REQUIRED_ALLOCATIONS) <= set(alloc)
    for rep_key in ("rep_probe_seeds", "rep_wrongcue_seeds", "retention_blank_reps",
                    "icarus_acquisition_reps"):
        assert rep_key not in alloc, "rep-level allocations are out of v3 scope"
    assert seeds["allocation_schema"]["required_by_v3"] == list(v2.V3_REQUIRED_ALLOCATIONS)


def test_v3_carried_units_match_the_builder_output():
    seeds = json.loads(SEEDS.read_text())
    prereg = json.loads(PREREG.read_text())
    units = v2.build_units_v3(prereg, seeds)
    assert sorted(u["unit_id"] for u in units) == sorted(seeds["carried_units"])
    assert len(units) == 30
    assert not ({u["family"] for u in units} & v2.V3_EXCLUDED_FAMILIES)
