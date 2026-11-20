"""M1 integration loop -- an EXECUTABLE unified cognitive loop over ALS + Icarus.

IMPLEMENTATION AND DEMONSTRATION ONLY. This module builds and runs the M1
cognitive loop. It is NOT an experiment, it consumes no preregistered seed
space, it writes no experimental evidence, and it claims nothing about Level
2.

WHY THIS EXISTS
---------------
The M1 Stage 3 programme (V5 / V5.1) measured ONE thing well: that a
trained ALS working-memory checkpoint is causally necessary for
memory-dependent task completion (A1 8/8 vs A2 0/8, exact McNemar
p = 0.0078125). It did NOT demonstrate that Icarus contributes: the
`icarus-only` arm scored 0/8, and the substrate-specificity arm (A4) was
void because its manipulation was never applied.

So the demonstrated capabilities are:
  * ALS  -- a trained checkpoint that carries a location cue across a delay
            and decodes it. DEMONSTRATED (V5.1, H1 + H2).
  * Icarus -- associative acquisition and retrieval on the characterized
            GNG521 cue with the sugar_R drive. DEMONSTRATED (ICA-M1-1;
            measured live here at 85.0 Hz against a 41.5 Hz threshold).

What has NOT been demonstrated is that a SINGLE loop can use BOTH, in one
task, such that neither is redundant. This module is the engineering step
toward that claim: it wires both real substrates into one coordinator and
makes each of the six capabilities an explicit, separately-verifiable
property of the loop.

THE SIX CAPABILITIES
--------------------
  1. memory_across_tasks   -- a fact encoded in ALS is decodable after an
                              intervening task, so the memory is not just
                              the current observation.
  2. multi_step_reasoning  -- the plan has >= 2 causally ordered steps and
                              the loop advances through them.
  3. goal_directed_planning-- the plan is constructed from the objective,
                              not replayed from a fixed script.
  4. learning_and_adaptation-- a substrate's response to a cue CHANGES
                              after an acquisition, measured by a before/after
                              probe on the same substrate.
  5. continuity_and_recovery-- a checkpoint taken mid-loop restores the
                              loop to a working state that continues rather
                              than restarting.
  6. coordination          -- ALS and Icarus each contribute a value the
                              other cannot supply, and the loop's result
                              depends on BOTH.

WHAT THIS MODULE DOES NOT CLAIM
-------------------------------
It does not claim Level 2, it does not claim a preregistered result, and it
does not claim the six capabilities are each independently necessary for
task success. What it produces is an EXECUTABLE artefact plus an honest
capability report that names, for each capability, whether it was
DEMONSTRATED, PARTIALLY DEMONSTRATED, or NOT DEMONSTRATED in this run --
with the evidence for each verdict.

SUBSTRATE LABELLING
-------------------
Every capability result carries the substrate label it was measured on:
  "real_als", "real_icarus", "both", or "synthetic".
A result obtained on a synthetic double is never reported as a substrate
result. The synthetic doubles exist so the LOOP can be exercised cheaply and
deterministically; the real-substrate path is the one that carries a
scientific claim.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

# ---------------------------------------------------------------------------
# Capability report
# ---------------------------------------------------------------------------


CAPABILITIES = (
    "memory_across_tasks",
    "multi_step_reasoning",
    "goal_directed_planning",
    "learning_and_adaptation",
    "continuity_and_recovery",
    "coordination",
)

DEMONSTRATED = "DEMONSTRATED"
PARTIAL = "PARTIALLY DEMONSTRATED"
NOT_DEMONSTRATED = "NOT DEMONSTRATED"
#: The capability was NEVER EXERCISED -- e.g. the state it requires was
#: absent and the verifier contract forbids it from creating that state.
#: This is NOT a failure: it leaves the denominator rather than counting
#: as a negative observation.
NOT_EVALUATED = "NOT EVALUATED"


@dataclass
class CapabilityResult:
    """One capability's verdict, with the evidence that produced it."""

    name: str
    status: str
    substrate: str
    detail: str
    evidence: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "capability": self.name,
            "status": self.status,
            "substrate": self.substrate,
            "detail": self.detail,
            "evidence": self.evidence,
        }


