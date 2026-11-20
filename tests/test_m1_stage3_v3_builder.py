"""V3 builder + scope-enforcement tests (synthetic inputs; no frozen-package dependency).

Covers the three execution-refusal blockers:
  B1  the v2 plan builder cannot build a v3 plan (v3 has its own)
  B2  the v2 unit builder would emit 93 units incl. A/D families (v3 emits exactly 30)
  B3  the v3 allocation schema is explicit (rep-level keys are out of scope)

NO experiment, NO real-substrate acquisition.
"""
import json
from pathlib import Path

import pytest

from src.m1 import stage3_matrix_v2 as v2

FAMS = sorted(v2.V3_UNIT_FAMILIES)
ENV_SEEDS = [200, 201, 202, 203, 204]


def _prereg(families=None):
    fams = families if families is not None else [{"family": f} for f in FAMS]
    return {
        "protocol_id": "M1-STAGE3-V3", "protocol_version": "3.0.0",
        "location_mapping": {"acquired_location": [2, 2],
                             "acquisition": {"n_trials": 1, "duration_ms": 1},
                             "retrieval_threshold_hz": 41.5, "readout_body_id": 10331},
        "unit_families": fams,
    }


def _seeds(carried=None, families=None):
    fams = families or FAMS
    alloc = {
        "env_seeds": list(ENV_SEEDS),
        "t2_env_seeds": [300, 301, 302, 303, 304],
        "als_torch_seeds": [600000, 600001, 600002, 600003, 600004],
        "retrieval_probe_seeds": [4400000, 4400001, 4400002, 4400003, 4400004],
        "wrongcue_probe_seeds": [4500000, 4500001, 4500002, 4500003, 4500004],
        "task_unit_acquisition_bases": [
            {"env_seed": s, "seed_base": 4100800 + s, "trial_seeds": [4100800 + s]} for s in ENV_SEEDS],
        "task_unit_blanks": [{"env_seed": s, "seeds": [4700000 + s]} for s in ENV_SEEDS],
    }
    ids = carried if carried is not None else [f"{f}-seed{s}" for f in fams for s in ENV_SEEDS]
    return {"stage3_allocations": alloc, "carried_units": ids}


# ---- B1 -------------------------------------------------------------------

def test_build_plan_v3_does_not_require_rep_level_allocations():
    plan = v2.build_plan_v3(_prereg(), _seeds())
    assert plan["protocol_id"] == "M1-STAGE3-V3"
    assert plan["task"]["families"] == FAMS
    assert plan["task"]["env_seeds"] == ENV_SEEDS
    assert plan["task"]["als_seeds"] and plan["task"]["probe_seeds"] and plan["task"]["wrong_seeds"]
    for rep_key in ("rep_probe_seeds", "rep_wrongcue_seeds", "retention_blank_reps",
                    "icarus_acquisition_reps"):
        assert rep_key not in plan["task"]


def test_build_plan_v3_fails_closed_on_missing_allocation():
    seeds = _seeds()
    del seeds["stage3_allocations"]["als_torch_seeds"]
    with pytest.raises(ValueError, match="missing required allocations"):
        v2.build_plan_v3(_prereg(), seeds)


def test_v2_builder_still_cannot_build_a_v3_plan():
    """B1 evidence: the v2 builder cannot consume the v3 package (why v3 needed its own)."""
    seeds = _seeds()
    with pytest.raises(KeyError):
        v2.build_plan_v2(_prereg(), seeds)


# ---- B2 -------------------------------------------------------------------

def test_build_units_v3_constructs_exactly_30_authorized_units():
    units = v2.build_units_v3(_prereg(), _seeds())
    assert len(units) == 30
    assert sorted(u["unit_id"] for u in units) == sorted(_seeds()["carried_units"])
    assert {u["family"] for u in units} == set(FAMS)
    assert all(u["kind"] == "task" for u in units)


def test_build_units_v3_rejects_missing_unit():
    carried = [u for u in _seeds()["carried_units"] if u != "e2e-seed203"]
    with pytest.raises(ValueError, match="missing="):
        v2.build_units_v3(_prereg(), _seeds(carried=carried))


