"""The SiR-ICE EXECUTION LEDGER - an append-only, hash-chained record.

WHY THIS EXISTS.

`docs/SIR_DECISIONS_REGISTER.md` is the project's running register of
outcomes, and it is ALSO one of the 43 authorization-bound files. The
package's digest tracks the commit that last touched any bound file, so
recording an outcome in the register MOVES THE PACKAGE ANCHOR - and a grant
that names the previous digest is then refused by the gate.

That is not a theoretical concern. It happened: the fourth grant authorized
one pre-flight, the pre-flight ran and passed independent verification, the
outcome was recorded in the register as D63, and the grant was refused
against the live package on G2/G2b. Of the 43 bound files, EXACTLY ONE
differed from what the grant bound - the register. The design, the
implementation, the config, the verifier and both substrates were
bit-identical to what the pre-flight executed under.

So the register is the right place for a DECISION and the wrong place for an
OPERATIONAL OUTCOME recorded during an execution.

THE FIX, IN TWO PARTS.

  1. DURING EXECUTION, the operational outcomes go HERE - to an append-only
     ledger that is NOT in the authorization-bound package. The register is
     left untouched, so the package's digest does not move and the grant
     that authorizes the execution keeps its anchor.

  2. AFTER EXECUTION, the ledger is RECONCILED into the register, with the
     provenance and the hashes preserved, so the register remains the
     project's single narrative history. The reconciliation happens after
     the execution, when moving the package anchor costs nothing.

WHY IT IS APPEND-ONLY, AND WHY IT IS HASH-CHAINED.

An append-only file cannot be rewritten: the ledger is opened in append mode
and never truncated. But "append-only" alone does not prove that an earlier
line was not altered, so every entry carries the sha256 of the entry before
it. A line that is edited, reordered or removed breaks the chain at that
point and every point after it. `verify_chain()` reports the first broken
link, and the verification is DEPENDENCY-FREE (this module imports only the
standard library), because a script that crashes on import reports NOTHING at
all, and a crashed verifier looks like a passing one.

WHAT THIS MODULE DOES NOT DO.

It does not decide whether an outcome is good, and it does not judge a run.
It records what happened, when, with what hashes. The judgment is the
independent verifier's (`scripts/sir_ice_verify_cell_run.py`), and this
module records that judgment's VERDICT as one more hash-anchored fact.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SIR = Path(__file__).resolve().parent.parent

#: THE LEDGER'S PATH. It is DELIBERATELY OUTSIDE the authorization-bound
#: package: it is not in the builder's BINDINGS list, and it is not a bound
#: file, so appending to it does not move the package's digest and does not
#: invalidate the grant that authorizes the execution in progress.
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"

#: THE GENESIS HASH. The chain's first entry's `previous_hash` is this, so
#: the chain has a fixed anchor that a reader can check independently.
GENESIS = "0" * 64


def _canonical(payload: Dict[str, Any]) -> str:
    """The canonical serialisation used for hashing.

    SORTED KEYS AND NO SPACES, so the same logical entry always produces the
    same bytes and therefore the same hash - on any machine, in any order of
    the dictionary's construction.
    """
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True)


def entry_hash(entry: Dict[str, Any]) -> str:
    """The sha256 of an entry, EXCLUDING its own `entry_hash` field.

    Excluding the hash field is what makes the chain verifiable: the hash is
    a function of the entry's CONTENT and its link to the previous entry, and
    nothing else. A verifier recomputes it from the stored fields.
    """
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    return hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()


def read_entries(path: Path = LEDGER) -> List[Dict[str, Any]]:
    """The ledger's entries, in order.

    A MALFORMED LINE IS AN ERROR, NOT A LINE TO SKIP. A ledger that silently
    drops the line it cannot parse is a ledger that can hide a record, and a
    ledger that can hide a record is not evidence.
    """
    if not Path(path).exists():
        return []
    entries: List[Dict[str, Any]] = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"the ledger's line {n} is not valid JSON: {exc}")
    return entries


def append_entry(payload: Dict[str, Any], path: Path = LEDGER) -> Dict[str, Any]:
    """Append one entry, and return the entry as it was written.

    THE CHAIN IS CHECKED BEFORE THE APPEND, not after. If the existing
    ledger is already broken - an earlier line altered, reordered or removed
    - then appending to it would EXTEND A BROKEN CHAIN and make the damage
    look like a longer history. So a broken chain is a REFUSAL.

    The file is opened in append mode and never truncated, so the earlier
    entries' bytes are not reachable by this function at all.
    """
    path = Path(path)
    entries = read_entries(path)
    previous = entries[-1]["entry_hash"] if entries else GENESIS
    # Refuse to extend a broken chain.
    broken = verify_chain(path=path)
    if broken is not None:
        raise ValueError(
            f"REFUSED: the ledger's chain is already broken at {broken['index']} "
            f"({broken['reason']}). Appending would extend a broken chain, so "
            f"the damage would look like a longer history. Repair the ledger "
            f"or restore it from its own record before appending.")
    entry: Dict[str, Any] = {
        "previous_hash": previous,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "sequence": len(entries),
    }
    entry.update(payload)
    entry["entry_hash"] = entry_hash(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(_canonical(entry) + "\n")
    return entry


def verify_chain(path: Path = LEDGER) -> Optional[Dict[str, Any]]:
    """Verify the chain. Returns None if it is intact, else the first break.

    THREE PROPERTIES ARE CHECKED, and all three matter:

      1. THE HASH OF EACH ENTRY MATCHES ITS CONTENT. An altered line fails
         here.
      2. EACH ENTRY LINKS TO ITS PREDECESSOR'S HASH. A REMOVED or REORDERED
         line fails here - and this is the check that a content-only
         verification would miss, because removing a line leaves every
         remaining line's own hash intact.
      3. THE SEQUENCE NUMBERS ARE CONTIGUOUS. A gap means a line was removed.

    The verifier is dependency-free by design, and it returns a DESCRIPTION
    of the first break rather than a boolean, so a failure can be reported
    rather than merely counted.
    """
    try:
        entries = read_entries(path)
    except ValueError as exc:
        return {"index": None, "reason": str(exc)}
    previous = GENESIS
    for index, entry in enumerate(entries):
        if entry.get("previous_hash") != previous:
            return {"index": index,
                    "reason": (f"the entry links to {entry.get('previous_hash')!r} "
                               f"but the previous entry's hash is {previous!r} - a "
                               f"line was altered, removed or reordered"),
                    "sequence": entry.get("sequence")}
        if entry.get("sequence") != index:
            return {"index": index,
                    "reason": (f"the entry's sequence is {entry.get('sequence')!r} "
                               f"but it is at position {index} - a line was removed"),
                    "sequence": entry.get("sequence")}
        recomputed = entry_hash(entry)
        if recomputed != entry.get("entry_hash"):
            return {"index": index,
                    "reason": (f"the entry's hash is {entry.get('entry_hash')!r} but "
                               f"its content hashes to {recomputed!r} - the entry was "
                               f"altered"),
                    "sequence": entry.get("sequence")}
        previous = entry["entry_hash"]
    return None


def reconcile_to_register_rows(path: Path = LEDGER) -> str:
    """The register's rows for the ledger's entries, as markdown.

    THE RECONCILIATION IS DEFERRED BY DESIGN. The register is a BOUND file,
    so appending to it moves the package's digest and invalidates the grant
    that authorizes the execution in progress. That is why this function
    RETURNS the rows as TEXT and does not write them: the operator appends
    them to the register AFTER the execution completes, and the package is
    re-frozen afterwards.

    PROVENANCE AND HASHES ARE PRESERVED. Each row carries the ledger entry's
    own hash, so a reader can tie the register's narrative back to the
    append-only record and verify the link; and it carries the sha256 of
    whatever artefact the entry refers to, so the register states WHICH
    bytes it is describing.
    """
    entries = read_entries(path)
    if not entries:
        return ""
    rows: List[str] = []
    for entry in entries:
        kind = entry.get("kind", "an operational outcome")
        when = entry.get("recorded_at", "")
        summary = entry.get("summary", "")
        artefact = entry.get("artefact_sha256")
        verdict = entry.get("verdict")
        detail = entry.get("detail", "")
        bits = [f"**{kind}**"]
        if when:
            bits.append(f"recorded {when}")
        if summary:
            bits.append(summary)
        if verdict:
            bits.append(f"the verdict: **{verdict}**")
        if detail:
            bits.append(detail)
        if artefact:
            bits.append(f"the artefact's sha256: `{artefact}`")
        bits.append(f"the ledger entry's hash: `{entry.get('entry_hash')}`")
        rows.append(f"| {kind} | " + "; ".join(bits) + " |")
    return "\n".join(rows) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--append", metavar="KIND",
                        help="append an entry of this kind")
    parser.add_argument("--summary", default="")
    parser.add_argument("--detail", default="")
    parser.add_argument("--verdict", default=None)
    parser.add_argument("--artefact", default=None,
                        help="a path whose sha256 is recorded with the entry")
    parser.add_argument("--verify", action="store_true",
                        help="verify the chain and report")
    parser.add_argument("--reconcile", action="store_true",
                        help="print the register rows for the ledger's entries")
    parser.add_argument("--ledger", default=str(LEDGER))
    args = parser.parse_args(argv)
    path = Path(args.ledger)

    if args.verify:
        broken = verify_chain(path=path)
        entries = read_entries(path)
        if broken is None:
            print(f"THE CHAIN IS INTACT: {len(entries)} entries, "
                  f"the head {entries[-1]['entry_hash'] if entries else GENESIS}")
            return 0
        print(f"THE CHAIN IS BROKEN at index {broken['index']}: {broken['reason']}")
        return 1

    if args.reconcile:
        sys.stdout.write(reconcile_to_register_rows(path=path))
        return 0

    if args.append:
        payload: Dict[str, Any] = {"kind": args.append, "summary": args.summary}
        if args.detail:
            payload["detail"] = args.detail
        if args.verdict is not None:
            payload["verdict"] = args.verdict
        if args.artefact:
            artefact = Path(args.artefact)
            if not artefact.exists():
                print(f"REFUSED: the artefact {artefact} does not exist")
                return 1
            payload["artefact"] = str(artefact)
            payload["artefact_sha256"] = hashlib.sha256(
                artefact.read_bytes()).hexdigest()
        entry = append_entry(payload, path=path)
        print(f"APPENDED: the sequence {entry['sequence']}, "
              f"the hash {entry['entry_hash']}")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
