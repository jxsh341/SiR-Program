"""The SiR-ICE LEDGER VERIFIER - an INDEPENDENT implementation of the chain.

WHY A SEPARATE IMPLEMENTATION.

The ledger is written by `scripts/sir_ice_execution_ledger.py`, and that
module also contains `verify_chain()`. A verifier that calls the same
`entry_hash()` the writer calls cannot catch a bug IN that function: if the
hash were computed over the wrong fields, the writer would write the wrong
hashes and the verifier would recompute the same wrong hashes and agree.

SO THIS MODULE RE-IMPLEMENTS THE CHAIN CHECK FROM THE SPECIFICATION, WITHOUT
IMPORTING THE WRITER. It is a second opinion, not a second call. The
specification it implements:

  * each line is one JSON object;
  * the object's `entry_hash` field is the sha256 of the object's OTHER
    fields, serialised as JSON with SORTED KEYS, NO SEPARATOR SPACES, and
    ASCII-only escaping;
  * each object's `previous_hash` field is the PREVIOUS object's
    `entry_hash`, and the first object's is 64 zeros;
  * each object's `sequence` field is its zero-based position.

This module is DEPENDENCY-FREE (standard library only) for the same reason
the cell-run verifier is: a script that crashes on import reports NOTHING at
all, and a crashed verifier looks like a passing one.

WHAT IT DETECTS.

  * DELETION - a removed line breaks the link: the next line names a
    `previous_hash` that no longer follows, and the sequence numbers have a
    gap. A content-only check would MISS this, because every remaining
    line's own hash is still correct.
  * MODIFICATION - an altered line's content no longer hashes to its
    recorded `entry_hash`.
  * REORDERING - a swapped pair breaks the link in the same way a deletion
    does.
  * A BROKEN LINK - the chain's predecessor reference does not match.
  * A MALFORMED LINE - a line that is not valid JSON is an ERROR, not a
    line to skip: a verifier that skips what it cannot parse is a verifier
    that can hide a record.

It also verifies the ledger's FIRST entry's genesis reference, and that the
sequence numbers are contiguous.

THE EXIT CODE IS THE VERDICT. Zero means the chain is intact; one means it
is broken, and the reason is printed. Nothing here raises on a broken chain:
a broken chain is a FINDING to report, not a crash.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

#: THE CHAIN'S GENESIS REFERENCE. The first entry's `previous_hash`.
GENESIS = "0" * 64

#: THE LEDGER'S DEFAULT PATH.
LEDGER = Path(__file__).resolve().parent.parent / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"


def canonical(payload: Dict[str, Any]) -> str:
    """The canonical serialisation, re-implemented from the specification.

    SORTED KEYS, NO SEPARATOR SPACES, ASCII-ONLY ESCAPING. These three
    choices are what make the hash reproducible: the same logical entry
    always produces the same bytes, whatever order its keys were inserted in.
    """
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True)


def expected_hash(entry: Dict[str, Any]) -> str:
    """The hash an entry SHOULD carry, computed from its other fields."""
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def verify(path: Path = LEDGER) -> Tuple[bool, List[Dict[str, Any]]]:
    """Verify the chain. Returns (is_intact, findings).

    The findings are DESCRIPTIONS, not booleans: a verifier that reports only
    "false" forces a reader back to the ledger to find out what happened.
    """
    findings: List[Dict[str, Any]] = []
    path = Path(path)
    if not path.exists():
        return True, []          # an absent ledger is an empty ledger
    raw = path.read_text(encoding="utf-8")
    entries: List[Dict[str, Any]] = []
    for number, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as exc:
            findings.append({"index": len(entries), "line": number,
                             "kind": "MALFORMED",
                             "detail": f"the line is not valid JSON: {exc}"})
            return False, findings
        if not isinstance(parsed, dict):
            findings.append({"index": len(entries), "line": number,
                             "kind": "MALFORMED",
                             "detail": "the line is not a JSON object"})
            return False, findings
        entries.append(parsed)

    previous = GENESIS
    for index, entry in enumerate(entries):
        if "entry_hash" not in entry:
            findings.append({"index": index, "kind": "BROKEN_LINK",
                             "detail": "the entry carries no entry_hash"})
            return False, findings
        if "previous_hash" not in entry:
            findings.append({"index": index, "kind": "BROKEN_LINK",
                             "detail": "the entry carries no previous_hash"})
            return False, findings

        # 1. THE LINK. This catches DELETION and REORDERING, which a
        #    content-only check cannot.
        if entry["previous_hash"] != previous:
            findings.append({
                "index": index, "kind": "BROKEN_LINK",
                "detail": (f"the entry links to {entry['previous_hash']!r} but the "
                           f"previous entry's hash is {previous!r} - a line was "
                           f"DELETED, REORDERED or ALTERED")})
            return False, findings

        # 2. THE CONTENT. This catches MODIFICATION.
        recomputed = expected_hash(entry)
        if recomputed != entry["entry_hash"]:
            findings.append({
                "index": index, "kind": "MODIFIED",
                "detail": (f"the entry's hash is {entry['entry_hash']!r} but its "
                           f"content hashes to {recomputed!r} - the entry was "
                           f"MODIFIED")})
            return False, findings

        # 3. THE SEQUENCE. A gap means a line was DELETED.
        if entry.get("sequence") != index:
            findings.append({
                "index": index, "kind": "DELETED",
                "detail": (f"the entry's sequence is {entry.get('sequence')!r} but "
                           f"it is at position {index} - a line was DELETED")})
            return False, findings

        previous = entry["entry_hash"]
    return True, findings


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--ledger", default=str(LEDGER))
    parser.add_argument("--json", action="store_true",
                        help="print the verdict as JSON")
    args = parser.parse_args(argv)
    intact, findings = verify(Path(args.ledger))
    if args.json:
        print(json.dumps({"the_chain_is_intact": intact,
                          "the_findings": findings}, indent=1, sort_keys=True))
    elif intact:
        print("THE CHAIN IS INTACT")
    else:
        print("THE CHAIN IS BROKEN")
        for finding in findings:
            print(f"   the index {finding.get('index')}: {finding['kind']} - "
                  f"{finding['detail']}")
    return 0 if intact else 1


if __name__ == "__main__":
    raise SystemExit(main())
