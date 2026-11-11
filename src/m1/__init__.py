"""SiR M1 — Hybrid-side implementation of the WP3 specification.

This package is the Hybrid (coordinator) side of the Minimal Unified Cognitive
Loop. It implements, against `docs/SIR_M1_*.md`:

  * `environment`  — the deterministic M1-GRIDFETCH world (CTR-ENV-1)
  * `journal`      — the authoritative, append-only, hash-chained execution journal
  * `state`        — `cognitive_state.v1`, the shared cognitive-state model
  * `ports`        — the subsystem contracts (ALS working memory, Icarus
                     associative memory, persistence) as structural Protocols
  * `reference`    — REFERENCE implementations of those ports, for CI and for
                     exercising the loop. Results from these are labelled
                     "reference substrate" and can never establish component
                     competence.
  * `real_icarus`  — the same port against the real Icarus `fly/api.py` v1.1.0
                     (`acquire` / `present_cue` / `erase`)
  * `planner`      — the coordinator's explicit dependent-step planner
  * `coordinator`  — the nine-stage cognitive loop, with bounded feedback loops
  * `persistence`  — the checkpoint store (CTR-PERSIST-1)
  * `evaluation`   — the independent scorer (ground truth only) and the
                     learning-verification probe (CTR-EVAL-1)
  * `experiment`   — the condition matrix and the acceptance-criterion scoring

DIScipline, from the WP3 specification:
  * The coordinator owns goals, planning, multi-step processing, evaluation,
    self-regulation and continuity. ALS and Icarus participate only through
    their demonstrated interfaces.
  * The loop never depends on an unqualified mechanism (B3 Arm B is
    unqualified) and never trusts an update signal: learning is only recorded
    as learning after a before/after probe shows a behavioural change.
  * Success is scored from environment ground truth, never from the system's
    own explanations.
  * ALS state is never authoritative for progress: the registered ALS progress
    probe found phase decodable (8/8) but not causally used (2/8), so phase is
    a correlate, not a cause.
"""

from .environment import GridFetchEnv, Action, ActionResult, Observation
from .journal import ExecutionJournal, JournalEntry
from .state import CognitiveState
from .ports import AssociativeMemoryPort, WorkingMemoryPort, RetrievalResult

__all__ = [
    "GridFetchEnv",
    "Action",
    "ActionResult",
    "Observation",
    "ExecutionJournal",
    "JournalEntry",
    "CognitiveState",
    "AssociativeMemoryPort",
    "WorkingMemoryPort",
    "RetrievalResult",
]
