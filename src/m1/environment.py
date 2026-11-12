"""M1-GRIDFETCH — the deterministic, machine-verifiable M1 environment.

Implements CTR-ENV-1 from `docs/SIR_M1_INTERFACE_CONTRACTS.md`.

Properties that the specification requires and that the tests enforce:

  * Fully observable ground truth for the evaluator (the agent does NOT see
    everything; the scorer does, and the scorer is a separate component).
  * A constrained action space; an illegal action changes nothing.
  * Explicit success and failure conditions.
  * Reproducible initial states: `reset(seed)` fully re-initialises.
  * Deterministic transition rules: the transition is a pure function of
    (state, action). There is no RNG during an episode.
  * Controlled obstacle / condition changes: `inject_obstacle` adds a wall
    cell and is recorded in the event log.
  * Independent scoring: the environment exposes `ground_truth()` and
    `state_hash()`; the scorer in `evaluation.py` reads only these.
  * Event logging: every action and every state change is logged.

The system must not be able to pass by generating plausible explanations:
`state_hash()` covers the world, not the agent's beliefs.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

GRID_W = 9
GRID_H = 7

# Interior wall row: the door is the only passage between the upper and lower
# halves, so "key -> door -> resource -> goal" is a genuine dependency chain.
WALL_ROW_Y = 3
DOOR_X = 4

WALL = "#"
FLOOR = "."
KEY = "K"
DOOR = "D"
RESOURCE = "R"
GOAL = "G"
AGENT = "A"

# Action space (8 ops). Movement is cardinal; `pick`, `use_key`, `deliver`,
# `sense`, `wait`, `report_failure` are the non-movement ops.
ACTIONS = (
    "move_north",
    "move_south",
    "move_east",
    "move_west",
    "pick",
    "use_key",
    "deliver",
    "sense",
    "wait",
    "report_failure",
)

MOVES = {
    "move_north": (0, -1),
    "move_south": (0, 1),
    "move_east": (1, 0),
    "move_west": (-1, 0),
}


@dataclass(frozen=True)
class Action:
    """An action request. `op` must be in `ACTIONS`."""

    op: str
    params: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"op": self.op, "params": dict(self.params)}


@dataclass(frozen=True)
class ActionResult:
    """The environment's answer to one action."""

    ok: bool
    message: str
    observation: "Observation"
    error_code: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "message": self.message,
            "error_code": self.error_code,
            "details": dict(self.details),
            "observation": self.observation.as_dict(),
        }


@dataclass(frozen=True)
class Observation:
    """What the agent sees.

    Deliberately *not* the ground truth: the agent does not see undiscovered
    obstacles, and in T2 it is not told where the resource is — it has to
    retrieve that from memory.
    """

    step: int
    position: Tuple[int, int]
    inventory: Tuple[str, ...]
    door_open: bool
    known_blocked: Tuple[Tuple[int, int], ...]
    objective: Dict[str, Any]
    message: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "position": list(self.position),
            "inventory": list(self.inventory),
            "door_open": self.door_open,
            "known_blocked": [list(c) for c in self.known_blocked],
            "objective": self.objective,
            "message": self.message,
        }


