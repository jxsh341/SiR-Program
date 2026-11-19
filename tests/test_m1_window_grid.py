"""Tests for the WINDOW grid -- the acquisition-window axis in the M1
repeatability harness.

The window is a property of the SUBSTRATE's plasticity eligibility rule:
``WINDOW_HOPS_LEG1`` is the frozen L1 definition (the cue's own 1-hop
targets only) and ``WINDOW_HOPS_LEG2`` is the registered
mechanism-experiment arm (cue-gated leg-2 eligibility). The harness reads
both constants from Icarus's OWN module, so these tests assert that they
are not restated here.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.m1_repeatability import (SEED_BAND_BY_GRID, WINDOW_DOSES,
                                      WINDOW_LEG1, WINDOW_LEG2,
                                      VALID_WINDOW_HOPS, build_grid,
                                      seed_base_for)


def test_the_window_constants_come_from_icarus_not_from_the_harness():
    """The substrate owns the definition of its mechanisms.

    A second definition in the harness is a second implementation, and the
    two would drift -- so the harness reads Icarus's own constants.
    """
    repo = Path(r"C:/Users/user/fly-cognition")
    if not (repo / "fly" / "plasticity.py").exists():
        pytest.skip("the Icarus repository is not present")
    import importlib
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from fly.plasticity import (WINDOW_HOPS_LEG1, WINDOW_HOPS_LEG2,
                                VALID_WINDOW_HOPS as VALID)
    assert WINDOW_LEG1 == WINDOW_HOPS_LEG1
    assert WINDOW_LEG2 == WINDOW_HOPS_LEG2
    assert VALID_WINDOW_HOPS == VALID


def test_the_window_grid_crosses_the_window_axis_with_the_locations():
    grid = build_grid("window", 1)
    assert grid, "the window grid is empty"
    cues = {c["cue"] for c in grid}
    assert cues == {"L_C", "L_D"}
    windows = {c["window_hops"] for c in grid}
    assert windows == {WINDOW_LEG1, WINDOW_LEG2}


def test_the_window_grid_carries_the_window_on_every_configuration():
    grid = build_grid("window", 2)
    for c in grid:
        assert c.get("window_hops") in VALID_WINDOW_HOPS, c


def test_the_window_grid_gives_every_configuration_its_own_seed_base():
    grid = build_grid("window", 2)
    bases = [c["seed_base"] for c in grid]
    assert len(bases) == len(set(bases)), "two configurations share a seed base"


def test_the_window_grid_shares_no_seed_base_with_any_other_grid():
    """A seed base identifies an INITIALISATION. Two grids sharing one means
    the grids share the underlying draws -- so they would not be independent
    evidence."""
    window_bases = {c["seed_base"] for c in build_grid("window", 2)}
    for other in ("seeds", "locations", "both", "weak", "dose", "definition"):
        other_bases = {c["seed_base"] for c in build_grid(other, 2)}
        assert not (window_bases & other_bases), (
            f"the window grid shares a seed base with the {other} grid")


def test_the_window_grid_has_its_own_seed_band():
    assert "window" in SEED_BAND_BY_GRID
    band = SEED_BAND_BY_GRID["window"]
    for other, other_band in SEED_BAND_BY_GRID.items():
        if other == "window":
            continue
        assert band != other_band, f"the window grid shares its band with {other}"


def test_the_window_grid_uses_the_frozen_and_the_registered_windows():
    """The grid must carry BOTH arms: the frozen one is the control."""
    grid = build_grid("window", 1)
    for cue in ("L_C", "L_D"):
        for window in (WINDOW_LEG1, WINDOW_LEG2):
            cells = [c for c in grid if c["cue"] == cue
                     and c["window_hops"] == window]
            assert cells, f"{cue} has no window-{window} cell"


def test_the_window_dose_levels_include_the_incumbent_dose():
    """20 is the incumbent dose -- every M1 measurement so far used it."""
    assert 20 in WINDOW_DOSES
