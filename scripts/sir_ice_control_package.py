"""The SiR-ICE CONTROL PACKAGE - the anchor for the EXECUTION-CONTROL files.

THE GAP THIS CLOSES.

The scientific package binds 43 files. The REGISTER GUARD, the GUARDED
LAUNCHER and the LEDGER VERIFIER are NOT among them - deliberately, because
the ledger must be writable during an execution and writing a bound file
moves the package's digest.

BUT THE GUARD AND THE LAUNCHER ENFORCE THE AUTHORIZATION BOUNDARY. If either
changed after verification, the 43-file package would remain byte-identical
while the mechanism enforcing its restrictions changed. That is a real
integrity gap: the thing that says "STOP" would itself be unprotected.

THE FIX: A SECOND, SEPARATE PACKAGE.

  * THE SCIENTIFIC PACKAGE binds the science: the design, the implementation,
    the config, the verifier and both substrates.
  * THE CONTROL PACKAGE binds the control: the guard, the launcher and the
    ledger verifier.
  * THE GRANT names BOTH packages' digests.

SO THE CHAIN IS: THE OWNER'S GRANT -> the control package's digest -> the
control files' digests. A change to the guard or the launcher changes the
control package, which changes its digest, which the grant does not name, and
the gate refuses.

THIS DOES NOT EXPAND THE 43-FILE SCIENTIFIC PACKAGE. The owner was explicit
about that. The control package is a SEPARATE artifact with its own digest,
and the scientific package's 43 bindings are untouched. The scientific
package's own digest does NOT move when the control package is rebuilt,
because the control files are not in its binding list.

THE CONTROL PACKAGE IS ALSO A BOUND FILE OF ITSELF - in the sense that the
grant names its digest, exactly as the grant names the scientific package's
digest. That is what makes it "independently protected": it cannot be
edited and re-sealed without the grant's reference to it ceasing to verify.

WHAT THE CONTROL PACKAGE RECORDS.

  * Each control file's path and sha256.
  * The ledger's path, and whether it exists.
  * The ledger's HEAD hash and entry count at the time the control package
    was built. The ledger is APPEND-ONLY, so its head ADVANCES during an
    execution - the control package records the head at SEAL time, and the
    ledger's chain is verified independently of it. A ledger whose head has
    gone BACKWARDS is a ledger that was truncated, and that is caught.
  * The launcher and the guard's OWN digests, so the launcher can verify
    itself and the guard it depends on before it executes anything.

WHY THE LEDGER IS NOT HASHED HERE.

The ledger grows during an execution. Hashing it into the control package
would make every append a control-package rebuild, which is exactly the
problem the unbound ledger was introduced to solve. Instead the ledger is
protected by its HASH CHAIN, verified by an INDEPENDENT implementation
(`scripts/sir_ice_ledger_verify.py`), and the control package records the
head at seal time so a truncation is detectable.

DEPENDENCY-FREE. This script imports only the standard library, for the same
reason the cell-run verifier does: a script that crashes on import reports
NOTHING at all, and a crashed verifier looks like a passing one.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SIR = Path(__file__).resolve().parent.parent

#: THE CONTROL PACKAGE'S PATH. It is filed under authorization/ungranted/
#: because it grants no authority - it is a package, and the GRANT that
#: authorizes the execution names its digest.
CONTROL_PACKAGE = (SIR / "authorization" / "ungranted" /
                   "sir_ice_execution_control_package_2026-11-29.json")

#: THE CONTROL FILES THIS PACKAGE BINDS. The execution-control mechanism:
#: the guard that detects a changed bound file, the launcher that seals and
#: verifies, and the INDEPENDENT ledger verifier.
CONTROL_FILES = [
    "scripts/sir_ice_register_guard.py",
    "scripts/sir_ice_guarded_launcher.py",
    "scripts/sir_ice_ledger_verify.py",
]

#: THE LEDGER. It is APPEND-ONLY and hash-chained, so it is NOT hashed into
#: the control package - hashing it would make every append a rebuild, which
#: is the problem the unbound ledger exists to solve. Its HEAD is recorded
#: instead, so a truncation is detectable.
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ledger_state(ledger: Path = LEDGER) -> Dict[str, Any]:
    """The ledger's head and entry count, read with the INDEPENDENT verifier."""
    sys.path.insert(0, str(SIR))
    from scripts.sir_ice_ledger_verify import verify as verify_chain

    path = Path(ledger)
    if not path.exists():
        return {"the_ledger_exists": False, "the_head": None, "n_entries": 0,
                "the_chain_is_intact": True}
    entries = [line for line in path.read_text(encoding="utf-8").splitlines()
               if line.strip()]
    intact, findings = verify_chain(path)
    head = None
    if entries:
        try:
            head = json.loads(entries[-1]).get("entry_hash")
        except json.JSONDecodeError:
            head = None
    return {"the_ledger_exists": True, "the_head": head,
            "n_entries": len(entries), "the_chain_is_intact": intact,
            "the_findings": findings}


