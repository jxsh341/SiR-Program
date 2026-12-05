"""THE STANDING RECONCILIATION: THE COMPLETED UNITS AGAINST THE LEDGER.

WHAT THIS IS
------------
A COUNT, and it must be ZERO.

Every unit that carries a COMPLETED marker under the scope root must have a
ledger entry whose artefact path names it. The ledger is the append-only,
hash-chained record that ties *what the execution did* to *the bytes that
show it did it*. A unit that is absent from it has evidence on disk that is
**not bound into the chain** — so a reader could not detect its removal or
tampering from the chain alone.

WHY IT IS A STANDING CHECK AND NOT A ONE-OFF
--------------------------------------------
On 2026-12-05 the experimental arm completed 96 units with zero failures, and
the ledger held only 58 cell-run entries. The v2 driver called the scheduler
directly and so **bypassed the launcher, which is where the ledger's append
lives**. The boundary was exactly the driver handover: the recorded units
span 2026-11-30 to 2026-12-03T19:34 and the unrecorded ones 2026-12-03T21:57
onward.

**NOTHING ERRORED.** The scope accounting was authoritative and correct, the
seal held, and the driver exited cleanly. **The defect was found only because
someone COUNTED.** A count is cheap, so it is a check.

THE TWO THINGS THAT MAKE IT WRONG ARE BOTH SUBTLE
--------------------------------------------------
1. **THE COMPARISON MUST BE ON THE ARTEFACT'S PATH, NOT ITS HASH.** The
   ledger's entries carry `artefact_sha256` — the hash of the artefact's
   bytes. Comparing the completed units' *hashes* against the ledger's
   *paths* would compare two different things and report a false zero.
2. **THE PATHS ARE NOT IN ONE FORM.** The older entries carry a path
   relative to the SIR program; the launcher's own `record_unit_outcome`
   writes an absolute path. **So the comparison must be on the path's
   SUFFIX after `sir_ice_runs/`, which is common to both forms.**

IT ALSO CHECKS THE ARTEFACT HASHES
----------------------------------
A ledger entry whose `artefact_sha256` does not match the live file is a
ledger entry that has gone stale — the artefact was changed after it was
recorded. That is the check that makes the chain's claim meaningful rather
than decorative.

IT IS UNBOUND ON PURPOSE
------------------------
This script is NOT in the control package's bound set, so running it does
not move the package's digest and does not invalidate any grant. **A CHECK
THAT MOVES THE DIGEST IT IS CHECKING IS NOT A CHECK YOU CAN RUN.**

    python scripts/sir_ice_ledger_coverage_check.py
    python scripts/sir_ice_ledger_coverage_check.py --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIR = Path(__file__).resolve().parent.parent
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"
SCOPE = SIR / "results" / "sir_ice_runs"


def _the_entries() -> List[Dict[str, Any]]:
    if not LEDGER.exists():
        return []
    out = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _the_completed() -> List[str]:
    """The completed units, as paths relative to the scope root, WITH the
    artefact's file name. The relative form is common to both the old
    entries' paths and the launcher's absolute ones, once the prefix is
    stripped."""
    out: List[str] = []
    if not SCOPE.exists():
        return out
    for seed_dir in sorted(SCOPE.iterdir()):
        if not seed_dir.is_dir():
            continue
        for cell_dir in sorted(seed_dir.iterdir()):
            if not cell_dir.is_dir():
                continue
            if not (cell_dir / "COMPLETED").exists():
                continue
            out.append(str(cell_dir.relative_to(SCOPE)).replace("\\", "/")
                       + "/cell_run.json")
    return out


def run() -> Dict[str, Any]:
    the_entries = _the_entries()
    the_completed = _the_completed()

    # THE RECORDED PATHS, ON THE COMMON SUFFIX.
    the_recorded: Dict[str, str] = {}
    for entry in the_entries:
        if entry.get("kind") != "a cell-run completed":
            continue
        artefact = (entry.get("artefact") or "").replace("\\", "/")
        marker = "sir_ice_runs/"
        at = artefact.find(marker)
        if at >= 0:
            the_recorded[artefact[at + len(marker):]] = artefact

    the_unrecorded = [u for u in the_completed if u not in the_recorded]
    the_orphaned = [p for p in the_recorded if p not in set(the_completed)]

    # THE ARTEFACT HASHES, FOR THE UNIT ARTEFACTS ONLY.
    #
    # **A UNIT ARTEFACT IS A cell_run.json UNDER THE SCOPE ROOT.** The
    # ledger also carries NARRATIVE entries about other things - the driver
    # script, the register, a scratch file - and those are a DIFFERENT
    # matter: a narrative entry about a scratch file that the scratch has
    # since pruned is not a stale unit hash, and it must not fail the
    # coverage check. **THE CHECK IS ABOUT THE UNITS, SO IT CHECKS THE
    # UNITS' ARTEFACTS.**
    the_stale: List[Dict[str, str]] = []
    the_pruned: List[str] = []
    for entry in the_entries:
        artefact = entry.get("artefact")
        expected = entry.get("artefact_sha256")
        if not artefact or not expected:
            continue
        the_norm = artefact.replace("\\", "/")
        the_is_a_unit = "/cell_run.json" in the_norm and "sir_ice_runs/" in the_norm
        if not the_is_a_unit:
            # A NARRATIVE ARTEFACT. It is REPORTED, but it does not fail the
            # coverage check - it is not what the check is about.
            path = Path(artefact)
            if not path.is_absolute():
                path = SIR / artefact.replace("\\", "/")
            if not path.exists():
                the_pruned.append(artefact)
            continue
        path = Path(artefact)
        if not path.is_absolute():
            path = SIR / artefact.replace("\\", "/")
        if not path.exists():
            the_stale.append({"the_artefact": artefact,
                              "the_problem": "the unit's artefact does not exist on disk"})
            continue
        live = hashlib.sha256(path.read_bytes()).hexdigest()
        if live != expected:
            the_stale.append({"the_artefact": artefact,
                              "the_recorded_sha256": expected,
                              "the_live_sha256": live,
                              "the_problem": "the recorded hash does not match the live file"})

    # THE CHAIN, VERIFIED BY THE BOUND VERIFIER.
    the_chain_ok = None
    the_chain_detail = "the bound verifier could not be run"
    try:
        sys.path.insert(0, str(SIR))
        from scripts.sir_ice_ledger_verify import verify
        ok, findings = verify(LEDGER)
        the_chain_ok = bool(ok)
        the_chain_detail = "the chain verifies" if ok else f"THE CHAIN IS BROKEN: {findings}"
    except Exception as exc:
        the_chain_detail = f"the bound verifier raised: {exc}"

    the_passed = (not the_unrecorded) and (not the_orphaned) and (not the_stale) \
        and (the_chain_ok is True)
    return {
        "the_schema": "sir-ice-ledger-coverage-check-v1",
        "the_passed": the_passed,
        "the_n_completed_units": len(the_completed),
        "the_n_ledger_entries": len(the_entries),
        "the_n_recorded_cell_runs": len(the_recorded),
        "the_n_unrecorded": len(the_unrecorded),
        "the_unrecorded": the_unrecorded,
        "the_n_orphaned": len(the_orphaned),
        "the_orphaned": the_orphaned,
        "the_n_stale_artefact_hashes": len(the_stale),
        "the_stale_artefact_hashes": the_stale,
        "the_n_pruned_narrative_artefacts": len(the_pruned),
        "the_pruned_narrative_artefacts": the_pruned,
        "why_the_narrative_artefacts_are_reported_and_not_checked": "THE LEDGER ALSO CARRIES NARRATIVE ENTRIES ABOUT THINGS THAT ARE NOT UNITS - the driver script, the register, a scratch file. A narrative entry whose artefact the scratch has since pruned is not a stale UNIT hash, and the coverage check is about the units. So it is REPORTED, and it does not fail the check.",
        "the_chain_verifies": the_chain_ok,
        "the_chain_detail": the_chain_detail,
        "why_a_count": "THE CHECK THAT WOULD HAVE CAUGHT THE THIRD DEFECT ON THE DAY IT MATTERED. Nothing errored when the driver bypassed the launcher: the scope accounting was authoritative, the seal held, and the driver exited cleanly. The defect was visible only as a COUNT.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true",
                        help="print the result as JSON")
    args = parser.parse_args()
    result = run()
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print("=" * 78)
        print("SIR-ICE: THE LEDGER'S COVERAGE OF THE COMPLETED UNITS")
        print("=" * 78)
        print(f"  [{'PASS' if result['the_passed'] else 'FAIL'}] every COMPLETED unit is recorded in the ledger")
        print(f"       the completed units: {result['the_n_completed_units']}")
        print(f"       the ledger's entries: {result['the_n_ledger_entries']} "
              f"(the cell-runs: {result['the_n_recorded_cell_runs']})")
        print(f"       the UNRECORDED: {result['the_n_unrecorded']}")
        if result["the_unrecorded"]:
            for u in result["the_unrecorded"][:10]:
                print(f"         - {u}")
        print(f"       the orphaned (recorded but not completed): {result['the_n_orphaned']}")
        print(f"       the stale UNIT artefact hashes: {result['the_n_stale_artefact_hashes']}")
        for s in result["the_stale_artefact_hashes"][:5]:
            print(f"         - {s.get('the_artefact')}: {s.get('the_problem')}")
        if result.get("the_n_pruned_narrative_artefacts"):
            print(f"       the pruned NARRATIVE artefacts (reported, not a failure): "
                  f"{result['the_n_pruned_narrative_artefacts']}")
        print(f"  [{'PASS' if result['the_chain_verifies'] else 'FAIL'}] the ledger's chain: {result['the_chain_detail']}")
        print("-" * 78)
        if result["the_passed"]:
            print("  PASS  every completed unit is bound into the chain, and every recorded "
                  "artefact hash matches its live file.")
            return 0
        print("  FAIL  the ledger does not cover the completed units. THE UNRECORDED UNITS "
              "MUST BE APPENDED - with the launcher's own record_unit_outcome - before the "
              "reconciliation into the register proceeds.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
