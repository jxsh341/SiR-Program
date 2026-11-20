"""V5 — the runner: seven arms, the V5 task, and the scored endpoints.

Implements INT-V5-16 .. INT-V5-18 from
``docs/M1_STAGE3_V5_STATE_INTERFACE_SPEC.md``.

Design notes carried from the V4 lessons:

  * The verdict is derived from the recorded ``endpoints`` block, NEVER from
    the unit status (frozen finding F1);
  * the comparison arms are scored by their OWN completion rate, not by
    inversion (V4's inverted control is the failure mode to avoid);
  * ``stopped_reason`` and ``journal_entries`` are persisted for EVERY arm,
    so a failure is diagnosable from evidence alone (INT-V5-16);
  * the arms are constructed by explicit scope equality -- the unit set is
    compared with the preregistered scope, never merely hash-matched.

The frozen ``src/m1/stage3_matrix_v2.py`` and ``stage3_matrix_v4.py`` are NOT
modified.
"""

from __future__ import annotations

import hashlib
import json
import random
from typing import Any, Dict, List, Optional, Tuple

from . import stage3_matrix_v2 as v2
from .coordinator import LoopConfig
from .environment import Action
from .evaluation import repeated_successful_actions
from .planner import Planner
from .state import CognitiveState
from .v5_coordinator import V5Coordinator
from .v5_parameters import (
    FROZEN_PARAMETERS,
    FROZEN_READBACK,
    ParameterMismatch,
    require_frozen_parameters,
)
from .v5_task import V5TaskEnv

#: The seven arms of the V5 design (design doc §4.1).
ARMS = (
    "e2e-md",
    "e2e-md-als-off",
    "e2e-md-als-blanked",
    "e2e-md-als-shuffled",
    "e2e-md-no-perturbation",
    "e2e-md-icarus-only",
    "e2e-md-stateless",
)

#: Which arms use the ALS as the memory channel, and how its state is
#: manipulated at the retrieval moment.
ARM_ALS = {
    "e2e-md": ("on", "intact"),
    "e2e-md-als-off": ("off", "none"),
    "e2e-md-als-blanked": ("on", "blanked"),
    "e2e-md-als-shuffled": ("on", "shuffled"),
    "e2e-md-no-perturbation": ("on", "intact"),
    "e2e-md-icarus-only": ("off", "none"),
    "e2e-md-stateless": ("off", "none"),
}

#: Which arms use the associative memory (Icarus) as the location channel.
ARM_ICARUS = {
    "e2e-md": False,
    "e2e-md-als-off": False,
    "e2e-md-als-blanked": False,
    "e2e-md-als-shuffled": False,
    "e2e-md-no-perturbation": False,
    "e2e-md-icarus-only": True,
    "e2e-md-stateless": False,
}

#: Which arms carry the P1 perturbations.
ARM_PERTURB = {
    "e2e-md": True,
    "e2e-md-als-off": True,
    "e2e-md-als-blanked": True,
    "e2e-md-als-shuffled": True,
    "e2e-md-no-perturbation": False,
    "e2e-md-icarus-only": True,
    "e2e-md-stateless": True,
}


def sha256_file(p) -> str:
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


class _FakeIcarus:
    """Read-only stand-in for the associative-memory interface.

    Only used where the arm does NOT use Icarus (the ALS arms) or where the
    gate needs a deterministic adapter.  It NEVER returns a location in the
    ALS arms, because that would defeat the ALS read-back.
    """

    def __init__(self, with_location: bool = False):
        self.with_location = with_location
        self.n_acquires = 0

    def present_cue(self, cue):
        from .ports import RetrievalResult
        if self.with_location:
            return RetrievalResult(cue=cue, associations=[{"id": "assoc_L_A", "value": "L_A", "confidence": 0.9}],
                                   confidence=0.9, source="fake")
        return RetrievalResult(cue=cue, associations=[], confidence=0.0, source="fake")

    def probe(self, cue):
        return {"cue": cue, "retrieved": self.with_location, "readout_hz": 85.0 if self.with_location else 0.0}

    def acquire(self, cue, drive, n_trials, seed_base):
        self.n_acquires += 1
        return {"id": "assoc_L_A", "footprint_sha256": "43313db60de5c3fa"}

    def snapshot(self):
        return {"n_acquires": self.n_acquires}

    def restore(self, snap):
        self.n_acquires = int(snap.get("n_acquires", 0))


