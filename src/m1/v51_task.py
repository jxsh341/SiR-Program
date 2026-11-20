"""V5.1 — the memory-dependent task environment.

Implements the leak-closure requirements INT-V5-01 .. INT-V5-07 from
``docs/M1_STAGE3_V5_STATE_INTERFACE_SPEC.md``.

WHY THIS EXISTS (verified 2026-11-15 against the frozen source):
  * ``GridFetchEnv.objective()`` publishes ``acquire_key.at`` and
    ``deliver.to`` unconditionally, and ``acquire_resource.at`` only when
    ``reveal_resource_location`` is True;
  * ``GridFetchEnv.known_grid()`` returns the TRUE grid with only
    undiscovered *obstacles* masked -- so the ``"R"`` (resource) tile is
    visible to the planner at all times, before the resource is ever
    encountered.

Together those mean a coordinator with NO working memory can solve the task
by reading ``"R"`` out of ``known_grid()``.  That is why V4's "integrated"
arm was observationally identical to its Icarus-only arm: the arm had no
power to detect a memory contribution even if one existed.

This module changes WHAT THE COGNITIVE SYSTEM CAN OBSERVE.  The scorer's
view (``ground_truth``, ``state_hash``, ``snapshot``) is inherited unchanged.

The frozen ``src/m1/environment.py`` is NOT modified: ``V51TaskEnv`` is a
subclass, so the v3 and v4 frozen manifests keep their pins intact.
"""

from __future__ import annotations

import hashlib
import json
import random
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .environment import (
    DOOR,
    DOOR_X,
    FLOOR,
    GRID_H,
    GRID_W,
    KEY,
    RESOURCE,
    WALL,
    WALL_ROW_Y,
    Action,
    ActionResult,
    GridFetchEnv,
    Observation,
)

Cell = Tuple[int, int]

#: The symbol used in the belief map for a cell the agent has never observed.
UNKNOWN = "?"


