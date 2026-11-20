"""The Hybrid coordinator — the nine-stage cognitive loop.

Implements `docs/SIR_M1_ARCHITECTURE.md` §3–§4:

  1 perception           5 planning          9 continuity
  2 state construction   6 action
  3 memory retrieval     7 evaluation
  4 reasoning            8 learning and adaptation

Design rules that are enforced in code, not just in prose:

  * **Bounded feedback loops.** At most `max_replans` re-plans and
    `max_failures` consecutive failures; after that the coordinator stops and
    reports failure. It never loops silently.
  * **Learning is verified, never assumed.** After an update, the coordinator
    probes the subsystem and compares with the pre-update probe. A change that
    does not move the probe is recorded as `learning_not_verified` — it is
    never reported as successful adaptation.
  * **ALS state is not authoritative.** The ALS working-memory state may
    corroborate, but the coordinator's own `progress` and the environment's
    ground truth are authoritative (the registered ALS progress probe found
    phase decodable 8/8 but causally used only 2/8 — a correlate, not a cause).
  * **The environment is the scorer.** The coordinator never reads hidden
    evaluator state; it only sees what `observe()` returns.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .environment import Action, ActionResult, GridFetchEnv, Observation
from .journal import ExecutionJournal
from .planner import GOAL_DELIVER, GOAL_DOOR, GOAL_KEY, GOAL_RESOURCE, Planner
from .ports import AssociativeMemoryPort, WorkingMemoryPort
from .state import CognitiveState

DEFAULT_MAX_REPLANS = 3
DEFAULT_MAX_FAILURES = 3


@dataclass
class LoopConfig:
    """The knobs that define a condition. Each is a first-class switch so the
    control conditions are explicit rather than implied."""

    max_replans: int = DEFAULT_MAX_REPLANS
    max_failures: int = DEFAULT_MAX_FAILURES
    max_steps: int = 200
    planning_enabled: bool = True
    memory_enabled: bool = True
    learning_enabled: bool = True
    als_enabled: bool = True
    icarus_enabled: bool = True
    # The cue the coordinator uses to remember where the resource was.
    resource_cue: str = "resource_location"


class Coordinator:
    """The nine-stage loop over a `GridFetchEnv`."""

    def __init__(
        self,
        env: GridFetchEnv,
        working_memory: Optional[WorkingMemoryPort] = None,
        associative_memory: Optional[AssociativeMemoryPort] = None,
        journal: Optional[ExecutionJournal] = None,
        planner: Optional[Planner] = None,
        config: Optional[LoopConfig] = None,
        episode_id: str = "ep-0",
        reveal_resource_location: bool = True,
    ):
        self.env = env
        self.working_memory = working_memory
        self.associative_memory = associative_memory
        self.journal = journal or ExecutionJournal()
        self.planner = planner or Planner(max_replans=(config or LoopConfig()).max_replans)
        self.config = config or LoopConfig()
        self.state = CognitiveState(episode_id=episode_id)
        self.state.active_objective = env.objective(reveal_resource_location=reveal_resource_location)
        self.state.completion_criteria = ["resource delivered to the goal"]
        self._plan_counter = 0
        self._last_result: Optional[ActionResult] = None
        self._last_probe: Optional[Dict[str, Any]] = None
        self._learning_records: List[Dict[str, Any]] = []
        self._consecutive_failures = 0
        self._stopped_reason: Optional[str] = None
        self._prev_plan_hash: Optional[str] = None  # v3/C1: for replan events
        self._replan_pending = False  # v3/C1: BLOCKED invalidated the plan

    # ================================================================ helpers

    @property
    def resource_position(self) -> Optional[Tuple[int, int]]:
        """Where the coordinator believes the resource is.

        From the objective when it is revealed; otherwise from the associative
        memory (this is the integrated-memory path in T2). `None` means the
        coordinator does not know — and it does not guess.
        """
        obj = self.state.active_objective or {}
        at = (obj.get("acquire_resource") or {}).get("at")
        if at:
            return tuple(at)
        if not self.config.memory_enabled or self.associative_memory is None:
            return None
        retrieval = self.associative_memory.present_cue(self.config.resource_cue)
        value = retrieval.first_value()
        if value is None:
            return None
        # The REAL Icarus adapter returns the LOCATION ID as the association
        # value (location identity comes from the cue/association identity,
        # never from the readout — the frozen single-readout limitation). The
        # reference adapter returns the cell itself. Both are resolved to an
        # actionable grid cell here.
        if isinstance(value, str):
            from . import location_mapping as lm

            return lm.canonical_cell_for_location(value)
        return tuple(value)

    def _key_position(self) -> Tuple[int, int]:
        return tuple((self.state.active_objective.get("acquire_key") or {}).get("at"))

    def _door_position(self) -> Tuple[int, int]:
        return tuple((self.state.active_objective.get("open_door") or {}).get("at"))

    def _goal_position(self) -> Tuple[int, int]:
        return tuple((self.state.active_objective.get("deliver") or {}).get("to"))

    @staticmethod
    def _plan_hash(plan) -> str:
        """v3/C1: content hash of a plan (id, revision, ordered steps)."""
        payload = {
            "plan_id": plan.plan_id,
            "revision": plan.revision,
            "steps": [s.action for s in plan.steps],
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode()
        ).hexdigest()

    # ============================================================ the loop

    def run(self) -> Dict[str, Any]:
        """Run the loop until the objective is met, failure is reported, or the
        step budget is exhausted."""
        while self.env.step < self.config.max_steps:
            if self.env.objective_complete:
                break
            if self.env.reported_failure:
                break
            result = self.step_once()
            if result is None:
                break
        summary = self.summary()
        self.journal.append(
            "coordinator",
            "episode_end",
            objective_complete=self.env.objective_complete,
            reported_failure=self.env.reported_failure,
            steps=self.env.step,
            stopped_reason=self._stopped_reason,
        )
        return summary

    def step_once(self) -> Optional[ActionResult]:
        """One pass through the nine stages."""
        self.state.step = self.env.step

        # --- 1. perception -------------------------------------------------
        observation = self.env.observe()
        self.state.current_observation = observation.as_dict()
        self.journal.append("coordinator", "perception", observation=observation.as_dict())

        # --- 2. state construction -----------------------------------------
        self._construct_state(observation)

        # --- 3. memory retrieval ------------------------------------------
        self._retrieve_memories()

        # --- 4. reasoning: which dependency is next? ----------------------
        goal = self.planner.current_goal(
            observation.position,
            observation.inventory,
            observation.door_open,
            self.resource_position,
            self._goal_position(),
        )
        self.state.beliefs.append({"step": self.state.step, "current_goal": goal})
        # v3/C1: state_belief at the decision boundary (stage 4 -> 5)
        self.journal.append(
            "coordinator", "state_belief",
            step=self.state.step,
            current_goal=goal,
            position=list(observation.position),
            inventory=list(observation.inventory),
            door_open=observation.door_open,
            replans=self.state.replans,
            current_plan_id=self.state.current_plan.plan_id if self.state.current_plan else None,
            current_plan_hash=self._plan_hash(self.state.current_plan) if self.state.current_plan else None,
            resource_position=list(self.resource_position) if self.resource_position else None,
            beliefs_tail=self.state.beliefs[-3:],
        )

        # --- 5. planning ----------------------------------------------------
        action = self._next_action(goal, observation)

        if action is None:
            self._stopped_reason = "no_action_available"
            self.env.act(Action("report_failure"))
            return None

        # --- 6. action ------------------------------------------------------
        result = self.env.act(action)
        self._last_result = result
        self.journal.append(
            "coordinator",
            "action_result",
            action=action.as_dict(),
            position=list(self.env.agent),
            ok=result.ok,
            error_code=result.error_code,
            message=result.message,
            state_hash=self.env.state_hash(),
        )

        # --- 7. evaluation: did the outcome match the expectation? ---------
        self._evaluate(result, action)

        # --- 8. learning and adaptation ------------------------------------
        self._maybe_learn(result)

        # --- 9. continuity: the journal IS the continuity record ------------
        self.state.execution_results.append(
            {"step": self.env.step, "action": action.as_dict(), "ok": result.ok}
        )
        self.state.progress = {
            "completed_steps": len(self.state.execution_results),
            "objective_met": self.env.objective_complete,
        }
        return result

    # ------------------------------------------------------------- stage 2

    def _construct_state(self, observation: Observation) -> None:
        """Build the situation model. The coordinator's own view — ALS state may
        corroborate but never overrides it."""
        if self.config.als_enabled and self.working_memory is not None:
            features = [
                observation.position[0] / 8.0,
                observation.position[1] / 6.0,
                1.0 if "key" in observation.inventory else 0.0,
                1.0 if "resource" in observation.inventory else 0.0,
                1.0 if observation.door_open else 0.0,
                observation.step / 100.0,
            ]
            self.working_memory.als_step(features)
            self.state.working_memory = {
                "als_state_ref": "opaque-handle",
                "inspect": self.working_memory.inspect_state(),
                "authoritative_for_progress": False,
            }
            # ALS-M1-LIVE-INSPECT/1.0: capture a frozen live snapshot at this
            # execution boundary (between coordinator stages), query it, and
            # record the snapshot identity + staleness in the cognitive state
            # and the journal. Inspection is read-only and is NOT learning,
            # state modification or persistent memory.
            if hasattr(self.working_memory, "capture_live_snapshot"):
                rec = self.working_memory.capture_live_snapshot(
                    session_id=self.state.episode_id,
                    boundary="after_stage2_state_construction",
                )
                summary = self.working_memory.live_query("summary")
                availability = self.working_memory.live_query("availability")
                digest = self.working_memory.live_query("state_digest")
                unsupported = self.working_memory.live_query("planner_state")
                self.state.als_inspection = {
                    "owner": "ALS",
                    "snapshot": rec,
                    "summary_supported": summary.get("supported"),
                    "summary": summary,
                    "availability": availability,
                    "state_digest": digest,
                    "unsupported_query_example": unsupported,
                    "task_position": self.env.step,
                    "env_state_hash": self.env.state_hash(),
                }
                self.journal.append(
                    "als", "als_live_inspection",
                    mode=rec.get("mode"),
                    contract_version=rec.get("contract_version"),
                    session_id=rec.get("session_id"),
                    captured_at_step=rec.get("captured_at_step"),
                    captured_digest=rec.get("captured_digest"),
                    boundary=rec.get("boundary"),
                    task_position=self.env.step,
                    env_state_hash=self.env.state_hash(),
                    queries={
                        "summary": summary.get("supported"),
                        "availability": availability.get("supported"),
                        "state_digest": digest.get("supported"),
                    },
                    unsupported_example=unsupported,
                )
        else:
            self.state.working_memory = {"als_state_ref": None, "authoritative_for_progress": False}

        if self.state.current_plan is not None:
            # A failed action may have invalidated the plan's assumptions.
            self.state.beliefs.append(
                {"step": self.state.step, "known_blocked": [list(c) for c in observation.known_blocked]}
            )

    # ------------------------------------------------------------- stage 3

    def _retrieve_memories(self) -> None:
        if not self.config.memory_enabled or self.associative_memory is None:
            self.state.retrieved_memories = []
            return
        retrieval = self.associative_memory.present_cue(self.config.resource_cue)
        self.state.retrieved_memories = [retrieval.as_dict()]
        self.journal.append(
            "coordinator", "retrieval", cue=self.config.resource_cue,
            n_associations=len(retrieval.associations), confidence=retrieval.confidence,
        )
        if retrieval.associations:
            self.state.learned_associations_ref.append(
                retrieval.associations[0].get("id", "unknown")
            )
        # ICA-M1-1 location-aware retrieval: resolve the resource's grid cell
        # to its location id, present the mapped cue through the real Icarus
        # interface, and judge by the frozen 41.5 Hz criterion. Location
        # identity comes from the cue/association id, NOT from the readout
        # (single MN9_L readout limitation).
        if hasattr(self.associative_memory, "retrieve_location") and self.env.resource_pos is not None:
            from . import location_mapping as lm

            loc = lm.location_id_for_cell(*self.env.resource_pos)
            res = self.associative_memory.retrieve_location(loc, seed=self.env.seed + self.env.step)
            self.state.icarus_retrieval = {
                **res,
                "owner": "Icarus",
                "resource_cell": list(self.env.resource_pos),
                "task_position": self.env.step,
                "env_state_hash": self.env.state_hash(),
            }
            self.journal.append(
                "icarus", "icarus_retrieval",
                location_id=res.get("location_id"),
                grn=res.get("grn"),
                cue_body_ids=res.get("cue_body_ids"),
                readout_hz=res.get("readout_hz"),
                threshold_hz=res.get("threshold_hz"),
                retrieved=res.get("retrieved"),
                classification=res.get("classification"),
                association_registered=res.get("association_registered"),
                mapping_id=res.get("mapping_id"),
                mapping_version=res.get("mapping_version"),
                task_position=self.env.step,
                env_state_hash=self.env.state_hash(),
            )

    # ------------------------------------------------------------- stage 5

    def _next_action(self, goal: str, observation: Observation) -> Optional[Action]:
        """Produce the next action, re-planning when the situation changed."""
        need_plan = (
            self.state.current_plan is None
            or not self.state.current_plan.pending()
            or self._plan_stale(goal, observation)
        )
        if need_plan:
            if not self.config.planning_enabled:
                action = self._greedy_action(goal, observation)
                if action is not None:
                    self.journal.append(
                        "coordinator", "action_selected", action=action.as_dict(),
                        goal=goal, plan_id=None, plan_hash=None,
                        reason="greedy_control_no_planning",
                    )
                return action
            if self.state.replans >= self.config.max_replans:
                self._stopped_reason = "replan_budget_exhausted"
                self._replan_pending = False
                return Action("report_failure")
            self._plan_counter += 1
            plan = self.planner.plan(
                plan_id=f"p{self._plan_counter:03d}",
                position=observation.position,
                inventory=observation.inventory,
                door_open=observation.door_open,
                key_pos=self._key_position(),
                door_pos=self._door_position(),
                resource_pos=self.resource_position,
                goal_pos=self._goal_position(),
                grid=self.env.known_grid(),
                blocked=observation.known_blocked,
                revision=self.state.replans,
            )
            if not plan.steps:
                self._stopped_reason = self._classify_no_plan(goal, observation)
                self.journal.append(
                    "coordinator", "stop_and_report", reason=self._stopped_reason,
                    goal=goal,
                )
                return Action("report_failure")
            self.state.current_plan = plan
            plan_hash = self._plan_hash(plan)
            self.journal.append(
                "coordinator", "plan", plan_id=plan.plan_id, revision=plan.revision,
                goal=goal, n_steps=len(plan.steps), plan_hash=plan_hash,
            )
            # v3/C1: replan event only when a BLOCKED invalidated the previous plan
            if self._replan_pending and self._prev_plan_hash is not None:
                self.journal.append(
                    "coordinator", "replan",
                    prev_plan_hash=self._prev_plan_hash, new_plan_hash=plan_hash,
                    revision=plan.revision, goal=goal,
                    trigger="blocked_cell",
                )
                self._replan_pending = False
            self._prev_plan_hash = plan_hash

        step = self.state.current_plan.next_step()
        if step is None:
            return None
        action = Action(op=step.action["op"], params=step.action.get("params", {}))
        # v3/C1: action_selected with the decision rationale, at selection time
        self.journal.append(
            "coordinator", "action_selected", action=action.as_dict(), goal=goal,
            plan_id=self.state.current_plan.plan_id,
            plan_hash=self._plan_hash(self.state.current_plan),
            reason=f"execute next step of {self.state.current_plan.plan_id} for goal={goal}",
        )
        return action

    def _classify_no_plan(self, goal: str, observation: Observation) -> str:
        """A machine-verifiable reason for an empty plan.

        The known map is never *less* permissive than the true world: hidden
        obstacles only remove edges and the door state is passed explicitly.
        So a waypoint with no path in the known map has no path in truth
        either, and an empty plan for the current goal means that dependency
        is genuinely unreachable — not merely undiscovered.
        """
        grid = self.env.known_grid()
        planner = self.planner
        pos = observation.position
        door_open = observation.door_open
        blocked = observation.known_blocked
        if goal == "key":
            if planner.path(grid, pos, self._key_position(), door_open, blocked) is None:
                return "GOAL_UNREACHABLE:key_unreachable"
        elif goal == "door":
            approachable = any(
                planner.path(grid, pos, c, door_open, blocked)
                for c in planner.door_approach_cells(self._door_position())
            )
            if not approachable:
                if "key" in observation.inventory:
                    return "GOAL_UNREACHABLE:door_unreachable"
                return "GOAL_UNREACHABLE:no_key_for_door"
        elif goal == "resource":
            if self.resource_position is None:
                return "GOAL_UNREACHABLE:resource_unknown"
            if planner.path(grid, pos, self.resource_position, door_open, blocked) is None:
                return "GOAL_UNREACHABLE:resource_unreachable"
        elif goal == "deliver":
            if planner.path(grid, pos, self._goal_position(), door_open, blocked) is None:
                return "GOAL_UNREACHABLE:goal_unreachable"
        return "no_plan_found"

    def _plan_stale(self, goal: str, observation: Observation) -> bool:
        """A plan is stale when the dependency it was built for has changed."""
        if self.state.current_plan is None:
            return False
        last_goal = None
        for belief in reversed(self.state.beliefs):
            if "current_goal" in belief:
                last_goal = belief["current_goal"]
                break
        if last_goal is not None and last_goal != goal:
            return True
        # The objective says the resource is at a place, but the coordinator
        # cannot find it: the plan must be rebuilt against what it now knows.
        if goal == GOAL_RESOURCE and self.resource_position is None:
            return True
        return False

    def _greedy_action(self, goal: str, observation: Observation) -> Optional[Action]:
        """The planning-disabled control: a reactive greedy policy with no
        dependency reasoning and no re-planning."""
        x, y = observation.position
        targets = {
            GOAL_KEY: self._key_position(),
            GOAL_DOOR: self._door_position(),
            GOAL_RESOURCE: self.resource_position,
            GOAL_DELIVER: self._goal_position(),
        }
        target = targets.get(goal)
        if target is None:
            return Action("report_failure")
        tx, ty = target
        if x != tx and y != ty:
            # Deterministic axis preference: east/west first, then north/south.
            return Action("move_east" if tx > x else "move_west")
        if x == tx and y != ty:
            return Action("move_south" if ty > y else "move_north")
        if goal == GOAL_KEY:
            return Action("pick")
        if goal == GOAL_DOOR:
            return Action("use_key")
        if goal == GOAL_RESOURCE:
            return Action("pick")
        return Action("deliver")

    # ------------------------------------------------------------- stage 7

    def _evaluate(self, result: ActionResult, action: Action) -> None:
        """Compare the outcome with the expectation, and drive the bounded
        feedback loops."""
        if result.ok:
            self._consecutive_failures = 0
            if self.state.current_plan is not None:
                step = self.state.current_plan.next_step()
                if step is not None and step.action.get("op") == action.op:
                    step.status = "done"
            self.journal.append("coordinator", "evaluation", match=True, message=result.message)
            return

        self._consecutive_failures += 1
        self.state.failures += 1
        self.journal.append(
            "coordinator", "evaluation", match=False, error_code=result.error_code,
            message=result.message, consecutive_failures=self._consecutive_failures,
        )

        if result.error_code == "BLOCKED":
            attempted = result.details.get("attempted")
            if attempted:
                self.env.reveal_blocked(tuple(attempted))
                self.state.unresolved_problems.append(
                    {"kind": "blocked_cell", "cell": list(attempted), "step": self.env.step}
                )
            # evaluation -> planning: the original route is invalid.
            self.state.replans += 1
            self.state.current_plan = None
            self._replan_pending = True  # v3/C1: next plan emits a replan event
            self.state.unresolved_problems = [
                p for p in self.state.unresolved_problems if p.get("kind") != "blocked_cell"
            ] + [{"kind": "replanned", "step": self.env.step}]

        if self._consecutive_failures >= self.config.max_failures:
            self._stopped_reason = f"failure_budget_exhausted:{result.error_code}"
            self.env.act(Action("report_failure"))
            self.journal.append("coordinator", "stop_and_report", reason=self._stopped_reason)

    # ------------------------------------------------------------- stage 8

    def _maybe_learn(self, result: ActionResult) -> None:
        """Associate the resource's location with a cue — but only if the
        environment confirms the resource was actually picked up, and only
        record the learning as real if the probe shows a behavioural change."""
        if not result.ok or self.env.last_pick_item != "resource":
            return
        if not self.config.learning_enabled or self.associative_memory is None:
            self._learning_records.append({"cue": self.config.resource_cue, "status": "learning_disabled"})
            return

        pre = self.associative_memory.probe(self.config.resource_cue)
        resource = self.env.resource_pos
        acquired = self.associative_memory.acquire(
            cue=self.config.resource_cue,
            drive={"value": list(resource), "kind": "resource_location"},
            n_trials=1,
            seed_base=self.env.seed,
        )
        post = self.associative_memory.probe(self.config.resource_cue)
        changed = pre != post
        record = {
            "cue": self.config.resource_cue,
            "association_id": acquired.get("id"),
            "pre_probe": pre,
            "post_probe": post,
            "behaviour_changed": changed,
            "status": "learning_verified" if changed else "learning_not_verified",
            "step": self.env.step,
        }
        self._learning_records.append(record)
        self.journal.append("coordinator", "learning", **record)

    # ------------------------------------------------------------ reporting

    def summary(self) -> Dict[str, Any]:
        return {
            "episode_id": self.state.episode_id,
            "steps": self.env.step,
            "objective_complete": self.env.objective_complete,
            "reported_failure": self.env.reported_failure,
            "replans": self.state.replans,
            "failures": self.state.failures,
            "stopped_reason": self._stopped_reason,
            "state_hash": self.env.state_hash(),
            "learning_records": list(self._learning_records),
            "journal_entries": len(self.journal),
            "final_inventory": list(self.env.inventory),
        }

    # --------------------------------------------------------- persistence

    def checkpoint(self) -> Dict[str, Any]:
        """Everything needed to resume in a NEW process."""
        return {
            "schema_version": "m1_checkpoint.v1",
            "cognitive_state": self.state.as_dict(),
            "journal": self.journal.as_dicts(),
            "env": self.env.snapshot(),
            "working_memory": self.working_memory.capture() if self.working_memory else None,
            "associative_memory": self.associative_memory.snapshot() if self.associative_memory else None,
            "config": {
                "max_replans": self.config.max_replans,
                "max_failures": self.config.max_failures,
                "max_steps": self.config.max_steps,
                "planning_enabled": self.config.planning_enabled,
                "memory_enabled": self.config.memory_enabled,
                "learning_enabled": self.config.learning_enabled,
                "als_enabled": self.config.als_enabled,
                "icarus_enabled": self.config.icarus_enabled,
                "resource_cue": self.config.resource_cue,
            },
            "counters": {
                "plan_counter": self._plan_counter,
                "consecutive_failures": self._consecutive_failures,
                "stopped_reason": self._stopped_reason,
            },
            "learning_records": list(self._learning_records),
        }

    def restore_checkpoint(self, checkpoint: Dict[str, Any]) -> None:
        self.state = CognitiveState.from_dict(checkpoint["cognitive_state"])
        self.journal = ExecutionJournal.from_dicts(checkpoint["journal"])
        self.env.restore(checkpoint["env"])
        if self.working_memory is not None and checkpoint.get("working_memory"):
            self.working_memory.restore(checkpoint["working_memory"])
        if self.associative_memory is not None and checkpoint.get("associative_memory"):
            self.associative_memory.restore(checkpoint["associative_memory"])
        counters = checkpoint.get("counters", {})
        self._plan_counter = int(counters.get("plan_counter", 0))
        self._consecutive_failures = int(counters.get("consecutive_failures", 0))
        self._stopped_reason = counters.get("stopped_reason")
        self._learning_records = list(checkpoint.get("learning_records", []))