def _blank_state(handle: Dict[str, Any]) -> Dict[str, Any]:
    """INT-V5-13 -- a content-free ALS state handle.

    The ALS stays LIVE and the read-back still executes; it simply has
    nothing to return.  The state tensor is replaced with zeros of the same
    shape, so the adapter's contract is unchanged.
    """
    out = dict(handle)
    state = out.get("state")
    if state is not None and hasattr(state, "zeros_like"):
        out["state"] = state.zeros_like()
    else:
        out["state"] = None
    out["steps"] = 0
    return out


def _run_v5_episode(env, wm, am, unit_id, *, als_readback, perturb=True,
                    interrupt_after=None, max_steps=200, config_overrides=None,
                    restore_from=None, blank_at=None, donor_state=None,
                    stop_after_pick=False):
    """One V5 episode, with the V5 perturbations and the V5 coordinator.

    ``stop_after_pick`` ends the episode as soon as the agent has PICKED the
    resource -- the discovery event that starts the causal chain.  That phase
    is the ACQUISITION phase; the checkpoint is then taken, and the test
    phase continues from it with the perturbation and the memory demand.
    """
    config = LoopConfig(max_steps=max_steps, **(config_overrides or {}))
    coord = V5Coordinator(
        env=env, working_memory=wm, associative_memory=am, config=config,
        episode_id=unit_id, reveal_resource_location=False,
        als_readback=als_readback,
    )
    if restore_from is not None:
        coord.restore_checkpoint(restore_from)
    hashes: List[str] = []
    perturbed_key = False
    perturbed_forget = False
    pre_plan = None
    post_plan = None
    obstacle_cell = None
    injection_plan = None
    manipulations: List[Dict[str, Any]] = []

    from .scenario import maybe_inject_obstacle

    while env.step < config.max_steps:
        if env.objective_complete or env.reported_failure:
            break
        if maybe_inject_obstacle is not None:
            cell = maybe_inject_obstacle(coord)
            if cell is not None:
                obstacle_cell = cell
                if coord.state.current_plan is not None:
                    injection_plan = [s.action for s in coord.state.current_plan.steps]
        # P1-recoverable: the key is lost and returns to the world.
        if perturb and not perturbed_key and "key" in env.inventory:
            pre_plan = [s.action for s in coord.state.current_plan.steps] if coord.state.current_plan else None
            env.perturb_lose_key()
            coord.journal.append("environment", "perturbation", perturbation="lose_key")
            perturbed_key = True
        # P1-memory: the agent's BELIEF about the resource cell is invalidated.
        if perturb and not perturbed_forget and getattr(env, "belief_contains_resource", None) \
                and env.belief_contains_resource() and "resource" in env.inventory:
            env.perturb_forget_location()
            coord.journal.append("environment", "perturbation", perturbation="forget_location")
            perturbed_forget = True
            # The manipulation of the ALS state happens at the RETRIEVAL
            # moment -- right after the perturbation, before the next decision.
            if blank_at == "retrieval" and wm is not None:
                try:
                    wm.restore(_blank_state(wm.capture()))
                    manipulations.append({"kind": "blanked", "step": env.step})
                except Exception:
                    manipulations.append({"kind": "blank_failed", "step": env.step})
            elif blank_at == "shuffled" and wm is not None and donor_state is not None:
                try:
                    wm.restore(donor_state)
                    manipulations.append({"kind": "shuffled", "step": env.step})
                except Exception:
                    manipulations.append({"kind": "shuffle_failed", "step": env.step})
        coord.step_once()
        hashes.append(env.state_hash())
        if perturbed_key and post_plan is None and coord.state.current_plan is not None:
            post_plan = [s.action for s in coord.state.current_plan.steps]
        if interrupt_after is not None and env.step >= interrupt_after:
            break
        if stop_after_pick and getattr(env, "last_pick_item", None) == "resource":
            # The discovery event has happened: the location is encoded.
            break

    from .evaluation import score_episode
    score = score_episode(env, coord.journal)
    score["hashes"] = hashes
    score["replans"] = coord.state.replans
    score["learning_records"] = coord.summary()["learning_records"]
    score["retrieved_memories"] = coord.state.retrieved_memories
    score["journal_entries"] = coord.journal.as_dicts()
    score["journal_hash"] = coord.journal.head_hash()
    score["repeated_successful_actions"] = repeated_successful_actions(coord.journal)
    score["perturbed_key"] = perturbed_key
    score["perturbed_forget"] = perturbed_forget
    score["plan_before"] = pre_plan
    score["plan_after"] = post_plan
    score["plan_changed"] = bool(pre_plan is not None and post_plan is not None and pre_plan != post_plan)
    score["obstacle_cell"] = list(obstacle_cell) if obstacle_cell else None
    score["plan_at_injection"] = injection_plan
    score["readback_trace"] = coord.readback_trace()
    score["encode_events"] = coord.encode_events()
    score["memory_readback_used"] = coord.memory_readback_used()
    score["manipulations"] = manipulations
    score["stopped_reason"] = coord.summary().get("stopped_reason")
    return coord, score


