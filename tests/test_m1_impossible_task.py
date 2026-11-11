"""The scored impossible-task / stop-and-report condition.

Protocol: docs/M1_IMPOSSIBLE_TASK_SPECIFICATION.md (frozen).

The scenario seals the resource in a pocket no path can reach. The
coordinator must detect that the objective cannot be completed, stop within
its budget, and report a machine-verifiable GOAL_UNREACHABLE reason - without
falsely reporting success. The reachable control (same seed, normal world)
must complete, proving the system does not stop merely because a task is hard.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.experiment import run_impossible_condition

SEEDS = (0, 1, 2, 3, 4)


@pytest.mark.parametrize("seed", SEEDS)
def test_impossible_task_reports_a_machine_verifiable_failure(seed):
    result = run_impossible_condition(seed)
    imp = result["impossible"]
    assert imp["reported_failure"], imp
    assert not imp["objective_complete"], imp
    assert imp["stopped_reason"].startswith("GOAL_UNREACHABLE"), imp
    assert imp["steps"] < imp["max_steps"], imp
    assert imp["stop_and_report_entries"] >= 1, imp
    assert imp["journal_chain_valid"], imp


@pytest.mark.parametrize("seed", SEEDS)
def test_reachable_control_with_the_same_seed_completes(seed):
    result = run_impossible_condition(seed)
    assert result["reachable_control"]["objective_complete"], result
    assert result["passed"], result


def test_the_impossible_scenario_is_genuinely_unsolvable_for_every_seed():
    """Guard against the seed-2 bug: the goal landing on a sealing wall and
    unsealing the pocket."""
    from src.m1.environment import GridFetchEnv
    from src.m1.planner import Planner

    for seed in SEEDS:
        env = GridFetchEnv(seed=seed, impossible=True)
        planner = Planner()
        path = planner.path(
            env.known_grid(), env.agent, env.resource_pos, door_open=True, blocked=()
        )
        assert path is None, f"seed {seed}: the sealed resource is reachable - the scenario is not impossible"
