"""V5 — the coordinator with an ALS read-back in the decision path.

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

The frozen ``src/m1/coordinator.py`` is NOT modified: ``V5Coordinator`` is a
subclass, so the v3 and v4 frozen manifests keep their pins intact.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from .coordinator import Coordinator, LoopConfig
from .environment import Action, ActionResult, Observation
from .journal import ExecutionJournal
from .planner import GOAL_DELIVER, GOAL_DOOR, GOAL_KEY, GOAL_RESOURCE, Planner
from .state import CognitiveState

Cell = Tuple[int, int]


class V5Coordinator(Coordinator):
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
    ):
        #: Frozen G3 selection output: {"candidate": ..., "config": ...,
        #: "threshold": ..., "decoder": ...}.  None -> no ALS read-back is
        #: available and the ALS arm fails honestly (INT-V5-12).
        self.als_readback = dict(als_readback) if als_readback else None
        self._readback_trace: List[Dict[str, Any]] = []
        self._readback_used = False
        self._encode_events: List[Dict[str, Any]] = []
        self._last_readback: Optional[Dict[str, Any]] = None
        super().__init__(
            env=env,
            working_memory=working_memory,
            associative_memory=associative_memory,
            journal=journal,
            planner=planner,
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
            # The G4 gate's best-possible-memory oracle.  A GATE INSTRUMENT
            # ONLY: it never runs in an experimental arm, and it does not
            # require an ALS adapter to be present.
            cell = (self.als_readback or {}).get("oracle_cell")
            if cell:
                out["value"] = list(cell)
                out["margin"] = 1.0
                out["candidate"] = "ORACLE"
                out["supported"] = True
            else:
                out["reason"] = "no_oracle_cell"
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
            from .v5_als import RidgeCellDecoder
            decoder = RidgeCellDecoder.from_dict(decoder_blob)
            vec = None
            if hasattr(wm, "state_vector"):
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
        try:
            wm.als_step(features)
        except Exception:
            return
        rec = {"step": self.env.step, "cell": [x, y], "features": features}
        self._encode_events.append(rec)
        self.journal.append("als", "als_encode", **rec)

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

    @property
    def resource_position(self) -> Optional[Cell]:
        """INT-V5-08 -- resolution order for the resource's location.

        1. the objective (only in arms where that is legitimate);
        2. the associative memory (Icarus), when enabled;
        3. the ALS read-back, when enabled and above the frozen threshold;
        4. otherwise ``None`` -> honest failure.

        Step 4 must NOT fall back to a world-derived coordinate: that would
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

        # ALS read-back — the V5 decision-relevant channel.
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

    # ------------------------------------------------------------- reporting

    def readback_trace(self) -> List[Dict[str, Any]]:
        return list(self._readback_trace)

    def encode_events(self) -> List[Dict[str, Any]]:
        return list(self._encode_events)

    def memory_readback_used(self) -> bool:
        return self._readback_used
