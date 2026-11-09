"""A mock Cadence-side agent for IPC conformance testing.

It is deliberately NOT Cadence: it is a stand-in that implements the agent
side of docs/CADENCE_IPC_PROTOCOL.md exactly as written, so that the host side
can be tested without a Cadence dependency, and so that the agent-side
conformance checklist can be tested against a known implementation.

Behaviour it must exhibit for the checklist:

  * rejects an unknown schema_version with `unsupported_version`
  * rejects an unknown message type with `unsupported_message_type`
  * echoes every id exactly
  * advertises only capabilities it implements
  * returns a settlement record on every step_result
  * reports `refused: true` rather than guessing when it cannot settle
  * does not update its parameters when `teach` is false
  * is reproducible from the seed alone
  * exits cleanly on shutdown

It runs as a child process: newline-delimited JSON on stdin, on stdout.
"""

from __future__ import annotations

import json
import os
import random
import sys
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import (  # noqa: E402
    ProtocolError, SCHEMA_VERSION, decode, encode, error_response,
    settlement_record,
)

#: the capabilities this mock actually implements. The host may ask for more;
#: the point of the checklist item is that the agent advertises only what it
#: implements, and the HOST refuses to proceed with a reduced capability.
IMPLEMENTED = ("observation", "teacher", "reward", "settlement_record",
               "episode_boundary")


class Agent:
    def __init__(self) -> None:
        self.capabilities = list(IMPLEMENTED)
        self.seed: Optional[int] = None
        self.inputs = 0
        self.actions = 0
        self.options: Dict[str, Any] = {}
        self.rng: Optional[random.Random] = None
        self.episode = -1
        self.history: List[str] = []
        self.steps: int = 0
        self.step_index: int = 0
        # the agent's own state. It is never sent over the wire.
        self.weights: Dict[str, float] = {"bias": 0.0}
        self.updates: int = 0
        self.audit: List[Dict[str, Any]] = []

    # -- the agent's "equilibrium": a deterministic iterative solve that either
    #    qualifies or does not. It is a stand-in for Cadence's settling.
    def _solve(self, observation: List[float], teach: bool, teacher: Optional[Any]) -> Dict[str, Any]:
        assert self.rng is not None
        tolerance = float(self.options.get("tolerance", 0.01))
        budget = int(self.options.get("budget", 64))
        # a configured "unsettleable" step exercises the refusal path
        refuse_at = self.options.get("refuse_at_steps")
        if isinstance(refuse_at, (list, tuple)) and self.step_index in [int(v) for v in refuse_at]:
            return {"refused": True,
                    "settlement": settlement_record(residual=float("inf"), steps=0,
                                                   budget=budget, tolerance=tolerance,
                                                   qualified=False, row_qualified=False)}
        target = sum(float(v) for v in observation)
        residual = 1.0
        steps = 0
        while residual > tolerance and steps < budget:
            residual *= 0.5
            steps += 1
        if teach and teacher is not None:
            # a teach=True step MAY update the agent's parameters
            self.weights["bias"] += 0.1 * float(teacher if isinstance(teacher, (int, float))
                                                 else (1.0 if teacher else 0.0))
            self.updates += 1
        action = [1.0, 0.0] if (target + self.weights["bias"]) >= 0.5 else [0.0, 1.0]
        return {"refused": False,
                "action": action,
                "settlement": settlement_record(residual=residual, steps=steps,
                                               budget=budget, tolerance=tolerance,
                                               qualified=residual <= tolerance,
                                               row_qualified=True,
                                               max_residual=residual,
                                               damping_halvings=0,
                                               stagnation_checks=steps // 8)}

    # -- message handling ----------------------------------------------------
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
            self.options = message.get("options") or {}
            self.rng = random.Random(self.seed)
            self.weights = {"bias": 0.0}
            self.updates = 0
            return {"schema_version": SCHEMA_VERSION, "type": "configured", "id": request_id,
                    "seed": self.seed}
        if mtype == "episode_begin":
            self.episode = int(message.get("episode", 0))
            self.history = list(message.get("history") or [])
            self.steps = int(message.get("steps", 0))
            self.step_index = 0
            return {"schema_version": SCHEMA_VERSION, "type": "episode_started",
                    "id": request_id, "episode": self.episode}
        if mtype == "step":
            self.step_index += 1
            observation = message.get("observation") or []
            teacher = message.get("teacher")
            teach = bool(message.get("teach", False))
            outcome = self._solve(observation, teach, teacher)
            self.audit.append({"episode": self.episode, "teach": teach,
                               "teacher": teacher, "refused": outcome["refused"],
                               "updates_after": self.updates})
            reply = {"schema_version": SCHEMA_VERSION, "type": "step_result",
                     "id": request_id, "refused": outcome["refused"],
                     "settlement": outcome["settlement"]}
            if not outcome["refused"]:
                reply["action"] = outcome["action"]
            return reply
        if mtype == "episode_end":
            return {"schema_version": SCHEMA_VERSION, "type": "episode_ended",
                    "id": request_id, "episode": self.episode}
        if mtype == "shutdown":
            return {"schema_version": SCHEMA_VERSION, "type": "shutdown_ack",
                    "id": request_id}
        return error_response(request_id, "unsupported_message_type",
                              f"unknown message type {mtype!r}")


def main() -> int:
    agent = Agent()
    out = sys.stdout
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = decode(line)
        except ProtocolError as exc:
            # a malformed message is answered, not fatal: the connection
            # continues, and the error carries the protocol's code
            out.write(encode(exc.to_message("0")))
            out.flush()
            continue
        try:
            reply = agent.handle(message)
        except ProtocolError as exc:
            reply = exc.to_message(message.get("id") if isinstance(message, dict) else "0")
        if reply is not None:
            out.write(encode(reply))
            out.flush()
        if isinstance(message, dict) and message.get("type") == "shutdown":
            break
    # a test-only audit trail, OUTSIDE the protocol (never on the wire)
    audit_path = os.environ.get("CADENCE_IPC_AGENT_AUDIT")
    if audit_path:
        with open(audit_path, "w", encoding="utf-8") as fh:
            json.dump({"updates": agent.updates, "audit": agent.audit}, fh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
