"""The coordinator's planner — explicit, dependent-step, deterministic.

OD-4 in `docs/SIR_M1_OPEN_DECISIONS.md`: for M1 the reasoning/planning stage is
an **explicit dependent-step processor over the environment's transition
model**, because neither ALS nor Icarus demonstrates multi-step reasoning
(WP1 §B22 ABSENT; WP2 §B5 ABSENT). This is a coordinator-owned capability and
is labelled as such; it is not a claim that either subsystem can reason.

The planner is a BFS over passable cells plus a small dependency layer:

  * to open the door you need the key, and to carry the key you must reach it;
  * the resource is only reachable once the door is open;
  * the goal is only meaningful once the resource is in hand.

A plan is a list of concrete actions. If the world changes (the controlled
obstacle), the planner is re-run and the plan is revised — that is the
evaluation -> planning feedback loop, bounded by `max_replans`.
"""

from __future__ import annotations

from collections import deque
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .environment import DOOR_X, FLOOR, GRID_H, GRID_W, WALL_ROW_Y, Action
from .state import Plan, PlanStep

Cell = Tuple[int, int]


def route_obstacle_cell(route: Sequence[Cell]) -> Optional[Cell]:
    """Pick the controlled-obstacle cell on a route.

    It must be a cell the agent can route AROUND. The cell immediately below
    the door — (DOOR_X, WALL_ROW_Y + 1) — is the only passage into the lower
    half, so blocking that one would seal the region rather than invalidate a
    plan. That case is a different experiment (an impossible task), which the
    environment supports separately.
    """
    passage = (DOOR_X, WALL_ROW_Y + 1)
    for cell in route:
        if cell[1] >= WALL_ROW_Y + 1 and cell != passage:
            return cell
    return None

# How the planner names the dependency it is currently satisfying.
GOAL_KEY = "key"
GOAL_DOOR = "door"
GOAL_RESOURCE = "resource"
GOAL_DELIVER = "deliver"


class Planner:
    """Deterministic planner over the grid world."""

    def __init__(self, max_replans: int = 3):
        self.max_replans = max_replans

    # ------------------------------------------------------------- geometry

    def passable(self, grid: List[List[str]], cell: Cell, door_open: bool) -> bool:
        x, y = cell
        if not (0 <= x < GRID_W and 0 <= y < GRID_H):
            return False
        c = grid[y][x]
        if c == "#":
            return False
        if c == "D" and not door_open:
            return False
        return True

    def door_approach_cells(self, door_pos: Cell) -> List[Cell]:
        """Cells adjacent to the door — the key is used from one of them."""
        x, y = door_pos
        return [(x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)]

    def _neighbours(self, cell: Cell) -> List[Cell]:
        x, y = cell
        return [(x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)]

    def path(
        self,
        grid: List[List[str]],
        start: Cell,
        goal: Cell,
        door_open: bool,
        blocked: Sequence[Cell] = (),
    ) -> Optional[List[Cell]]:
        """Shortest path (BFS, deterministic tie-break) or None."""
        blocked_set = {(int(a), int(b)) for a, b in blocked}
        if start == goal:
            return [start]
        seen = {start}
        queue = deque([(start, [start])])
        while queue:
            cell, path = queue.popleft()
            for nxt in self._neighbours(cell):
                if nxt in seen or nxt in blocked_set:
                    continue
                if not self.passable(grid, nxt, door_open):
                    continue
                new_path = path + [nxt]
                if nxt == goal:
                    return new_path
                seen.add(nxt)
                queue.append((nxt, new_path))
        return None

    def _move_actions(self, path: Sequence[Cell]) -> List[Action]:
        actions: List[Action] = []
        for a, b in zip(path, path[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            op = {(0, -1): "move_north", (0, 1): "move_south", (1, 0): "move_east", (-1, 0): "move_west"}[(dx, dy)]
            actions.append(Action(op=op))
        return actions

    # --------------------------------------------------------------- planning

    def current_goal(
        self,
        position: Cell,
        inventory: Sequence[str],
        door_open: bool,
        resource_pos: Optional[Cell],
        goal_pos: Cell,
    ) -> str:
        """Which dependency is next? This is the explicit dependency order."""
        if "key" not in inventory and not door_open:
            return GOAL_KEY
        if not door_open:
            return GOAL_DOOR
        if "resource" not in inventory and resource_pos is not None:
            return GOAL_RESOURCE
        return GOAL_DELIVER

    def plan(
        self,
        plan_id: str,
        position: Cell,
        inventory: Sequence[str],
        door_open: bool,
        key_pos: Cell,
        door_pos: Cell,
        resource_pos: Optional[Cell],
        goal_pos: Cell,
        grid: List[List[str]],
        blocked: Sequence[Cell] = (),
        revision: int = 0,
    ) -> Plan:
        """Produce a concrete plan of actions for the current situation."""
        goal = self.current_goal(position, inventory, door_open, resource_pos, goal_pos)
        steps: List[PlanStep] = []
        idx = 0

        def add(action: Action, pre: Sequence[str] = (), eff: Sequence[str] = ()) -> None:
            nonlocal idx
            steps.append(
                PlanStep(
                    step_id=f"s{idx:02d}",
                    action=action.as_dict(),
                    preconditions=list(pre),
                    effects=list(eff),
                )
            )
            idx += 1

        if goal == GOAL_KEY:
            path = self.path(grid, position, key_pos, door_open, blocked)
            if path is None:
                return Plan(plan_id=plan_id, steps=[], revision=revision)
            for action in self._move_actions(path):
                add(action, eff=["moved"])
            add(Action("pick"), pre=["at key"], eff=["key held"])

        elif goal == GOAL_DOOR:
            # The closed door cell is impassable: approach it from a neighbour.
            approach = None
            for candidate in self.door_approach_cells(door_pos):
                if candidate == position:
                    approach = candidate
                    break
                path = self.path(grid, position, candidate, door_open, blocked)
                if path:
                    approach = candidate
                    for action in self._move_actions(path):
                        add(action, eff=["moved"])
                    break
            if approach is None:
                return Plan(plan_id=plan_id, steps=[], revision=revision)
            add(Action("use_key"), pre=["adjacent to door", "key held"], eff=["door open"])

        elif goal == GOAL_RESOURCE:
            if resource_pos is None:
                return Plan(plan_id=plan_id, steps=[], revision=revision)
            path = self.path(grid, position, resource_pos, door_open, blocked)
            if path is None:
                return Plan(plan_id=plan_id, steps=[], revision=revision)
            for action in self._move_actions(path):
                add(action, eff=["moved"])
            add(Action("pick"), pre=["at resource"], eff=["resource held"])

        else:  # GOAL_DELIVER
            path = self.path(grid, position, goal_pos, door_open, blocked)
            if path is None:
                return Plan(plan_id=plan_id, steps=[], revision=revision)
            for action in self._move_actions(path):
                add(action, eff=["moved"])
            add(Action("deliver"), pre=["at goal", "resource held"], eff=["objective complete"])

        return Plan(plan_id=plan_id, steps=steps, revision=revision)
