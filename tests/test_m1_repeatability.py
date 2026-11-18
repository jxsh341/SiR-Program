"""Tests for the M1 repeatability harness.

The harness is the instrument that turns "one successful run" into a
repeatability estimate. These tests pin the properties that make that estimate
honest:

  * the seed band is DISJOINT from the Icarus protocol's own seed base and
    from the G2/G3 VAL seed space -- a repeatability harness that consumed an
    experimental seed would contaminate the experiment it runs alongside;
  * the seed axis genuinely VARIES the seed base, so the runs are independent
    rather than replays;
  * the location axis covers all four characterized ICA-M01-1 locations;
  * the aggregation reports a failure rate with an interval, and an interval
    that is honest about a small number of runs -- an all-success grid must
    NOT be reported as reliability;
  * a run that RAISES is counted as a failure, not silently dropped.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import (LOCATIONS, SEED_BAND_EXCLUSIONS,
                                       SEED_BAND_START, SEED_BAND_STEP,
                                       aggregate, build_grid, seed_base_for)


# --------------------------------------------------------------- seed band
def test_seed_band_is_disjoint_from_the_icarus_protocol_and_g2g3():
    """The harness must not consume a seed that an experiment owns."""
    icarus_base = SEED_BAND_EXCLUSIONS["icarus_protocol_base"]
    g2g3_max = SEED_BAND_EXCLUSIONS["g2g3_val_seed_max"]
    demo_base = SEED_BAND_EXCLUSIONS["m1_demo_base"]

    for index in range(64):
        seed = seed_base_for(index)
        assert seed > icarus_base, f"seed {seed} collides with the Icarus protocol"
        assert seed > g2g3_max, f"seed {seed} collides with the G2/G3 VAL space"
        assert seed != demo_base, f"seed {seed} collides with the M1 demo"


def test_seed_band_step_keeps_configurations_distinct():
    """Two configurations must never share a seed base."""
    seeds = [seed_base_for(i) for i in range(32)]
    assert len(set(seeds)) == len(seeds)
    assert SEED_BAND_STEP > 0


def test_seed_band_start_is_above_every_exclusion():
    assert SEED_BAND_START > SEED_BAND_EXCLUSIONS["icarus_protocol_base"]
    assert SEED_BAND_START > SEED_BAND_EXCLUSIONS["g2g3_val_seed_max"]
    assert SEED_BAND_START > SEED_BAND_EXCLUSIONS["m1_demo_base"]


# ------------------------------------------------------------------- grid
def test_seed_grid_varies_the_seed_base():
    """The seed axis must actually vary the seed -- otherwise the runs are
    replays of one another and the 'repeatability' estimate is vacuous."""
    configs = build_grid("seeds", 4)
    seeds = [c["seed_base"] for c in configs]
    assert len(set(seeds)) == 4
    assert all(c["cue"] == "L_A" for c in configs)


def test_location_grid_covers_all_four_characterized_locations():
    configs = build_grid("locations", 2)
    assert [c["cue"] for c in configs] == LOCATIONS
    assert len(LOCATIONS) == 4


def test_both_grid_is_the_cross_product():
    configs = build_grid("both", 3)
    assert len(configs) == 3 + len(LOCATIONS)
    assert len({c["seed_base"] for c in configs}) == len(configs)


def test_per_run_artefact_names_carry_the_substrate():
    """A synthetic run and a real run of the SAME configuration must not
    overwrite each other's artefact. The substrate is part of the filename."""
    import re
    src = (ROOT / "scripts" / "m1_repeatability.py").read_text(encoding="utf-8")
    # every per-run write must interpolate the substrate
    writes = re.findall(r"OUT_DIR / f\"([^\"]*)\"", src)
    assert writes, "no per-run artefact writes found"
    for w in writes:
        assert "args.substrate" in w, f"artefact name does not carry the substrate: {w}"


# ------------------------------------------------------------- aggregation
def _run(statuses, error=None, readout=None):
    return {"capability_status": statuses, "error": error, "readout_hz": readout}


def test_aggregate_counts_demonstrations_and_exercises():
    runs = [
        _run({"a": "DEMONSTRATED", "b": "NOT DEMONSTRATED"}),
        _run({"a": "DEMONSTRATED", "b": "DEMONSTRATED"}),
    ]
    agg = aggregate(runs)
    assert agg["per_capability"]["a"]["demonstrated"] == 2
    assert agg["per_capability"]["a"]["exercised"] == 2
    assert agg["per_capability"]["b"]["demonstrated"] == 1
    assert agg["per_capability"]["b"]["exercised"] == 2


def test_an_all_success_grid_is_NOT_reported_as_reliability():
    """6/6 is 'no failure observed', not 'reliable'. The interval must say so."""
    runs = [_run({"a": "DEMONSTRATED"}) for _ in range(6)]
    agg = aggregate(runs)
    cap = agg["per_capability"]["a"]
    assert cap["demonstrated"] == 6
    assert cap["success_rate"] == 1.0
    lo, hi = cap["wilson_95"]
    assert hi == 1.0
    assert lo < 0.9, "the lower bound must not imply reliability at n=6"
    assert "not the same as reliability" in agg["interpretation"]


def test_wilson_interval_brackets_the_observed_rate():
    runs = [_run({"a": "DEMONSTRATED" if i < 3 else "NOT DEMONSTRATED"})
            for i in range(10)]
    agg = aggregate(runs)
    cap = agg["per_capability"]["a"]
    lo, hi = cap["wilson_95"]
    assert lo <= cap["success_rate"] <= hi
    assert 0.0 <= lo and hi <= 1.0


def test_a_raising_run_is_counted_as_a_failure_not_dropped():
    """A configuration that ERRORS is a failure of that configuration. It
    must not vanish from the denominator."""
    runs = [
        _run({"a": "DEMONSTRATED"}),
        _run({}, error="RuntimeError: substrate blew up"),
    ]
    agg = aggregate(runs)
    assert agg["n_failed_runs"] == 1
    assert agg["n_runs"] == 2


def test_readout_summary_reports_the_min_and_max():
    runs = [_run({"a": "DEMONSTRATED"}, readout=80.0),
            _run({"a": "DEMONSTRATED"}, readout=83.0),
            _run({"a": "DEMONSTRATED"}, readout=None)]
    agg = aggregate(runs)
    assert agg["readout_hz"]["n"] == 2
    assert agg["readout_hz"]["min"] == 80.0
    assert agg["readout_hz"]["max"] == 83.0


def test_aggregate_handles_an_empty_grid_without_dividing_by_zero():
    agg = aggregate([])
    assert agg["n_runs"] == 0
    assert agg["per_capability"] == {}
