"""A REAL Cadence-side agent for IPC conformance testing.

This is the counterpart to `mock_agent.py`: it speaks the same protocol but
drives an actual Cadence brain, so the protocol's agent-side obligations are
tested against the real participant rather than against a stand-in.

It imports Cadence and uses only its public API. No Cadence source is copied,
and it is a research prototype, not a combined distributable.

The mapping from the protocol to Cadence's semantics:

  `configure`    -> `Brain.compose(inputs, actions, seed=seed, **options)`
  `episode_begin`-> `brain.reset()` (a fresh stream; the batch's row identities
                    are retained between calls otherwise)
  `step`         -> `brain.step(observations, reward=..., teacher=...)`
                    Cadence has NO training/inference switch: a step learns
                    from the reward event and from the teacher label. So the
                    protocol's `teach` flag is honoured by passing NEITHER a
                    reward nor a teacher on a `teach: false` step - that is
                    what makes the step non-learning.
  settlement     -> `brain.last_settlement`, whose real keys (qualified,
                    row_qualified, residual, max_residual, steps, budget,
                    tolerance, residual_checks, damping_halvings) are exactly
                    the protocol's certificate fields.
  refusal        -> the solver raises RuntimeError when it cannot qualify the
                    action, and `last_settlement` may be absent or
                    unqualified. Both are reported as `refused: true` with NO
                    action, never as a guess.

Usage:
    PYTHONPATH=<cadence src> python prototypes/cadence_ipc/cadence_agent.py
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import (  # noqa: E402
    ProtocolError, SCHEMA_VERSION, decode, encode, error_response,
    settlement_record,
)

import numpy as np  # noqa: E402
import cadence as cd  # noqa: E402

IMPLEMENTED = ("observation", "teacher", "reward", "settlement_record",
               "episode_boundary")


def to_protocol_settlement(report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Map Cadence's own settlement report onto the protocol's certificate."""
    if not report:
        return settlement_record(residual=float("inf"), steps=0, budget=0,
                                 tolerance=0.0, qualified=False, row_qualified=False)
    residual = report.get("residual")
    if isinstance(residual, (list, tuple, np.ndarray)):
        values = [float(v) for v in np.asarray(residual).ravel()]
        worst = max(values) if values else float("inf")
    else:
        worst = float(residual)
    row_qualified = report.get("row_qualified")
    if isinstance(row_qualified, (list, tuple, np.ndarray)):
        rows = [bool(v) for v in np.asarray(row_qualified).ravel()]
    else:
        rows = [bool(row_qualified)]
    return {
        "residual": worst,
        "steps": int(report.get("steps", 0)),
        "budget": int(report.get("budget", 0)),
        "tolerance": float(report.get("tolerance", 0.0)),
        "qualified": bool(report.get("qualified", False)),
        "row_qualified": all(rows) if rows else False,
        "max_residual": float(report.get("max_residual", worst)),
        "damping_halvings": int(report.get("damping_halvings", 0)),
        "stagnation_checks": int(report.get("stagnation_checks",
                                            report.get("residual_checks", 0))),
    }