def build(control_package: Path = CONTROL_PACKAGE,
          ledger: Path = LEDGER) -> Dict[str, Any]:
    """Build the control package."""
    resolved: Dict[str, str] = {}
    unresolved: Dict[str, str] = {}
    for rel in CONTROL_FILES:
        target = SIR / rel
        if not target.exists():
            unresolved[rel] = "the control file does not exist"
            continue
        resolved[rel] = sha256(target)
    state = ledger_state(ledger)
    record: Dict[str, Any] = {
        "schema": "sir-ice-execution-control-package-v1",
        "created": datetime.now(timezone.utc).isoformat(),
        "the_package_file": str(Path(control_package).relative_to(SIR)
                                 ).replace("\\", "/"),
        "the_purpose": ("THE EXECUTION-CONTROL MECHANISM'S ANCHOR. The scientific package binds 43 files - the "
                         "design, the implementation, the config, the verifier and both substrates. The REGISTER "
                         "GUARD, the GUARDED LAUNCHER and the LEDGER VERIFIER enforce the authorization boundary "
                         "but are deliberately NOT among the 43, because the ledger must be writable during an "
                         "execution and writing a bound file moves the scientific package's digest. WITHOUT AN "
                         "ANCHOR, THE MECHANISM THAT SAYS 'STOP' WOULD ITSELF BE UNPROTECTED: a change to the "
                         "guard or the launcher would leave the 43-file package byte-identical while the thing "
                         "enforcing its restrictions changed."),
        "the_control_files_resolved": resolved,
        "the_control_files_unresolved": unresolved,
        "the_ledger": {
            "the_path": str(Path(ledger).relative_to(SIR)).replace("\\", "/"),
            "the_head_at_seal_time": state.get("the_head"),
            "n_entries_at_seal_time": state.get("n_entries"),
            "the_chain_is_intact_at_seal_time": state.get("the_chain_is_intact"),
            "why_the_ledger_is_NOT_hashed_here": ("THE LEDGER IS APPEND-ONLY. Hashing it into the control package "
                                                 "would make every append a control-package rebuild, which is exactly "
                                                 "the problem the UNBOUND ledger was introduced to solve. It is "
                                                 "protected instead by its HASH CHAIN, verified by an INDEPENDENT "
                                                 "implementation (scripts/sir_ice_ledger_verify.py) that does not "
                                                 "import the writer. The head at seal time is recorded so a "
                                                 "TRUNCATION - the head going backwards - is detectable."),
        },
        "the_chain_of_trust": ("THE OWNER'S GRANT names this package's digest, exactly as it names the scientific "
                               "package's digest. So: the grant -> this package's digest -> the control files' "
                               "digests. A change to the guard or the launcher changes this package, which changes "
                               "its digest, which the grant does not name, and the gate refuses."),
        "this_does_NOT_expand_the_scientific_package": ("THE SCIENTIFIC PACKAGE'S 43 BINDINGS ARE UNTOUCHED. This "
                                                        "is a SEPARATE artifact with its own digest, and the "
                                                        "scientific package's own digest does not move when this one "
                                                        "is rebuilt, because the control files are not in its binding "
                                                        "list."),
        "the_verifier_is_independent": ("scripts/sir_ice_ledger_verify.py RE-IMPLEMENTS the chain check from the "
                                         "specification and does NOT import the writer. A verifier that calls the "
                                         "same hash function the writer calls cannot catch a bug in that function."),
    }
    Path(control_package).parent.mkdir(parents=True, exist_ok=True)
    Path(control_package).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n",
                                      encoding="utf-8", newline="\n")
    return record


def verify_control_files(control_package: Path = CONTROL_PACKAGE) -> Dict[str, Any]:
    """The control files' LIVE digests against what the package recorded.

    THIS IS THE CHECK THE LAUNCHER RUNS BEFORE IT EXECUTES ANYTHING, and it
    is also runnable on its own.
    """
    path = Path(control_package)
    if not path.exists():
        return {"the_control_package_exists": False,
                "the_control_files_are_EXACTLY_what_the_package_bound": False,
                "the_violations": [{"file": None, "kind": "NO_CONTROL_PACKAGE",
                                    "detail": "the control package does not exist"}]}
    record = json.loads(path.read_text(encoding="utf-8"))
    recorded = record.get("the_control_files_resolved") or {}
    violations: List[Dict[str, Any]] = []
    for rel, expected in sorted(recorded.items()):
        target = SIR / rel
        if not target.exists():
            violations.append({"file": rel, "expected": expected, "actual": None,
                               "kind": "MISSING",
                               "detail": "the control file does not exist on disk"})
            continue
        live = sha256(target)
        if live != expected:
            violations.append({"file": rel, "expected": expected, "actual": live,
                               "kind": "CHANGED",
                               "detail": "the control file's bytes differ from what the control package bound"})
    for rel in sorted(record.get("the_control_files_unresolved") or {}):
        violations.append({"file": rel, "expected": None, "actual": None,
                           "kind": "UNRESOLVED",
                           "detail": "the control package recorded this file as unresolved"})
    return {
        "the_control_package_exists": True,
        "the_control_package_file": str(path),
        "the_control_package_sha256": sha256(path),
        "n_control_files": len(recorded),
        "n_intact": len(recorded) - len(violations),
        "the_violations": violations,
        "the_control_files_are_EXACTLY_what_the_package_bound": not violations,
    }


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--build", action="store_true",
                        help="build the control package")
    parser.add_argument("--verify", action="store_true",
                        help="verify the control files against the package")
    parser.add_argument("--package", default=str(CONTROL_PACKAGE))
    args = parser.parse_args(argv)
    path = Path(args.package)

    if args.build:
        record = build(control_package=path)
        digest = sha256(path)
        print(f"BUILT: {record['the_control_files_resolved'] and len(record['the_control_files_resolved'])} "
              f"control files bound")
        for rel, value in sorted(record["the_control_files_resolved"].items()):
            print(f"   {rel}: {value}")
        print(f"the control package's sha256: {digest}")
        return 0

    if args.verify:
        report = verify_control_files(path)
        print(json.dumps(report, indent=1, sort_keys=True))
        if report["the_violations"]:
            print("\nCONTROL INTEGRITY VIOLATION: the execution-control "
                  "mechanism is not what the control package bound.")
            return 1
        print("\nThe control files are EXACTLY what the control package bound.")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
