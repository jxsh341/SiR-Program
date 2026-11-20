"""V5.1 -- the frozen parameters MUST be enforced (no silent fallback).

The V5 owner condition: the runner and the gate runner MUST receive all three
values explicitly and MUST refuse a missing or different value.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.v51_parameters import (  # noqa: E402
    FROZEN_CHECKPOINT,
    FROZEN_PARAMETERS,
    ParameterMismatch,
    require_frozen_parameters,
)


def test_frozen_values_are_the_owner_approved_ones():
    assert FROZEN_PARAMETERS["readback_delay"] == 6
    assert FROZEN_PARAMETERS["r_sense"] == 1
    assert FROZEN_PARAMETERS["recovery_step_budget"] == 40


def test_missing_parameter_is_refused():
    with pytest.raises(ParameterMismatch):
        require_frozen_parameters({"r_sense": 1, "recovery_step_budget": 40})


def test_different_parameter_is_refused():
    with pytest.raises(ParameterMismatch):
        require_frozen_parameters({"readback_delay": 5, "r_sense": 1,
                                   "recovery_step_budget": 40})


def test_correct_parameters_are_accepted():
    require_frozen_parameters(dict(FROZEN_PARAMETERS))


def test_checkpoint_is_hash_bound():
    assert FROZEN_CHECKPOINT["sha256"] == \
        "75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483"
    assert FROZEN_CHECKPOINT["node_feature_dim"] == 16
    assert FROZEN_CHECKPOINT["num_nodes"] == 100
