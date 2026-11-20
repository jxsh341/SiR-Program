"""V5.1 — the coordinator with an ALS read-back in the decision path.

Implements INT-V5-08 .. INT-V5-12 from
``docs/M1_STAGE3_V5_STATE_INTERFACE_SPEC.md``.

WHY THIS EXISTS (verified 2026-11-15):
The frozen ``Coordinator`` writes ALS state and never reads it back:

  * ``coordinator.py:260-265`` -- ``als_step(features)`` then
    ``self.state.working_memory = {"als_state_ref": "opaque-handle", ...}``;
  * ``coordinator.py:185-191`` -- ``current_goal`` is
    ``planner.current_goal(position, inventory, door_open, resource_position,
    goal_position)`` -- no ALS term;
  * ``coordinator.py:96-122`` -- ``resource_position`` reads the objective or
    the ASSOCIATIVE memory -- no ALS term.

So ALS was observationally inert: enabling/disabling it produced byte
identical trajectories on all five V4 seeds.

V5 adds ONE decision-relevant read-back: when the coordinator needs the
resource's location and no other channel can supply it, it asks the ALS.
Critically (INT-V5-12) it does NOT fall back to a world-derived coordinate
when the read-back fails -- it reports failure honestly, because a silent
fallback would re-introduce the very leak V5 closes.

The frozen ``src/m1/coordinator.py`` is NOT modified: ``V51Coordinator`` is a
subclass, so the v3 and v4 frozen manifests keep their pins intact.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from .coordinator import Coordinator, LoopConfig
from .environment import Action, ActionResult, Observation, WALL
from .journal import ExecutionJournal
from .planner import GOAL_DELIVER, GOAL_DOOR, GOAL_KEY, GOAL_RESOURCE, Planner
from .v51_parameters import FROZEN_PARAMETERS
from .v51_planner import V51Planner
from .state import CognitiveState

Cell = Tuple[int, int]


class V51Coordinator(Coordinator):
    """Coordinator whose resource-location decision may be driven by ALS.

    New behaviour relative to the frozen ``Coordinator``:

    * ``resource_position`` resolves through the ALS read-back when no other
      channel can supply the location (INT-V5-08);
    * every read-back is journalled with its value, margin, threshold and the
      ALS state digest (INT-V5-11);
    * when the read-back is unavailable or below threshold, the coordinator
      reports honest failure and NEVER substitutes a world-derived
      coordinate (INT-V5-12).
    """

    def __init__(
        self,
        env,
        working_memory=None,
        associative_memory=None,
        journal: Optional[ExecutionJournal] = None,
        planner: Optional[Planner] = None,
        config: Optional[LoopConfig] = None,
        episode_id: str = "ep-0",
        reveal_resource_location: bool = False,
        als_readback: Optional[Dict[str, Any]] = None,
        allow_oracle: bool = False,
        als_codebook: Optional[Dict[str, Any]] = None,
    ):
        #: Frozen G3 selection output: {"candidate": ..., "config": ...,
        #: "threshold": ..., "decoder": ...}.  None -> no ALS read-back is
        #: available and the ALS arm fails honestly (INT-V5-12).
        self.als_readback = dict(als_readback) if als_readback else None
        # The ENCODE addressing (the cue codebook) is INDEPENDENT of the
        # DECODE (the read-back).  Disabling the read-back must not disable
        # the encode -- otherwise the acquisition phase could not encode what
        # it discovered, which is exactly the V5 circularity (D3).
        #
        # The codebook is therefore its OWN parameter.  The ACQUISITION phase
        # runs with NO read-back (so the discovery cannot depend on the memory
        # it creates) but WITH the codebook (so it can encode what it found).
        self.als_codebook = None
        cb = als_codebook
        if cb is None and als_readback:
            cb = {
                "cue_prototypes": als_readback.get("cue_prototypes"),
                "cue_cells": als_readback.get("cue_cells"),
                "delay": als_readback.get("delay"),
            }
        if cb:
            self.als_codebook = {
                "cue_prototypes": cb.get("cue_prototypes"),
                "cue_cells": cb.get("cue_cells"),
                "delay": cb.get("delay"),
            }
        self._swept_cells: set = set()
        self._associative_acquired = False
        self._readback_trace: List[Dict[str, Any]] = []
        self._readback_used = False
        self._encode_events: List[Dict[str, Any]] = []
        # ORACLE isolation: the flag is OFF by default and is set ONLY by the
        # gate scripts that own the oracle instrument.
        self._allow_oracle = bool(allow_oracle)
        self._oracle_used = False
        self._encode_failures: List[Dict[str, Any]] = []
        self._last_readback: Optional[Dict[str, Any]] = None
        super().__init__(
            env=env,
            working_memory=working_memory,
            associative_memory=associative_memory,
            journal=journal,
            # the discovery-corrected goal order (see v51_planner.py)
            planner=planner or V51Planner(),
            config=config,
            episode_id=episode_id,
            reveal_resource_location=reveal_resource_location,
        )

    # --------------------------------------------------------- ALS read-back

    def _do_readback(self) -> Dict[str, Any]:
        """INT-V5-09 -- the single ALS read-back interface.

        Calls only the ALS port's existing READ-ONLY methods:
        ``live_query("availability")``, ``live_query("summary")``,
        ``live_query("state_digest")``, ``live_digest()``,
        ``inspect_state()``, ``probe(features)``.  Nothing here simulates an
        unsupported query.
        """
        out: Dict[str, Any] = {
            "supported": False,
            "value": None,
            "margin": None,
            "state_digest": None,
            "contract_version": None,
            "reason": "",
            "step": self.env.step,
        }
        wm = self.working_memory
        if not self.als_readback:
            out["reason"] = "no_readback_selected"
            return out
        candidate = (self.als_readback or {}).get("candidate")
        if candidate == "ORACLE":
            # The G4/G5 gate's best-possible-memory oracle.  A GATE INSTRUMENT
            # ONLY.
            #
            # ISOLATION (owner requirement, 2026-11-16): the oracle answers
            # with the TRUE resource cell, so it must be unreachable from an
            # experimental arm.  Three independent guards:
            #   (a) the runner NEVER constructs an ORACLE read-back -- it
            #       loads the G3-fitted decoder, whose candidate is "C5";
            #   (b) the coordinator refuses an ORACLE read-back unless the
            #       episode was explicitly opened with ``allow_oracle=True``,
            #       which only the GATE scripts do;
            #   (c) an ORACLE read-back is recorded in the episode's evidence
            #       as ``oracle_instrument``, so an arm that somehow carried
            #       one would be visible in the record.
            #
            # The oracle deliberately precedes the encode guard: it stands in
            # for the BEST POSSIBLE MEMORY, so it must be able to answer in
            # exactly the state where the real memory would be asked for it.
            if not getattr(self, "_allow_oracle", False):
                out["reason"] = "oracle_not_permitted_in_this_episode"
                return out
            cell = (self.als_readback or {}).get("oracle_cell")
            if cell:
                out["value"] = list(cell)
                out["margin"] = 1.0
                out["candidate"] = "ORACLE"
                out["supported"] = True
                self._oracle_used = True
            else:
                out["reason"] = "no_oracle_cell"
            return out
        # The ADAPTER says whether a cue is held: the encode happened in the
        # ACQUISITION phase and the read-back happens in the TEST phase, and
        # the two are separated by a checkpoint (different coordinator
        # objects).  The adapter's hold fields cross that boundary.
        encoded = bool(self._encode_events)
        if hasattr(wm, "has_encoded_cue"):
            encoded = bool(wm.has_encoded_cue)
        if not encoded:
            # C2 (V5 §3.4) -- a read-back taken BEFORE anything has been
            # encoded is OUT OF CONTRACT: the ALS holds no cue, so the
            # decoder's answer is an artefact of the projection, not a
            # memory.  Measured 2026-11-16: before the encode the decoder
            # returned the cell (2,4) and the coordinator planned towards it
            # -- the agent walked to a cell the resource was never at.  With
            # no encode there is no read-back and the coordinator explores.
            out["reason"] = "no_encode_yet"
            return out
        if wm is None:
            out["reason"] = "no_als_adapter"
            return out
        try:
            if hasattr(wm, "live_query"):
                avail = wm.live_query("availability")
                summ = wm.live_query("summary")
                out["supported"] = bool(avail.get("supported", False))
                out["contract_version"] = summ.get("contract_version")
            if hasattr(wm, "live_digest"):
                out["state_digest"] = wm.live_digest()
        except Exception as exc:  # a substrate read-back must never crash the loop
            out["reason"] = f"readback_error:{type(exc).__name__}"
            return out
        if not out["supported"]:
            out["reason"] = out["reason"] or "als_contract_unsupported"
            return out

        # Name the location.  The candidate + configuration + decoder were
        # frozen by gate G3 BEFORE any experimental seed was accessed, so the
        # read-back here is a FIXED function of the ALS state -- it does not
        # choose a metric at run time.
        candidate = (self.als_readback or {}).get("candidate")
        decoder_blob = (self.als_readback or {}).get("decoder")
        if candidate in ("C4", "C5") and decoder_blob:
            from .v51_als import RidgeCellDecoder
            decoder = RidgeCellDecoder.from_dict(decoder_blob)
            vec = None
            if hasattr(wm, "read_back_state"):
                # the state AT the frozen horizon -- the decoder was fitted
                # there, so reading it elsewhere is out of distribution
                vec = wm.read_back_state()
            elif hasattr(wm, "state_vector"):
                vec = wm.state_vector()
            if vec is not None:
                got = decoder.predict(vec)
                out["value"] = got.get("value")
                out["margin"] = got.get("margin")
                out["candidate"] = candidate
                out["decoder_nearest_cell"] = got.get("nearest_cell")
            else:
                out["reason"] = "no_state_vector"
        elif candidate in ("C1", "C2", "C3"):
            # Presence-only candidates: they can report a score but they CANNOT
            # name a location, so they are not eligible as the primary
            # read-back (prereg §2b.1).
            out["reason"] = "presence_only_candidate"
        return out

    def _encode_location(self, cell: Cell) -> None:
        """INT-V5-10 -- encode a location token into ALS.

        The token is written into the ALS through its normal step path, with
        the location carried in dedicated feature channels.  The encoding is
        recorded so the causal chain (encode -> retrieve -> decide -> verify)
        is auditable.
        """
        wm = self.working_memory
        if wm is None:
            return
        x, y = cell
        # The encode goes through the ALS's NATIVE cue addressing (D1): the
        # trained ALS was trained to carry a CUE identity through blank delay
        # steps, addressed through the cue channels of the graph observation.
        # A flat feature vector on one node measures 0/8 at every horizon --
        # it is the addressing, not the substrate.
        prototypes = (self.als_codebook or {}).get("cue_prototypes")
        cells = (self.als_codebook or {}).get("cue_cells")
        features: Optional[List[float]] = None
        cue_row: Optional[List[float]] = None
        addressing = "flat_features"
        try:
            if prototypes and cells and hasattr(wm, "present_cue"):
                # The NATIVE addressing: the location's cue prototype is
                # presented through the ALS's own cue protocol.  A flat
                # feature vector measures 0/8 at every horizon -- it is the
                # ADDRESSING, not the substrate.
                from .v51_als import cue_row_for_cell
                row = cue_row_for_cell(cell, prototypes, cells)
                if row is None:
                    self._encode_failures.append({
                        "step": self.env.step, "cell": [x, y],
                        "error": "cell_not_in_codebook"})
                    return
                # the INTENDED row is handed to the substrate, which verifies
                # it against its own frozen codebook before presenting it
                wm.present_cue(cell, row)
                cue_row = row
                addressing = "native_cue"
                # The ALS now holds at the FROZEN horizon: it advances exactly
                # `readback_delay` blank steps and is then held until the
                # retrieval, so the read-back always occurs inside the regime
                # G3 validated.
                if hasattr(wm, "hold_after_delay"):
                    wm.hold_after_delay(int((self.als_codebook or {}).get(
                        "delay", FROZEN_PARAMETERS["readback_delay"])))
            else:
                features = [
                    self.env.agent[0] / 8.0,
                    self.env.agent[1] / 6.0,
                    1.0 if "key" in self.env.inventory else 0.0,
                    1.0 if "resource" in self.env.inventory else 0.0,
                    1.0 if self.env.door_open else 0.0,
                    self.env.step / 100.0,
                    x / 8.0,
                    y / 6.0,
                ]
                wm.als_step(features)
        except Exception as exc:
            # The failure must be DIAGNOSTICABLE: an encode that silently
            # does nothing is the V5 failure mode.  The reason is recorded.
            self._encode_failures.append({"step": self.env.step, "cell": [x, y],
                                          "error": f"{type(exc).__name__}: {exc}"})
            return
        rec = {"step": self.env.step, "cell": [x, y], "features": features,
               "addressing": addressing, "cue_row": cue_row}
        self._encode_events.append(rec)
        self.journal.append("als", "als_encode", **rec)

    def maybe_encode_perceived(self) -> None:
        """D3 -- encode the PERCEIVED resource cell (the acquisition trigger).

        The agent discovers the resource by SENSING its neighbourhood: the
        cell enters its belief map as a perceived world feature.  Encoding it
        HERE is what breaks the V5 circularity -- the acquisition phase must
        be able to encode what it finds without depending on the memory it is
        about to create.

        The encoding is a legitimate perception-derived input: the cell came
        from the agent's own map, populated only by standing on a cell or by
        the ``sense`` action.  No privileged channel is involved.
        """
        if self._encode_events:
            return
        # The encode is an ALS-specific operation: with no ALS there is
        # nothing to encode into.  (Without this guard the ALS-off arms
        # raised a TypeError on a None working memory.)
        wm = self.working_memory
        if wm is None:
            return
        # The encode happens ONCE.  The adapter is the source of truth: the
        # ACQUISITION phase encodes, the TEST phase must not re-encode (a
        # second encode would reset the ALS state and destroy the memory it
        # is supposed to carry across the boundary).
        if hasattr(wm, "has_encoded_cue") and wm.has_encoded_cue:
            return
        cell = self.perceived_resource_cell()
        if cell is None:
            return
        self._encode_location(cell)

    def maybe_acquire_associative(self) -> None:
        """D3 -- the ASSOCIATIVE substrate acquires the location at DISCOVERY.

        Symmetric with the ALS encode: whichever substrate carries the
        location must take it when the agent DISCOVERS it, not when it
        picks the item up.  The pickup now happens in the memory-dependent
        TEST phase -- after the location has been withheld -- so a substrate
        that acquired at the pickup would acquire it too late to be useful.

        The value acquired is the PERCEIVED cell -- the agent's own knowledge
        from its belief map -- never a world-derived coordinate.  (The frozen
        coordinator's own learning path derives it from the world truth; it
        is disabled in every arm, and this path replaces it.)
        """
        if self.associative_memory is None or not self.config.memory_enabled:
            return
        if getattr(self, "_associative_acquired", False):
            return
        cell = self.perceived_resource_cell()
        if cell is None:
            return
        try:
            self.associative_memory.acquire(
                cue=self.config.resource_cue,
                drive={"value": [int(cell[0]), int(cell[1])], "kind": "resource_location"},
                n_trials=1,
                seed_base=self.env.seed,
            )
            self._associative_acquired = True
            self.journal.append("coordinator", "associative_acquire",
                                cell=[int(cell[0]), int(cell[1])],
                                cue=self.config.resource_cue, step=self.env.step)
        except Exception:
            return

    def _maybe_encode_resource(self) -> None:
        """Encode the resource's location at the moment it is DISCOVERED.

        Discovery is a permitted interaction: the agent physically reaches the
        resource and picks it up.  At that moment the cell is known to the
        agent (it stood there) but NOT to any later channel, because the
        P1-memory perturbation will invalidate the belief.  The encode is
        what puts it into ALS.

        The trigger is the PICK event (``last_pick_item == "resource"``),
        because that is the unambiguous discovery moment -- the agent cannot
        pick up a resource it has not reached.
        """
        if self._encode_events:
            return
        if getattr(self.env, "last_pick_item", None) != "resource":
            return
        cell = tuple(self.env.agent)
        self._encode_location(cell)

    # -------------------------------------------------------- decision path

    def perceived_resource_cell(self) -> Optional[Cell]:
        """D3 -- the resource cell the agent has PERCEIVED, or None.

        The cell is read from the agent's OWN BELIEF MAP -- the same map the
        planner already consults.  It is populated only by legitimate
        interaction: standing on a cell or sensing within ``r_sense``.  There
        is no privileged channel, no oracle and no environment query here.

        This is what breaks the V5 circularity: the ACQUISITION phase can
        FIND the resource by sensing (and therefore encode it) without
        depending on the memory it is about to create.  In the TEST phase the
        P1-memory perturbation invalidates the belief, so this returns None
        and the ALS read-back is the only remaining source.
        """
        env = self.env
        if not getattr(env, "belief_contains_resource", None):
            return None
        if not env.belief_contains_resource():
            return None
        cell = env.belief_resource_cell()
        return tuple(cell) if cell else None

    @property
    def resource_position(self) -> Optional[Cell]:
        """INT-V5-08 -- resolution order for the resource's location.

        1. the objective (only in arms where that is legitimate);
        2. the ASSOCIATIVE memory (Icarus), when enabled;
        3. the PERCEIVED cell -- the agent's own belief map (D3).  This is
           legitimate perception, not privilege: the cell is there because the
           agent sensed or stood on it.  It is what makes the acquisition
           phase able to DISCOVER the resource it will encode;
        4. the ALS read-back, when enabled and above the frozen threshold;
        5. otherwise ``None`` -> honest failure.

        Step 5 must NOT fall back to a world-derived coordinate: that would
        re-introduce the leak and make every negative control pass.
        """
        obj = self.state.active_objective or {}
        at = (obj.get("acquire_resource") or {}).get("at")
        if at:
            return tuple(at)

        if self.config.memory_enabled and self.associative_memory is not None:
            try:
                retrieval = self.associative_memory.present_cue(self.config.resource_cue)
                value = retrieval.first_value()
            except Exception:
                value = None
            if value is not None:
                if isinstance(value, str):
                    from . import location_mapping as lm
                    return lm.canonical_cell_for_location(value)
                return tuple(value)

        # D3: the PERCEIVED cell (the agent's own belief map).  In the
        # acquisition phase this is how the resource is found; in the test
        # phase the perturbation has invalidated it, so it is None and the
        # ALS read-back below is the only remaining source.
        perceived = self.perceived_resource_cell()
        if perceived is not None:
            return perceived

        # ALS read-back — the V5.1 decision-relevant channel.
        rb = self._do_readback()
        self._last_readback = rb
        used = False
        cell: Optional[Cell] = None
        margin = rb.get("margin")
        threshold = (self.als_readback or {}).get("threshold")
        if rb.get("supported") and rb.get("value") is not None:
            if threshold is None or (margin is not None and margin >= threshold):
                cell = tuple(rb["value"])
                used = True
                self._readback_used = True
            else:
                rb["reason"] = "below_threshold"
        else:
            rb["reason"] = rb["reason"] or "unsupported"

        entry = {
            "step": rb.get("step"),
            "supported": rb.get("supported"),
            "value": list(cell) if cell else None,
            "margin": margin,
            "threshold": threshold,
            "state_digest": rb.get("state_digest"),
            "contract_version": rb.get("contract_version"),
            "decision": "used" if used else "not_used",
            "reason": rb.get("reason", ""),
        }
        self._readback_trace.append(entry)
        self.journal.append("coordinator", "als_readback", **entry)
        return cell

    def step_once(self) -> Optional[ActionResult]:
        """The frozen nine-stage loop, with the encode hook added.

        The encode hook fires when the agent's belief about the resource
        first becomes available -- the discovery event that starts the
        causal chain.
        """
        result = super().step_once()
        self._maybe_encode_resource()
        return result


    # ------------------------------------------------------------ exploration
    # D3 -- the legitimate discovery path.
    #
    # The agent does NOT receive the resource's coordinates from anywhere.
    # It DISCOVERS them by SENSING its neighbourhood: the ``sense`` action
    # reveals the cells within ``r_sense`` and writes what it found into the
    # agent's OWN BELIEF MAP.  A cell the agent has sensed is therefore
    # legitimately known to it, and the coordinator may plan towards it.
    #
    # This is NOT an oracle: the only inputs are the task's own actions
    # (``move_*``, ``sense``) and the agent's own belief map.  The resource's
    # true cell is never consulted -- the exploration policy is driven by the
    # BELIEF map, which by construction never contains the resource's cell
    # until the agent has actually sensed it (gate G1 enforces that).

    def _exploration_cells(self) -> List[Cell]:
        """The cells to sweep, in a FIXED deterministic order.

        The order is row-major over the belief map's non-wall cells.  It does
        not depend on the resource's true position, so it cannot leak it.
        """
        grid = self.env.known_grid()
        cells: List[Cell] = []
        for y, row in enumerate(grid):
            for x, ch in enumerate(row):
                if ch == WALL:
                    continue
                cells.append((x, y))
        return cells

    def _exploration_action(self, observation) -> Optional[Action]:
        """One step of the systematic sweep: move to the next cell, then sense.

        Returns ``None`` when no sweep cell is reachable, so the base loop
        can report failure honestly.
        """
        if self.working_memory is None and False:
            return None
        pos = tuple(observation.position)
        grid = self.env.known_grid()
        blocked = observation.known_blocked
        door_open = observation.door_open
        sensed = set(getattr(self.env, "_observed", set()) or set())
        # the cells already swept -- those the agent has stood on or sensed
        swept = set(self._swept_cells)
        for cell in self._exploration_cells():
            if cell in swept:
                continue
            path = self.planner.path(grid, pos, cell, door_open, blocked)
            if path is None:
                # unreachable -- mark it swept so the sweep makes progress
                self._swept_cells.add(cell)
                continue
            if len(path) <= 1:
                # we are there: SENSE.  This is the legitimate observation.
                self._swept_cells.add(cell)
                self.journal.append("coordinator", "exploration_sense",
                                    cell=list(cell), step=self.env.step)
                return Action("sense")
            # move one step along the path
            nxt = path[1]
            if nxt[0] > pos[0]:
                act = Action("move_east")
            elif nxt[0] < pos[0]:
                act = Action("move_west")
            elif nxt[1] > pos[1]:
                act = Action("move_south")
            else:
                act = Action("move_north")
            self.journal.append("coordinator", "exploration_move",
                                from_cell=list(pos), to_cell=list(nxt),
                                target=list(cell), step=self.env.step)
            return act
        return None

    def _plan_stale(self, goal: str, observation) -> bool:
        """Staleness, with the GOAL-CHANGE detection the frozen check misses.

        The frozen check compares the goal with the MOST RECENT belief -- but
        the current goal has already been appended to the beliefs by stage 4,
        so the comparison is always against itself and a genuine goal change
        is never detected.  That never mattered in v3/v4 (the goal never
        changed mid-episode); in V5.1 it does, because the agent DISCOVERS
        the resource and the goal changes from DELIVER to RESOURCE.

        V5.1 compares the goal with the PREVIOUS belief, so the plan is
        rebuilt when the dependency chain actually changes.
        """
        prev = None
        for belief in reversed(self.state.beliefs[:-1]):
            if "current_goal" in belief:
                prev = belief["current_goal"]
                break
        if prev is not None and prev != goal:
            return True
        return super()._plan_stale(goal, observation)

    def _next_action(self, goal: str, observation):
        """The frozen action selection, with the exploration hook.

        When the goal is the resource and NO channel can supply its location
        -- not the objective, not Icarus, not the ALS read-back, not the
        agent's belief -- the agent EXPLORES instead of declaring failure.
        This is what lets the ACQUISITION phase discover the resource without
        depending on the memory it is about to create (D3).
        """
        if goal == GOAL_RESOURCE and self.resource_position is None:
            action = self._exploration_action(observation)
            if action is not None:
                self.journal.append(
                    "coordinator", "action_selected", action=action.as_dict(),
                    goal=goal, plan_id=None, plan_hash=None,
                    reason="exploration_discover_resource",
                )
                return action
        return super()._next_action(goal, observation)

    # ------------------------------------------------------------- reporting

    def readback_trace(self) -> List[Dict[str, Any]]:
        return list(self._readback_trace)

    def encode_events(self) -> List[Dict[str, Any]]:
        return list(self._encode_events)

    def memory_readback_used(self) -> bool:
        return self._readback_used

    def oracle_instrument_used(self) -> bool:
        """Whether the ORACLE gate instrument was used in this episode.

        Recorded in every episode's evidence so that an arm which somehow
        carried an oracle read-back would be VISIBLE in the record.
        """
        return bool(getattr(self, "_oracle_used", False))
