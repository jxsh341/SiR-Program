"""Tests for the V4 runner's scope, preflight and authorization gates.

These are REF-SUBSTRATE tests: they never load a real substrate and never
execute an experiment. They verify that the V4 runner fails closed on a scope
violation and that the preflight/authorization contracts are enforced.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from src.m1 import stage3_matrix_v4 as v4  # noqa: E402

V4_FAMILIES = ("e2e", "e2e-icarus-only")
EXPECTED_NEW_UNITS = sorted(
    f"{fam}-seed{s}" for fam in V4_FAMILIES for s in (200, 201, 202, 203, 204))
EXPECTED_CARRY_FORWARD = sorted(
    f"{fam}-seed{s}"
    for fam in ("e2e-als-only", "e2e-stateless", "restart-from-scratch")
    for s in (200, 201, 202, 203, 204))
EXPECTED_EXCLUDED = sorted(f"resume-twin-seed{s}" for s in (200, 201, 202, 203, 204))


# --------------------------------------------------------------------------
# fixtures: a minimal but structurally valid v4 prereg/seeds pair
# --------------------------------------------------------------------------
def _fake_v3_prereg() -> dict:
    return {
        "criteria": {"A": {}, "B": {}, "C": {}, "D": {}, "E": {}},
        "statistics": {"x": 1},
        "end_to_end": {"y": 2},
        "location_mapping": {
            "acquired_location": "L_A",
            "retrieval_threshold_hz": 41.5,
            "readout_body_id": 10331,
            "acquisition": {"n_trials": 20, "duration_ms": 1000.0,
                            "guard": {"max_spikes_per_trial": 150000,
                                      "precedence": "ABSOLUTE"}},
        },
    }


def _fake_v4_prereg() -> dict:
    return {
        "record": v4.V4_PREREG_RECORD,
        "protocol_id": v4.V4_PROTOCOL_ID,
        "protocol_version": v4.V4_PROTOCOL_VERSION,
        "authorization": {"execution_authorized": False},
        "criteria": {"A": {}, "B": {}, "C": {}, "D": {}, "E": {}},
        "statistics": {"x": 1},
        "end_to_end": {"y": 2},
        "location_mapping": _fake_v3_prereg()["location_mapping"],
        "unit_families": [{"family": "e2e"}, {"family": "e2e-icarus-only"}],
        "scope": {
            "new_units": EXPECTED_NEW_UNITS,
            "new_unit_count": 10,
            "carry_forward_units": EXPECTED_CARRY_FORWARD,
            "carry_forward_count": 15,
            "preserved_exclusions": EXPECTED_EXCLUDED,
            "evidence_classes": {
                "newly_acquired_v4": "n",
                "carried_forward_v3": "c",
                "previously_excluded": "e",
                "not_established_by_v4": ["E", "A-D", "M1"],
                "known_limitations_carried_into_v4": ["footprint", "disarm"],
            },
        },
    }


def _fake_seeds() -> dict:
    env_seeds = [200, 201, 202, 203, 204]
    return {
        "record": v4.V4_SEEDS_RECORD,
        "protocol_id": v4.V4_PROTOCOL_ID,
        "stage3_allocations": {
            "env_seeds": env_seeds,
            "t2_env_seeds": [300, 301, 302, 303, 304],
            "als_torch_seeds": [400, 401, 402, 403, 404],
            "retrieval_probe_seeds": [500, 501, 502, 503, 504],
            "wrongcue_probe_seeds": [600, 601, 602, 603, 604],
            "task_unit_acquisition_bases": [
                {"env_seed": s, "seed_base": 700 + i,
                 "trial_seeds": [800 + i, 801 + i, 802 + i]}
                for i, s in enumerate(env_seeds)],
            "task_unit_blanks": [{"env_seed": s, "seeds": [900 + i, 901 + i]}
                                  for i, s in enumerate(env_seeds)],
        },
    }


# --------------------------------------------------------------------------
# scope
# --------------------------------------------------------------------------
def test_v4_builds_exactly_ten_units():
    units = v4.build_units_v4(_fake_v4_prereg(), _fake_seeds())
    assert len(units) == 10
    assert sorted(u["unit_id"] for u in units) == EXPECTED_NEW_UNITS
    assert {u["family"] for u in units} == set(V4_FAMILIES)
    assert all(u["kind"] == "task" for u in units)


def test_v4_refuses_a_carry_forward_family():
    """A settled family must never be re-executed."""
    prereg = _fake_v4_prereg()
    prereg["unit_families"] = [{"family": "e2e"}, {"family": "e2e-icarus-only"},
                               {"family": "e2e-als-only"}]
    with pytest.raises(ValueError, match="unit families must be exactly"):
        v4.build_units_v4(prereg, _fake_seeds())


def test_v4_refuses_the_resume_twin_family():
    prereg = _fake_v4_prereg()
    prereg["unit_families"] = [{"family": "e2e"}, {"family": "e2e-icarus-only"},
                               {"family": "resume-twin"}]
    with pytest.raises(ValueError, match="unit families must be exactly"):
        v4.build_units_v4(prereg, _fake_seeds())


def test_v4_refuses_a_unit_set_that_is_not_the_preregistered_one():
    prereg = _fake_v4_prereg()
    prereg["scope"]["new_units"] = EXPECTED_NEW_UNITS[:-1]   # nine units
    with pytest.raises(ValueError, match="new_units"):
        v4.build_units_v4(prereg, _fake_seeds())


def test_v4_refuses_an_excluded_family():
    prereg = _fake_v4_prereg()
    prereg["unit_families"] = [{"family": "e2e"}, {"family": "e2e-icarus-only"},
                               {"family": "learning-disabled"}]
    with pytest.raises(ValueError):
        v4.build_units_v4(prereg, _fake_seeds())


# --------------------------------------------------------------------------
# authorization gate (fail closed)
# --------------------------------------------------------------------------
def _fake_preflight(tmp_path: Path) -> dict:
    # the real coordinator hash, so the binding check exercises the real path
    coord_sha = v4.sha256_file(REPO / "src" / "m1" / "coordinator.py")
    man = {"pinned_file_sha256": {"src/m1/coordinator.py": coord_sha}}
    return {"manifest": man, "manifest_sha256": "m" * 64,
            "prereg_sha256": "p" * 64, "seeds_sha256": "s" * 64}


def _auth_record(**overrides) -> dict:
    coord_sha = v4.sha256_file(REPO / "src" / "m1" / "coordinator.py")
    rec = {
        "protocol_id": v4.V4_PROTOCOL_ID,
        "authorized": True,
        "execution_authorized": True,
        "manifest_sha256": "m" * 64,
        "prereg_sha256": "p" * 64,
        "seed_manifest_sha256": "s" * 64,
        "runner_sha256": "r" * 64,
        "coordinator_sha256": coord_sha,
        "author": "test",
        "created": "2026-11-15",
        "statement": "M1-STAGE3-V4 execution authorized",
        "scope": {
            "outdir": str(v4.V4_OUTDIR / "execution"),
            "n_units": 10,
            "families": list(V4_FAMILIES),
            "no_v3_execution_rewrite": True,
            "known_limitations_acknowledged": True,
        },
    }
    rec.update(overrides)
    return rec


def test_v4_authorization_accepts_a_complete_record(tmp_path):
    p = tmp_path / "auth.json"
    p.write_text(json.dumps(_auth_record()))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert res["ok"], [c for c in res["checks"] if not c["ok"]]


def test_v4_authorization_refuses_a_v3_record(tmp_path):
    p = tmp_path / "auth.json"
    p.write_text(json.dumps(_auth_record(protocol_id="M1-STAGE3-V3")))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "protocol_id_is_v4" and not c["ok"] for c in res["checks"])


def test_v4_authorization_refuses_a_mismatched_runner_hash(tmp_path):
    p = tmp_path / "auth.json"
    p.write_text(json.dumps(_auth_record(runner_sha256="x" * 64)))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "runner_sha256_bound" and not c["ok"] for c in res["checks"])


def test_v4_authorization_refuses_a_mismatched_manifest_hash(tmp_path):
    p = tmp_path / "auth.json"
    p.write_text(json.dumps(_auth_record(manifest_sha256="x" * 64)))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "manifest_sha256_bound" and not c["ok"] for c in res["checks"])


def test_v4_authorization_refuses_the_wrong_outdir(tmp_path):
    p = tmp_path / "auth.json"
    rec = _auth_record()
    rec["scope"]["outdir"] = str(REPO / "results" / "m1_stage3_v3" / "execution")
    p.write_text(json.dumps(rec))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "scope_outdir_is_v4_execution" and not c["ok"]
               for c in res["checks"])


def test_v4_authorization_refuses_a_twenty_unit_scope(tmp_path):
    p = tmp_path / "auth.json"
    rec = _auth_record()
    rec["scope"]["n_units"] = 20
    p.write_text(json.dumps(rec))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "scope_ten_units_only" and not c["ok"] for c in res["checks"])


def test_v4_authorization_refuses_an_unacknowledged_limitation(tmp_path):
    p = tmp_path / "auth.json"
    rec = _auth_record()
    rec["scope"]["known_limitations_acknowledged"] = False
    p.write_text(json.dumps(rec))
    res = v4.verify_authorization_v4(p, "r" * 64, _fake_preflight(tmp_path),
                                     v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "scope_known_limitations_acknowledged" and not c["ok"]
               for c in res["checks"])


def test_v4_authorization_refuses_a_relative_path(tmp_path):
    res = v4.verify_authorization_v4(Path("auth.json"), "r" * 64,
                                     _fake_preflight(tmp_path), v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "path_is_absolute" and not c["ok"] for c in res["checks"])


def test_v4_authorization_refuses_a_missing_record(tmp_path):
    res = v4.verify_authorization_v4(tmp_path / "nope.json", "r" * 64,
                                     _fake_preflight(tmp_path), v4.V4_OUTDIR)
    assert not res["ok"]
    assert any(c["name"] == "record_exists" and not c["ok"] for c in res["checks"])


# --------------------------------------------------------------------------
# the runner must never re-enter the v3 package
# --------------------------------------------------------------------------
def test_v4_outdir_is_pinned_away_from_v3():
    assert v4.V4_OUTDIR.name == "m1_stage3_v4"
    assert "m1_stage3_v3" not in str(v4.V4_OUTDIR)


def test_v4_carried_forward_families_are_not_in_the_execution_families():
    assert not set(v4.V4_CARRY_FORWARD_FAMILIES) & set(v4.V4_FAMILIES)
    assert v4.V4_EXCLUDED_FAMILY not in v4.V4_FAMILIES
