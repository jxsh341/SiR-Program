"""NEXT-1 — the run ledger, and the anchoring of each unit **at creation**.

THE DEFECT THIS CLOSES
======================
The technical review of the submitted package required:

* "Append each unit's identity-record digest and receipt digest to the
  hash-chained run ledger **before the artefact is finalized**."
* "Test: missing ledger entries, reordered entries, modified entries,
  mismatched identity and receipt digests, **coordinated post-hoc rewriting of
  the unit artefact and its internal digests**."
* "**The external ledger must detect a coordinated rewrite that the record's own
  digest cannot detect.**"

WHY THE RECORD's OWN DIGEST IS NOT ENOUGH
==========================================
The identity record carries `the_record_digest`, which detects **an edit that
was not accompanied by a recomputation**. A **coordinated rewrite** — edit the
artefact, recompute the receipt digest, recompute the identity record, recompute
the record's own digest — leaves **every internal digest self-consistent**. The
defence is therefore an **external anchor**: the ledger, whose entries are
hash-chained, whose chain is verified **before every append**, and whose
sequence numbers are contiguous.

**THE CHAIN IS NOT REIMPLEMENTED HERE.** **THE SAME HASH-CHAINED LEDGER
MACHINERY THE SiR-ICE CAMPAIGN USED IS IMPORTED AND REUSED** — `scripts/
sir_ice_execution_ledger.py` — **SO THE CHAIN's PROPERTIES ARE NOT RE-DERIVED
AND THE SiR-ICE BOUND FILE IS NOT EDITED.** **THE IMPORT IS BY PATH, BECAUSE
THE LEDGER IS A SCRIPT AND NOT A PACKAGE MEMBER.**

WHAT THIS MODULE DOES NOT DO
============================
It does not run an experiment, it does not create a grant, and it does not
decide anything about the science. **THE NEXT-1 RESULT ROOT MUST NOT EXIST
WHILE THE PACKAGE IS UNDER REVIEW**, and this module creates nothing at import
time — the ledger file is created by the first append, and only ever by an
append.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Mapping

SIR = Path(__file__).resolve().parents[1]

#: **THE NEXT-1 LEDGER's PATH.** **IT IS INSIDE THE NEXT-1 RESULT ROOT, WHICH
#: MUST NOT EXIST BEFORE THE EXECUTION IS AUTHORIZED — **AND THIS MODULE NEVER
#: CREATES IT AT IMPORT TIME.**
NEXT1_RESULT_ROOT = SIR / "results" / "sir_next1_runs"
NEXT1_LEDGER = NEXT1_RESULT_ROOT / "NEXT1_EXECUTION_LEDGER.jsonl"


def _the_ledger_module():
    """**THE SiR-ICE HASH-CHAINED LEDGER, IMPORTED BY PATH AND REUSED.**

    **IT IS NOT EDITED AND NOT COPIED: **THE CHAIN's PROPERTIES ARE THE
    PROPERTIES OF THE MACHINERY THE CAMPAIGN ALREADY USED.**
    """
    the_name = "sir_ice_execution_ledger"
    the_existing = sys.modules.get(the_name)
    if the_existing is not None:
        return the_existing
    the_path = SIR / "scripts" / "sir_ice_execution_ledger.py"
    the_spec = importlib.util.spec_from_file_location(the_name, the_path)
    if the_spec is None or the_spec.loader is None:
        raise RuntimeError(f"the hash-chained ledger machinery could not be loaded from {the_path}")
    the_module = importlib.util.module_from_spec(the_spec)
    sys.modules[the_name] = the_module
    the_spec.loader.exec_module(the_module)
    return the_module


def ledger_entries(the_ledger_path: Path = NEXT1_LEDGER) -> list[dict[str, Any]]:
    """The ledger's entries, in order."""
    return _the_ledger_module().read_entries(Path(the_ledger_path))


def verify_ledger_chain(the_ledger_path: Path = NEXT1_LEDGER) -> dict[str, Any] | None:
    """**THE CHAIN's VERDICT: `None` WHEN IT IS INTACT, ELSE THE FIRST BREAK.**"""
    return _the_ledger_module().verify_chain(Path(the_ledger_path))