class GridFetchEnv:
    """The M1 environment.

    Layout (fixed walls, seeded item positions):

        upper half: agent start, key
        wall row y=3 with a single door at x=4
        lower half: resource, goal

    The agent starts in the upper half without the key; the door is closed; the
    resource and goal are in the lower half. A correct run therefore *must*
    perform dependent steps in order.
    """

    def __init__(self, seed: int = 0, impossible: bool = False, reveal_resource_location: bool = True,
                 canonical_resource_location: Optional[str] = None):
        self.seed = int(seed)
        self.impossible = bool(impossible)
        self.reveal_resource_location = bool(reveal_resource_location)
        #: Stage 3 Gate 2 v2 protocol: place the resource at the CANONICAL cell
        #: of this location id, so that a cue-retrieved location id resolves
        #: to an exact actionable cell. None -> the v1 behaviour (seeded random
        #: lower-half placement) is unchanged.
        self.canonical_resource_location = canonical_resource_location
        self._rng = random.Random(self.seed)
        self.events: List[Dict[str, Any]] = []
        self.reset(self.seed)

    # ------------------------------------------------------------------ setup

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        """Fully re-initialise the world. Returns the ground truth."""
        if seed is not None:
            self.seed = int(seed)
        self._rng = random.Random(self.seed)
        self.step = 0
        self.grid = [[WALL for _ in range(GRID_W)] for _ in range(GRID_H)]
        for y in range(1, GRID_H - 1):
            for x in range(1, GRID_W - 1):
                self.grid[y][x] = FLOOR
        for x in range(1, GRID_W - 1):
            self.grid[WALL_ROW_Y][x] = WALL
        self.grid[WALL_ROW_Y][DOOR_X] = DOOR

        upper = [(x, y) for y in range(1, WALL_ROW_Y) for x in range(1, GRID_W - 1)]
        lower = [(x, y) for y in range(WALL_ROW_Y + 1, GRID_H - 1) for x in range(1, GRID_W - 1)]
        self.start = (1, 1)
        self.key_pos = self._rng.choice(upper)
        if self.canonical_resource_location:
            # Stage 3 Gate 2 v2: the resource sits at the canonical cell of a
            # fixed location id, so a cue-retrieved location id resolves to an
            # exact actionable cell (see location_mapping.CANONICAL_CELLS).
            from . import location_mapping as lm
            self.resource_pos = lm.canonical_cell_for_location(self.canonical_resource_location)
        else:
            self.resource_pos = self._rng.choice(lower)
        self.goal_pos = self._rng.choice([c for c in lower if c != self.resource_pos])
        if self.impossible:
            # Seal the resource in a pocket no path can reach, so no plan can
            # succeed: the coordinator must detect this and report failure.
            pocket = (2, GRID_H - 2)
            self.resource_pos = pocket
            self.grid[pocket[1]][pocket[0]] = RESOURCE
            sealed = {pocket, (1, pocket[1]), (3, pocket[1]), (pocket[0], pocket[1] - 1)}
            for neighbour in ((1, pocket[1]), (3, pocket[1]), (pocket[0], pocket[1] - 1)):
                self.grid[neighbour[1]][neighbour[0]] = WALL
            # The goal must not land on a sealing wall: placing it there would
            # unseal the pocket and make the "impossible" task solvable (this
            # actually happened for seed 2 before the fix).
            self.goal_pos = self._rng.choice([c for c in lower if c not in sealed])
            self.grid[self.goal_pos[1]][self.goal_pos[0]] = GOAL

        self.grid[self.key_pos[1]][self.key_pos[0]] = KEY
        self.grid[self.resource_pos[1]][self.resource_pos[0]] = RESOURCE
        self.grid[self.goal_pos[1]][self.goal_pos[0]] = GOAL

        self.agent = self.start
        self.inventory: List[str] = []
        self.last_pick_item: Optional[str] = None
        self.obstacle_cells: List[Tuple[int, int]] = []
        self.door_open = False
        self.objective_complete = False
        self.reported_failure = False
        self.known_blocked: List[Tuple[int, int]] = []
        self.events = []
        self._log("reset", seed=self.seed)
        return self.ground_truth()

    def _log(self, kind: str, **payload: Any) -> None:
        self.events.append({"step": self.step, "kind": kind, **payload})
    # ------------------------------------------------------------- perception

    def objective(self, reveal_resource_location: bool = True) -> Dict[str, Any]:
        """The structured objective handed to the coordinator."""
        obj: Dict[str, Any] = {
            "kind": "resource_acquisition",
            "acquire_key": {"id": "key", "at": list(self.key_pos)},
            "open_door": {"id": "door", "at": [DOOR_X, WALL_ROW_Y], "key": "key"},
            "acquire_resource": {"id": "resource", "at": list(self.resource_pos)},
            "deliver": {"item": "resource", "to": list(self.goal_pos)},
        }
        if not reveal_resource_location:
            obj["acquire_resource"] = {"id": "resource", "at": None}
        return obj

    def observe(self, message: str = "") -> Observation:
        return Observation(
            step=self.step,
            position=self.agent,
            inventory=tuple(self.inventory),
            door_open=self.door_open,
            known_blocked=tuple(self.known_blocked),
            objective=self.objective(reveal_resource_location=self.reveal_resource_location),
            message=message,
        )

    # ---------------------------------------------------------------- actions

    def act(self, action: Action) -> ActionResult:
        """Apply one action. An illegal action changes nothing."""
        if action.op not in ACTIONS:
            return self._error("ILLEGAL_ACTION", f"unknown op {action.op!r}")
        self.step += 1
        if action.op in MOVES:
            return self._move(action.op)
        if action.op == "pick":
            return self._pick()
        if action.op == "use_key":
            return self._use_key()
        if action.op == "deliver":
            return self._deliver()
        if action.op == "sense":
            self._log("sense", position=list(self.agent))
            return self._ok(f"sensed at {self.agent}")
        if action.op == "wait":
            self._log("wait")
            return self._ok("waited")
        # report_failure
        self.reported_failure = True
        self._log("report_failure", position=list(self.agent))
        return self._ok("failure reported")

    def _move(self, op: str) -> ActionResult:
        dx, dy = MOVES[op]
        x, y = self.agent
        nx, ny = x + dx, y + dy
        if not (0 <= nx < GRID_W and 0 <= ny < GRID_H):
            return self._error("OUT_OF_BOUNDS", f"{op} leaves the grid", {"attempted": [nx, ny]})
        cell = self.grid[ny][nx]
        if cell == WALL:
            return self._error("BLOCKED", f"{op} hit a wall at {(nx, ny)}", {"attempted": [nx, ny]})
        if cell == DOOR and not self.door_open:
            return self._error("DOOR_CLOSED", f"{op} hit a closed door at {(nx, ny)}", {"attempted": [nx, ny]})
        self.agent = (nx, ny)
        self._log("move", op=op, to=[nx, ny])
        return self._ok(f"moved to {(nx, ny)}")

    def _pick(self) -> ActionResult:
        cell = self.grid[self.agent[1]][self.agent[0]]
        if cell == KEY:
            self.inventory.append("key")
            self.grid[self.agent[1]][self.agent[0]] = FLOOR
            self.last_pick_item = "key"
            self._log("pick", item="key", position=list(self.agent))
            return self._ok("picked up the key")
        if cell == RESOURCE:
            self.inventory.append("resource")
            self.grid[self.agent[1]][self.agent[0]] = FLOOR
            self.last_pick_item = "resource"
            self._log("pick", item="resource", position=list(self.agent))
            return self._ok("picked up the resource")
        return self._error("NOTHING_TO_PICK", "no item at this cell")

    def _use_key(self) -> ActionResult:
        # The key is used from a cell adjacent to the door: the closed door
        # cell itself is impassable, so the agent never stands inside it.
        door = (DOOR_X, WALL_ROW_Y)
        if abs(self.agent[0] - door[0]) + abs(self.agent[1] - door[1]) != 1:
            return self._error("NOT_AT_DOOR", "not adjacent to the door")
        if "key" not in self.inventory:
            return self._error("NO_KEY", "the key is required")
        if self.door_open:
            return self._error("DOOR_ALREADY_OPEN", "the door is already open")
        self.inventory.remove("key")
        self.door_open = True
        self.grid[WALL_ROW_Y][DOOR_X] = FLOOR
        self._log("use_key", at=[DOOR_X, WALL_ROW_Y])
        return self._ok("opened the door")

    def _deliver(self) -> ActionResult:
        if self.agent != self.goal_pos:
            return self._error("NOT_AT_GOAL", "not standing at the goal")
        if "resource" not in self.inventory:
            return self._error("NOTHING_TO_DELIVER", "the resource is required")
        self.objective_complete = True
        self._log("deliver", item="resource", at=list(self.goal_pos))
        return self._ok("delivered the resource")

    def _ok(self, message: str) -> ActionResult:
        return ActionResult(ok=True, message=message, observation=self.observe(message))

    def _error(self, code: str, message: str, details: Optional[Dict[str, Any]] = None) -> ActionResult:
        self._log("error", code=code, message=message)
        return ActionResult(
            ok=False,
            message=message,
            observation=self.observe(message),
            error_code=code,
            details=dict(details or {}),
        )

    # ------------------------------------------------------- controlled change

    def inject_obstacle(self, cell: Tuple[int, int]) -> bool:
        """Add a wall at `cell` (the controlled obstacle). Records the change.

        The obstacle is NOT visible to the agent until it tries to move into
        it: `known_grid()` still shows that cell as floor, and the agent
        discovers the blockage by hitting it. This is what makes the
        evaluation -> planning feedback loop real.
        """
        x, y = cell
        if not (0 < x < GRID_W - 1 and 0 < y < GRID_H - 1):
            return False
        if self.grid[y][x] != FLOOR:
            return False
        self.grid[y][x] = WALL
        self.obstacle_cells.append((x, y))
        self._log("obstacle_injected", at=[x, y])
        return True

    def known_grid(self) -> List[List[str]]:
        """The map as the agent knows it: static walls and the door, but NOT
        undiscovered obstacles."""
        grid = [list(row) for row in self.grid]
        for x, y in self.obstacle_cells:
            if grid[y][x] == WALL:
                grid[y][x] = FLOOR
        return grid

    def perturb_lose_key(self) -> bool:
        """Remove the key from the inventory (the wrong-assumption probe)."""
        if "key" not in self.inventory:
            return False
        self.inventory.remove("key")
        self._log("perturbation", perturbation="lose_key", position=list(self.agent))
        return True

    def reveal_blocked(self, cell: Tuple[int, int]) -> None:
        """Record that the agent has discovered `cell` is impassable."""
        if cell not in self.known_blocked:
            self.known_blocked.append(cell)

    # -------------------------------------------------------------- ground truth

    def ground_truth(self) -> Dict[str, Any]:
        """The full world state — what the evaluator sees."""
        return {
            "seed": self.seed,
            "step": self.step,
            "grid": ["".join(row) for row in self.grid],
            "agent": list(self.agent),
            "inventory": list(self.inventory),
            "last_pick_item": self.last_pick_item,
            "door_open": self.door_open,
            "objective_complete": self.objective_complete,
            "reported_failure": self.reported_failure,
            "key_pos": list(self.key_pos),
            "resource_pos": list(self.resource_pos),
            "goal_pos": list(self.goal_pos),
            "start": list(self.start),
            "impossible": self.impossible,
            "reveal_resource_location": self.reveal_resource_location,
            "obstacle_cells": [list(c) for c in self.obstacle_cells],
        }

    def state_hash(self) -> str:
        """A verifiable snapshot of the world (not of the agent's beliefs)."""
        payload = json.dumps(self.ground_truth(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def event_log(self) -> List[Dict[str, Any]]:
        return list(self.events)

    # -------------------------------------------------- persistence (snapshots)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "ground_truth": self.ground_truth(),
            "known_blocked": [list(c) for c in self.known_blocked],
            "events": list(self.events),
        }

    def restore(self, snapshot: Dict[str, Any]) -> None:
        gt = snapshot["ground_truth"]
        self.seed = int(gt["seed"])
        self.step = int(gt["step"])
        self.grid = [list(row) for row in gt["grid"]]
        self.agent = tuple(gt["agent"])
        self.inventory = list(gt["inventory"])
        self.last_pick_item = gt.get("last_pick_item")
        self.door_open = bool(gt["door_open"])
        self.objective_complete = bool(gt["objective_complete"])
        self.reported_failure = bool(gt["reported_failure"])
        self.key_pos = tuple(gt["key_pos"])
        self.resource_pos = tuple(gt["resource_pos"])
        self.goal_pos = tuple(gt["goal_pos"])
        self.start = tuple(gt["start"])
        self.impossible = bool(gt["impossible"])
        self.reveal_resource_location = bool(gt.get("reveal_resource_location", True))
        self.obstacle_cells = [tuple(c) for c in gt.get("obstacle_cells", [])]
        self.known_blocked = [tuple(c) for c in snapshot.get("known_blocked", [])]
        self.events = list(snapshot.get("events", []))
