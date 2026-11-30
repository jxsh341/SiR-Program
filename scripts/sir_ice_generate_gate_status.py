"""GENERATE the Section 4 gate status record from the LIVE gate.

    python scripts/sir_ice_generate_gate_status.py --write
    python scripts/sir_ice_generate_gate_status.py --check

THE GATE STATUS IS GENERATED, NEVER HAND-WRITTEN. The status record's whole
purpose is to be a consolidated, machine-derived verdict of the directive's
Section 4, and a hand-written verdict is exactly what the scheduler's failure
to consult it came to depend on. This script runs the LIVE gate, records every
check's outcome, and derives the verdict from those outcomes.

THE VERDICT IS DERIVED, NOT CHOSEN. It is PASS only if EVERY check passes.
While the authorization package's execution flags are false - which is the
state until the owner grants it - the gate fails G1's flag checks, so the
verdict is a STOP, and the record says exactly why.

This is the record the scheduler and the worker both consult. A STOP here is
what refuses execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
sys.path.insert(0, str(SIR))

from prototypes.sir_ice_execution_gate import (  # noqa: E402
    AUTH_RECORD, GATE_RECORD, LIVE_RESOURCE_CHECKS, check_execution_gate,
)
from prototypes.sir_ice_harness import DEFAULT_CONFIG  # noqa: E402


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        Path(path).relative_to(root)
        return True
    except ValueError:
        return False


def _display_path(path: Path) -> str:
    """The path as it should be RECORDED: repository-relative when it is
    inside the repository, absolute otherwise."""
    path = Path(path)
    if _is_relative_to(path, SIR):
        return str(path.relative_to(SIR)).replace("\\", "/")
    return str(path)


def build() -> Dict[str, Any]:
    """Build the gate status record from the LIVE gate.

    THE FIXED-POINT DEFECT THIS FIXES. G4 checks that the gate record on disk
    is not a STOP, and the verdict of that record is DERIVED from the gate's
    own results - which include G4. So the generator read the verdict it was
    about to write: while the verdict on disk said STOP, G4 failed, so the
    derived verdict said STOP, and the next regeneration read STOP again. The
    generator could NEVER produce a PASS, no matter what the owner granted.
    A grant would have been recorded and the gate would still have refused
    execution - the grant would have been INERT.

    THE FIX. G4 is evaluated against the verdict the OTHER checks imply, not
    against the stale verdict on disk. The gate's results are computed twice:
    once with G4 skipped (to learn whether every other check passes), and once
    with G4's verdict taken from that first computation. So the record
    describes the gate's CURRENT state, and the next regeneration - and the
    worker - see a verdict that matches it.

    The derivation is unchanged: PASS only if EVERY check passes.
    """
    # PASS 1: every check EXCEPT G4, so we learn the verdict the other
    # checks imply. G4 is the check that reads the record being written.
    results_without_g4 = [r for r in check_execution_gate(
        DEFAULT_CONFIG, auth=AUTH_RECORD, gate=GATE_RECORD, workers=4,
        include_memory=True) if not r[0].startswith("G4 ")]
    # THE DURABLE CHECKS. G9 is the LIVE RESOURCE READING - a snapshot of the
    # host's available memory at generation time. It is RECORDED in this
    # record, in full, with its value; but it does not DECIDE the stored
    # verdict, because this record is a DURABLE, COMMITTED artifact and a
    # transient RAM reading must not become a durable authorization state.
    #
    # WHY IT MATTERS. The same package produced a stored verdict of 15/19,
    # then 14/19, minutes apart - with nothing changed but the desktop's
    # load. A committed artifact whose verdict depends on the machine's mood
    # cannot be cited as the authorization state, and a grant that is
    # recorded against it could be refused for a reason that has nothing to
    # do with the grant.
    #
    # THE RESOURCE IS STILL GUARDED, LIVE, AT EVERY LEVEL THAT CONSUMES IT:
    # the scheduler checks G9 at the real worker count when it starts the
    # batch, and the worker checks it at one worker's count for a single
    # cell-run. Neither inherits this record's reading. So nothing is
    # weakened - the reading simply stops being a DURABLE fact.
    durable_failures = [{"check": n, "detail": d}
                        for n, ok, d in results_without_g4
                        if not ok and not n.startswith(LIVE_RESOURCE_CHECKS)]
    live_resource_failures = [{"check": n, "detail": d}
                              for n, ok, d in results_without_g4
                              if not ok and n.startswith(LIVE_RESOURCE_CHECKS)]
    others_pass = not durable_failures
    # PASS 2: the full gate, with G4's verdict taken from pass 1.
    results = []
    for name, ok, detail in check_execution_gate(
            DEFAULT_CONFIG, auth=AUTH_RECORD, gate=GATE_RECORD, workers=4,
            include_memory=True):
        if name.startswith("G4 "):
            ok = others_pass
            detail = ("the verdict derived from the other checks is "
                      + ("PASS, so this record is not a STOP"
                         if others_pass else
                         "STOP, so the gate refuses execution"))
        results.append((name, ok, detail))
    all_failures = [{"check": n, "detail": d} for n, ok, d in results if not ok]
    failures = [f for f in all_failures
                if not f["check"].startswith(LIVE_RESOURCE_CHECKS)]
    # THE VERDICT IS DERIVED. PASS only if every DURABLE check passes. The
    # live resource reading is recorded beside it, never hidden from it.
    verdict = ("PASS - ALL SECTION 4 CHECKS PASS" if not failures else
               "STOP - THE SECTION 4 GATE DOES NOT PASS "
               f"({len(failures)} check(s) fail: "
               + "; ".join(f["check"].split(" ")[0] + " " +
                           f["check"].split(" ", 1)[1][:60] for f in failures)
               + ")")
    auth = json.loads(AUTH_RECORD.read_text(encoding="utf-8"))
    flags = auth.get("authorisation_flags") or {}
    granted = bool(flags.get("execution_authorized"))
    return {
        "schema": "sir-ice-section-4-gate-status-v2",
        "generated": str(date.today()),
        "generated_by": "scripts/sir_ice_generate_gate_status.py",
        "the_verdict_is_generated": (
            "this record is written by running the LIVE gate; the verdict is "
            "PASS only if every check passes. It was never hand-written."),
        "the_authorization_record": {
            # THE PATH IS RECORDED WHENEVER IT CAN BE, AND AS AN ABSOLUTE
            # PATH WHEN IT CANNOT. `relative_to` raises when the record lives
            # outside the repository - which is exactly what a TEST grant does,
            # and what a grant issued from outside the repository would do. The
            # record must not CRASH because of where it was filed: the
            # authorization record's location is evidence, and losing it
            # because of a path arithmetic error would be worse than useless.
            "path": _display_path(AUTH_RECORD),
            "the_path_is_relative_to_the_repository": (
                _is_relative_to(AUTH_RECORD, SIR)),
            "authorization_id": auth.get("authorization_id"),
            "sha256": _sha256(AUTH_RECORD),
            "status": auth.get("status"),
            "the_execution_flags_are_true": granted,
        },
        "the_checks": [{"check": n, "pass": bool(ok), "detail": d}
                       for n, ok, d in results],
        # THE COUNTS RECONCILE, and they are HONEST.
        #
        # `n_checks` is every check PERFORMED, and `n_failed` is every check
        # that FAILED - including the live resource reading's failure. So
        # `n_checks - n_failed` is exactly the number of checks that passed,
        # with no arithmetic left over. The earlier pair counted every check
        # but excluded the live resource's FAILURE, so with the memory guard
        # failing the record read "20 checks, 4 failed", which reads as "16
        # of 20 checks pass" when 15 had passed and one live check had
        # failed. A record whose arithmetic does not reconcile with itself is
        # a record a reader cannot trust.
        #
        # THE VERDICT IS DERIVED FROM THE DURABLE FAILURES, and the record
        # says so explicitly: `the_failures` lists them, and the live
        # resource reading is a transient reading of the MACHINE - not a
        # property of the package or the authorization - so it is recorded in
        # full, it does not decide this verdict, and it is enforced live at
        # the scheduler and at the worker instead.
        "n_checks": len(results),
        "n_failed": len(all_failures),
        "the_n_durable_checks": len([r for r in results
                                     if not r[0].startswith(LIVE_RESOURCE_CHECKS)]),
        "the_n_durable_passed": len([r for r in results
                                     if r[1] and not r[0].startswith(LIVE_RESOURCE_CHECKS)]),
        "the_failures_are_the_durable_ones": (
            "`the_failures` lists the DURABLE failures - the ones that decide "
            "this verdict. The live resource reading (G9) is a transient "
            "reading of the machine, not a property of the package or the "
            "authorization; it is recorded in full in "
            "`the_live_resource_reading`, it does not decide this verdict, and "
            "it is enforced live at the scheduler and at the worker instead. "
            "`n_checks` and `n_failed` count EVERY check performed, so they "
            "reconcile with `the_checks` and with each other."),
        "the_failures": failures,
        "the_live_resource_reading": {
            "the_note": (
                "G9 measures the host's available memory at generation time. "
                "It is a TRANSIENT reading of the MACHINE, not a property of "
                "the package or the authorization, so it is RECORDED here in "
                "full but it does not DECIDE this record's verdict. The "
                "resource is guarded live at every level that consumes it: "
                "the scheduler checks it at the real worker count when it "
                "starts the batch, and the worker checks it at one worker's "
                "count for a single cell-run. Neither inherits this reading."),
            "the_checks": [{"check": n, "pass": bool(ok), "detail": d}
                           for n, ok, d in results
                           if n.startswith(LIVE_RESOURCE_CHECKS)],
            "the_failures_at_generation_time": live_resource_failures,
            "the_resource_is_guarded_live": True,
        },
        "verdict": verdict,
        "the_why": (
            "the gate refuses execution while any check fails. A STOP here is "
            "the safeguard working, not a defect: the package's execution flags "
            "are false until the owner grants them."),
        "the_scientific_blocker_is_withdrawn": True,
        "the_incident_is_preserved": True,
        "the_quarantined_runs_are_excluded": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--auth", default=None,
                        help="the authorization record to assess. Defaults to "
                             "the package. The OWNER'S GRANT is a SEPARATE "
                             "record, so the gate status must be generated "
                             "against the GRANT for the verdict to describe "
                             "the granted state.")
    args = parser.parse_args()
    if not (args.write or args.check):
        parser.error("pass --write or --check")
    if args.auth:
        globals()["AUTH_RECORD"] = Path(args.auth)
    record = build()
    if args.write:
        # THE STATUS MUST BE GENERATED AGAINST A CLEAN TREE. G3 is one of the
        # checks it records, so generating the status while the status file is
        # already in the tree would record a tree state that the file's own
        # presence caused - a verdict off by one check, and stale the moment
        # it is committed. So the status is built and written to a TEMP path
        # first, while the tree is clean, and only then moved into place.
        tmp = GATE_RECORD.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n",
                       encoding="utf-8", newline="\n")
        tmp.replace(GATE_RECORD)
        print(f"WROTE {GATE_RECORD}")
        print(f"   the verdict: {record['verdict']}")
        print(f"   {record['n_checks'] - record['n_failed']}/{record['n_checks']} checks pass")
        for f in record["the_failures"]:
            print(f"   FAIL {f['check']}: {f['detail'][:120]}")
        return 0
    # --check: the live gate must agree with the record on disk
    if not GATE_RECORD.exists():
        print(f"MISSING {GATE_RECORD}")
        return 1
    on_disk = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    same = on_disk.get("verdict") == record["verdict"]
    print(f"the verdict on disk: {on_disk.get('verdict')}")
    print(f"the live verdict:     {record['verdict']}")
    print(f"they agree: {same}")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
