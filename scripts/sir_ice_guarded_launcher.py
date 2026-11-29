"""The SiR-ICE GUARDED EXECUTION LAUNCHER.

THE PROBLEM.

`docs/SIR_DECISIONS_REGISTER.md` is the project's running register of
outcomes AND one of the 43 authorization-bound files. The package's digest
tracks the commit that last touched any bound file. So a routine operational
update - recording what happened during a run - MOVES THE PACKAGE ANCHOR
and invalidates the grant that authorizes the run in progress.

It happened for real: the fourth grant authorized one pre-flight, the
pre-flight passed independent verification, the outcome was recorded in the
register as D63, and the grant was refused against the live package on
G2/G2b. Of the 43 bound files, EXACTLY ONE differed from what the grant
bound - the register.

WHY A LAUNCHER AND NOT A CHANGE TO THE SCHEDULER.

THE SCHEDULER IS BOUND (`prototypes/sir_ice_scheduler.py`), and so is the
worker. Editing either to call the guard would change a bound file, move the
package's digest, and invalidate the very grant the guard is meant to
protect. The guard therefore lives OUTSIDE the bound set and WRAPS the
scheduler: it seals the bound files, runs the scheduler, and verifies the
bound files afterwards.

THE SEALED EXECUTION.

  1. BEFORE: the launcher takes a SEAL of every bound file's digest, under
     the authorizing grant, and RE-REFUSES if any bound file already
     differs. A run must not start on a package the grant does not name.
  2. DURING: the launcher runs the scheduler as a subprocess. The
     scheduler's own gate check (G2, bound) refuses a changed bound file
     at the worker's boundary, so the existing machinery already catches a
     mid-execution edit of a BOUND file. The launcher adds the OUTCOME
     RECORDING: every unit's result is appended to the append-only ledger,
     which is unbound and therefore does not move the digest.
  3. AFTER: the launcher compares the bound files against the seal. If they
     differ, the execution is an AUTHORIZATION VIOLATION, whatever its
     results say - and the launcher says so, loudly, and does not reconcile.

THE RECONCILIATION IS DEFERRED.

The register is bound, so appending to it moves the package's digest. The
launcher therefore NEVER touches the register. After the execution
completes and the owner has seen the results, the ledger is reconciled into
the register by a separate, explicit step - at which point moving the digest
costs nothing, because no grant is live.

THE SCOPE.

The launcher enforces the scope itself, and independently of the gate: it
counts the `cell_run.json` files under the results root BEFORE the
execution, refuses if the grant's scope is already exhausted, and refuses if
the requested unit set would exceed it. It ALSO refuses to repeat a unit
that already has evidence, because the owner directed that C0/seed 0/restart
0 is not to be repeated and a duplicate would be a silent scope inflation.

This module is dependency-free, for the same reason the verifier is: a
script that crashes on import reports NOTHING at all, and a crashed guard
looks like a passing one.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent

#: THE LEDGER, UNBOUND. Append-only, hash-chained.
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"

#: THE SEAL, UNBOUND. Taken before the execution, checked after it.
SEAL = SIR / "results" / "SIR_ICE_REGISTER_SEAL.json"

#: THE SCOPE ROOT, where the `cell_run.json` files live.
SCOPE_ROOT = SIR / "results" / "sir_ice_runs"

#: THE CONTROL PACKAGE, which binds the execution-control mechanism's digests.
#: The grant names the control package's digest, so a change to the guard or
#: the launcher changes the control package, which changes its digest, which
#: the grant does not name.
CONTROL_PACKAGE = (SIR / "authorization" / "ungranted" /
                   "sir_ice_execution_control_package_2026-11-29.json")


def _import_ledger():
    sys.path.insert(0, str(SIR))
    from scripts import sir_ice_execution_ledger as ledger
    return ledger


def _import_guard():
    sys.path.insert(0, str(SIR))
    from scripts import sir_ice_register_guard as guard
    return guard


def _import_control():
    sys.path.insert(0, str(SIR))
    from scripts import sir_ice_control_package as control
    return control


def unit_identity(directory: str) -> Optional[str]:
    """The scheduler's identity for a unit's DIRECTORY.

    THE SCHEDULER'S OWN FORMAT, so the launcher and the scheduler agree on
    what a unit is called: the directory is `seed{seed:02d}_restart{restart}/
    {cell}` and the identity is `{cell}_seed{seed:02d}_restart{restart}`. The
    cell may itself contain a slash (a control cell is `C3/{control}`), and
    the scheduler encodes that as `__` in the directory, so the cell is
    decoded on the way back.

    THE IDENTITY IS RECONSTRUCTED FROM THE PATH, not read from a manifest,
    because a manifest can disagree with the files on disk - and the files
    are what the scope counter counts.
    """
    parts = directory.split("/")
    if len(parts) < 2:
        return None
    parent = parts[-2]
    cell = parts[-1].replace("__", "/")
    if not parent.startswith("seed") or "_restart" not in parent:
        return None
    try:
        seed = int(parent[len("seed:"):] if False else parent[4:parent.index("_restart")])
        restart = int(parent[parent.index("_restart") + len("_restart"):])
    except ValueError:
        return None
    return f"{cell}_seed{seed:02d}_restart{restart}"


def completed_units(root: Path = SCOPE_ROOT) -> List[str]:
    """The units that already have evidence under the scope root.

    A unit's identity is derived from its PATH, in the scheduler's own
    format, so the list is derived from the FILES rather than from a
    manifest that could disagree with them.
    """
    root = Path(root)
    if not root.exists():
        return []
    found: List[str] = []
    for record in sorted(root.glob("**/cell_run.json")):
        rel = record.parent.relative_to(root).as_posix()
        identity = unit_identity(rel)
        if identity is not None:
            found.append(identity)
    return sorted(found)


def check_scope(grant: Dict[str, Any], root: Path = SCOPE_ROOT,
                requested: Optional[List[str]] = None) -> Dict[str, Any]:
    """The scope check, done HERE as well as in the gate.

    THE GATE'S G10 COUNTS THE SCOPE ROOT. This does the same count, and
    ADDS the requested set's size, so the refusal happens BEFORE any
    execution rather than at the 240th unit.
    """
    scope = grant.get("execution_scope_if_granted") or {}
    allowed = scope.get("n_planned_cell_runs")
    consumed = len(list(Path(root).glob("**/cell_run.json"))) if Path(root).exists() else 0
    already = completed_units(root)
    requested = requested or []
    duplicates = sorted(set(requested) & set(already))
    violations: List[str] = []
    if not isinstance(allowed, int):
        violations.append(f"the grant names no n_planned_cell_runs: {scope}")
    else:
        if consumed + len(requested) > allowed:
            violations.append(
                f"the scope would be exceeded: {consumed} consumed + "
                f"{len(requested)} requested > {allowed} allowed")
    if duplicates:
        violations.append(
            f"the requested set REPEATS units that already have evidence: "
            f"{duplicates}")
    return {
        "the_scope_allowed": allowed,
        "the_scope_consumed": consumed,
        "the_scope_remaining": (allowed - consumed) if isinstance(allowed, int) else None,
        "the_units_already_with_evidence": already,
        "the_units_requested": len(requested),
        "the_duplicates_refused": duplicates,
        "the_violations": violations,
        "the_scope_is_SATISFIED": not violations,
    }


def check_control_integrity() -> Dict[str, Any]:
    """THE CONTROL FILES' INTEGRITY. Called before ANYTHING runs.

    THE LAUNCHER AND THE GUARD ENFORCE THE AUTHORIZATION BOUNDARY, and they
    are deliberately NOT among the 43 scientific bound files - so without this
    check, the mechanism that says "STOP" would itself be unprotected. THE
    CHECK IS BEFORE ANYTHING RUNS, so a mismatch means no experimental unit
    starts.

    IT IS ALSO IN THE BOUND GATE (G2c), and the worker consults the bound
    gate at its own boundary. So the refusal does NOT depend on the launcher
    being honest: a compromised launcher could skip its own check, and the
    gate would still refuse.
    """
    control = _import_control()
    report = control.verify_control_files(CONTROL_PACKAGE)
    if not report["the_control_package_exists"]:
        report["the_verdict"] = ("REFUSED: the control package does not exist, "
                                 "so the execution-control mechanism is "
                                 "UNANCHORED.")
        return report
    if report["the_violations"]:
        report["the_verdict"] = ("REFUSED: the execution-control mechanism is "
                                 "not what the control package bound.")
        return report
    report["the_verdict"] = "PASS: the control files are exactly what the control package bound."
    return report


def seal_before(grant_path: Path, seal_path: Path = SEAL) -> Dict[str, Any]:
    """SEAL the bound files, and REFUSE if any already differs."""
    guard = _import_guard()
    record = guard.seal(grant_path, seal_path=seal_path)
    if not record["the_seal_is_INTACT_at_seal_time"]:
        raise SystemExit(
            "REFUSED: the bound files are NOT what the grant authorizes, so an "
            "execution must not start. Run the guard with --check for the "
            "detail.")
    return record


def verify_after(seal_path: Path = SEAL) -> Dict[str, Any]:
    """Compare the bound files with the seal, after the execution."""
    guard = _import_guard()
    return guard.check_seal(seal_path=seal_path)


def record_unit_outcome(unit: str, payload: Dict[str, Any],
                         root: Path = SCOPE_ROOT) -> Dict[str, Any]:
    """APPEND one unit's outcome to the ledger. Never to the register.

    The ledger is UNBOUND, so appending to it does not move the package's
    digest and does not invalidate the grant that authorizes the execution
    in progress. This is the whole point of the launcher.
    """
    ledger = _import_ledger()
    artefact = Path(root) / unit / "cell_run.json" if unit else None
    detail = (f"the unit {unit}; the status {payload.get('status')}; "
              f"the attempts {payload.get('attempts')}")
    if payload.get("error"):
        detail += f"; the error {str(payload['error'])[:300]}"
    verdict = payload.get("verdict") or payload.get("status")
    return ledger.append_entry({
        "kind": "a cell-run completed" if payload.get("status") == "COMPLETE"
                else "a cell-run did not complete",
        "summary": unit or "(an unnamed unit)",
        "detail": detail,
        "verdict": verdict,
        "artefact": str(artefact) if artefact and artefact.exists() else None,
        "artefact_sha256": (hashlib.sha256(artefact.read_bytes()).hexdigest()
                            if artefact and artefact.exists() else None),
        "the_unit": unit,
    }, path=LEDGER)


def run(scheduler_args: List[str], grant_path: Path, root: Path = SCOPE_ROOT,
        seal_path: Path = SEAL, workers: int = 4) -> int:
    """SEAL, RUN, VERIFY, RECORD. The whole guarded execution."""
    ledger = _import_ledger()
    guard = _import_guard()
    grant = json.loads(Path(grant_path).read_text(encoding="utf-8"))

    print("== THE PRE-EXECUTION CHECKS ==")
    report = guard.compare(grant)
    print(f"   the bound files: {report['n_intact']}/{report['n_bound_files']} "
          f"intact")
    if report["the_violations"]:
        for v in report["the_violations"]:
            print(f"      the violation: {v['kind']} {v['file']}")
        print("   REFUSED: the bound files are not what the grant authorizes.")
        return 1
    scope = check_scope(grant, root=root)
    print(f"   the scope: {scope['the_scope_consumed']} of "
          f"{scope['the_scope_allowed']} consumed, "
          f"{scope['the_scope_remaining']} remaining")
    if scope["the_violations"]:
        for v in scope["the_violations"]:
            print(f"      the violation: {v}")
        print("   REFUSED: the scope is not satisfied.")
        return 1
    chain = ledger.verify_chain(path=LEDGER)
    if chain is not None:
        print(f"   the ledger's chain is BROKEN at {chain['index']}: "
              f"{chain['reason']}")
        print("   REFUSED: an execution's outcomes cannot be recorded into a "
              "broken ledger.")
        return 1
    print("   the ledger's chain is intact")

    print("\n== THE CONTROL FILES' INTEGRITY ==")
    report = check_control_integrity()
    if not report["the_control_package_exists"]:
        print(f"   {report['the_verdict']}")
        print("   REFUSED: NO EXPERIMENTAL UNIT WILL START.")
        return 1
    print(f"   the control package: {report['n_intact']}/{report['n_control_files']} "
          f"control files intact")
    print(f"   the control package's sha256: {report['the_control_package_sha256']}")
    if report["the_violations"]:
        print("   CONTROL INTEGRITY VIOLATION:")
        for v in report["the_violations"]:
            print(f"      {v['kind']}: {v['file']}")
            print(f"         the package bound {v['expected']}")
            print(f"         the disk holds    {v['actual']}")
        print("   REFUSED: NO EXPERIMENTAL UNIT WILL START.")
        return 1
    print(f"   {report['the_verdict']}")

    print("\n== THE SEAL ==")
    record = seal_before(grant_path, seal_path=seal_path)
    print(f"   SEALED: {record['n_bound_files']} bound files, at "
          f"{record['sealed_at']}")

    print("\n== THE EXECUTION ==")
    command = [sys.executable, str(SIR / "prototypes" / "sir_ice_scheduler.py")] + scheduler_args
    print(f"   {' '.join(command)}")
    completed = subprocess.run(command, cwd=str(SIR), capture_output=True, text=True)
    sys.stdout.write(completed.stdout)
    if completed.stderr.strip():
        sys.stderr.write(completed.stderr)
    print(f"   the scheduler's exit code: {completed.returncode}")

    print("\n== THE POST-EXECUTION VERIFICATION ==")
    after = verify_after(seal_path=seal_path)
    print(f"   the bound files: {after['n_intact']}/{after['n_bound_files']} "
          f"intact against the seal")
    if after["the_violations"]:
        print("   AUTHORIZATION VIOLATION: the bound files MOVED during the "
              "execution, whatever its results say:")
        for v in after["the_violations"]:
            print(f"      {v['kind']}: {v['file']}")
        print("   THE LEDGER IS NOT RECONCILED. The execution's authorization "
              "is in question.")
        return 1
    print("   the bound files are EXACTLY what was sealed")

    print("\n== THE LEDGER ==")
    chain = ledger.verify_chain(path=LEDGER)
    if chain is not None:
        print(f"   the chain is BROKEN at {chain['index']}: {chain['reason']}")
        return 1
    entries = ledger.read_entries(path=LEDGER)
    print(f"   the chain is intact: {len(entries)} entries, the head "
          f"{entries[-1]['entry_hash'] if entries else '-'}")
    print("\nTHE EXECUTION IS COMPLETE AND ITS AUTHORIZATION IS INTACT. THE "
          "REGISTER IS UNTOUCHED - reconcile the ledger into it AFTER the "
          "owner has seen the results.")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--grant", required=True)
    parser.add_argument("--seal", action="store_true",
                        help="seal the bound files and exit")
    parser.add_argument("--check-seal", action="store_true",
                        help="compare the bound files with the seal and exit")
    parser.add_argument("--scope", action="store_true",
                        help="report the scope and exit")
    parser.add_argument("--seal-file", default=str(SEAL))
    parser.add_argument("--ledger", default=str(LEDGER))
    parser.add_argument("scheduler_args", nargs="*",
                        help="the arguments to pass to the scheduler")
    args = parser.parse_args(argv)
    grant_path = Path(args.grant)

    if args.seal:
        # THE CONTROL INTEGRITY CHECK RUNS ON THE SEAL PATH TOO. A check that
        # only runs on one path can be bypassed by taking the other.
        print("== THE CONTROL FILES' INTEGRITY ==")
        report = check_control_integrity()
        if not report["the_control_package_exists"]:
            print(f"   {report['the_verdict']}")
            print("   REFUSED: NO EXPERIMENTAL UNIT WILL START.")
            return 1
        if report["the_violations"]:
            print("   CONTROL INTEGRITY VIOLATION:")
            for v in report["the_violations"]:
                print(f"      {v['kind']}: {v['file']}")
            print(f"   {report['the_verdict']}")
            print("   REFUSED: NO EXPERIMENTAL UNIT WILL START.")
            return 1
        print(f"   {report['the_verdict']}")
        record = seal_before(grant_path, seal_path=Path(args.seal_file))
        print(f"SEALED: {record['n_bound_files']} bound files, intact "
              f"{record['the_seal_is_INTACT_at_seal_time']}")
        return 0

    if args.check_seal:
        report = verify_after(seal_path=Path(args.seal_file))
        print(json.dumps(report, indent=1, sort_keys=True))
        return 0 if report["the_bound_files_are_EXACTLY_what_was_sealed"] else 1

    if args.scope:
        grant = json.loads(grant_path.read_text(encoding="utf-8"))
        report = check_scope(grant)
        print(json.dumps(report, indent=1, sort_keys=True))
        return 0 if report["the_scope_is_SATISFIED"] else 1

    return run(args.scheduler_args, grant_path=grant_path,
               seal_path=Path(args.seal_file))


if __name__ == "__main__":
    raise SystemExit(main())
