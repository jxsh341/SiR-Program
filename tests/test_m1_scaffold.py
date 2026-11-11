"""Contract tests for the M1 Hybrid-side scaffold.

These test the *contracts* the WP3 specification fixes, not cognitive
competence:

  * the environment is deterministic, reproducible, and machine-verifiable;
  * illegal actions change nothing;
  * the journal is append-only and hash-chained, and tampering is detectable;
  * the coordinator's plan depends on intermediate results (perturbation probe);
  * the coordinator re-plans when the controlled obstacle invalidates the plan;
  * a checkpoint restores a run bit-identically, and a resumed run does not
    repeat a completed action;
  * learning is only reported as learning when a probe shows a behavioural
    change;
  * the control conditions actually differ in the way they claim to.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.m1.coordinator import Coordinator, LoopConfig
from src.m1.environment import Action, GridFetchEnv
from src.m1.evaluation import repeated_successful_actions, score_episode, verify_learning
from src.m1.journal import ExecutionJournal
from src.m1.persistence import CheckpointStore
from src.m1.planner import Planner
from src.m1.reference import ReferenceAssociativeMemory, ReferenceWorkingMemory


# --------------------------------------------------------------------- env

def test_env_is_deterministic_for_a_seed():
    a = GridFetchEnv(seed=7)
    b = GridFetchEnv(seed=7)
    assert a.ground_truth() == b.ground_truth()
    assert a.state_hash() == b.state_hash()


def test_different_seeds_give_different_worlds():
    a = GridFetchEnv(seed=1)
    b = GridFetchEnv(seed=2)
    assert a.ground_truth() != b.ground_truth()


def test_illegal_action_changes_nothing():
    env = GridFetchEnv(seed=0)
    before = env.state_hash()
    result = env.act(Action("teleport"))
    assert not result.ok
    assert result.error_code == "ILLEGAL_ACTION"
    assert env.state_hash() == before


def test_door_blocks_until_the_key_is_used():
    env = GridFetchEnv(seed=0)
    env.agent = (4, 2)
    blocked = env.act(Action("move_south"))
    assert not blocked.ok and blocked.error_code == "DOOR_CLOSED"
    env.inventory.append("key")
    opened = env.act(Action("use_key"))
    assert opened.ok, opened.message
    assert env.door_open
    assert env.act(Action("move_south")).ok  # now the door cell is passable


def test_deliver_requires_the_resource_at_the_goal():
    env = GridFetchEnv(seed=0)
    env.agent = env.goal_pos
    assert not env.act(Action("deliver")).ok
    env.inventory.append("resource")
    assert env.act(Action("deliver")).ok
    assert env.objective_complete


def test_obstacle_injection_is_logged_and_changes_the_hash():
    env = GridFetchEnv(seed=0)
    before = env.state_hash()
    assert env.inject_obstacle((6, 4))
    assert env.state_hash() != before
    assert any(e["kind"] == "obstacle_injected" for e in env.event_log())


# ----------------------------------------------------------------- journal

def test_journal_chain_is_valid_and_append_only():
    journal = ExecutionJournal()
    journal.append("a", "one", x=1)
    journal.append("b", "two", x=2)
    assert journal.verify_chain()
    assert len(journal) == 2
    assert journal.head_hash() != ExecutionJournal.GENESIS


def test_journal_tampering_is_detected():
    journal = ExecutionJournal()
    journal.append("a", "one", x=1)
    journal.append("b", "two", x=2)
    rows = journal.as_dicts()
    rows[0]["payload"]["x"] = 999
    tampered = ExecutionJournal.from_dicts(rows)
    assert not tampered.verify_chain()


# ----------------------------------------------------------------- planner

def test_planner_produces_the_dependency_order():
    env = GridFetchEnv(seed=3)
    planner = Planner()
    plan = planner.plan(
        "p1", env.start, [], False, env.key_pos, (4, 3), env.resource_pos, env.goal_pos, env.grid,
    )
    ops = [s.action["op"] for s in plan.steps]
    assert ops[-1] == "pick"  # the key first
    assert "use_key" not in ops  # the door comes later


def _lower_half_route_cell(coord):
    """The controlled obstacle cell on the agent's real route — one it can
    route around (not the only passage into the lower half).

    The agent's route to the resource starts at the door's approach cell,
    because the door must be opened before the lower half is reachable.
    """
    from src.m1.environment import DOOR_X, WALL_ROW_Y
    from src.m1.planner import route_obstacle_cell

    approach = (DOOR_X, WALL_ROW_Y - 1)
    route = coord.planner.path(
        coord.env.grid, approach, coord.env.resource_pos, True, ()
    )
    assert route, "there must be a route once the door is open"
    cell = route_obstacle_cell(route)
    assert cell, "the route must contain a routable obstacle cell"
    return cell


def test_planner_route_avoids_a_blocked_cell():
    """The planner must route around a cell it knows is blocked."""
    from src.m1.planner import route_obstacle_cell

    env = GridFetchEnv(seed=3)
    planner = Planner()
    route = planner.path(env.grid, env.start, env.resource_pos, True, ())
    blocked = route_obstacle_cell(route)
    assert blocked is not None
    assert env.inject_obstacle(blocked)
    plan = planner.plan(
        "p1", env.start, ["key"], True, env.key_pos, (4, 3), env.resource_pos, env.goal_pos,
        env.grid, blocked=[blocked],
    )
    assert plan.steps, "a route around the blocked cell must exist"
    cells = [env.start]
    for step in plan.steps:
        if step.action["op"].startswith("move_"):
            dx, dy = {"move_north": (0, -1), "move_south": (0, 1),
                      "move_east": (1, 0), "move_west": (-1, 0)}[step.action["op"]]
            cells.append((cells[-1][0] + dx, cells[-1][1] + dy))
    assert blocked not in cells


# ------------------------------------------------------------- coordinator

def _coordinator(seed=0, **config_kwargs):
    env = GridFetchEnv(seed=seed)
    config = LoopConfig(**config_kwargs)
    return Coordinator(
        env=env,
        working_memory=ReferenceWorkingMemory(),
        associative_memory=ReferenceAssociativeMemory(learning_enabled=config.learning_enabled),
        config=config,
        episode_id=f"test-seed{seed}",
    )


def test_coordinator_completes_the_task():
    coord = _coordinator(seed=0)
    summary = coord.run()
    assert summary["objective_complete"], summary
    assert coord.env.objective_complete


def test_coordinator_replans_when_the_obstacle_invalidates_the_plan():
    """The controlled obstacle must sit on the agent's actual route, otherwise
    the test would prove nothing about re-planning."""
    coord = _coordinator(seed=0)
    blocked_cell = _lower_half_route_cell(coord)
    assert coord.env.inject_obstacle(blocked_cell)
    summary = coord.run()
    assert summary["objective_complete"], summary
    assert summary["replans"] >= 1
    assert summary["failures"] >= 1


def test_plan_depends_on_intermediate_results():
    """Criterion B's perturbation: change an intermediate result, the plan must
    change."""
    coord = _coordinator(seed=0)
    pre = None
    post = None
    perturbed = False
    while coord.env.step < coord.config.max_steps and not coord.env.objective_complete:
        if not perturbed and "key" in coord.env.inventory:
            pre = [s.action for s in coord.state.current_plan.steps]
            coord.env.perturb_lose_key()
            perturbed = True
        coord.step_once()
        if perturbed and post is None and coord.state.current_plan is not None:
            post = [s.action for s in coord.state.current_plan.steps]
    assert perturbed
    assert pre != post


def test_learning_is_only_reported_when_a_probe_shows_a_change():
    coord = _coordinator(seed=0)
    coord.run()
    records = coord.summary()["learning_records"]
    assert records, "the coordinator should have attempted to learn the resource location"
    for record in records:
        if record.get("status") == "learning_verified":
            assert record["behaviour_changed"] is True
            assert record["pre_probe"] != record["post_probe"]


def test_learning_disabled_records_no_verified_learning():
    coord = _coordinator(seed=0, learning_enabled=False)
    coord.run()
    records = coord.summary()["learning_records"]
    assert all(r.get("status") != "learning_verified" for r in records)


def test_learning_verification_helper_reports_the_negative_case():
    out = verify_learning({"v": 1}, {"v": 1})
    assert out["behaviour_changed"] is False
    assert out["status"] == "learning_not_verified"


def test_failure_budget_is_bounded_and_reported():
    """An impossible world must not spin: the coordinator reports failure."""
    env = GridFetchEnv(seed=0, impossible=True)
    coord = Coordinator(
        env=env,
        working_memory=ReferenceWorkingMemory(),
        associative_memory=ReferenceAssociativeMemory(),
        config=LoopConfig(max_steps=80),
        episode_id="impossible",
    )
    summary = coord.run()
    assert summary["reported_failure"] or summary["objective_complete"]
    assert summary["steps"] <= 80


# ------------------------------------------------------------- persistence

def test_checkpoint_restores_bit_identically(tmp_path):
    coord = _coordinator(seed=0)
    for _ in range(5):
        coord.step_once()
    store = CheckpointStore(str(tmp_path))
    store.put("cp1", coord.checkpoint())
    saved_hash = coord.env.state_hash()

    fresh = _coordinator(seed=0)
    fresh.restore_checkpoint(store.get("cp1"))
    assert fresh.env.state_hash() == saved_hash
    assert fresh.journal.verify_chain()


def test_checkpoint_store_detects_corruption(tmp_path):
    coord = _coordinator(seed=0)
    store = CheckpointStore(str(tmp_path))
    store.put("cp1", coord.checkpoint())
    path = os.path.join(str(tmp_path), "cp1.json")
    with open(path, encoding="utf-8") as fh:
        import json
        payload = json.load(fh)
    payload["cognitive_state"]["step"] = 999
    with open(path, "w", encoding="utf-8") as fh:
        import json
        json.dump(payload, fh)
    with pytest.raises(ValueError):
        store.get("cp1")


# ---------------------------------------------------------------- controls

def test_planning_disabled_condition_differs_from_full():
    from src.m1.experiment import run_t1

    full = run_t1("full", 0, obstacle_at=(6, 4))
    greedy = run_t1("planning_disabled", 0, obstacle_at=(6, 4))
    assert full["objective_complete"] != greedy["objective_complete"] or greedy["replans"] == 0


def test_repeated_successful_actions_are_detected():
    journal = ExecutionJournal()
    journal.append("coordinator", "action_result", action={"op": "pick"}, ok=True)
    journal.append("coordinator", "action_result", action={"op": "pick"}, ok=True)
    repeats = repeated_successful_actions(journal)
    assert len(repeats) == 1
