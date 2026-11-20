"""V5.1 — the runner: seven arms, the V5.1 task, and the scored endpoints.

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
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import stage3_matrix_v2 as v2
from .coordinator import LoopConfig
from .environment import Action
from .evaluation import repeated_successful_actions
from .planner import Planner
from .state import CognitiveState
from .v51_coordinator import V51Coordinator
from .v51_parameters import (
    FROZEN_CHECKPOINT,
    FROZEN_PARAMETERS,
    FROZEN_READBACK,
    ParameterMismatch,
    require_frozen_parameters,
)
from .v51_task import V51TaskEnv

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


#: The V5.1 gate result.  The runner reads the FROZEN read-back -- the
#: decoder and the cue codebook -- from here.  There is no fallback: an ALS
#: arm cannot run without them.
GATES_PATH = Path(__file__).resolve().parents[2] / "results" / "m1_stage3_v51" / "gates.json"


def sha256_file(p) -> str:
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def load_frozen_readback(gates_path) -> Dict[str, Any]:
    """D2 -- attach the G3-fitted decoder, with its identity pinned.

    The decoder is read from the GATE RESULT (``gates.json``), where G3
    recorded it together with the candidate, the configuration and the
    threshold.  The V5 run failed because this was never done: the read-back
    had no decoder and therefore could never name a cell.

    The decoder's identity is pinned by hashing its canonical serialisation,
    so a change to the fitted decoder is visible in the package manifest.
    """
    gates = json.loads(Path(gates_path).read_text())
    selected = None
    for r in gates.get("results", []):
        if r.get("id") == "G3":
            selected = (r.get("evidence") or {}).get("selected")
    if not selected:
        raise RuntimeError("G3 recorded no selected read-back")
    if selected.get("candidate") != FROZEN_READBACK["candidate"] or \
       selected.get("config") != FROZEN_READBACK["config"]:
        raise RuntimeError("the G3 selection does not match the frozen read-back")
    decoder = selected.get("decoder")
    if not decoder:
        raise RuntimeError("the G3 selection carries no decoder")
    out = dict(FROZEN_READBACK)
    out["decoder"] = decoder
    out["cue_prototypes"] = selected.get("cue_prototypes")
    # the decode's cell list IS the codebook's cell list -- the encode and
    # the decode must use the SAME cells or the codebook cannot be shared.
    out["cue_cells"] = (decoder or {}).get("cells")
    out["delay"] = int(selected.get("delay", FROZEN_READBACK["delay"]))
    out["decoder_sha256"] = hashlib.sha256(
        json.dumps(decoder, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    out["checkpoint_sha256"] = FROZEN_CHECKPOINT["sha256"]
    return out


class _FakeIcarus:
    """Read-only stand-in for the associative-memory interface.

    Only used where the arm does NOT use Icarus (the ALS arms) or where the
    gate needs a deterministic adapter.  It NEVER returns a location in the
    ALS arms, because that would defeat the ALS read-back.
    """

    def __init__(self, with_location: bool = False):
        self.with_location = with_location
        self.n_acquires = 0
        self.acquired_value = None

    def present_cue(self, cue):
        from .ports import RetrievalResult
        # The stand-in carries WHAT IT ACQUIRED.  A fixed value would make the
        # A6 cross-substrate control meaningless: it would fail because the
        # stand-in names a wrong cell, not because a non-ALS substrate cannot
        # carry the location.
        if self.with_location and self.acquired_value is not None:
            return RetrievalResult(cue=cue,
                                   associations=[{"id": "assoc_L_A", "value": list(self.acquired_value),
                                                 "confidence": 0.9}],
                                   confidence=0.9, source="fake")
        if self.with_location:
            return RetrievalResult(cue=cue, associations=[{"id": "assoc_L_A", "value": "L_A", "confidence": 0.9}],
                                   confidence=0.9, source="fake")
        return RetrievalResult(cue=cue, associations=[], confidence=0.0, source="fake")

    def probe(self, cue):
        return {"cue": cue, "retrieved": self.with_location, "readout_hz": 85.0 if self.with_location else 0.0}

    def acquire(self, cue, drive, n_trials, seed_base):
        self.n_acquires += 1
        value = (drive or {}).get("value")
        if value is not None:
            self.acquired_value = list(value)
        return {"id": "assoc_L_A", "footprint_sha256": "43313db60de5c3fa"}

    def snapshot(self):
        return {"n_acquires": self.n_acquires, "acquired_value": self.acquired_value}

    def restore(self, snap):
        self.n_acquires = int(snap.get("n_acquires", 0))
        self.acquired_value = snap.get("acquired_value")


def repeated_completed_actions_perturbed(journal) -> List[Dict[str, Any]]:
    """The "no repeated completed action" check, aware of the perturbations.

    The frozen ``evaluation.repeated_successful_actions`` counts every
    successful ``pick`` / ``use_key`` / ``deliver`` at the same cell.  The
    P1-recoverable perturbation RETURNS THE KEY TO THE WORLD, so the agent
    must legitimately pick it up a second time -- and the frozen check then
    counts that mandated re-acquisition as a repeat, which can never be
    satisfied in ANY arm.  Measured 2026-11-16: the key was picked twice at
    (3,2) in every arm.

    The counter is therefore RESET by a perturbation: a completed action that
    the environment itself invalidated and forced the agent to repeat is not
    a degenerate policy.  The frozen evaluation module is NOT modified; this
    is the V5.1 endpoint rule.
    """
    completing = {"pick", "use_key", "deliver"}
    seen: Dict[str, int] = {}
    repeats: List[Dict[str, Any]] = []
    for entry in journal:
        kind = getattr(entry, "kind", None)
        payload = getattr(entry, "payload", {}) or {}
        if kind == "perturbation" or payload.get("event") == "perturbation":
            # the environment's own perturbation: it invalidated a completed
            # action (the key is returned to the world and must be
            # re-acquired), so the counter restarts.
            seen = {}
            continue
        if kind != "action_result" or not payload.get("ok"):
            continue
        action = payload.get("action", {})
        if action.get("op") not in completing:
            continue
        key = json.dumps({"op": action.get("op"), "position": payload.get("position")},
                         sort_keys=True)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            repeats.append({"action": action, "count": seen[key], "step": entry.seq})
    return repeats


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
                    stop_after_pick=False, stop_after_encode=False,
                    fire_memory_perturbation=True, allow_oracle=False,
                    als_codebook=None):
    """One V5 episode, with the V5 perturbations and the V5 coordinator.

    ``stop_after_pick`` ends the episode as soon as the agent has PICKED the
    resource -- the discovery event that starts the causal chain.  That phase
    is the ACQUISITION phase; the checkpoint is then taken, and the test
    phase continues from it with the perturbation and the memory demand.
    """
    config = LoopConfig(max_steps=max_steps, **(config_overrides or {}))
    coord = V51Coordinator(
        env=env, working_memory=wm, associative_memory=am, config=config,
        episode_id=unit_id, reveal_resource_location=False,
        als_readback=als_readback, allow_oracle=allow_oracle,
        als_codebook=als_codebook,
    )
    if restore_from is not None:
        coord.restore_checkpoint(restore_from)
    hashes: List[str] = []
    perturbed_key = False
    perturbed_forget = False
    pre_plan = None
    post_plan = None
    pre_plan_id = None
    key_post_plan = None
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
        #
        # D3 -- the perturbation fires AFTER THE ENCODE and BEFORE THE PICKUP.
        # The design (V5 §3.3) says "the resource is still at its true cell and
        # is still pickable": the belief is invalidated while the agent still
        # has to GO to the resource.  If it fired after the pickup the agent
        # would no longer need the location at all (it only has to deliver),
        # and the memory would never be consulted -- the endpoint
        # ``memory_readback_used`` would be unreachable in EVERY arm.
        if perturb and fire_memory_perturbation and not perturbed_forget \
                and getattr(env, "belief_contains_resource", None) \
                and env.belief_contains_resource() and "resource" not in env.inventory:
            # The plan BEFORE the perturbation, and its identity: the endpoint
            # is "the plan was REBUILT in response to the perturbation".  The
            # V5 capture compared the plan's CONTENT one step later, which
            # was still the OLD plan -- so the endpoint could never be true.
            pre_plan = [s.action for s in coord.state.current_plan.steps] \
                if coord.state.current_plan else None
            pre_plan_id = coord.state.current_plan.plan_id \
                if coord.state.current_plan else None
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
        # D3: encode as soon as the resource is PERCEIVED.  The acquisition
        # phase discovers the cell by sensing; encoding it there is what gives
        # the test phase something to retrieve.  (The pickup is a second,
        # redundant trigger -- the perceived cell is already known by then.)
        coord.maybe_encode_perceived()
        coord.maybe_acquire_associative()
        hashes.append(env.state_hash())
        if perturbed_forget and post_plan is None and coord.state.current_plan is not None:
            # the plan AFTER the perturbation has been acted upon: the
            # coordinator has REBUILT it (a new plan id), so the endpoint
            # measures a genuine replan rather than a stale plan.
            if coord.state.current_plan.plan_id != pre_plan_id:
                post_plan = [s.action for s in coord.state.current_plan.steps]
        if perturbed_key and key_post_plan is None and coord.state.current_plan is not None:
            key_post_plan = [s.action for s in coord.state.current_plan.steps]
        if interrupt_after is not None and env.step >= interrupt_after:
            break
        if stop_after_pick and getattr(env, "last_pick_item", None) == "resource":
            # The discovery event has happened: the location is encoded.
            break
        if stop_after_encode and getattr(env, "belief_contains_resource", None) \
                and env.belief_contains_resource():
            # D3 -- the ACQUISITION phase ends at the DISCOVERY: the agent has
            # PERCEIVED the resource's location (its belief now contains the
            # cell) and, where an ALS is present, the cell has been ENCODED
            # into it.  The resource has NOT been picked up: the pickup belongs
            # to the memory-dependent TEST phase, where the location has been
            # withheld and must be RETRIEVED.
            #
            # The end condition is the DISCOVERY, not the encode: in an arm
            # with no ALS there is nothing to encode, and an encode-based end
            # condition would leave that arm running the whole episode --
            # picking the resource up and completing BEFORE the perturbation
            # could fire.  The end condition must be identical in every arm.
            break

    from .evaluation import score_episode
    score = score_episode(env, coord.journal)
    score["hashes"] = hashes
    score["replans"] = coord.state.replans
    score["learning_records"] = coord.summary()["learning_records"]
    score["retrieved_memories"] = coord.state.retrieved_memories
    score["journal_entries"] = coord.journal.as_dicts()
    score["journal_hash"] = coord.journal.head_hash()
    score["repeated_successful_actions"] = repeated_completed_actions_perturbed(coord.journal)
    score["repeated_successful_actions_frozen"] = repeated_successful_actions(coord.journal)
    score["perturbed_key"] = perturbed_key
    score["perturbed_forget"] = perturbed_forget
    score["plan_before"] = pre_plan
    score["plan_after"] = post_plan
    score["plan_changed"] = bool(post_plan is not None)
    score["plan_before_perturbation"] = pre_plan
    score["plan_after_perturbation"] = post_plan
    score["key_plan_changed"] = bool(pre_plan is not None and key_post_plan is not None
                                     and pre_plan != key_post_plan)
    score["obstacle_cell"] = list(obstacle_cell) if obstacle_cell else None
    score["plan_at_injection"] = injection_plan
    score["readback_trace"] = coord.readback_trace()
    score["encode_events"] = coord.encode_events()
    score["memory_readback_used"] = coord.memory_readback_used()
    score["manipulations"] = manipulations
    score["oracle_instrument_used"] = coord.oracle_instrument_used()
    # D3 evidence: the agent PERCEIVED the resource's cell (its own belief
    # map holds it) -- this is what the acquisition phase discovered, without
    # any read-back.
    score["reached_resource"] = bool(
        getattr(env, "belief_contains_resource", None) and env.belief_contains_resource())
    score["perceived_cell"] = list(coord.perceived_resource_cell()) \
        if coord.perceived_resource_cell() else None
    score["readback_enabled_during_acquisition"] = coord.als_readback is not None
    score["stopped_reason"] = coord.summary().get("stopped_reason")
    return coord, score


def run_arm_unit_v5(unit: Dict[str, Any], plan: Dict[str, Any], arm: str,
                    als_readback: Optional[Dict[str, Any]],
                    r_sense: int, recovery_step_budget: int,
                    donor_state: Optional[Dict[str, Any]] = None,
                    readback_delay: Optional[int] = None,
                    parameters: Optional[Dict[str, Any]] = None,
                    gates_path: Optional[Any] = None) -> Dict[str, Any]:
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

    # D2: the read-back -- WITH the G3-fitted decoder -- is loaded from the
    # gate result and passed by reference, so the runner can never run
    # without a decoder.  (The V5 run passed a decoder-less dict and no
    # read-back could ever name a cell.)
    if als_mode == "on":
        # D2: the read-back -- WITH the G3-fitted decoder AND the cue codebook
        # -- is ALWAYS loaded from the gate result.  There is no fallback to a
        # decoder-less constant: that is exactly the V5 defect (D2), where the
        # runner ran with no decoder and no read-back could name a cell.
        als_readback = load_frozen_readback(gates_path or GATES_PATH)
        # ISOLATION: the experimental runner NEVER enables the ORACLE gate
        # instrument.  The loaded read-back is the G3-fitted decoder; if it
        # were somehow an ORACLE, the run is refused rather than executed.
        if (als_readback or {}).get("candidate") == "ORACLE":
            raise RuntimeError(
                "the experimental runner refuses an ORACLE read-back: it is a "
                "gate instrument and must never run in an experimental arm")

    t2_seed = int(unit["t2_env_seed"])
    als_seed = int(unit.get("als_seed", 42))
    interrupt_after = plan["task"].get("interrupt_after")

    env = V51TaskEnv(seed=t2_seed, reveal_resource_location=False,
                    r_sense=r_sense, recovery_step_budget=recovery_step_budget)
    wm = None
    if als_mode == "on":
        # D1: the TRAINED adapter, with the checkpoint bound by hash.  The V5
        # run constructed the frozen (UNTRAINED) adapter here and the ALS
        # therefore carried nothing.
        from .v51_als import V51ALSWorkingMemory
        wm = V51ALSWorkingMemory(seed=als_seed, configuration="CFG-TRAINED",
                                  checkpoint=FROZEN_CHECKPOINT["path"],
                                  require_checkpoint_sha256=FROZEN_CHECKPOINT["sha256"],
                                  cue_codebook=(als_readback or {}).get("cue_prototypes"),
                                  cue_cells=(als_readback or {}).get("cue_cells"))
    am = _FakeIcarus(with_location=icarus_on) if icarus_on else None
    overrides = {"als_enabled": als_mode == "on",
                 "icarus_enabled": icarus_on,
                 "memory_enabled": icarus_on}

    blank_at = None
    if manip == "blanked":
        blank_at = "retrieval"
    elif manip == "shuffled":
        blank_at = "shuffled"

    # ---- PHASE 1: ACQUISITION (D3).  The agent DISCOVERS the resource by
    # sensing its neighbourhood and ENCODES the cell into ALS.  The phase ends
    # at the encode: the resource has NOT been picked up.  The P1-recoverable
    # key perturbation may fire in this phase; the P1-memory perturbation does
    # NOT (it belongs to the test phase).
    # D3: the ACQUISITION phase runs with NO read-back.  The agent must find
    # the resource by SENSING it -- through its own belief map -- so the
    # discovery demonstrably does not depend on the memory it is about to
    # create.  (The read-back is enabled in the TEST phase only.)
    coord1, part1 = _run_v5_episode(
        env, wm, am, unit["unit_id"], als_readback=None,
        perturb=perturb, interrupt_after=interrupt_after,
        config_overrides=overrides, blank_at=blank_at, donor_state=donor_state,
        stop_after_encode=True,
        fire_memory_perturbation=False,
        # the ENCODE addressing is supplied independently of the read-back
        als_codebook={"cue_prototypes": (als_readback or {}).get("cue_prototypes"),
                      "cue_cells": (als_readback or {}).get("cue_cells"),
                      "delay": (als_readback or {}).get("delay")},
    )
    # checkpoint -> fresh env/adapters -> restore (the V4 in-process boundary)
    ckpt = coord1.checkpoint()
    env2 = V51TaskEnv(seed=t2_seed, reveal_resource_location=False,
                     r_sense=r_sense, recovery_step_budget=recovery_step_budget)
    wm2 = None
    if als_mode == "on":
        # D1: the TRAINED adapter in the TEST phase as well -- the state must
        # be carried across the checkpoint/restore boundary.
        from .v51_als import V51ALSWorkingMemory
        wm2 = V51ALSWorkingMemory(seed=als_seed, configuration="CFG-TRAINED",
                                   checkpoint=FROZEN_CHECKPOINT["path"],
                                   require_checkpoint_sha256=FROZEN_CHECKPOINT["sha256"],
                                   cue_codebook=(als_readback or {}).get("cue_prototypes"),
                                   cue_cells=(als_readback or {}).get("cue_cells"))
    am2 = _FakeIcarus(with_location=icarus_on) if icarus_on else None
    # ---- PHASE 2: TEST (D3).  The checkpoint carries the encoded memory
    # across the state-interface boundary.  The P1-memory perturbation
    # invalidates the agent's belief about the resource cell; the location is
    # now withheld and the agent must RETRIEVE it from ALS to go and pick the
    # resource up.  Recovery therefore requires the ALS read-back.
    _c2, score = _run_v5_episode(
        env2, wm2, am2, unit["unit_id"], als_readback=als_readback,
        perturb=perturb, config_overrides=overrides, restore_from=ckpt,
        blank_at=blank_at, donor_state=donor_state,
    )

    # ---- the PRODUCTION evidence G7 reads ---------------------------------
    # (a) ACQUISITION: did the agent reach/perceive the resource WITHOUT the
    #     memory it was about to create?
    acq_enc = part1.get("encode_events") or []
    acq = {
        "reached_resource": bool(part1.get("reached_resource")),
        "perceived_cell": (part1.get("perceived_cell") or None),
        "readback_enabled_during_acquisition": False,
        "n_encode_events": len(acq_enc),
        "encode_cell": (acq_enc[0].get("cell") if acq_enc else None),
        "encode_addressing": (acq_enc[0].get("addressing") if acq_enc else None),
        "cue_presented": (getattr(wm, "last_present_cue", None) if wm else None),
        "stopped_reason": part1.get("stopped_reason"),
        "steps": part1.get("steps"),
    }
    # (b) DISCRIMINATION: in the TEST phase the read-back must be the ONLY
    #     remaining source of the target.  The evidence is taken from the
    #     PRODUCTION coordinator's own resolution, with and without the
    #     read-back -- the same object, the same state, the same decision
    #     function.
    disc = {}
    try:
        with_rb = _c2.resource_position
        saved_rb = _c2.als_readback
        _c2.als_readback = None
        without_rb = _c2.resource_position
        _c2.als_readback = saved_rb
        disc = {"target_with_readback": list(with_rb) if with_rb else None,
                "target_without_readback": list(without_rb) if without_rb else None,
                "readback_value": (score.get("readback_trace") or [{}])[-1].get("value")
                if score.get("readback_trace") else None}
    except Exception as exc:
        disc = {"error": f"{type(exc).__name__}: {exc}"}
    # (c) VERIFICATION against the ENVIRONMENT'S OWN ground truth.  The
    #     environment's truth is read by the RUNNER for the verification
    #     record only -- it is NEVER used to plan an action, and it is not
    #     available to the cognitive system.
    truth = tuple(env2.resource_pos)
    tgt = disc.get("target_with_readback")
    ver = {"coordinator_target": list(tgt) if tgt else None,
           "environment_truth": list(truth),
           "match": bool(tgt) and tuple(tgt) == truth,
           "note": "the ground truth is read by the runner for verification "
                   "only; it is never a planning input"}

    # ---- INT-V5-16: the diagnostic fields, for EVERY arm
    out: Dict[str, Any] = {}
    out["arm"] = arm
    out["unit_id"] = unit["unit_id"]
    out["frozen_parameters"] = dict(FROZEN_PARAMETERS)
    out["readback_delay"] = int(FROZEN_PARAMETERS["readback_delay"])
    out["acquisition"] = acq
    out["discrimination"] = disc
    out["verification"] = ver
    out["oracle_instrument_used"] = bool(score.get("oracle_instrument_used"))
    if als_readback:
        out["readback_identity"] = {
            "candidate": als_readback.get("candidate"),
            "config": als_readback.get("config"),
            "delay": als_readback.get("delay"),
            "threshold": als_readback.get("threshold"),
            "decoder_sha256": als_readback.get("decoder_sha256"),
            "checkpoint_sha256": als_readback.get("checkpoint_sha256"),
        }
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
    # The ENCODE happens in the ACQUISITION phase (phase 1); the READ-BACK
    # happens in the TEST phase (phase 2).  Both are reported, each tagged with
    # the phase it belongs to, so the causal chain is auditable.
    out["encode_events"] = (part1.get("encode_events") or []) + [
        dict(e, phase="test") for e in (score.get("encode_events") or [])]
    out["encode_events_acquisition"] = part1.get("encode_events") or []
    out["discovery"] = {
        "phase1_steps": part1.get("steps"),
        "phase1_encode_events": len(part1.get("encode_events") or []),
        "phase2_steps": score.get("steps"),
        "perturbation_fired": bool(score.get("perturbed_forget")),
    }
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


def build_donor_state(donor_seed: int, als_readback: Optional[Dict[str, Any]],
                      r_sense: int, recovery_step_budget: int,
                      parameters: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The A4 (shuffled) donor: ANOTHER seed's ALS state at the encode.

    The donor is produced by running the ACQUISITION phase for a DIFFERENT
    seed and capturing the ALS state at its encode.  It therefore carries a
    DIFFERENT location, which is exactly what the specificity control needs:
    the memory is present and non-empty, but it names the WRONG cell.

    The V5 executor returned ``None`` here, so the A4 manipulation was never
    applied -- the arm silently behaved like the intact arm.
    """
    from .v51_als import V51ALSWorkingMemory
    from .v51_coordinator import V51Coordinator
    env = V51TaskEnv(seed=int(donor_seed), reveal_resource_location=False,
                     r_sense=int(r_sense), recovery_step_budget=int(recovery_step_budget))
    wm = V51ALSWorkingMemory(seed=42, configuration="CFG-TRAINED",
                              checkpoint=FROZEN_CHECKPOINT["path"],
                              require_checkpoint_sha256=FROZEN_CHECKPOINT["sha256"],
                              cue_codebook=(als_readback or {}).get("cue_prototypes"),
                              cue_cells=(als_readback or {}).get("cue_cells"))
    coord = V51Coordinator(env=env, working_memory=wm, associative_memory=None,
                           als_readback=als_readback, episode_id=f"donor-{donor_seed}")
    for _ in range(int(recovery_step_budget) * 8):
        coord.step_once()
        coord.maybe_encode_perceived()
        if coord.encode_events():
            return wm.capture()
    return None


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
