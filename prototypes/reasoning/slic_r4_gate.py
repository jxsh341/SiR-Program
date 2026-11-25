"""SLIC-R4 reference authorization gate.

SPECIFICATION ONLY: this module contains no inference and reads no label. It is
the gate a future executor would have to use, written now so that its REFUSAL
semantics can be tested before any experiment is contemplated - the same lesson
R2's INC-2 (a verifier that checked the wrong field list) and R3's INC-6 (a
bound executor that could not run) taught.

It refuses unless EVERY binding matches, and it never falls back to a default.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Mapping

SIR = Path("C:/Users/user/SIR program")
PROTOCOL_DIR = SIR / "results/slic_r4_protocol"

AUTHORIZATION_FIELDS = ("prereg_sha256", "populations_sha256", "provenance_sha256",
                         "protocol_module_sha256", "generator_sha256", "gate_module_sha256",
                         "unit_id_set_sha256", "group_id_set_sha256", "population_sha256")


class AuthorizationRefused(Exception):
    def __init__(self, check: str, detail: str) -> None:
        super().__init__(f"{check}: {detail}")
        self.check = check
        self.detail = detail


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def expected_bindings(protocol: Mapping[str, Any], populations: Mapping[str, Any]) -> Dict[str, Any]:
    """The bindings a future execution authorization would have to name."""
    units = populations["units"]
    return {
        "protocol_version": protocol["protocol_version"],
        "prereg_sha256": file_sha256(PROTOCOL_DIR / "PREREGISTRATION.json"),
        "populations_sha256": file_sha256(PROTOCOL_DIR / "POPULATIONS.json"),
        "provenance_sha256": file_sha256(PROTOCOL_DIR / "PROVENANCE.json"),
        "protocol_module_sha256": file_sha256(SIR / "prototypes/reasoning/slic_r4_protocol.py"),
        "generator_sha256": file_sha256(SIR / "scripts/slic_r4_generate_protocol.py"),
        "gate_module_sha256": file_sha256(Path(__file__)),
        "unit_id_set_sha256": digest(sorted(u["id"] for u in units)),
        "group_id_set_sha256": digest(sorted({u["group"] for u in units})),
        "population_sha256": digest([u["problem_sha256"] for u in units]),
        "n_units": len(units),
        "scope": "slic-r4-shadow-pathway-evaluation",
    }


def verify_proposal_authorization(record: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """Refuse unless EVERY binding matches. There is no lenient path."""
    if not isinstance(record, Mapping):
        raise AuthorizationRefused("record_present", "the authorization record is not an object")
    if record.get("protocol_version") != expected["protocol_version"]:
        raise AuthorizationRefused("protocol_version",
                                   f"record={record.get('protocol_version')!r} "
                                   f"expected={expected['protocol_version']!r}")
    if record.get("experiment_execution_authorized") is not True:
        raise AuthorizationRefused("execution_authorized",
                                   f"experiment_execution_authorized="
                                   f"{record.get('experiment_execution_authorized')!r}")
    for field in AUTHORIZATION_FIELDS:
        if record.get(field) != expected[field]:
            raise AuthorizationRefused(field, f"record={record.get(field)!r} "
                                               f"expected={expected[field]!r}")
    if record.get("n_units") != expected["n_units"]:
        raise AuthorizationRefused("n_units", f"record={record.get('n_units')!r} "
                                               f"expected={expected['n_units']!r}")
    if record.get("scope") != expected["scope"]:
        raise AuthorizationRefused("scope", f"record={record.get('scope')!r} "
                                            f"expected={expected['scope']!r}")