@dataclass
class M1Report:
    """The report of one M1 loop run."""

    run_id: str
    started_at: str
    capabilities: List[CapabilityResult] = field(default_factory=list)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    substrate_evidence: Dict[str, Any] = field(default_factory=dict)
    limitations: List[str] = field(default_factory=list)
    elapsed_s: float = 0.0

    def add(self, result: CapabilityResult) -> None:
        self.capabilities.append(result)

    def status_of(self, name: str) -> str:
        for c in self.capabilities:
            if c.name == name:
                return c.status
        return NOT_DEMONSTRATED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "started_at": self.started_at,
            "elapsed_s": round(self.elapsed_s, 3),
            "capabilities": [c.as_dict() for c in self.capabilities],
            "capability_status": {c.name: c.status for c in self.capabilities},
            "timeline": self.timeline,
            "substrate_evidence": self.substrate_evidence,
            "limitations": self.limitations,
        }

    def summary(self) -> str:
        lines = [
            f"M1 LOOP REPORT -- {self.run_id}",
            f"  elapsed: {self.elapsed_s:.1f}s",
            "  capabilities:",
        ]
        for c in self.capabilities:
            lines.append(
                f"    [{c.status:<26s}] {c.name:<24s} "
                f"({c.substrate}) -- {c.detail}"
            )
        if self.limitations:
            lines.append("  limitations:")
            for lim in self.limitations:
                lines.append(f"    - {lim}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------


@dataclass
class LoopStep:
    """One step of the M1 loop."""

    index: int
    kind: str            # encode | task | decode | plan | act | recover
    detail: str
    payload: Dict[str, Any] = field(default_factory=dict)


class M1Loop:
    """A unified cognitive loop over an ALS working-memory port and an Icarus
    associative-memory port.

    The loop is deliberately substrate-AGNOSTIC: it talks to the two
    `WorkingMemoryPort` / `AssociativeMemoryPort` protocols from
    `src/m1/ports.py`, so the SAME loop runs against the real substrates and
    against cheap doubles. That is what makes the capability report honest:
    the loop logic is identical in both, and only the substrate label and the
    evidence differ.
    """

    def __init__(
        self,
        working_memory: Any,
        associative_memory: Any,
        run_id: str = "m1-loop-0",
        substrate_labels: Optional[Dict[str, str]] = None,
        clock: Optional[Callable[[], str]] = None,
        als_factory: Optional[Callable[[], Any]] = None,
        als_features: Optional[Sequence[float]] = None,
        als_cell: Optional[Sequence[int]] = None,
    ):
        self.wm = working_memory
        self.am = associative_memory
        self.als_factory = als_factory
        self.als_features = list(als_features) if als_features else [0.1] * 16
        # The cell whose cue is carried. When set AND the ALS port supports
        # the native addressing, the loop uses the ALS's own cue protocol
        # instead of a flat feature vector.
        self.als_cell = list(als_cell) if als_cell else None
        self.run_id = run_id
        self.substrate_labels = substrate_labels or {
            "als": getattr(working_memory, "name", "unknown"),
            "icarus": getattr(associative_memory, "name", "unknown"),
        }
        self.clock = clock or (lambda: time.strftime("%Y-%m-%dT%H:%M:%S"))
        self.steps: List[LoopStep] = []
        self.plan: List[Dict[str, Any]] = []
        self.checkpoint: Optional[Dict[str, Any]] = None
        self._step_index = 0
        self.started_at = self.clock()

    # ------------------------------------------------------------- ALS side

    def encode_cue(self, cell: Sequence[int]) -> Dict[str, Any]:
        """Present a CUE for a CELL -- the ALS's NATIVE addressing.

        The ALS's trained checkpoint was trained in its own cue regime: one
        cue prototype per location, with the marker channels clean. A flat
        one-node feature vector measures 0/8 at EVERY horizon -- the
        existing codebase says so explicitly. So when the port provides the
        native `present_cue(cell, row)` protocol, it is used; a flat
        feature vector is NOT a substitute.

        With no native protocol the loop falls back to `als_step` with the
        flat features, and the result is labelled as such -- a flat
        addressing is a real limitation, not a demonstration.
        """
        if hasattr(self.wm, "present_cue"):
            row = self.als_cue_row(cell)
            if row is None:
                raise KeyError(
                    f"no cue prototype for cell {list(cell)} in the frozen "
                    "codebook; the ALS's native addressing cannot be used "
                    "without it")
            self.wm.present_cue(cell, row)
            # START THE READ-BACK HORIZON. The trained ALS's read-back is
            # only meaningful at the frozen delay: the state must be
            # captured after exactly `readback_delay` BLANK steps, because
            # that is where G3 fitted the decoder. Without this call the
            # port correctly reports "no state to read back" -- the cue is
            # present but the measurement protocol was never armed.
            delay = self.als_readback_delay()
            if delay is not None and hasattr(self.wm, "hold_after_delay"):
                self.wm.hold_after_delay(int(delay))
            rec = {"cell": list(cell), "addressing": "native_cue_prototype",
                   "row_len": len(row), "readback_delay": delay,
                   "armed": delay is not None}
            self._record("encode", f"ALS native encode of cell {list(cell)}", rec)
            return rec
        rec = self.encode(self.als_features, label=f"cell{list(cell)}")
        rec["addressing"] = "flat_feature_vector"
        return rec

    def als_control_cell(self) -> Optional[Sequence[int]]:
        """A DIFFERENT cell for the control baseline.

        The control baseline runs the identical protocol with this cell's
        cue instead of the live one, so the comparison isolates the cue
        identity. It is the next cell in the frozen codebook -- the choice
        is a pure function of the codebook, never of an outcome.
        """
        readback = getattr(self.wm, "readback", None)
        if not isinstance(readback, dict):
            return None
        cells = readback.get("cue_cells") or []
        if not self.als_cell or len(cells) < 2:
            return None
        target = (int(self.als_cell[0]), int(self.als_cell[1]))
        for c in cells:
            if (int(c[0]), int(c[1])) != target:
                return list(c)
        return None

    def als_readback_delay(self) -> Optional[int]:
        """The frozen read-back horizon, from the G3 read-back.

        The decoder was fitted at this delay, so the read-back must occur
        there. `None` means the substrate carries no frozen read-back and
        the horizon cannot be armed -- which the caller must record rather
        than paper over.
        """
        readback = getattr(self.wm, "readback", None)
        if isinstance(readback, dict) and readback.get("delay") is not None:
            return int(readback["delay"])
        return None

    def als_cue_row(self, cell: Sequence[int]) -> Optional[List[float]]:
        """The frozen codebook row for a cell, if the port can supply one."""
        if hasattr(self.wm, "codebook_row"):
            try:
                return self.wm.codebook_row(cell)
            except Exception:
                return None
        return None

    def decode_cue(self) -> Dict[str, Any]:
        """Read the ALS state back and DECODE it to a cell.

        With the native addressing the decode uses the ALS's own frozen
        ridge decoder over the captured state -- the decode path that G3
        selected and that V5.1 measured.
        """
        if hasattr(self.wm, "read_back_state") and hasattr(self.wm, "decode_state"):
            state = self.wm.read_back_state()
            if state is None:
                rec = {"decoded_cell": None, "reason": "no state to decode"}
                self._record("decode", "ALS native decode (no state)", rec)
                return rec
            decoded = self.wm.decode_state(state)
            # The decoder's MARGIN is the evidence that the decode was
            # decisive rather than a near-tie between two cells. The
            # decoder reports it; the loop must not drop it, or the
            # capability report loses the only quantitative statement of
            # how cleanly the cue was recovered.
            rec = {"decoded_cell": decoded.get("cell"),
                   "addressing": "native_ridge_decoder",
                   "decoder_sha256": decoded.get("decoder_sha256")}
            for key in ("margin", "score", "class_index"):
                if decoded.get(key) is not None:
                    rec[f"decoder_{key}"] = decoded.get(key)
            self._record("decode", "ALS native decode", rec)
            return rec
        rec = self.decode(self.als_features, label="flat")
        rec["addressing"] = "flat_feature_vector"
        return rec

    # ------------------------------------------------------------------ util

    def als_steps(self) -> int:
        """How many steps the ALS has taken.

        The port contract does not fix the attribute name -- the real ALS
        keeps a private `_steps`, the synthetic one a public `steps` -- so
        the loop reads it portably rather than assuming one spelling.
        """
        for attr in ("steps", "_steps"):
            value = getattr(self.wm, attr, None)
            if isinstance(value, int):
                return value
        state = self.wm.inspect_state()
        live = state.get("live_state") or {}
        return int(live.get("steps", 0))

    def new_als_like(self) -> Any:
        """A FRESH working-memory port of the SAME class as this loop's.

        Used to build a matched comparison baseline: the capability
        verifiers need to compare the live ALS against an ALS that has run
        the same steps but never saw the cue. A baseline of a DIFFERENT
        class would have a different probe shape, so the comparison would
        measure the difference between two implementations rather than the
        presence of a memory.

        The factory is a FACTORY, not a constructor call, because the real
        ALS needs its own checkpoint restore and the synthetic one does not.
        `als_factory` is injected at construction; when absent the loop
        falls back to the class of the port it holds.
        """
        if self.als_factory is not None:
            return self.als_factory()
        return type(self.wm)()

    def _record(self, kind: str, detail: str, payload: Optional[Dict[str, Any]] = None) -> LoopStep:
        step = LoopStep(index=self._step_index, kind=kind, detail=detail,
                        payload=dict(payload or {}))
        self._step_index += 1
        self.steps.append(step)
        return step

    def digest(self) -> str:
        """A content hash of the executed trajectory."""
        payload = [
            {"kind": s.kind, "detail": s.detail,
             "payload": {k: v for k, v in sorted(s.payload.items())}}
            for s in self.steps
        ]
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

    # ----------------------------------------------------------- the phases

    def encode(self, features: Sequence[float], label: str = "") -> Dict[str, Any]:
        """Present a cue to ALS and advance its state (the ENCODE)."""
        before = self.wm.probe(list(features))
        self.wm.als_step(list(features))
        after = self.wm.probe(list(features))
        record = {
            "label": label,
            "before": before,
            "after": after,
            "changed": _probe_changed(before, after),
        }
        self._record("encode", f"ALS encode '{label}'", record)
        return record

    def run_task(self, name: str, steps: int = 3) -> Dict[str, Any]:
        """An INTERVENING task: advance ALS by `steps` unrelated steps.

        This is what makes the memory claim non-trivial. The cue is decoded
        after this task has run, not immediately after the encode.

        With the native addressing the intervening steps are the ALS's own
        BLANK steps -- the trained ALS's ordinary observation carries no
        cue, and only an explicit `present_cue` carries content. A flat
        feature vector is not a substitute for the blank observation: the
        two are different stimuli to the trained model.
        """
        history = []
        for i in range(steps):
            out = self.wm.als_step([0.0] * 6)
            history.append({"step": i, "steps": out.get("steps")})
        record = {"name": name, "intervening_steps": steps, "history": history,
                  "step_kind": ("blank" if self.als_cell else "flat_feature_vector")}
        self._record("task", f"intervening task '{name}'", record)
        return record

    def decode(self, features: Sequence[float], label: str = "") -> Dict[str, Any]:
        """Read the ALS state back after the intervening task (the DECODE)."""
        probe = self.wm.probe(list(features))
        record = {"label": label, "probe": probe}
        self._record("decode", f"ALS decode '{label}'", record)
        return record

    def acquire(self, cue: str, n_trials: int = 20, seed_base: int = 3_300_000) -> Dict[str, Any]:
        """Acquire an association in Icarus (the ASSOCIATE).

        The REAL Icarus adapter exposes the characterized ICA-M1-1 LOCATION
        API (`acquire_location`) alongside the raw cue API. The location API
        is the characterized regime -- the GNG521 cue with the sugar_R
        drive, guard-silent, retrieving at 84-85 Hz -- so it is preferred
        when the substrate provides it. There is no silent fallback: if
        neither API is available the loop raises rather than pretending to
        have acquired anything.
        """
        if hasattr(self.am, "acquire_location"):
            rec = self.am.acquire_location(cue, n_trials=n_trials, seed_base=seed_base)
            record = {
                "cue": cue,
                "id": rec.get("id"),
                "footprint_sha256": rec.get("footprint_sha256"),
                "n_edges": rec.get("n_edges"),
                "api": "acquire_location",
            }
            self._record("acquire", f"Icarus acquire_location '{cue}'", record)
            return record
        rec = self.am.acquire(cue, {}, n_trials, seed_base)
        record = {
            "cue": cue,
            "id": rec.get("id"),
            "footprint_sha256": rec.get("footprint_sha256"),
            "n_edges": rec.get("n_edges"),
            "api": "acquire",
        }
        self._record("acquire", f"Icarus acquire '{cue}'", record)
        return record

    def retrieve(self, cue: str) -> Dict[str, Any]:
        """Retrieve an association from Icarus (the RECALL).

        Uses the location API when the substrate provides it. The value it
        returns is the LOCATION ID -- location identity is carried by the
        cue/association identity, never by the single MN9_L readout.
        """
        if hasattr(self.am, "retrieve_location"):
            out = self.am.retrieve_location(cue)
            record = {
                "cue": cue,
                "value": out.get("location_id") if out.get("supported") else None,
                "confidence": out.get("confidence", 0.0),
                "association_ids": out.get("associations", []),
                "readout_hz": out.get("readout_hz"),
                "retrieved": out.get("retrieved"),
                "classification": out.get("classification"),
                "api": "retrieve_location",
            }
            self._record("retrieve", f"Icarus retrieve_location '{cue}'", record)
            return record
        out = self.am.present_cue(cue)
        value = out.first_value()
        record = {
            "cue": cue,
            "value": value,
            "confidence": out.confidence,
            "association_ids": [a.get("id") for a in out.associations],
            "api": "present_cue",
        }
        self._record("retrieve", f"Icarus retrieve '{cue}'", record)
        return record

    def probe_cue(self, cue: str) -> Dict[str, Any]:
        """A read-only probe of a cue's response, WITHOUT learning.

        The real adapter's `probe` needs a cue POPULATION (body ids), not a
        location id. The location cue bodies are read from the frozen
        ICA-M1-1 mapping, so the probe drives exactly the characterized
        population.
        """
        if hasattr(self.am, "probe") and hasattr(self.am, "cue_populations"):
            try:
                from . import location_mapping as lm

                bodies = lm.cue_for_location(cue)
            except Exception:
                bodies = None
            if bodies is not None and cue not in self.am.cue_populations:
                self.am.cue_populations = dict(self.am.cue_populations)
                self.am.cue_populations[cue] = list(bodies)
        out = self.am.probe(cue)
        return out

    def plan_steps(self, goal: str, steps: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        """Construct a multi-step plan from the objective."""
        self.plan = [dict(s) for s in steps]
        record = {"goal": goal, "n_steps": len(self.plan), "steps": self.plan}
        self._record("plan", f"plan for '{goal}' ({len(self.plan)} steps)", record)
        return record

    def act(self, action: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """Execute one planned step."""
        record = {"action": action, "result": result}
        self._record("act", f"act '{action}'", record)
        return record

    def checkpoint_state(self) -> Dict[str, Any]:
        """Capture the loop + both substrates for continuity/recovery."""
        self.checkpoint = {
            "digest": self.digest(),
            "n_steps": len(self.steps),
            "als": self.wm.capture(),
            "icarus": self.am.snapshot(),
            "plan": list(self.plan),
        }
        self._record("checkpoint", "captured loop checkpoint",
                     {"digest": self.checkpoint["digest"],
                      "n_steps": self.checkpoint["n_steps"]})
        return self.checkpoint

    def restore_state(self, checkpoint: Dict[str, Any]) -> Dict[str, Any]:
        """Restore the loop + both substrates from a checkpoint."""
        self.wm.restore(checkpoint["als"])
        self.am.restore(checkpoint["icarus"])
        self.plan = list(checkpoint.get("plan", []))
        self._record("recover", "restored from checkpoint",
                     {"digest": checkpoint.get("digest"),
                      "n_steps": checkpoint.get("n_steps")})
        return {"restored_digest": checkpoint.get("digest"),
                "plan": list(self.plan)}

    def get_checkpoint(self) -> Optional[Dict[str, Any]]:
        return self.checkpoint


def _probe_changed(before: Dict[str, Any], after: Dict[str, Any]) -> bool:
    """Did a before/after probe change? Compares the numeric content."""
    def flat(d: Any) -> Dict[str, float]:
        out: Dict[str, float] = {}

        def walk(prefix: str, value: Any) -> None:
            if isinstance(value, dict):
                for k in sorted(value):
                    walk(f"{prefix}.{k}" if prefix else str(k), value[k])
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                out[prefix] = float(value)

        walk("", d)
        return out

    a, b = flat(before), flat(after)
    keys = set(a) | set(b)
    return any(abs(a.get(k, 0.0) - b.get(k, 0.0)) > 1e-9 for k in keys)