def anchor_unit(
    the_unit_id: str,
    the_identity_digest: str,
    the_receipt_digest: str,
    *,
    the_ledger_path: Path = NEXT1_LEDGER,
    the_pin_record_digest: str = "",
    the_extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """**ANCHOR ONE UNIT's IDENTITY AND RECEIPT DIGESTS IN THE LEDGER — **AT
    CREATION, WHICH IS BEFORE THE ARTEFACT IS FINALISED.**

    **THE APPEND IS REFUSED IF:**
    * **THE CHAIN IS ALREADY BROKEN** — **APPENDING WOULD EXTEND A BROKEN
      CHAIN AND MAKE THE DAMAGE LOOK LIKE A LONGER HISTORY.**
    * **THE UNIT IS ALREADY ANCHORED** — **A SECOND ANCHOR FOR THE SAME UNIT
      WOULD BE A SECOND VERSION OF THE SAME EVIDENCE.**
    * **EITHER DIGEST IS NOT A DIGEST.**

    **THE ANCHOR IS WHAT DETECTS A COORDINATED REWRITE:** **THE ARTEFACT AND
    EVERY INTERNAL DIGEST CAN BE REWRITTEN TOGETHER, AND THE LEDGER's ENTRY
    STILL CARRIES THE DIGESTS THAT WERE ANCHORED AT CREATION.**
    """
    for the_label, the_value in (("the identity digest", the_identity_digest),
                                  ("the receipt digest", the_receipt_digest)):
        if not isinstance(the_value, str) or len(the_value) != 64 or \
                any(the_character not in "0123456789abcdef" for the_character in the_value):
            raise ValueError(f"{the_label} is not a sha256 digest: {the_value!r}")
    the_entries = ledger_entries(the_ledger_path)
    for the_entry in the_entries:
        if the_entry.get("the_unit_id") == the_unit_id:
            raise ValueError(
                f"REFUSED: the unit {the_unit_id!r} is already anchored in the ledger at sequence "
                f"{the_entry.get('sequence')}. A unit is anchored once, at creation.")
    the_payload: dict[str, Any] = {
        "the_event": "a NEXT-1 unit was anchored at creation",
        "the_unit_id": the_unit_id,
        "the_identity_digest": the_identity_digest,
        "the_receipt_digest": the_receipt_digest,
    }
    if the_pin_record_digest:
        the_payload["the_pin_record_digest"] = the_pin_record_digest
    if the_extra:
        the_payload.update(dict(the_extra))
    return _the_ledger_module().append_entry(the_payload, path=Path(the_ledger_path))


def verify_anchor(
    the_unit_id: str,
    the_identity_digest: str,
    the_receipt_digest: str,
    *,
    the_ledger_path: Path = NEXT1_LEDGER,
) -> dict[str, Any]:
    """**VERIFY THAT A UNIT IS ANCHORED WITH THE DIGESTS IT CLAIMS.

    **FOUR FAILURES ARE DISTINGUISHED, BECAUSE THEY ARE DIFFERENT DEFECTS:**
    * **THE LEDGER HAS NO ENTRY FOR THE UNIT** — the unit was never anchored.
    * **THE ANCHOR's IDENTITY DIGEST DIFFERS** — the identity was rewritten.
    * **THE ANCHOR's RECEIPT DIGEST DIFFERS** — the receipts were rewritten.
    * **THE CHAIN IS BROKEN** — the ledger itself is not trustworthy.
    """
    the_failures: list[str] = []
    the_entries = ledger_entries(the_ledger_path)
    the_matching = [e for e in the_entries if e.get("the_unit_id") == the_unit_id]
    if not the_matching:
        the_failures.append(
            f"the ledger carries no anchor for the unit {the_unit_id!r}: the unit was never anchored")
    else:
        the_anchor = the_matching[-1]
        if the_anchor.get("the_identity_digest") != the_identity_digest:
            the_failures.append(
                "the ledger's anchored identity digest does not match the record's identity digest: "
                "the identity was rewritten after the anchor")
        if the_anchor.get("the_receipt_digest") != the_receipt_digest:
            the_failures.append(
                "the ledger's anchored receipt digest does not match the artefact's receipt digest: "
                "the receipts were rewritten after the anchor")
    the_break = verify_ledger_chain(the_ledger_path)
    if the_break is not None:
        the_failures.append(
            f"the ledger's chain is broken at {the_break.get('index')} ({the_break.get('reason')})")
    return {
        "the_pass": not the_failures,
        "the_failures": the_failures,
        "the_anchors": len(the_matching),
        "the_entries": len(the_entries),
    }


def digest_of(value: Any) -> str:
    """The canonical digest helper, **the same canonical form the ledger uses**."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
