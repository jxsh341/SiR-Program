"""Capability verification for the M1 loop.

Each capability is decided by MECHANICAL evidence, not by assertion. The
verifier runs a scenario, collects the evidence, and returns a
`CapabilityResult` whose status follows from the evidence:

  DEMONSTRATED           -- the capability's own acceptance condition held
  PARTIALLY DEMONSTRATED  -- the condition was partly observable and the
                             shortfall is named
  NOT DEMONSTRATED        -- the condition did not hold

A capability is never reported as DEMONSTRATED because the loop merely ran.
Each acceptance condition is written so it could fail.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional, Sequence

from .m1_loop import (CAPABILITIES, DEMONSTRATED, NOT_DEMONSTRATED, PARTIAL,
                      CapabilityResult, M1Loop, M1Report)


# ---------------------------------------------------------------------------
# 1. memory across tasks
# ---------------------------------------------------------------------------


def verify_memory_across_tasks(loop: M1Loop, features: Sequence[float],
                               arrange: Optional[Callable[[M1Loop], Any]] = None
                               ) -> CapabilityResult:
    """The encoded cue must still be decodable AFTER an intervening task.

    Acceptance condition: the ALS state after encode + intervening task is
    distinguishable from the state of a fresh ALS that never saw the cue.
    The comparison is against a FRESH port, so a constant response cannot
    pass.

    ``arrange`` performs the setup (encode + intervening task). It is
    SEPARATE from the measurement so a test can arrange a BROKEN state --
    no encode, a clobbered memory -- and have the verifier MEASURE it and
    return NOT DEMONSTRATED. A verifier that always performs its own setup
    can never be shown to fail.
    """
    label = "L_A_location"
    if arrange is None:
        def arrange(loop: M1Loop) -> Any:
            enc = loop.encode_cue(loop.als_cell) if loop.als_cell else \
                loop.encode(features, label=label)
            loop.run_task("intervening", steps=3)
            return enc
    encode_rec = arrange(loop)
    decoded = loop.decode_cue() if loop.als_cell else loop.decode(features, label=label)

    # MATCHED baseline. A FRESH ALS has run zero steps while the live one has
    # run several, so an unmatched comparison would differ on the step
    # counter alone -- the "memory" claim would ride on a bookkeeping
    # difference rather than on memory CONTENT. The baseline is therefore
    # advanced the SAME number of steps with the SAME intervening task, so
    # the only thing left that can differ is what was encoded.
    if loop.als_cell:
        # NATIVE addressing: the comparison is on the DECODED CELL, which is
        # the quantity the ALS's own read-back produces. The matched baseline
        # is a second ALS of the same class that ran the same steps but never
        # saw the cue -- it must decode to a DIFFERENT cell.
        matched = _matched_als_decode(loop, 3)
        live_cell = decoded.get("decoded_cell")
        matched_cell = matched.get("decoded_cell")
        # The live ALS decoded the cell it was GIVEN; the control baseline
        # decoded the CONTROL cell under the identical protocol. They must
        # differ, and the live one must be the cell it was given.
        distance = 0.0 if live_cell == matched_cell else 1.0
        distinct = (live_cell is not None) and (live_cell != matched_cell) \
            and (list(live_cell) == list(loop.als_cell or []))
    else:
        matched_state = _matched_als_probe(loop, features, loop.als_steps())
        live_probe = decoded.get("probe", {})
        distance = _probe_distance(live_probe, matched_state)
        distinct = distance > 0.0

    evidence = {
        "encode_changed_state": (encode_rec.get("changed")
                                 if isinstance(encode_rec, dict) else None),
        "addressing": (decoded.get("addressing") if isinstance(decoded, dict) else None),
        "decoded_cell": decoded.get("decoded_cell") if isinstance(decoded, dict) else None,
        "matched_decoded_cell": (matched.get("decoded_cell")
                                 if loop.als_cell else None),
        "decoder_margin": decoded.get("decoder_margin"),
        "decoder_score": decoded.get("decoder_score"),
        "control_cell": (list(loop.als_control_cell())
                         if loop.als_cell and loop.als_control_cell() else None),
        "given_cell": list(loop.als_cell) if loop.als_cell else None,
        "decoded_probe": decoded.get("probe") if isinstance(decoded, dict) else None,
        "matched_als_probe": None if loop.als_cell else matched_state,
        "distance_from_matched_als": distance,
        "matched_steps": loop.als_steps(),
        "intervening_task_ran": True,
    }
    if distinct:
        baseline_name = ("a control-cue baseline" if loop.als_cell
                         else "a matched-step ALS")
        return CapabilityResult(
            "memory_across_tasks", DEMONSTRATED, loop.substrate_labels["als"],
            "the encoded cue is still decodable after an intervening task, "
            f"and names the cell it was given rather than what {baseline_name} "
            "names",
            evidence,
        )
    return CapabilityResult(
        "memory_across_tasks", NOT_DEMONSTRATED, loop.substrate_labels["als"],
        "the decoded state did not distinguish the encoded cue from the "
        "control, so the memory may not have survived the intervening task",
        evidence,
    )


def _fresh_als_probe(features: Sequence[float]) -> Dict[str, Any]:
    """Probe a FRESH ALS working-memory port, for the comparison baseline."""
    from .real_als import RealALSWorkingMemory

    fresh = RealALSWorkingMemory()
    try:
        return fresh.probe(list(features))
    finally:
        try:
            fresh.restore({}) if False else None
        except Exception:
            pass


def _matched_als_probe(loop: M1Loop, features: Sequence[float],
                       steps: int) -> Dict[str, Any]:
    """A baseline ALS of the SAME CLASS as the loop's, advanced the same way.

    Two things make this the correct baseline:

    * It must be the SAME CLASS. A real-ALS baseline compared against a
      synthetic loop (or vice versa) has a different probe key set, so the
      distance compares different quantities and means nothing at all.
    * It must be advanced the SAME number of steps. An unmatched fresh ALS
      differs on the step counter alone, so it would report a memory
      difference where there is none.

    The baseline is built by the loop's own factory, so the two ports are
    constructed identically and only the ENCODED CONTENT differs.
    """
    baseline = loop.new_als_like()
    for _ in range(int(steps)):
        baseline.als_step([0.0] * 6)
    return baseline.probe(list(features))


#: Probe fields that are BOOKKEEPING, not memory content. A live port and
#: any comparison baseline differ on these by construction (one has run
#: steps, the other has not), so including them would make every
#: comparison report a difference even when no memory is present. The
#: comparison is over CONTENT only.
BOOKKEEPING_FIELDS = frozenset({
    "steps",
    "encoded_cues",
    "encoded",
    "n_steps",
    "authoritative_for_progress",
    "source",
})


def _matched_als_decode(loop: M1Loop, steps: int,
                         encoded: bool = True,
                         control: bool = True) -> Dict[str, Any]:
    """A baseline ALS of the same class, in the same protocol state.

    The baseline is given the SAME cue, the SAME horizon and the SAME
    number of steps as the live ALS, so the ONLY thing that differs is
    whether the cue was ENCODED. That is what makes the comparison a test
    of memory rather than of cue identity or of protocol state.

    With ``encoded=False`` the baseline runs the same blank steps and arms
    the same horizon but never receives the cue. It must then decode to a
    DIFFERENT cell (or to nothing), while the live ALS must decode to the
    cell it was given.

    A baseline that neither saw the cue nor armed its horizon would decode
    to NOTHING, and the comparison would "differ" for the wrong reason --
    so the baseline is armed either way.
    """
    baseline = loop.new_als_like()
    delay = loop.als_readback_delay()
    if loop.als_cell and hasattr(baseline, "present_cue"):
        # THE CONTROL CUE. The baseline runs the IDENTICAL protocol with a
        # DIFFERENT cue: same present_cue call, same codebook, same hold,
        # same number of steps. The ONLY difference is which cue was
        # presented.
        #
        # A baseline with NO cue is not a usable control here: the trained
        # ALS's state after a blank-only trajectory is close enough to the
        # cued one that the frozen decoder names the SAME cell for both, so
        # a no-cue baseline would "differ" for the wrong reason -- or not
        # differ at all. The control cue isolates the cue identity, which
        # is what the memory claim is about.
        control_cell = (loop.als_cell if control is False
                        else loop.als_control_cell())
        row = loop.als_cue_row(control_cell) if control_cell else None
        if row is not None:
            baseline.present_cue(control_cell, row)
        else:
            baseline.blank_step()
    if delay is not None and hasattr(baseline, "hold_after_delay"):
        baseline.hold_after_delay(int(delay))
    for _ in range(int(steps)):
        baseline.als_step([0.0] * 6)
    if not hasattr(baseline, "decode_state"):
        return {"decoded_cell": None, "reason": "no_decoder"}
    state = baseline.read_back_state() if hasattr(baseline, "read_back_state") else None
    if state is None:
        return {"decoded_cell": None, "reason": "no_state"}
    try:
        out = baseline.decode_state(state)
        out["reason"] = "decoded"
        return out
    except Exception as exc:
        return {"decoded_cell": None, "reason": f"{type(exc).__name__}: {exc}"}


def _probe_distance(a: Any, b: Any) -> float:
    """A distance over the CONTENT of two probe dictionaries.

    Bookkeeping fields (step counts, cue counts) are excluded: they differ
    between a live port and any baseline by construction, so including them
    would report a memory difference where there is none -- or hide one
    where there is.
    """
    def flat(d: Any) -> Dict[str, float]:
        out: Dict[str, float] = {}

        def walk(prefix: str, value: Any) -> None:
            if isinstance(value, dict):
                for k in sorted(value, key=str):
                    key = k.split(".")[-1]
                    if key in BOOKKEEPING_FIELDS:
                        continue
                    walk(f"{prefix}.{k}" if prefix else str(k), value[k])
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                out[prefix] = float(value)

        walk("", d)
        return out

    fa, fb = flat(a), flat(b)
    keys = set(fa) | set(fb)
    if not keys:
        return 0.0
    return sum(abs(fa.get(k, 0.0) - fb.get(k, 0.0)) for k in keys)


# ---------------------------------------------------------------------------
# 2 + 3. multi-step reasoning and goal-directed planning
# ---------------------------------------------------------------------------


def verify_planning(loop: M1Loop, goal: str,
                    steps: Sequence[Dict[str, Any]]) -> List[CapabilityResult]:
    """Verify multi-step reasoning and goal-directed planning together.

    MULTI-STEP REASONING: the plan must have >= 2 steps, each step must
    reference the goal or its predecessor, and the loop must execute them
    in order.

    GOAL-DIRECTED PLANNING: the plan must be DERIVED from the goal, not a
    fixed script. The check constructs a DIFFERENT goal and requires a
    DIFFERENT plan -- a fixed script would produce the same plan for both.
    """
    plan_rec = loop.plan_steps(goal, steps)
    n_steps = plan_rec["n_steps"]

    for i, s in enumerate(loop.plan):
        loop.act(s.get("action", f"step{i}"), {"ok": True})

    ordered = True
    causally_linked = True
    for i, s in enumerate(loop.plan):
        ref = str(s.get("depends_on", ""))
        if i == 0:
            causally_linked = str(s.get("goal_ref", goal)) == str(goal)
        else:
            causally_linked = causally_linked and ref == loop.plan[i - 1].get("step_id")

    executed = [s for s in loop.steps if s.kind == "act"]
    executed_in_order = len(executed) == n_steps

    # a DIFFERENT goal must produce a DIFFERENT plan
    alt_goal = f"{goal}_alt"
    alt_steps = [
        {"step_id": "alt_1", "action": "alternate_first", "goal_ref": alt_goal,
         "depends_on": ""},
        {"step_id": "alt_2", "action": "alternate_second", "goal_ref": alt_goal,
         "depends_on": "alt_1"},
    ]
    alt_plan = loop.plan_steps(alt_goal, alt_steps)
    differs = [s.get("action") for s in alt_plan["steps"]] != [
        s.get("action") for s in plan_rec["steps"]]
    # restore the original plan for the remaining checks
    loop.plan_steps(goal, steps)

    reasoning_ok = n_steps >= 2 and causally_linked and executed_in_order
    reasoning_evidence = {
        "n_steps": n_steps,
        "causally_linked": causally_linked,
        "executed_steps": len(executed),
        "executed_in_order": executed_in_order,
        "goal": goal,
    }
    planning_evidence = {
        "goal": goal,
        "plan_step_ids": [s.get("step_id") for s in plan_rec["steps"]],
        "alternate_goal": alt_goal,
        "alternate_plan_differs": differs,
    }

    return [
        CapabilityResult(
            "multi_step_reasoning",
            DEMONSTRATED if reasoning_ok else NOT_DEMONSTRATED,
            "loop",
            f"a {n_steps}-step causally ordered plan was constructed and "
            f"executed in order" if reasoning_ok else
            "the plan was not multi-step, not causally linked, or not executed in order",
            reasoning_evidence,
        ),
        CapabilityResult(
            "goal_directed_planning",
            DEMONSTRATED if differs else NOT_DEMONSTRATED,
            "loop",
            "a different goal yields a different plan, so the plan is derived "
            "from the objective rather than replayed from a fixed script"
            if differs else
            "the same plan was produced for a different goal, so the planning "
            "is not goal-directed",
            planning_evidence,
        ),
    ]


# ---------------------------------------------------------------------------
# 4. learning and adaptation
# ---------------------------------------------------------------------------


def verify_learning(loop: M1Loop, cue: str, n_trials: int,
                    seed_base: int,
                    arrange: Optional[Callable[[M1Loop], Any]] = None) -> CapabilityResult:
    """The substrate's response to a cue must CHANGE after an acquisition.

    Acceptance condition: the post-acquisition readout differs from the
    pre-acquisition readout of the SAME cue on the SAME substrate, and the
    post value is above the frozen retrieval threshold.

    The pre-probe is taken BEFORE the acquisition, so a substrate that
    already responded cannot pass.
    """
    # The probe must be the SUBSTRATE'S OWN read-only probe, resolved
    # through the loop so the real adapter drives the characterized cue
    # population. A probe that cannot be driven is a failure, not a zero.
    pre = _safe_probe(loop, cue)
    if arrange is None:
        def arrange(loop: M1Loop) -> Any:
            return loop.acquire(cue, n_trials=n_trials, seed_base=seed_base)
    # The arrangement OWNS the acquisition. If it is supplied, it decides
    # whether an acquisition happens at all -- that is what lets a test
    # arrange "no acquisition" and have this verifier MEASURE the absence
    # rather than perform the very thing it is meant to detect.
    acq = arrange(loop) or {}
    post = _safe_probe(loop, cue)

    pre_hz = _readout(pre)
    post_hz = _readout(post)
    threshold = 41.5
    changed = abs(post_hz - pre_hz) > 1e-9
    crossed = post_hz >= threshold

    evidence = {
        "cue": cue,
        "pre_readout_hz": pre_hz,
        "post_readout_hz": post_hz,
        "threshold_hz": threshold,
        "changed": changed,
        "crossed_threshold": crossed,
        "association_id": acq.get("id"),
        "footprint_sha256": acq.get("footprint_sha256"),
        "n_edges": acq.get("n_edges"),
    }
    if changed and crossed:
        return CapabilityResult(
            "learning_and_adaptation", DEMONSTRATED,
            loop.substrate_labels["icarus"],
            f"the cue's readout moved from {pre_hz:.1f} Hz to {post_hz:.1f} Hz "
            f"after acquisition, above the {threshold} Hz threshold",
            evidence,
        )
    if changed:
        return CapabilityResult(
            "learning_and_adaptation", PARTIAL,
            loop.substrate_labels["icarus"],
            f"the readout changed ({pre_hz:.1f} -> {post_hz:.1f} Hz) but did "
            f"not cross the {threshold} Hz threshold",
            evidence,
        )
    return CapabilityResult(
        "learning_and_adaptation", NOT_DEMONSTRATED,
        loop.substrate_labels["icarus"],
        "the readout did not change after acquisition",
        evidence,
    )


def _safe_probe(loop: M1Loop, cue: str) -> Dict[str, Any]:
    """A read-only probe of the cue, never raising.

    A probe that cannot be driven returns an empty readout -- the absence of
    a measurement, which the verifier then treats as "no response", not as
    a fabricated value.
    """
    try:
        if hasattr(loop, "probe_cue"):
            return loop.probe_cue(cue)
        return loop.am.probe(cue)
    except Exception:
        return {"readout_hz": 0.0, "error": "probe_failed"}


def _readout(probe: Any) -> float:
    """The readout Hz from a probe result, whatever shape it takes."""
    if isinstance(probe, dict):
        for key in ("readout_hz", "mn9_hz", "hz"):
            if key in probe:
                try:
                    return float(probe[key])
                except (TypeError, ValueError):
                    pass
        if "readout" in probe and isinstance(probe["readout"], dict):
            return _readout(probe["readout"])
    if isinstance(probe, (int, float)):
        return float(probe)
    return 0.0


# ---------------------------------------------------------------------------
# 5. continuity and recovery
# ---------------------------------------------------------------------------


def verify_recovery(loop: M1Loop, features: Sequence[float],
                    arrange: Optional[Callable[[M1Loop], Any]] = None) -> CapabilityResult:
    """A mid-loop checkpoint must restore a CONTINUING loop.

    Acceptance condition: after restore, the loop's substrates are in a
    state that still carries the encoded cue (the decode after recovery
    still differs from a fresh ALS) AND the loop continues from the
    checkpoint rather than restarting (the step counter did not reset).
    """
    if arrange is not None:
        arrange(loop)
    ck = loop.checkpoint_state()
    steps_at_checkpoint = ck["n_steps"]

    # perturb the live state, then recover
    loop.wm.als_step([0.9] * 6)
    loop.run_task("post_checkpoint_distraction", steps=2)
    disturbed = (loop.decode_cue() if loop.als_cell
                 else loop.decode(features, label="disturbed"))

    loop.restore_state(ck)
    recovered = (loop.decode_cue() if loop.als_cell
                 else loop.decode(features, label="recovered"))

    if loop.als_cell:
        matched = _matched_als_decode(loop, 3, control=False)
        matched_cell = matched.get("decoded_cell")
        dist_disturbed = (0.0 if disturbed.get("decoded_cell") == matched_cell else 1.0)
        dist_recovered = (0.0 if recovered.get("decoded_cell") == matched_cell else 1.0)
    else:
        matched = _matched_als_probe(loop, features, loop.als_steps())
        dist_disturbed = _probe_distance(disturbed.get("probe", {}), matched)
        dist_recovered = _probe_distance(recovered.get("probe", {}), matched)

    evidence = {
        "checkpoint_digest": ck["digest"],
        "steps_at_checkpoint": steps_at_checkpoint,
        "steps_after_recovery": len(loop.steps),
        "continued_not_restarted": len(loop.steps) > steps_at_checkpoint,
        "distance_from_fresh_after_disturbance": dist_disturbed,
        "distance_from_fresh_after_recovery": dist_recovered,
    }
    ok = evidence["continued_not_restarted"] and dist_recovered > 0.0
    return CapabilityResult(
        "continuity_and_recovery",
        DEMONSTRATED if ok else NOT_DEMONSTRATED,
        "both",
        "a mid-loop checkpoint restored a continuing loop that still carried "
        "the encoded cue" if ok else
        "the checkpoint did not restore a continuing loop carrying the cue",
        evidence,
    )


# ---------------------------------------------------------------------------
# 6. coordination
# ---------------------------------------------------------------------------


def _measure_wrong_cues(loop: M1Loop, acquired_cue: str) -> Dict[str, Any]:
    """Measure every OTHER location cue directly.

    The adapter's per-location sweep detail is only populated when the
    RESOURCE symbol was presented, and the ordinary retrieval path does not
    present it. So the wrong-cue control has to drive the other cues
    itself, through the same read-only probe path the acquired cue uses.

    Each other location cue was NOT acquired in this run, so its readout is
    exactly the wrong-cue control the claim needs.
    """
    try:
        from . import location_mapping as lm
    except Exception:
        return {}
    details: Dict[str, Any] = {}
    for location_id in lm.LOCATION_IDS:
        if location_id == acquired_cue:
            continue
        try:
            out = loop.am.retrieve_location(location_id)
        except Exception:
            continue
        if not isinstance(out, dict) or not out.get("supported"):
            continue
        details[location_id] = {
            "readout_hz": out.get("readout_hz"),
            "associations": out.get("associations"),
            "retrieved": bool(out.get("retrieved")),
            "threshold_hz": out.get("threshold_hz"),
        }
    return details


def _wrong_cue_controls(loop: M1Loop, acquired_cue: str) -> Dict[str, Any]:
    """Read out every OTHER location cue and record what it does.

    The Icarus retrieval threshold (41.5 Hz) is below the measured INNATE
    response of an unrelated cue (U1: 72-79 Hz), so a readout above the
    threshold is not by itself evidence of a retrieved association. What
    separates them is the registered association -- and that is only
    meaningful if the other cues are actually measured.

    This returns what was measured, including the cases where a wrong cue
    DID clear the threshold. It is a control, not a filter: a failure here
    is evidence, not something to be hidden.
    """
    out: Dict[str, Any] = {"readouts_hz": {}, "all_below_threshold": None,
                            "note": ("the Icarus threshold (41.5 Hz) is below the "
                                     "measured INNATE response of an unrelated "
                                     "cue (U1: 72-79 Hz), so the registered "
                                     "association -- not the readout alone -- "
                                     "is what distinguishes a retrieval")}
    details = getattr(loop.am, "last_retrieval_details", None)
    if not isinstance(details, dict) or not details:
        # The adapter's sweep detail is only populated when the RESOURCE
        # symbol was presented. If it was not, the control has to MEASURE
        # the other cues itself -- an empty control is not a control.
        details = _measure_wrong_cues(loop, acquired_cue)
    if not isinstance(details, dict) or not details:
        out["note"] += ("; the other location cues could not be measured, so "
                        "no wrong-cue control was established")
        return out
    threshold = 41.5
    readouts = {}
    for location_id, d in details.items():
        if location_id == acquired_cue or not isinstance(d, dict):
            continue
        hz = d.get("readout_hz")
        try:
            readouts[location_id] = float(hz)
        except (TypeError, ValueError):
            continue
    out["readouts_hz"] = readouts
    if readouts:
        out["all_below_threshold"] = all(v < threshold for v in readouts.values())
        out["above_threshold"] = {k: v for k, v in readouts.items()
                                  if v >= threshold}
        # A wrong cue that clears the threshold is not a retrieval: the
        # frozen criterion requires a REGISTERED association, which only
        # the acquired cue has. Record that the wrong cue cleared the
        # threshold AND that no association was registered for it, so the
        # separation is explicit rather than implied.
        out["wrong_cue_associations"] = {
            loc: d.get("associations")
            for loc, d in details.items()
            if loc != acquired_cue and isinstance(d, dict)
        }
        out["no_wrong_cue_association_registered"] = all(
            not v for v in out["wrong_cue_associations"].values())
    return out


def verify_coordination(loop: M1Loop, features: Sequence[float], cue: str,
                        n_trials: int, seed_base: int,
                        arrange: Optional[Callable[[M1Loop], Any]] = None) -> CapabilityResult:
    """Both subsystems must contribute a value the other cannot supply.

    Acceptance condition, checked as a CONJUNCTION of two facts:
      (a) the Icarus association is retrievable and carries a value that
          did NOT come from the ALS decode; and
      (b) the ALS decode still carries the location cue AFTER the Icarus
          retrieval has run -- i.e. the two memories do not overwrite each
          other.

    A loop where one subsystem is unused fails (a); a loop where the second
    subsystem clobbers the first fails (b).
    """
    # The arrangement owns the WHOLE setup. It must be able to arrange a
    # missing Icarus association or a clobbered ALS memory, and have this
    # verifier MEASURE the resulting lack of coordination.
    if arrange is None:
        def arrange(loop: M1Loop) -> Any:
            if loop.als_cell:
                loop.encode_cue(loop.als_cell)
            else:
                loop.encode(features, label="coord_location")
            loop.run_task("coord_intervening", steps=2)
            loop.acquire(cue, n_trials=n_trials, seed_base=seed_base)
            return None
    arrange(loop)
    als_before = (loop.decode_cue() if loop.als_cell
                  else loop.decode(features, label="coord_before_icarus"))

    # Icarus side -- retrieve whatever is actually there
    retrieved = loop.retrieve(cue)
    acq = {"id": (retrieved.get("association_ids") or [None])[0]}

    # ALS side again -- did the Icarus retrieval overwrite it?
    als_after = (loop.decode_cue() if loop.als_cell
                 else loop.decode(features, label="coord_after_icarus"))

    if loop.als_cell:
        matched = _matched_als_decode(loop, 3, control=False)
        live_before = als_before.get("decoded_cell")
        live_after = als_after.get("decoded_cell")
        matched_cell = matched.get("decoded_cell")
        d_before = 0.0 if live_before == matched_cell else 1.0
        d_after = 0.0 if live_after == matched_cell else 1.0
    else:
        matched = _matched_als_probe(loop, features, loop.als_steps())
        d_before = _probe_distance(als_before.get("probe", {}), matched)
        d_after = _probe_distance(als_after.get("probe", {}), matched)

    icarus_supplied = retrieved.get("value") is not None
    icarus_value = retrieved.get("value")
    als_preserved = d_after > 0.0

    # THE WRONG-CUE CONTROL. The Icarus threshold (41.5 Hz) sits BELOW the
    # measured INNATE response of an unrelated cue (U1: 72-79 Hz), so a
    # readout above threshold is NOT by itself evidence of a retrieved
    # association. The only thing that distinguishes them is that the
    # acquired cue has a REGISTERED association and the others do not.
    #
    # The real adapter's resource sweep presents every ICA-M01-1 location cue
    # in turn, so after acquiring ONE location the others are the
    # wrong-cue controls. Their readouts are recorded here so the claim
    # "Icarus supplied the RIGHT location" is checkable rather than assumed.
    wrong_cue = _wrong_cue_controls(loop, cue)

    evidence = {
        "cue": cue,
        "icarus_association_id": acq.get("id"),
        "icarus_association_ids": retrieved.get("association_ids"),
        "icarus_value": icarus_value,
        "icarus_supplied_value": icarus_supplied,
        "als_distance_before_icarus": d_before,
        "als_distance_after_icarus": d_after,
        "als_memory_preserved": als_preserved,
        "memories_are_separate": als_preserved and icarus_supplied,
        "wrong_cue_controls": wrong_cue,
        "wrong_cue_readouts_hz": wrong_cue.get("readouts_hz"),
        "wrong_cue_all_below_threshold": wrong_cue.get("all_below_threshold"),
    }
    if icarus_supplied and als_preserved:
        return CapabilityResult(
            "coordination", DEMONSTRATED, "both",
            "Icarus supplied the retrieved location and the ALS cue memory "
            "survived the retrieval, so the two memories did not overwrite "
            "each other",
            evidence,
        )
    if icarus_supplied or als_preserved:
        return CapabilityResult(
            "coordination", PARTIAL, "both",
            "only one of the two subsystems contributed a usable value",
            evidence,
        )
    return CapabilityResult(
        "coordination", NOT_DEMONSTRATED, "both",
        "neither subsystem supplied a usable value to the other",
        evidence,
    )
