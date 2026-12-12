"""SiR reusable infrastructure — **THE HISTORICAL INVENTORY OF THE SiR-ICE SCOPE**.

**WHY THIS EXISTS (2026-12-12, THE INDEPENDENT REVIEW's FINDING 1 / I9):**

> "The historical inventory is a separate problem. A verifier that expects 240
> historical artefacts on disk cannot establish that historical scope from a
> fresh checkout if those artefacts are not tracked or represented by a
> separately bound inventory. [...] **Required correction:** use Git blob
> identities for repository-bound inputs, and **a tracked, digest-bound historical
> inventory** for the 240 SiR-ICE artefacts. **A clean checkout should produce
> the same verification result without relying on the original working tree.**"

**THE ARTEFACTS CANNOT BE TRACKED: **`.gitignore` LINE 35 EXCLUDES `results/*`,
**SO THE 240 `cell_run.json` ARTEFACTS ARE **BY CONSTRUCTION** NEVER IN A
CHECKOUT.**** **SO THE INVENTORY IS **THE TRACKED, DIGEST-BOUND REPRESENTATION
OF THAT SCOPE**, **AND THE VERIFIER CHECKS **THE INVENTORY **RATHER THAN **THE
ARTEFACTS' PRESENCE.**

**THE INVENTORY RECORDS, FOR EACH OF THE 240 ARTEFACTS:**
- the path **relative to the scope root**,
- the **SHA-256 over the raw bytes**,
- the byte count,
- the **cell** and the **arm** it belongs to,
- **whether it carries a backend execution identity** — **THE "**NOT RETROFITTED**"
  BOUNDARY THE PACKAGE's VERIFIER ENFORCES**,
- and **the arm's unit count**.

**AND ONE AGGREGATE DIGEST OVER THE WHOLE SET**, **SO **THE INVENTORY ITSELF
IS **BOUND BY **A SINGLE VALUE** IN THE MANIFEST.**

**WHAT THE INVENTORY IS **NOT**: **IT IS **NOT** A COPY OF THE ARTEFACTS, **AND
**IT DOES NOT ASSERT ANYTHING THE ARTEFACTS DO NOT ALREADY SAY** — **THE
VERIFIER STILL CHECKS THE ARTEFACTS' **OWN** DIGESTS **WHEN THEY ARE PRESENT**,
**AND THE INVENTORY SAYS WHICH DIGESTS THEY MUST HAVE.**
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SIR = Path(__file__).resolve().parents[1]
if str(_SIR) not in sys.path:
    sys.path.insert(0, str(_SIR))

THE_SCOPE_ROOT = "results/sir_ice_runs"
THE_OUTPUT = _SIR / "inventories" / "sir_ice_historical_inventory.json"
THE_SCHEMA = "sir-ice-historical-inventory-v1"


def _the_digest(the_path: Path) -> str:
    the_hash = hashlib.sha256()
    with open(the_path, "rb") as the_handle:
        for the_chunk in iter(lambda: the_handle.read(1024 * 1024), b""):
            the_hash.update(the_chunk)
    return the_hash.hexdigest()


def build_inventory(the_sir: Path = _SIR) -> dict[str, Any]:
    """**MEASURE THE HISTORICAL SCOPE AND WRITE ITS TRACKED INVENTORY.****"""
    the_scope = the_sir / THE_SCOPE_ROOT
    if not the_scope.exists():
        raise FileNotFoundError(f"the historical scope root does not exist: {the_scope}")
    the_artefacts = sorted(the_scope.rglob("cell_run.json"))
    if not the_artefacts:
        raise RuntimeError(f"the historical scope root holds no artefacts: {the_scope}")
    the_records = []
    the_by_cell: dict[str, int] = {}
    the_by_arm: dict[str, int] = {}
    the_with_identity = []
    for the_artefact in the_artefacts:
        the_relative = the_artefact.relative_to(the_scope).as_posix()
        the_parts = the_relative.split("/")
        the_arm = the_parts[-2] if len(the_parts) > 1 else "the_scope_root"
        the_cell = the_parts[-3] if len(the_parts) > 2 else "the_scope_root"
        the_body = the_artefact.read_text(encoding="utf-8", errors="replace")
        the_has_identity = "the_execution_identity" in the_body
        if the_has_identity:
            the_with_identity.append(the_relative)
        the_by_arm[the_arm] = the_by_arm.get(the_arm, 0) + 1
        the_by_cell[the_cell] = the_by_cell.get(the_cell, 0) + 1
        the_records.append({
            "the_relative_path": the_relative,
            "the_sha256": _the_digest(the_artefact),
            "the_bytes": the_artefact.stat().st_size,
            "the_cell": the_cell,
            "the_arm": the_arm,
            "the_carries_a_backend_execution_identity": the_has_identity,
        })
    the_aggregate = hashlib.sha256()
    for the_record in the_records:
        the_aggregate.update(the_record["the_relative_path"].encode("utf-8"))
        the_aggregate.update(b"\0")
        the_aggregate.update(the_record["the_sha256"].encode("ascii"))
        the_aggregate.update(b"\n")
    return {
        "the_schema": THE_SCHEMA,
        "the_scope_root": THE_SCOPE_ROOT,
        "the_unit_count": len(the_records),
        "the_total_bytes": sum(r["the_bytes"] for r in the_records),
        "the_by_cell": dict(sorted(the_by_cell.items())),
        "the_by_arm": dict(sorted(the_by_arm.items())),
        "the_artefacts_carrying_a_backend_execution_identity": the_with_identity,
        "the_artefacts": the_records,
        "the_aggregate_sha256": the_aggregate.hexdigest(),
        "the_built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "the_notes": {
            "the_why": "the 240 SiR-ICE artefacts are excluded by .gitignore (results/*), so they can never be "
                       "present in a checkout. This inventory is the tracked, digest-bound representation of that "
                       "scope, and the verifier checks IT rather than the artefacts' presence",
            "the_authority": "the aggregate digest over the sorted (path, digest) pairs is the single value the "
                             "manifest binds; a changed artefact, a renamed artefact, a missing artefact or an "
                             "added artefact all change it",
            "the_retrofitment_boundary": "the records carry whether each artefact contains a backend execution "
                                          "identity, because the package's verifier enforces that the historical "
                                          "scope was NOT retrofitted",
            "the_limitation": "this inventory asserts what the artefacts contained when it was built. It does not "
                              "put them in a checkout, and the verifier can only check the artefacts' own digests "
                              "when they are present on disk",
        },
    }


def verify_inventory(the_inventory: dict[str, Any], the_sir: Path = _SIR,
                     the_artefacts_are_present: bool | None = None) -> list[str]:
    """**VERIFY THE INVENTORY AGAINST ITSELF **AND, **WHEN THE ARTEFACTS ARE
    PRESENT, **AGAINST **THE ARTEFACTS.****

    **RETURNS **A LIST OF FAILURES — **AN EMPTY LIST MEANS **THE INVENTORY
    HOLDS.**"""
    the_failures: list[str] = []
    if the_inventory.get("the_schema") != THE_SCHEMA:
        the_failures.append(f"the historical inventory's schema is {the_inventory.get('the_schema')!r} and this "
                             f"verifier requires {THE_SCHEMA!r}")
        return the_failures
    the_records = the_inventory.get("the_artefacts", [])
    if len(the_records) != the_inventory.get("the_unit_count"):
        the_failures.append(f"the historical inventory's unit count ({the_inventory.get('the_unit_count')}) does "
                             f"not match its own inventory ({len(the_records)} entries)")
    # **THE AGGREGATE, **RECOMPUTED FROM THE INVENTORY.
    the_aggregate = hashlib.sha256()
    for the_record in the_records:
        the_aggregate.update(the_record["the_relative_path"].encode("utf-8"))
        the_aggregate.update(b"\0")
        the_aggregate.update(the_record["the_sha256"].encode("ascii"))
        the_aggregate.update(b"\n")
    if the_aggregate.hexdigest() != the_inventory.get("the_aggregate_sha256"):
        the_failures.append("the historical inventory's aggregate digest does not match a recomputation from its "
                             "own inventory")
    # **THE ARTEFACTS, **WHEN THEY ARE PRESENT.
    the_scope = the_sir / THE_SCOPE_ROOT
    the_present = {p.relative_to(the_scope).as_posix(): p for p in the_scope.rglob("cell_run.json")} \
        if the_scope.exists() else {}
    if the_artefacts_are_present is None:
        the_artefacts_are_present = bool(the_present)
    if the_artefacts_are_present:
        if len(the_present) != the_inventory.get("the_unit_count"):
            the_failures.append(f"the historical scope root holds {len(the_present)} artefacts, but the tracked "
                                 f"inventory records {the_inventory.get('the_unit_count')}")
        for the_record in the_records:
            the_artefact = the_present.get(the_record["the_relative_path"])
            if the_artefact is None:
                the_failures.append(f"the historical artefact the inventory records is absent: "
                                    f"{the_record['the_relative_path']}")
                continue
            if _the_digest(the_artefact) != the_record["the_sha256"]:
                the_failures.append(f"the historical artefact does not match its inventory digest: "
                                    f"{the_record['the_relative_path']}")
    return the_failures


def main() -> int:
    the_inventory = build_inventory()
    THE_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    THE_OUTPUT.write_text(json.dumps(the_inventory, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"the historical inventory written to {THE_OUTPUT}")
    print(f"   the units: {the_inventory['the_unit_count']}")
    print(f"   the bytes: {the_inventory['the_total_bytes']}")
    print(f"   the aggregate digest: {the_inventory['the_aggregate_sha256']}")
    print(f"   the artefacts carrying a backend identity: "
          f"{len(the_inventory['the_artefacts_carrying_a_backend_execution_identity'])}")
    the_failures = verify_inventory(the_inventory)
    print(f"   the inventory verifies against itself: {not the_failures}")
    for the_failure in the_failures:
        print(f"      FAIL: {the_failure}")
    return 0 if not the_failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
