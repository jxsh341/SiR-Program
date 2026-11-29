"""The SiR-ICE REGISTER IMMUTABILITY GUARD.

THE PROBLEM IT SOLVES.

`docs/SIR_DECISIONS_REGISTER.md` is the project's running register of
outcomes AND one of the 43 authorization-bound files. The package's digest
tracks the commit that last touched any bound file. So a routine operational
update - recording what happened during a run - MOVES THE PACKAGE ANCHOR
and invalidates the grant that authorizes the run in progress.

That is not hypothetical. The fourth grant authorized one pre-flight; the
pre-flight passed independent verification; recording the outcome as D63
moved the anchor; and the grant was refused against the live package on
G2/G2b. Of the 43 bound files, EXACTLY ONE differed from what the grant
bound - the register.

THE GUARD.

WHILE AN EXECUTION IS IN PROGRESS, THE BOUND FILES ARE IMMUTABLE. The guard
computes the bound files' current digests and compares them with the digests
the AUTHORIZING GRANT recorded. If they differ, the guard reports an
AUTHORIZATION VIOLATION - not a housekeeping mismatch - because a bound
file changing under a live grant is precisely the thing that must not
happen.

Two ways to use it:

  * `--check` - the guard's VERIFY mode. It answers "are the bound files
    exactly what the grant authorized?" and exits non-zero if not. This is
    what the gate and the scheduler should call, and what a human runs
    before and after an execution.

  * `--seal` - the guard's RECORD mode. It writes a SEAL - the bound files'
    digests, the grant's digest, and the package's digest - into a file that
    is NOT bound. The seal is what the post-execution reconciliation is
    checked against, so the reconciliation can prove that the bound files
    are byte-identical to what was authorized.

WHY IT IS A SEPARATE TOOL AND NOT PART OF THE GATE.

The gate already DETECTS a changed bound file - that is what G2 does, and
it is how the D63 problem was caught. But G2 reports it as a DIGEST
MISMATCH, which is a fact about files. The guard reports it as an
AUTHORIZATION VIOLATION, which is a fact about the experiment: the thing
the grant authorized is not the thing on disk. The distinction is the one
that matters when the question is "did the execution happen under the
authorization it claims?"

This module is dependency-free, for the same reason the verifier is: a
script that crashes on import reports NOTHING at all, and a crashed guard
looks like a passing one.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent

#: THE SEAL'S PATH. NOT a bound file, for the same reason the ledger is not:
#: writing it must not move the package's digest.
SEAL = SIR / "results" / "SIR_ICE_REGISTER_SEAL.json"

#: THE LEDGER'S PATH.
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve_binding(rel: str) -> Optional[Path]:
    """A bound file's path, resolved the way the gate resolves it."""
    if rel.startswith("ALS/"):
        base = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
        return base / rel[4:]
    if rel.startswith("ICARUS/"):
        base = Path(r"C:\Users\user\fly-cognition")
        return base / rel[7:]
    return SIR / rel


def bound_digests(grant: Dict[str, Any]) -> Dict[str, Optional[str]]:
    """The CURRENT digest of every file the grant bound.

    A MISSING FILE IS RECORDED AS None, not skipped: a bound file that has
    vanished is a violation, and a verification that silently omits it would
    report the rest as intact.
    """
    resolved = grant.get("bindings_resolved") or {}
    out: Dict[str, Optional[str]] = {}
    for rel in sorted(resolved):
        target = resolve_binding(rel)
        if target is None or not Path(target).exists():
            out[rel] = None
        else:
            out[rel] = sha256(target)
    return out


def compare(grant: Dict[str, Any]) -> Dict[str, Any]:
    """Compare the bound files NOW with what the grant bound.

    Returns a report with the violations. An EMPTY `the_violations` means the
    bound files are exactly what the grant authorized.
    """
    recorded = grant.get("bindings_resolved") or {}
    current = bound_digests(grant)
    violations: List[Dict[str, Any]] = []
    for rel, expected in sorted(recorded.items()):
        live = current.get(rel)
        if live is None:
            violations.append({"file": rel, "expected": expected,
                               "actual": None, "kind": "MISSING",
                               "detail": "the bound file does not exist on disk"})
        elif live != expected:
            violations.append({"file": rel, "expected": expected,
                               "actual": live, "kind": "CHANGED",
                               "detail": "the bound file's bytes differ from what the grant bound"})
    return {
        "the_grant": grant.get("authorization_id"),
        "the_grant's_package_sha256": grant.get("the_package_sha256"),
        "n_bound_files": len(recorded),
        "n_intact": len(recorded) - len(violations),
        "the_violations": violations,
        "the_bound_files_are_EXACTLY_what_the_grant_authorized": not violations,
    }