def test_build_units_v3_rejects_extra_unit():
    carried = list(_seeds()["carried_units"]) + ["e2e-seed205"]
    with pytest.raises(ValueError, match="extra="):
        v2.build_units_v3(_prereg(), _seeds(carried=carried))


def test_build_units_v3_rejects_ad_family_reintroduction():
    families = [{"family": f} for f in FAMS] + [{"family": "learning-disabled"}]
    carried = [f"{f['family']}-seed{s}" for f in families for s in ENV_SEEDS]
    with pytest.raises(ValueError, match="excluded families"):
        v2.build_units_v3(_prereg(families), _seeds(carried=carried, families=[f["family"] for f in families]))


def test_build_units_v3_rejects_bc_family_reintroduction():
    families = [{"family": f} for f in FAMS] + [{"family": "obstacle"}]
    carried = [f"{f['family']}-seed{s}" for f in families for s in ENV_SEEDS]
    with pytest.raises(ValueError, match="excluded families"):
        v2.build_units_v3(_prereg(families), _seeds(carried=carried, families=[f["family"] for f in families]))


def test_build_units_v3_rejects_wrong_family_set():
    families = [{"family": f} for f in FAMS if f != "e2e-stateless"]
    with pytest.raises(ValueError, match="unit families must be exactly"):
        v2.build_units_v3(_prereg(families), _seeds(families=[f["family"] for f in families]))


def test_excluded_family_blocklist_covers_ad_bc_and_controls():
    for fam in ("acq-rep", "t1t2", "t1t2-shuffled-cue", "t1t2-memory-disabled",
                "t1t2-observation-only", "learning-disabled", "planning-disabled",
                "random-policy", "impossible", "chain", "perturbation", "obstacle"):
        assert fam in v2.V3_EXCLUDED_FAMILIES
    assert not (v2.V3_UNIT_FAMILIES & v2.V3_EXCLUDED_FAMILIES)


# ---- B3 -------------------------------------------------------------------

def test_v3_allocation_schema_is_explicit():
    required = set(v2.V3_REQUIRED_ALLOCATIONS)
    assert required == {"env_seeds", "t2_env_seeds", "als_torch_seeds",
                        "retrieval_probe_seeds", "wrongcue_probe_seeds",
                        "task_unit_acquisition_bases", "task_unit_blanks"}
    assert not (required & {"rep_probe_seeds", "rep_wrongcue_seeds",
                             "retention_blank_reps", "icarus_acquisition_reps"})


# ---- execution wiring + E gate -------------------------------------------

def test_v3_execution_uses_the_scope_checked_unit_list():
    src = Path(v2.__file__).read_text()
    assert 'plan.get("units") or build_units_v2(plan)' in src, \
        "the executor must consume the v3 scope-checked unit list"
    assert "build_units_v3(pf[\"prereg\"], pf[\"seeds\"])" in src, \
        "the v3 path must build its units through build_units_v3"


def test_v3_scope_checks_exist_in_preflight():
    src = Path(v2.__file__).read_text()
    for name in ("constructed_units_equal_carried_units", "no_excluded_families_in_v3_plan",
                 "no_ad_or_control_units", "v3_unit_count_30", "v3_units_constructible"):
        assert name in src, f"preflight must enforce {name}"


def test_e_gate_exclusion_and_subflag_persistence_present():
    src = Path(v2.__file__).read_text()
    assert '"recovery_not_established"' in src and 'return "EXCLUDED", out' in src, \
        "an unrecoverable twin must be EXCLUDED, never a pass"
    assert "rc2.update(child)" in src, "resume-child sub-flags must be persisted"


def test_v3_unit_families_include_e_and_e2e_only():
    units = v2.build_units_v3(_prereg(), _seeds())
    fams = sorted({u["family"] for u in units})
    assert fams == ["e2e", "e2e-als-only", "e2e-icarus-only", "e2e-stateless",
                    "restart-from-scratch", "resume-twin"]
    assert len([u for u in units if u["family"] == "resume-twin"]) == 5
    assert len([u for u in units if u["family"] == "restart-from-scratch"]) == 5
    assert "resume-twin-seed200" in {u["unit_id"] for u in units}