class V51TaskEnv(GridFetchEnv):
    """GridFetch with the hidden-resource leak closed.

    New behaviour relative to the frozen ``GridFetchEnv``:

    * ``known_grid()`` returns a BELIEF map (INT-V5-01) -- walls and the door
      are structural and always visible; item tiles appear only at cells the
      agent has actually observed.
    * ``sense`` reveals the agent's local neighbourhood (INT-V5-02).
    * ``objective()`` publishes dependency structure without coordinates
      (INT-V5-03).
    * ``perturb_lose_key()`` returns the KEY tile to the world (INT-V5-05).
    * ``perturb_forget_location()`` invalidates the agent's belief about the
      resource cell while leaving the world unchanged (INT-V5-06).
    * A recovery step budget bounds the post-perturbation recovery window
      (INT-V5-07).
    """

    def __init__(
        self,
        seed: int = 0,
        impossible: bool = False,
        reveal_resource_location: bool = False,
        canonical_resource_location: Optional[str] = None,
        r_sense: int = 1,
        recovery_step_budget: int = 40,
        publish_goal: bool = True,
    ):
        self.r_sense = int(r_sense)
        self.recovery_step_budget = int(recovery_step_budget)
        #: The goal is a CONSTRAINT of the task (where to deliver), not the
        #: learned content.  It is published; the resource location is not.
        self.publish_goal = bool(publish_goal)
        #: Cells the agent has observed (visited or sensed).
        self._observed: Set[Cell] = set()
        #: Observed content per cell.
        self._observed_content: Dict[Cell, str] = {}
        #: Cells whose content the P1-memory perturbation invalidated.
        self._forgotten: Set[Cell] = set()
        #: D3 -- after the P1-memory perturbation the resource's LOCATION is
        #: WITHHELD: its cell no longer reads as the resource to the agent.
        #: The world (and the scorer) are unchanged -- the resource is still
        #: at its true cell and is still pickable there -- but the agent can
        #: no longer PERCEIVE where it is.  The ALS read-back is then the only
        #: channel that can supply the location.
        #:
        #: WHY THIS IS REQUIRED: with only the BELIEF invalidated, the agent
        #: stands within one cell of the resource when the perturbation fires
        #: (it sensed it there), so a single further ``sense`` action
        #: re-discovers the location in ONE step.  Gate G2 measured this
        #: directly: the memoryless run COMPLETED 8/8, i.e. the task was not
        #: memory-dependent at all.  The design's own premise (V5 §3.3/§4.4)
        #: is that "recovery now REQUIRES the memory read-back"; withholding
        #: the location is what makes that premise true.  The owner's
        #: instruction is the same: "subsequently retrieve that information
        #: when the location is withheld".
        self._resource_hidden: bool = False
        #: Recovery bookkeeping.
        self._recovery_started_at: Optional[int] = None
        self._recovery_budget_exhausted = False
        super().__init__(
            seed=seed,
            impossible=impossible,
            reveal_resource_location=reveal_resource_location,
            canonical_resource_location=canonical_resource_location,
        )

    # ------------------------------------------------------------------ setup

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        out = super().reset(seed)
        self._observed = set()
        self._observed_content = {}
        self._forgotten = set()
        self._resource_hidden = False
        self._recovery_started_at = None
        self._recovery_budget_exhausted = False
        self._observe_cell(self.agent)
        return out

    # ------------------------------------------------------------- perception

    def _observe_cell(self, cell: Cell) -> None:
        """Record what the agent legitimately sees at ``cell``.

        Standing on a cell reveals its content.  This is the permitted
        discovery interaction (INT-V5-04): the agent learns the resource's
        location by physically reaching it, not by being told.
        """
        x, y = cell
        if not (0 <= x < GRID_W and 0 <= y < GRID_H):
            return
        content = self.grid[y][x]
        self._observed.add(cell)
        # A cell that has been emptied (a picked-up item) reads as floor.
        if self._resource_hidden and content == RESOURCE:
            # D3 -- the location is WITHHELD: the cell reads as floor.
            content = FLOOR
        self._observed_content[cell] = content
        if cell in self._forgotten:
            # Re-observing restores the belief -- this is what makes the
            # P1-memory perturbation a RECOVERY problem rather than a
            # permanent one.
            self._forgotten.discard(cell)

    def _neighbourhood(self, cell: Cell, radius: int) -> List[Cell]:
        x, y = cell
        out: List[Cell] = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                nx, ny = x + dx, y + dy
                if 0 <= nx < GRID_W and 0 <= ny < GRID_H:
                    out.append((nx, ny))
        return out

    def known_grid(self) -> List[List[str]]:
        """INT-V5-01 -- the map as the AGENT knows it.

        The frozen implementation returns the true grid with only
        undiscovered obstacles masked, which exposes the ``"R"`` tile
        globally.  V5 returns a BELIEF map: structural walls and the door are
        always visible; item tiles appear only where the agent has observed
        them; everything else is UNKNOWN.

        Invariant enforced by gate G1: the ``"R"`` symbol appears only at
        observed cells.
        """
        grid = [[UNKNOWN for _ in range(GRID_W)] for _ in range(GRID_H)]
        for y in range(GRID_H):
            for x in range(GRID_W):
                cell = (x, y)
                true_content = self.grid[y][x]
                if true_content == WALL:
                    grid[y][x] = WALL
                elif true_content == DOOR:
                    grid[y][x] = DOOR
                elif cell in self._observed and cell not in self._forgotten:
                    grid[y][x] = self._observed_content.get(cell, FLOOR)
                else:
                    grid[y][x] = UNKNOWN
        return grid

    def objective(self, reveal_resource_location: bool = True) -> Dict[str, Any]:
        """INT-V5-03 -- goals and constraints, NOT hidden coordinates.

        The RESOURCE location is the one piece of learned content, and it is
        always withheld: ``acquire_resource.at`` is ``None`` regardless of
        the argument.  The key position, the door position and the goal
        position are TASK CONSTRAINTS (where the key is, which door to open,
        where to deliver) -- they are part of the task specification, not
        something the agent had to learn, and withholding them would make the
        task unsolvable rather than memory-dependent.

        The scorer reads the true coordinates from ``ground_truth()``.
        """
        obj: Dict[str, Any] = {
            "kind": "resource_acquisition",
            "acquire_key": {"id": "key", "at": list(self.key_pos)},
            "open_door": {"id": "door", "at": [DOOR_X, WALL_ROW_Y], "key": "key"},
            "acquire_resource": {"id": "resource", "at": None},
            "deliver": {"item": "resource", "to": list(self.goal_pos) if self.publish_goal else None},
        }
        return obj

    def observe(self, message: str = "") -> Observation:
        """Observation carries the belief map, never the world.

        The frozen ``Observation`` has no map field, so V5's belief map is
        exposed through ``known_grid()`` (which the planner already consults)
        and the observed neighbourhood is returned in the ``sense`` result.
        """
        self._observe_cell(self.agent)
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
        result = super().act(action)
        # Standing on a cell reveals it (INT-V5-04).
        self._observe_cell(self.agent)
        if action.op == "sense":
            revealed = self._sense()
            return ActionResult(
                ok=result.ok,
                message=result.message,
                observation=result.observation,
                error_code=result.error_code,
                details={"observed": [[c[0], c[1]] for c in revealed]},
            )
        if self._recovery_started_at is not None and not self._recovery_budget_exhausted:
            if self.step - self._recovery_started_at >= self.recovery_step_budget:
                self._recovery_budget_exhausted = True
                self.reported_failure = True
                self._log("error", code="RECOVERY_BUDGET_EXHAUSTED",
                          message="recovery step budget exhausted")
                return ActionResult(
                    ok=False,
                    message="recovery step budget exhausted",
                    observation=self.observe("recovery budget exhausted"),
                    error_code="RECOVERY_BUDGET_EXHAUSTED",
                    details={"budget": self.recovery_step_budget,
                             "started_at": self._recovery_started_at},
                )
        return result

    def _sense(self) -> List[Cell]:
        """INT-V5-02 -- sensing reveals the local neighbourhood."""
        cells = self._neighbourhood(self.agent, self.r_sense)
        for c in cells:
            self._observe_cell(c)
        return cells

    # ------------------------------------------------------- controlled change

    def perturb_lose_key(self) -> bool:
        """INT-V5-05 -- the recoverable wrong-assumption probe.

        The frozen implementation removes the key from the inventory and
        never returns it to the world: after it fires, the key exists
        NOWHERE and the task is unsatisfiable by ANY policy (verified
        2026-11-15 -- reachable-action enumeration gives
        ``pick -> NOTHING_TO_PICK`` forever).

        V5 returns the KEY tile to the world at its recorded position, so the
        task stays satisfiable and recovery is possible.  Read-only probe
        (2026-11-15): the V4 primary arm goes 1/5 -> 5/5 complete with this
        change, and the perturbation still fires in 4/5 seeds -- genuine
        recovery, not a bypass.
        """
        if "key" not in self.inventory:
            return False
        self.inventory.remove("key")
        self.grid[self.key_pos[1]][self.key_pos[0]] = KEY
        self._observed.add(self.key_pos)
        self._observed_content[self.key_pos] = KEY
        self._log("perturbation", perturbation="lose_key",
                  position=list(self.agent), recoverable=True)
        return True

    def perturb_forget_location(self) -> bool:
        """INT-V5-06 -- invalidate the agent's BELIEF about the resource cell.

        The world is unchanged: the resource is still at its true cell and is
        still pickable.  Only the agent's belief is invalidated, so recovery
        requires either a memory read-back or re-sensing within the bounded
        recovery budget.
        """
        cell = self.resource_pos
        self._forgotten.add(cell)
        self._observed.discard(cell)
        self._observed_content.pop(cell, None)
        # D3 -- the location is WITHHELD from every perceptual channel: the
        # agent can no longer re-sense where the resource is.  The world is
        # unchanged (the resource is still at its true cell and is still
        # pickable there); only the agent's ACCESS to the location is
        # removed.  The ALS read-back is now the only channel.
        self._resource_hidden = True
        self._recovery_started_at = self.step
        self._recovery_budget_exhausted = False
        self._log("perturbation", perturbation="forget_location",
                  position=list(self.agent), recoverable=True)
        return True

    # -------------------------------------------------------------- ground truth

    def ground_truth(self) -> Dict[str, Any]:
        """The scorer's view -- UNCHANGED from the frozen environment.

        V5 adds the belief bookkeeping so a checkpoint round-trips it, but
        the scorer-visible fields are byte-compatible with the frozen
        ``ground_truth()``.
        """
        gt = super().ground_truth()
        gt["v5_observed"] = [[c[0], c[1]] for c in sorted(self._observed)]
        gt["v5_forgotten"] = [[c[0], c[1]] for c in sorted(self._forgotten)]
        gt["v5_recovery_started_at"] = self._recovery_started_at
        return gt

    def snapshot(self) -> Dict[str, Any]:
        snap = super().snapshot()
        snap["v5_observed"] = [[c[0], c[1]] for c in sorted(self._observed)]
        snap["v5_observed_content"] = {f"{c[0]},{c[1]}": v for c, v in sorted(self._observed_content.items())}
        snap["v5_forgotten"] = [[c[0], c[1]] for c in sorted(self._forgotten)]
        snap["v5_resource_hidden"] = bool(self._resource_hidden)
        snap["v5_recovery_started_at"] = self._recovery_started_at
        snap["v5_recovery_budget_exhausted"] = self._recovery_budget_exhausted
        snap["v5_r_sense"] = self.r_sense
        snap["v5_recovery_step_budget"] = self.recovery_step_budget
        snap["v5_publish_goal"] = self.publish_goal
        return snap

    def restore(self, snapshot: Dict[str, Any]) -> None:
        super().restore(snapshot)
        self._observed = {tuple(c) for c in snapshot.get("v5_observed", [])}
        self._observed_content = {
            (int(k.split(",")[0]), int(k.split(",")[1])): v
            for k, v in snapshot.get("v5_observed_content", {}).items()
        }
        self._forgotten = {tuple(c) for c in snapshot.get("v5_forgotten", [])}
        self._resource_hidden = bool(snapshot.get("v5_resource_hidden", False))
        self._recovery_started_at = snapshot.get("v5_recovery_started_at")
        self._recovery_budget_exhausted = bool(snapshot.get("v5_recovery_budget_exhausted", False))
        self.r_sense = int(snapshot.get("v5_r_sense", self.r_sense))
        self.recovery_step_budget = int(snapshot.get("v5_recovery_step_budget", self.recovery_step_budget))
        self.publish_goal = bool(snapshot.get("v5_publish_goal", self.publish_goal))

    # ------------------------------------------------------------------ helpers

    def belief_contains_resource(self) -> bool:
        """Whether the agent currently believes it knows where the resource is."""
        if self._resource_hidden:
            return False
        return self.resource_pos in self._observed and self.resource_pos not in self._forgotten

    def belief_resource_cell(self) -> Optional[Cell]:
        return self.resource_pos if self.belief_contains_resource() else None

    def leak_audit(self) -> Dict[str, Any]:
        """INT-V5-04 / gate G1 -- enumerate what the cognitive system can see.

        Returns the objective actually published, the belief map, and the
        observed set, so a gate can assert that no hidden coordinate is
        reachable.
        """
        kg = self.known_grid()
        resource_in_belief = any(
            kg[y][x] == RESOURCE for y in range(GRID_H) for x in range(GRID_W)
        )
        return {
            "objective": self.objective(),
            "known_grid": ["".join(row) for row in kg],
            "resource_visible_in_belief": resource_in_belief,
            "resource_observed": self.belief_contains_resource(),
            "observed_count": len(self._observed),
            "forgotten": [[c[0], c[1]] for c in sorted(self._forgotten)],
        }