def _grant_ref(grant_path: Path) -> str:
    """How the seal refers to the grant.

    A grant INSIDE the repository is referred to by its repository-relative
    path, so the seal survives the repository being moved. A grant OUTSIDE it
    is referred to by its absolute path. THE SEAL MUST NOT ASSUME THE GRANT
    IS INSIDE THE REPOSITORY - it crashed on that assumption, and a crashed
    guard reports NOTHING at all.
    """
    path = Path(grant_path)
    try:
        return str(path.resolve().relative_to(SIR.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve())


def _resolve_grant_ref(ref: str) -> Path:
    """The grant's path, from the seal's reference."""
    candidate = Path(ref)
    if candidate.is_absolute():
        return candidate
    return SIR / ref


def seal(grant_path: Path, seal_path: Path = SEAL) -> Dict[str, Any]:
    """RECORD the seal: what the bound files are NOW, under which grant.

    The seal is written UNBOUND, and it is written BEFORE an execution
    begins. After the execution, the reconciliation compares the bound
    files' digests against the seal: if they match, the bound files are
    byte-identical to what was authorized at the start of the execution, and
    the reconciliation into the register can proceed knowing that nothing
    under the execution moved.
    """
    grant = json.loads(Path(grant_path).read_text(encoding="utf-8"))
    report = compare(grant)
    record = {
        "schema": "sir-ice-register-seal-v1",
        "sealed_at": datetime.now(timezone.utc).isoformat(),
        "the_grant_file": _grant_ref(grant_path),
        "the_grant_id": grant.get("authorization_id"),
        "the_grant_status": grant.get("status"),
        "the_grants_package_sha256": grant.get("the_package_sha256"),
        "the_bound_files_digests_at_seal_time": bound_digests(grant),
        "n_bound_files": report["n_bound_files"],
        "n_intact": report["n_intact"],
        "the_seal_is_INTACT_at_seal_time": report["the_bound_files_are_EXACTLY_what_the_grant_authorized"],
        "the_violations_at_seal_time": report["the_violations"],
        "why_a_seal": ("THE SEAL PROVES THE BOUND FILES DID NOT MOVE DURING THE EXECUTION. It records each bound "
                       "file's digest at the moment the execution begins, and the post-execution reconciliation "
                       "compares against it. A reconciliation that cannot show the bound files unchanged is a "
                       "reconciliation into a register that no longer describes what was executed."),
    }
    Path(seal_path).parent.mkdir(parents=True, exist_ok=True)
    Path(seal_path).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n",
                               encoding="utf-8", newline="\n")
    return record


def check_seal(seal_path: Path = SEAL) -> Dict[str, Any]:
    """Compare the bound files NOW against the seal.

    The seal's digests are the ones the AUTHORIZING GRANT recorded, so this
    is the same comparison the grant does - but it is asked as its own
    question, and it can be asked AFTER an execution, which is when the
    question matters.
    """
    if not Path(seal_path).exists():
        return {"the_seal_exists": False,
                "the_bound_files_are_EXACTLY_what_was_sealed": False,
                "the_violations": [{"file": None, "kind": "NO_SEAL",
                                    "detail": "there is no seal to compare against"}]}
    record = json.loads(Path(seal_path).read_text(encoding="utf-8"))
    sealed = record.get("the_bound_files_digests_at_seal_time") or {}
    grant_path = _resolve_grant_ref(record.get("the_grant_file", ""))
    grant = json.loads(Path(grant_path).read_text(encoding="utf-8"))
    current = bound_digests(grant)
    violations: List[Dict[str, Any]] = []
    for rel, expected in sorted(sealed.items()):
        live = current.get(rel)
        if live is None:
            violations.append({"file": rel, "expected": expected, "actual": None,
                               "kind": "MISSING",
                               "detail": "the bound file does not exist on disk"})
        elif live != expected:
            violations.append({"file": rel, "expected": expected, "actual": live,
                               "kind": "CHANGED",
                               "detail": "the bound file's bytes differ from what was sealed"})
    return {
        "the_seal_exists": True,
        "the_seal_file": str(seal_path),
        "sealed_at": record.get("sealed_at"),
        "the_grant_id": record.get("the_grant_id"),
        "n_bound_files": len(sealed),
        "n_intact": len(sealed) - len(violations),
        "the_violations": violations,
        "the_bound_files_are_EXACTLY_what_was_sealed": not violations,
    }


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--grant", required=True, help="the authorizing grant")
    parser.add_argument("--check", action="store_true",
                        help="compare the bound files with what the grant bound")
    parser.add_argument("--seal", action="store_true",
                        help="record the seal of the bound files' current digests")
    parser.add_argument("--check-seal", action="store_true",
                        help="compare the bound files with the seal")
    parser.add_argument("--seal-file", default=str(SEAL))
    args = parser.parse_args(argv)
    grant_path = Path(args.grant)

    if args.seal:
        record = seal(grant_path, seal_path=Path(args.seal_file))
        print(f"SEALED: {record['n_bound_files']} bound files, "
              f"intact {record['the_seal_is_INTACT_at_seal_time']}, "
              f"at {record['sealed_at']}")
        if record["the_violations_at_seal_time"]:
            for v in record["the_violations_at_seal_time"]:
                print(f"   the violation: {v['kind']} {v['file']}")
            return 1
        return 0

    if args.check_seal:
        report = check_seal(seal_path=Path(args.seal_file))
        print(json.dumps(report, indent=1, sort_keys=True))
        return 0 if report["the_bound_files_are_EXACTLY_what_was_sealed"] else 1

    if args.check:
        grant = json.loads(grant_path.read_text(encoding="utf-8"))
        report = compare(grant)
        print(json.dumps(report, indent=1, sort_keys=True))
        if report["the_violations"]:
            print("\nAUTHORIZATION VIOLATION: the bound files are NOT what the "
                  "grant authorized.")
            for v in report["the_violations"]:
                print(f"   {v['kind']}: {v['file']}")
                print(f"      the grant bound {v['expected']}")
                print(f"      the disk holds  {v['actual']}")
            return 1
        print("\nThe bound files are EXACTLY what the grant authorized.")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
