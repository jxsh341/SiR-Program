"""cadence-ipc/1.0 - the implementation-neutral wire protocol.

Implements exactly what docs/CADENCE_IPC_PROTOCOL.md specifies: the message
envelope, the seven message types, the error codes, and the framing
(newline-delimited JSON over a pipe). No Cadence source is imported and no
Cadence type appears here - the protocol is implementation-neutral by
construction, and this module is the only place both sides share.

Reference: docs/CADENCE_IPC_PROTOCOL.md
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterator, Optional

SCHEMA_VERSION = "1.0"
PROTOCOL = "cadence-ipc/1.0"

#: every message type the protocol defines: the seven requests and their
#: replies. Both directions are validated with this set.
MESSAGE_TYPES = frozenset({
    # host -> agent
    "hello", "configure", "episode_begin", "step", "episode_end", "shutdown",
    # agent -> host
    "step_result", "episode_result", "configured", "episode_started",
    "episode_ended", "shutdown_ack",
    # either direction
    "error",
})

ERROR_CODES = frozenset({
    "unsupported_version", "unsupported_message_type", "bad_request",
    "not_settled", "internal",
})

#: the capabilities a Cadence-side agent may advertise
CAPABILITIES = frozenset({
    "observation", "teacher", "reward", "settlement_record", "episode_boundary",
})


class ProtocolError(Exception):
    """A protocol violation. `code` is one of ERROR_CODES; `fatal` says whether
    the connection may continue."""

    def __init__(self, code: str, message: str, fatal: bool = True):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.fatal = fatal

    def to_message(self, request_id: str = "0") -> Dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "type": "error", "id": request_id,
                "code": self.code, "message": self.message, "fatal": self.fatal}


def validate_envelope(message: Any) -> Dict[str, Any]:
    """Check the envelope and the type, and return the message.

    Unknown FIELDS are ignored (forward compatibility). An unknown major
    version is `unsupported_version`; an unknown message TYPE is
    `unsupported_message_type` - never a silent no-op.
    """
    if not isinstance(message, dict):
        raise ProtocolError("bad_request", "a message must be a JSON object")
    version = message.get("schema_version")
    if not isinstance(version, str) or not version:
        raise ProtocolError("bad_request", "schema_version is mandatory")
    try:
        major = int(version.split(".")[0])
    except ValueError:
        raise ProtocolError("unsupported_version", f"cannot read the version {version!r}")
    if major != int(SCHEMA_VERSION.split(".")[0]):
        raise ProtocolError("unsupported_version",
                            f"schema_version {version!r} is not implemented")
    mtype = message.get("type")
    if not isinstance(mtype, str) or not mtype:
        raise ProtocolError("bad_request", "type is mandatory")
    if mtype not in MESSAGE_TYPES:
        raise ProtocolError("unsupported_message_type", f"unknown message type {mtype!r}")
    request_id = message.get("id")
    if not isinstance(request_id, str) or not request_id:
        raise ProtocolError("bad_request", "id must be a non-empty string")
    return message


def encode(message: Dict[str, Any]) -> str:
    """Frame a message: one JSON object per line, newline terminated."""
    return json.dumps(message, separators=(",", ":"), sort_keys=True) + "\n"


def decode(line: str) -> Dict[str, Any]:
    line = line.strip()
    if not line:
        raise ProtocolError("bad_request", "an empty line is not a message")
    try:
        message = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError("bad_request", f"not JSON: {exc}") from exc
    return validate_envelope(message)


def read_messages(stream) -> Iterator[Dict[str, Any]]:
    """Yield messages from a text stream, one per line."""
    for line in stream:
        if not line.strip():
            continue
        yield decode(line)


def error_response(request_id: Optional[str], code: str, message: str,
                   fatal: bool = True) -> Dict[str, Any]:
    if code not in ERROR_CODES:
        raise ValueError(f"{code!r} is not a protocol error code")
    return {"schema_version": SCHEMA_VERSION, "type": "error",
            "id": request_id or "0", "code": code, "message": message, "fatal": fatal}


def settlement_record(residual: float, steps: int, budget: int, tolerance: float,
                      qualified: bool, row_qualified: bool = True,
                      max_residual: Optional[float] = None,
                      damping_halvings: int = 0, stagnation_checks: int = 0) -> Dict[str, Any]:
    """The equilibrium certificate that must accompany every step_result."""
    return {"residual": residual, "steps": steps, "budget": budget,
            "tolerance": tolerance, "qualified": qualified,
            "row_qualified": row_qualified,
            "max_residual": max_residual if max_residual is not None else residual,
            "damping_halvings": damping_halvings,
            "stagnation_checks": stagnation_checks}