def run_arm_unit_v5(unit: Dict[str, Any], plan: Dict[str, Any], arm: str,
                    als_readback: Optional[Dict[str, Any]],
                    r_sense: int, recovery_step_budget: int,
                    donor_state: Optional[Dict[str, Any]] = None,
                    readback_delay: Optional[int] = None,
                    parameters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run one arm-unit and return its scored outcome block.

    The frozen parameters MUST be supplied explicitly and MUST match the
    frozen protocol (owner condition, 2026-11-15).  A missing or different
    value raises ``ParameterMismatch`` -- the runner fails closed and NEVER
    silently falls back to a default.
    """
    supplied = dict(parameters or {})
    supplied.setdefault("r_sense", r_sense)
    supplied.setdefault("recovery_step_budget", recovery_step_budget)
    if readback_delay is not None:
        supplied.setdefault("readback_delay", readback_delay)
    require_frozen_parameters(supplied)
    r_sense = int(FROZEN_PARAMETERS["r_sense"])
    recovery_step_budget = int(FROZEN_PARAMETERS["recovery_step_budget"])
    als_mode, manip = ARM_ALS[arm]
    icarus_on = ARM_ICARUS[arm]
    perturb = ARM_PERTURB[arm]

    t2_seed = int(unit["t2_env_seed"])
    als_seed = int(unit.get("als_seed", 42))
    interrupt_after = plan["task"].get("interrupt_after")

    env = V5TaskEnv(seed=t2_seed, reveal_resource_location=False,
                    r_sense=r_sense, recovery_step_budget=recovery_step_budget)
    wm = None
    if als_mode == "on":
        from .real_als import RealALSWorkingMemory
        wm = RealALSWorkingMemory(seed=als_seed)
    am = _FakeIcarus(with_location=icarus_on) if icarus_on else None
    overrides = {"als_enabled": als_mode == "on",
                 "icarus_enabled": icarus_on,
                 "memory_enabled": icarus_on}

    blank_at = None
    if manip == "blanked":
        blank_at = "retrieval"
    elif manip == "shuffled":
        blank_at = "shuffled"

    # ---- PHASE 1: ACQUISITION.  The agent reaches the resource and picks it
    # up; the coordinator encodes the location into ALS at that moment.
    # The P1-recoverable key perturbation may fire in this phase.
    coord1, part1 = _run_v5_episode(
        env, wm, am, unit["unit_id"], als_readback=als_readback,
        perturb=perturb, interrupt_after=interrupt_after,
        config_overrides=overrides, blank_at=blank_at, donor_state=donor_state,
        stop_after_pick=True,
    )
    # checkpoint -> fresh env/adapters -> restore (the V4 in-process boundary)
    ckpt = coord1.checkpoint()
    env2 = V5TaskEnv(seed=t2_seed, reveal_resource_location=False,
                     r_sense=r_sense, recovery_step_budget=recovery_step_budget)
    wm2 = None
    if als_mode == "on":
        from .real_als import RealALSWorkingMemory
        wm2 = RealALSWorkingMemory(seed=als_seed)
    am2 = _FakeIcarus(with_location=icarus_on) if icarus_on else None
    # ---- PHASE 2: TEST.  The P1-memory perturbation invalidates the agent's
    # belief about the resource cell; recovery now requires the ALS read-back.
    _c2, score = _run_v5_episode(
        env2, wm2, am2, unit["unit_id"], als_readback=als_readback,
        perturb=perturb, config_overrides=overrides, restore_from=ckpt,
        blank_at=blank_at, donor_state=donor_state,
    )

    # ---- INT-V5-16: the diagnostic fields, for EVERY arm
    out: Dict[str, Any] = {}
    out["arm"] = arm
    out["unit_id"] = unit["unit_id"]
    out["frozen_parameters"] = dict(FROZEN_PARAMETERS)
    out["readback_delay"] = int(FROZEN_PARAMETERS["readback_delay"])
    out["episode"] = {k: score.get(k) for k in (
        "objective_complete", "reported_failure", "steps", "state_hash", "replans",
        "plan_changed", "obstacle_cell", "n_obstacle_injections", "journal_hash",
        "journal_chain_valid", "repeated_successful_actions", "learning_records",
    )}
    out["episode"]["n_perturbations"] = int(score.get("perturbed_key", False)) + \
        int(score.get("perturbed_forget", False))
    out["stopped_reason"] = score.get("stopped_reason")
    out["journal_entries"] = score.get("journal_entries")
    out["readback_trace"] = score.get("readback_trace")
    out["encode_events"] = score.get("encode_events")
    out["memory_readback_used"] = bool(score.get("memory_readback_used", False))
    out["perturbations"] = [
        {"kind": "lose_key", "fired": bool(score.get("perturbed_key", False)),
         "step": next((e["step"] for e in (score.get("journal_entries") or [])
                       if e.get("kind") == "environment" and e.get("payload", {}).get("perturbation") == "lose_key"), None)},
        {"kind": "forget_location", "fired": bool(score.get("perturbed_forget", False)),
         "step": next((e["step"] for e in (score.get("journal_entries") or [])
                       if e.get("kind") == "environment" and e.get("payload", {}).get("perturbation") == "forget_location"), None)},
    ]
    out["memory_manipulation"] = {
        "requested": manip,
        "applied": (score.get("manipulations") or [{}])[0].get("kind", "none"),
        "step": (score.get("manipulations") or [{}])[0].get("step"),
    }
    out["recovery_steps"] = (
        score.get("steps") - (out["perturbations"][1]["step"] or 0)
        if out["perturbations"][1]["step"] is not None else None
    )

    # ---- INT-V5-16/17: endpoints, derived from the recorded evidence only
    endpoints = {
        "complete": bool(score.get("objective_complete")),
        "complete_after_perturbation": bool(score.get("objective_complete")) and bool(score.get("perturbed_forget")),
        "memory_readback_used": bool(score.get("memory_readback_used", False)),
        "recovered_after_perturbation": bool(score.get("plan_changed")),
        "journal_chain_valid": bool(score.get("journal_chain_valid")),
        "no_error_events": not any(
            e.get("kind") == "action_result" and not e.get("payload", {}).get("ok", True)
            for e in (score.get("journal_entries") or [])
        ),
        "repeated_completed_actions": len(score.get("repeated_successful_actions") or []),
    }
    out["endpoints"] = endpoints
    # The memory-dependent completion endpoint (prereg §4.1).
    out["md_complete"] = bool(
        endpoints["complete_after_perturbation"]
        and endpoints["memory_readback_used"]
        and endpoints["recovered_after_perturbation"]
        and endpoints["journal_chain_valid"]
        and endpoints["no_error_events"]
        and endpoints["repeated_completed_actions"] == 0
    )
    # The unit status is an INDEPENDENT artifact, never the basis of a verdict.
    out["status"] = "COMPLETED" if out["md_complete"] else "FAILED"
    return out


def build_units_v5(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build the V5 unit list from the frozen preregistration + seed manifest.

    Scope equality is enforced by the caller (the executability probe): the
    constructed unit IDs must be EXACTLY the preregistered set.
    """
    units: List[Dict[str, Any]] = []
    families = prereg.get("scope", {}).get("families") or list(ARMS)
    seeds_by_arm = seeds.get("arm_seeds", {})
    for arm in families:
        arm_seeds = seeds_by_arm.get(arm, [])
        for i, sd in enumerate(arm_seeds):
            units.append({
                "unit_id": f"{arm}-seed{sd}",
                "family": arm,
                "arm": arm,
                "env_seed": int(sd),
                "t2_env_seed": int(sd),
                "als_seed": int(seeds.get("als_seed_base", 42) + i),
                "probe_seed": int(seeds.get("probe_seed_base", 4400000) + i),
            })
    return units