class RealCadenceAgent:
    def __init__(self) -> None:
        self.capabilities = list(IMPLEMENTED)
        self.brain = None
        self.seed: Optional[int] = None
        self.inputs = 0
        self.actions = 0
        self.options: Dict[str, Any] = {}
        self.episode = -1
        self.audit: List[Dict[str, Any]] = []

    def handle(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        mtype = message["type"]
        request_id = message["id"]
        if mtype == "hello":
            return {"schema_version": SCHEMA_VERSION, "type": "hello", "id": request_id,
                    "role": "agent", "protocol": "cadence-ipc/1.0",
                    "capabilities": list(self.capabilities)}
        if mtype == "configure":
            self.seed = message.get("seed")
            self.inputs = int(message.get("inputs", 0))
            self.actions = int(message.get("actions", 0))
            self.options = dict(message.get("options") or {})
            # `learning` is the agent's own configuration namespace, applied
            # to the learner's config below - it is NOT a Brain.compose option
            options = {k: v for k, v in self.options.items()
                       if k not in ("tolerance", "budget", "refuse_at_steps",
                                    "learning")}
            self.brain = cd.Brain.compose(self.inputs, self.actions,
                                          seed=int(self.seed or 0), **options)
            # `learning` is the learner's own configuration namespace: the
            # protocol declares `options` opaque to the host, and the agent
            # maps them onto its own config dataclass. A dict is not accepted
            # by Brain.compose, so it is applied here.
            learning = self.options.get("learning")
            if isinstance(learning, dict) and self.brain is not None:
                from dataclasses import replace
                from cadence.learning import LearnerConfig
                known = {f for f in LearnerConfig.__dataclass_fields__ if f in learning}
                self.brain.learner.config = replace(
                    self.brain.learner.config,
                    **{k: learning[k] for k in known})
            return {"schema_version": SCHEMA_VERSION, "type": "configured",
                    "id": request_id, "seed": self.seed}
        if mtype == "episode_begin":
            self.episode = int(message.get("episode", 0))
            if self.brain is not None:
                self.brain.reset()
            return {"schema_version": SCHEMA_VERSION, "type": "episode_started",
                    "id": request_id, "episode": self.episode}
        if mtype == "step":
            return self._step(message, request_id)
        if mtype == "episode_end":
            return {"schema_version": SCHEMA_VERSION, "type": "episode_ended",
                    "id": request_id, "episode": self.episode}
        if mtype == "shutdown":
            return {"schema_version": SCHEMA_VERSION, "type": "shutdown_ack",
                    "id": request_id}
        return error_response(request_id, "unsupported_message_type",
                              f"unknown message type {mtype!r}")

    def _step(self, message: Dict[str, Any], request_id: str) -> Dict[str, Any]:
        if self.brain is None:
            raise ProtocolError("bad_request", "the agent is not configured")
        observation = np.asarray(message.get("observation") or [], dtype=float)
        teacher = message.get("teacher")
        teach = bool(message.get("teach", False))
        reward = message.get("reward")
        # the protocol's `teach` flag decides whether this step may learn:
        # Cadence learns from a reward event and from a teacher label, so a
        # non-teaching step passes neither
        use_reward = reward if teach else None
        use_teacher = teacher if teach else None
        refused = False
        action = None
        try:
            action = self.brain.step(observation.reshape(1, -1),
                                     reward=None if use_reward is None
                                     else np.asarray([use_reward], dtype=float),
                                     teacher=None if use_teacher is None
                                     else np.asarray([use_teacher]))
        except (RuntimeError, ValueError) as exc:
            # the solver could not qualify the action: a legitimate refusal
            refused = True
            self.audit.append({"episode": self.episode, "teach": teach,
                               "teacher_passed": use_teacher is not None,
                               "reward_passed": use_reward is not None,
                               "refused": True,
                               "error": f"{type(exc).__name__}: {exc}"[:200]})
        report = self.brain.last_settlement
        certificate = to_protocol_settlement(report)
        if not refused and not certificate["qualified"]:
            refused = True
        self.audit.append({"episode": self.episode, "teach": teach,
                           "teacher_passed": use_teacher is not None,
                           "reward_passed": use_reward is not None,
                           "refused": refused,
                           "settlement": certificate})
        reply = {"schema_version": SCHEMA_VERSION, "type": "step_result",
                 "id": request_id, "refused": refused, "settlement": certificate}
        if not refused and action is not None:
            reply["action"] = np.asarray(action).ravel().tolist()
        else:
            self.audit.append({"episode": self.episode, "teach": teach,
                               "teacher_passed": use_teacher is not None,
                               "reward_passed": use_reward is not None,
                               "refused": True,
                               "settlement": certificate})
        return reply


def main() -> int:
    agent = RealCadenceAgent()
    out = sys.stdout
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = decode(line)
        except ProtocolError as exc:
            out.write(encode(exc.to_message("0")))
            out.flush()
            continue
        try:
            reply = agent.handle(message)
        except ProtocolError as exc:
            reply = exc.to_message(message.get("id") if isinstance(message, dict) else "0")
        except Exception as exc:  # an internal failure is a protocol error, not a crash
            reply = error_response(message.get("id", "0"), "internal",
                                   f"{type(exc).__name__}: {exc}"[:300])
        if reply is not None:
            out.write(encode(reply))
            out.flush()
        if isinstance(message, dict) and message.get("type") == "shutdown":
            break
    audit_path = os.environ.get("CADENCE_IPC_AGENT_AUDIT")
    if audit_path:
        with open(audit_path, "w", encoding="utf-8") as fh:
            json.dump({"audit": agent.audit}, fh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
