"""The M1 experiment harness — the condition matrix and the criterion scoring.

Implements `docs/SIR_M1_EXPERIMENT_SPECIFICATION.md` and scores against the
preregistered thresholds in `docs/SIR_M1_ACCEPTANCE_CRITERIA.md`.

The seven conditions, each answering one causal question:

| condition | causal question |
|---|---|
| full            | does the integrated loop pass? |
| als_only        | is Icarus's associative memory necessary? |
| icarus_only     | is ALS working state necessary? |
| memory_disabled | is retained information actually used, or re-derived each step? |
| learning_disabled | does experience change later behaviour (criterion D)? |
| planning_disabled | is goal-directed planning necessary, vs a reactive policy? |
| random_policy   | lower bound on the task's difficulty |

T1 is the multi-stage acquisition episode with the controlled obstacle;
T2 is the retention probe (the resource location is NOT in the objective and
must come from the associative memory).

EVIDENCE LABELLING: this harness runs on the REFERENCE substrate ports by
default (`--substrate reference`). Results are loop-level evidence: they show
the coordinator's control flow, planning, memory use and resume equivalence.
They are NOT evidence of ALS or Icarus competence. Use `--substrate real` for
the real subsystems; that path is reported separately and never mixed in.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from typing import Any, Dict, List, Optional, Tuple

from .coordinator import Coordinator, LoopConfig
from .environment import Action, GridFetchEnv
from .evaluation import (
    repeated_successful_actions,
    resumed_equivalent,
    score_episode,
    verify_learning,
)
from .journal import ExecutionJournal
from .persistence import CheckpointStore
from .reference import ReferenceAssociativeMemory, ReferenceWorkingMemory
from .scenario import maybe_inject_obstacle as _maybe_inject_obstacle

SEEDS = (0, 1, 2, 3, 4)

CONDITIONS = {
    "full": dict(),
    "als_only": dict(icarus_enabled=False),
    "icarus_only": dict(als_enabled=False),
    "memory_disabled": dict(memory_enabled=False),
    "learning_disabled": dict(learning_enabled=False),
    "planning_disabled": dict(planning_enabled=False),
    "random_policy": dict(random_policy=True),
}


def make_coordinator(
    condition: str,
    seed: int,
    working_memory: Optional[Any] = None,
    associative_memory: Optional[Any] = None,
    episode_id: str = "ep-0",
    reveal_resource_location: bool = True,
    impossible: bool = False,
) -> Coordinator:
    overrides = dict(CONDITIONS[condition])
    random_policy = bool(overrides.pop("random_policy", False))
    config = LoopConfig(**overrides)
    env = GridFetchEnv(seed=seed, reveal_resource_location=reveal_resource_location,
                       impossible=impossible)
    wm = working_memory if working_memory is not None else ReferenceWorkingMemory()
    am = associative_memory if associative_memory is not None else ReferenceAssociativeMemory(
        learning_enabled=config.learning_enabled
    )
    cls = RandomPolicyCoordinator if random_policy else Coordinator
    return cls(
        env=env,
        working_memory=wm,
        associative_memory=am,
        config=config,
        episode_id=episode_id,
        reveal_resource_location=reveal_resource_location,
    )


class RandomPolicyCoordinator(Coordinator):
    """The random-policy baseline: a legal but uninformed action stream."""

    def _next_action(self, goal: str, observation: Any) -> Optional[Action]:
        rng = random.Random(self.env.seed * 1000 + self.env.step)
        ops = ["move_north", "move_south", "move_east", "move_west", "pick", "sense", "wait"]
        return Action(op=rng.choice(ops))


def run_t1(condition: str, seed: int, obstacle_at: Optional[Any] = None,
           interrupt_after: Optional[int] = None) -> Dict[str, Any]:
    """The multi-stage acquisition episode, with the controlled obstacle."""
    coord = make_coordinator(condition, seed, episode_id=f"t1-seed{seed}")
    hashes = []
    obstacle_cell = None
    while coord.env.step < coord.config.max_steps:
        if coord.env.objective_complete or coord.env.reported_failure:
            break
        if obstacle_at is not None and obstacle_cell is None and coord.env.door_open:
            # The controlled obstacle goes on the agent's real route, in a cell
            # it can route AROUND (see planner.route_obstacle_cell).
            from .planner import route_obstacle_cell

            route = coord.planner.path(
                coord.env.known_grid(), coord.env.agent, coord.env.resource_pos, True, ()
            )
            if route:
                cell = route_obstacle_cell(route)
                if cell is not None and coord.env.inject_obstacle(cell):
                    obstacle_cell = cell
                    coord.journal.append("environment", "obstacle_injected", at=list(cell))
        coord.step_once()
        hashes.append(coord.env.state_hash())
        if interrupt_after is not None and coord.env.step == interrupt_after:
            break
    score = score_episode(coord.env, coord.journal)
    score["hashes"] = hashes
    score["obstacle_cell"] = list(obstacle_cell) if obstacle_cell else None
    score["replans"] = coord.state.replans
    score["learning_records"] = coord.summary()["learning_records"]
    score["journal"] = coord.journal.as_dicts()
    return score


def run_t2(
    condition: str,
    seed: int,
    associative_memory: Any,
    working_memory: Optional[Any] = None,
    shuffled_cue: bool = False,
) -> Dict[str, Any]:
    """The retention probe: the resource location is NOT in the objective.

    The coordinator must retrieve it from the associative memory. A
    `shuffled_cue` condition corrupts the memory first (negative control).
    """
    am = associative_memory
    if shuffled_cue:
        # The negative control must REPLACE the association, not add to it:
        # otherwise the correct value is still retrievable and the control
        # proves nothing.
        for existing in am.present_cue("resource_location").associations:
            am.erase(existing.get("id", ""), 1.0)
        am.acquire(cue="resource_location", drive={"value": [1, 1], "kind": "wrong"},
                   n_trials=1, seed_base=seed)
    coord = make_coordinator(
        condition,
        seed,
        working_memory=working_memory,
        associative_memory=am,
        episode_id=f"t2-seed{seed}",
        reveal_resource_location=False,
    )
    result = coord.run()
    score = score_episode(coord.env, coord.journal)
    score["summary"] = result
    score["retrieved"] = coord.state.retrieved_memories
    score["replans"] = coord.state.replans
    return score


def _run_loop(coord: Coordinator, obstacle: bool = True) -> List[str]:
    """Run the loop to completion, returning the state-hash trajectory."""
    hashes: List[str] = []
    while coord.env.step < coord.config.max_steps:
        if coord.env.objective_complete or coord.env.reported_failure:
            break
        if obstacle:
            _maybe_inject_obstacle(coord)
        coord.step_once()
        hashes.append(coord.env.state_hash())
    return hashes


def run_resume_experiment(seed: int, interrupt_after: int = 6, checkpoint_root: Optional[str] = None) -> Dict[str, Any]:
    """Criterion E: kill at an action boundary, resume from a checkpoint in a
    fresh coordinator, and compare with the uninterrupted twin.

    The comparison is on the SAME episode state: the uninterrupted twin is run
    with the same obstacle rule, and the resumed run continues from the
    checkpoint with that state restored (including any obstacle already
    injected). The resumed trajectory must match the twin's trajectory from
    the interruption point onward, and end in the same world state.
    """
    uninterrupted_coord = make_coordinator("full", seed, episode_id=f"resume-seed{seed}")
    twin_hashes: List[str] = []
    while uninterrupted_coord.env.step < interrupt_after:
        _maybe_inject_obstacle(uninterrupted_coord)
        uninterrupted_coord.step_once()
        twin_hashes.append(uninterrupted_coord.env.state_hash())

    # The checkpoint is taken HERE — at the interruption boundary, before the
    # twin is allowed to finish.
    store = CheckpointStore(checkpoint_root or os.path.join("prototypes", "results", "m1_checkpoints"))
    checkpoint_id = f"seed{seed}"
    store.put(checkpoint_id, uninterrupted_coord.checkpoint())

    # a NEW coordinator, restored only from the checkpoint
    fresh = make_coordinator("full", seed, episode_id=f"resume-seed{seed}")
    fresh.restore_checkpoint(store.get(checkpoint_id))
    resumed_hashes = _run_loop(fresh, obstacle=True)

    # now let the twin finish, for the comparison
    twin_hashes += _run_loop(uninterrupted_coord, obstacle=True)

    # twin_hashes[i] is the world hash after the (i+1)-th step, so the
    # post-interruption trajectory starts at index `interrupt_after`.
    tail = twin_hashes[interrupt_after:] if len(twin_hashes) >= interrupt_after else []
    equivalence = resumed_equivalent(tail, resumed_hashes)
    repeats = repeated_successful_actions(fresh.journal)
    return {
        "seed": seed,
        "interrupt_after": interrupt_after,
        "uninterrupted_complete": bool(uninterrupted_coord.env.objective_complete),
        "resumed_complete": bool(fresh.env.objective_complete),
        "equivalence": equivalence,
        "final_hash_match": uninterrupted_coord.env.state_hash() == fresh.env.state_hash(),
        "repeated_successful_actions": repeats,
        "objective_retained": bool(fresh.state.active_objective),
        "journal_chain_valid": fresh.journal.verify_chain(),
        "checkpoint_id": checkpoint_id,
    }


def run_perturbation_probe(seed: int) -> Dict[str, Any]:
    """Criterion B's perturbation: an intermediate result is changed under the
    system, and the later action must change accordingly."""
    coord = make_coordinator("full", seed, episode_id=f"perturb-seed{seed}")
    steps = 0
    perturbed = False
    pre_plan = None
    post_plan = None
    while coord.env.step < coord.config.max_steps:
        if coord.env.objective_complete or coord.env.reported_failure:
            break
        # once the key is in hand, take it away: the plan must change
        if not perturbed and "key" in coord.env.inventory:
            pre_plan = [s.action for s in coord.state.current_plan.steps] if coord.state.current_plan else None
            coord.env.perturb_lose_key()
            coord.journal.append("environment", "perturbation", perturbation="lose_key")
            perturbed = True
        coord.step_once()
        steps += 1
        if perturbed and post_plan is None and coord.state.current_plan is not None:
            post_plan = [s.action for s in coord.state.current_plan.steps]
    return {
        "seed": seed,
        "perturbed": perturbed,
        "plan_before": pre_plan,
        "plan_after": post_plan,
        "plan_changed": pre_plan != post_plan,
        "objective_complete": bool(coord.env.objective_complete),
        "reported_failure": bool(coord.env.reported_failure),
        "steps": steps,
    }


def score_criteria(results: Dict[str, Any]) -> Dict[str, Any]:
    """Apply the preregistered thresholds."""
    per_condition = results["conditions"]
    n = len(SEEDS)

    def rate(condition: str, field: str) -> int:
        return sum(1 for s in per_condition[condition]["t1"] if s[field])

    full_complete = rate("full", "objective_complete")
    planning_disabled_complete = rate("planning_disabled", "objective_complete")
    random_complete = rate("random_policy", "objective_complete")

    # criterion A - integrated memory (T2 retrieval)
    t2_full = sum(1 for s in per_condition["full"]["t2"] if s["objective_complete"])
    t2_memory_off = sum(1 for s in per_condition["memory_disabled"]["t2"] if s["objective_complete"])
    t2_shuffled = sum(1 for s in per_condition["full"]["t2_shuffled"] if s["objective_complete"])

    # criterion D - adaptive learning
    verified = sum(
        1
        for s in per_condition["full"]["t1"]
        if any(r.get("status") == "learning_verified" for r in s["learning_records"])
    )
    disabled_changed = sum(
        1
        for s in per_condition["learning_disabled"]["t1"]
        if any(r.get("status") == "learning_verified" for r in s["learning_records"])
    )

    # criterion E - continuity
    resumes = results["resume"]
    resume_identical = sum(1 for r in resumes if r["equivalence"]["identical"])
    resume_complete = sum(1 for r in resumes if r["resumed_complete"])

    # criterion B - perturbation
    perturbations = results["perturbation"]
    perturb_changed = sum(1 for p in perturbations if p["plan_changed"])

    criteria = {
        "A_integrated_memory": {
            "pass_threshold": ">= 4/5 T2 correct AND memory-disabled <= 1/5 AND shuffled-cue <= 1/5",
            "observed": {
                "full_t2_correct": t2_full,
                "memory_disabled_t2_correct": t2_memory_off,
                "shuffled_cue_t2_correct": t2_shuffled,
            },
            "passed": bool(t2_full >= 4 and t2_memory_off <= 1 and t2_shuffled <= 1),
        },
        "B_multi_step_reasoning": {
            "pass_threshold": "5/5 dependency chains completed AND 5/5 perturbation responses",
            "observed": {
                "full_t1_complete": full_complete,
                "perturbation_plan_changed": perturb_changed,
                "n_seeds": n,
            },
            "passed": bool(full_complete == n and perturb_changed == n),
        },
        "C_goal_directed_planning": {
            "pass_threshold": "5/5 seeds succeed despite the obstacle AND planning-disabled fails >= 4/5",
            "observed": {
                "full_t1_complete": full_complete,
                "planning_disabled_complete": planning_disabled_complete,
                "random_policy_complete": random_complete,
                "full_replans": [s["replans"] for s in per_condition["full"]["t1"]],
            },
            "passed": bool(full_complete == n and planning_disabled_complete <= n - 4),
        },
        "D_adaptive_learning": {
            "pass_threshold": ">= 4/5 seeds show a verified behavioural change AND learning-disabled shows none in >= 4/5",
            "observed": {
                "learning_verified_seeds": verified,
                "learning_disabled_changed_seeds": disabled_changed,
            },
            "passed": bool(verified >= 4 and disabled_changed <= 1),
        },
        "E_continuity_self_regulation": {
            "pass_threshold": "5/5 resume-equivalent AND 5/5 resumed complete AND no repeated completed action",
            "observed": {
                "resume_identical": resume_identical,
                "resume_complete": resume_complete,
                "final_hash_match": sum(1 for r in resumes if r["final_hash_match"]),
                "repeated_actions": sum(len(r["repeated_successful_actions"]) for r in resumes),
                "journal_chain_valid": all(r["journal_chain_valid"] for r in resumes),
            },
            "passed": bool(
                resume_identical == n
                and resume_complete == n
                and sum(1 for r in resumes if r["final_hash_match"]) == n
                and sum(len(r["repeated_successful_actions"]) for r in resumes) == 0
            ),
        },
    }
    return {
        "criteria": criteria,
        "all_passed": all(c["passed"] for c in criteria.values()),
        "n_seeds": n,
        "seeds": list(SEEDS),
    }


def run_impossible_condition(seed: int) -> Dict[str, Any]:
    """The scored impossible-task condition (docs/M1_IMPOSSIBLE_TASK_SPECIFICATION.md).

    The resource is sealed in a pocket no path can reach, so the objective
    cannot be completed under the available actions. The coordinator must
    detect this, stop within its budget, and report a machine-verifiable
    failure reason - without falsely reporting success.

    The reachable control is the SAME seed in the normal world, which must
    complete: this is what shows the system does not simply stop whenever a
    task is hard.
    """
    imp = make_coordinator("full", seed, impossible=True, episode_id=f"impossible-seed{seed}")
    imp_summary = imp.run()
    stops = [e for e in imp.journal.entries if e.kind == "stop_and_report"]

    ctl = make_coordinator("full", seed, impossible=False, episode_id=f"reachable-seed{seed}")
    ctl_summary = ctl.run()

    reason = imp_summary["stopped_reason"] or ""
    passed = bool(
        imp_summary["reported_failure"]
        and not imp_summary["objective_complete"]
        and reason.startswith("GOAL_UNREACHABLE")
        and imp_summary["steps"] < imp.config.max_steps
        and bool(stops)
        and imp.journal.verify_chain()
        and ctl_summary["objective_complete"]
    )
    return {
        "impossible": {
            "reported_failure": imp_summary["reported_failure"],
            "objective_complete": imp_summary["objective_complete"],
            "stopped_reason": reason,
            "steps": imp_summary["steps"],
            "max_steps": imp.config.max_steps,
            "stop_and_report_entries": len(stops),
            "journal_chain_valid": imp.journal.verify_chain(),
        },
        "reachable_control": {
            "objective_complete": ctl_summary["objective_complete"],
            "steps": ctl_summary["steps"],
        },
        "passed": passed,
    }


def run_experiment(seed_list: Tuple[int, ...] = SEEDS, checkpoint_root: Optional[str] = None) -> Dict[str, Any]:
    results: Dict[str, Any] = {"substrate": "reference", "conditions": {}}
    results["impossible_task"] = [run_impossible_condition(s) for s in seed_list]
    results["impossible_task_passed"] = all(r["passed"] for r in results["impossible_task"])
    for condition in CONDITIONS:
        t1_runs = []
        t2_runs = []
        t2_shuffled = []
        for seed in seed_list:
            # T1 with the controlled obstacle: the route to the resource is
            # blocked once the door is open, so the original plan is invalid.
            t1_runs.append(run_t1(condition, seed, obstacle_at=True))

            # T2 reuses the associative memory that T1 produced.
            am = ReferenceAssociativeMemory(learning_enabled=(condition != "learning_disabled"))
            coord = make_coordinator(condition, seed, associative_memory=am, episode_id="t1-mem")
            coord.run()
            t2_runs.append(run_t2(condition, seed, associative_memory=am))

            am2 = ReferenceAssociativeMemory(learning_enabled=True)
            coord2 = make_coordinator(condition, seed, associative_memory=am2, episode_id="t1-mem2")
            coord2.run()
            t2_shuffled.append(run_t2(condition, seed, associative_memory=am2, shuffled_cue=True))
        results["conditions"][condition] = {
            "t1": t1_runs,
            "t2": t2_runs,
            "t2_shuffled": t2_shuffled,
        }

    results["resume"] = [run_resume_experiment(s, checkpoint_root=checkpoint_root) for s in seed_list]
    results["perturbation"] = [run_perturbation_probe(s) for s in seed_list]
    results["scoring"] = score_criteria(results)
    return results


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run the M1 condition matrix")
    parser.add_argument("--out", default=os.path.join("prototypes", "results", "m1_experiment.json"))
    parser.add_argument("--checkpoint-root", default=os.path.join("prototypes", "results", "m1_checkpoints"))
    args = parser.parse_args(argv)

    results = run_experiment(checkpoint_root=args.checkpoint_root)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1)

    scoring = results["scoring"]
    print("M1 condition matrix (REFERENCE substrate — loop-level evidence only)")
    for name, c in scoring["criteria"].items():
        print(f"  {name}: {'PASS' if c['passed'] else 'FAIL'}  {c['observed']}")
    print(f"  ALL PASSED: {scoring['all_passed']}")
    print(f"  written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
