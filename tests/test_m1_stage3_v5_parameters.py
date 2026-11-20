"""V5 — the frozen-parameter enforcement tests.

The owner's condition before freezing: the runner MUST reject missing or
different parameter values rather than silently falling back to defaults.

These tests are substrate-free: they never load the ALS or Icarus, never
acquire, and never run an episode.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v5_parameters import (  # noqa: E402
    FROZEN_PARAMETERS,
    FROZEN_READBACK,
    ParameterMismatch,
    require_frozen_parameters,
)


def test_frozen_values_are_the_approved_ones():
    assert FROZEN_PARAMETERS["readback_delay"] == 6
    assert FROZEN_PARAMETERS["r_sense"] == 1
    assert FROZEN_PARAMETERS["recovery_step_budget"] == 40


def test_frozen_readback_is_the_g3_selection():
    assert FROZEN_READBACK["candidate"] == "C5"
    assert FROZEN_READBACK["config"] == "CFG-TRAINED"
    assert FROZEN_READBACK["delay"] == 6


def test_exact_match_is_accepted():
    out = require_frozen_parameters(dict(FROZEN_PARAMETERS))
    assert out == dict(FROZEN_PARAMETERS)


def test_missing_parameter_is_rejected():
    supplied = dict(FROZEN_PARAMETERS)
    del supplied["readback_delay"]
    with pytest.raises(ParameterMismatch) as exc:
        require_frozen_parameters(supplied)
    assert "readback_delay" in str(exc.value)
    assert "MISSING" in str(exc.value)


def test_different_value_is_rejected():
    for name in FROZEN_PARAMETERS:
        supplied = dict(FROZEN_PARAMETERS)
        supplied[name] = int(FROZEN_PARAMETERS[name]) + 1
        with pytest.raises(ParameterMismatch) as exc:
            require_frozen_parameters(supplied)
        assert name in str(exc.value)
        assert "frozen" in str(exc.value)


def test_empty_supply_is_rejected():
    with pytest.raises(ParameterMismatch):
        require_frozen_parameters({})


def test_none_value_is_rejected():
    supplied = dict(FROZEN_PARAMETERS)
    supplied["r_sense"] = None
    with pytest.raises(ParameterMismatch):
        require_frozen_parameters(supplied)


def test_non_integer_is_rejected():
    supplied = dict(FROZEN_PARAMETERS)
    supplied["recovery_step_budget"] = "forty"
    with pytest.raises(ParameterMismatch):
        require_frozen_parameters(supplied)


def test_runner_fails_closed_on_mismatched_parameters():
    """The runner itself must refuse, not fall back."""
    from src.m1.stage3_matrix_v5 import run_arm_unit_v5
    unit = {"unit_id": "e2e-md-seed900", "t2_env_seed": 900, "als_seed": 42}
    plan = {"task": {"interrupt_after": 6}}
    with pytest.raises(ParameterMismatch):
        run_arm_unit_v5(unit, plan, "e2e-md", als_readback=None,
                        r_sense=99, recovery_step_budget=40,
                        parameters={**FROZEN_PARAMETERS, "r_sense": 99})


def test_runner_fails_closed_on_missing_parameters():
    from src.m1.stage3_matrix_v5 import run_arm_unit_v5
    unit = {"unit_id": "e2e-md-seed900", "t2_env_seed": 900, "als_seed": 42}
    plan = {"task": {"interrupt_after": 6}}
    with pytest.raises(ParameterMismatch):
        run_arm_unit_v5(unit, plan, "e2e-md", als_readback=None,
                        r_sense=1, recovery_step_budget=40,
                        parameters={"r_sense": 1, "recovery_step_budget": 40})
