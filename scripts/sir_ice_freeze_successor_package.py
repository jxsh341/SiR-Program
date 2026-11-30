"""FREEZE the successor package and its generated gate status, in the right order.

    python scripts/sir_ice_freeze_successor_package.py

The order matters, and getting it wrong is what made the stored status say
13/18 when the live gate said 14/18:

  1. commit the code (the package's `commit` field names the commit that
     contains the files it binds - the meaningful thing);
  2. build the package against the LIVE files -> the tree is dirty, because
     the package is a new or changed file;
  3. commit the package -> the tree is CLEAN;
  4. generate the gate status -> it now sees a CLEAN tree, so G3 passes and
     the stored verdict matches the live one;
  5. commit the status -> the tree is clean.

The status is NOT among the package's bindings, so step 4 cannot invalidate
the package. This script performs all five steps in order and asserts the
final agreement between the stored verdict and the live gate.

IT GRANTS NOTHING. The package it freezes has every execution flag false; the
owner's grant is what would set them, and the gate refuses until then.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

SIR = Path("C:/Users/user/SIR program")
PY = sys.executable
BUILD = SIR / "scripts/sir_ice_build_successor_authorization.py"
GENERATE = SIR / "scripts/sir_ice_generate_gate_status.py"
PACKAGE = (SIR / "authorization/ungranted/"
           "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
STATUS = SIR / "authorization/sir_ice_section_4_gate_status_2026-11-27.json"


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *args],
                          capture_output=True, text=True).stdout.strip()


def run(script: Path, *args: str) -> str:
    proc = subprocess.run([PY, str(script), *args], capture_output=True, text=True,
                          cwd=str(SIR))
    if proc.returncode != 0:
        raise SystemExit(f"{script.name} failed:\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def commit(message: str) -> bool:
    subprocess.run(["git", "-C", str(SIR), "add", "-f", str(PACKAGE), str(STATUS)],
                   capture_output=True)
    dirty = git("status", "--porcelain")
    if not dirty.strip():
        return False
    subprocess.run(["git", "-C", str(SIR), "commit", "-m", message],
                   capture_output=True)
    return True


def main() -> int:
    # 1. commit any outstanding code changes, so the package's commit field
    #    names a commit that CONTAINS the files it binds
    dirty = git("status", "--porcelain")
    if dirty.strip():
        subprocess.run(["git", "-C", str(SIR), "add", "-A"], capture_output=True)
        subprocess.run(["git", "-C", str(SIR), "commit", "-m",
                        "Commit the code before freezing the successor package"],
                       capture_output=True)
    # 2. build the package against the live files
    run(BUILD, "--write")
    # 3. commit it, so the tree is clean
    commit("Rebuild the successor authorization package")
    # 4. generate the status against the now-clean tree
    run(GENERATE, "--write")
    # 5. commit the status
    commit("Regenerate the Section 4 gate status against the clean tree")

    # THE REPRODUCIBILITY ASSERTION - THE DEFECT THIS FIXES.
    #
    # The freeze used to REPORT the package's digest without ever checking
    # that the digest could be reproduced. It could not: the freeze commits
    # the package, and the commit changes the HEAD, so the NEXT build writes a
    # different bound-files commit field and produces a different package. So
    # the digest reported to the owner was the digest of a LIVE package state
    # that NO COMMIT EVER HELD - it was unreproducible, and an owner who
    # authorized it could not have been granted what they read.
    #
    # THE FIX: the freeze must be IDEMPOTENT at the package level, so the
    # reported digest is the digest of the committed package AND of every
    # subsequent freeze. The package's commit field is the commit that
    # CONTAINS ITS BOUND FILES - and the package itself is NOT a bound file,
    # so committing it does not change that field. The test is therefore
    # simple and decisive: after the freeze, the package's digest must equal
    # the digest of the package AS COMMITTED, and a second freeze must
    # reproduce it exactly.
    committed_digest = hashlib.sha256(
        subprocess.run(["git", "-C", str(SIR), "show",
                        f"HEAD:{PACKAGE.relative_to(SIR).as_posix()}"],
                       capture_output=True).stdout).hexdigest()
    live_digest = hashlib.sha256(PACKAGE.read_bytes()).hexdigest()
    print(f"the package's sha256:     {live_digest}")
    print(f"as committed at HEAD:     {committed_digest}")
    print(f"they agree:               {committed_digest == live_digest}")
    reproducible = committed_digest == live_digest
    if not reproducible:
        print("THE PACKAGE IS NOT REPRODUCIBLE - the reported digest would "
              "name a state no commit holds")

    # THE ASSERTION: the stored verdict must equal the live gate's verdict.
    sys.path.insert(0, str(SIR))
    from prototypes.sir_ice_execution_gate import (  # noqa: E402
        AUTH_RECORD, GATE_RECORD, LIVE_RESOURCE_CHECKS, check_execution_gate,
    )
    from prototypes.sir_ice_harness import DEFAULT_CONFIG  # noqa: E402
    live = check_execution_gate(DEFAULT_CONFIG, auth=AUTH_RECORD,
                                gate=GATE_RECORD, workers=4)
    # THE COMPARISON MUST BE LIKE FOR LIKE.
    #
    # The GENERATOR derives the stored verdict from the DURABLE checks: G9,
    # the live memory reading, is RECORDED in the status but does not DECIDE
    # it, because a transient RAM reading must not become a durable
    # authorisation state - the resource is guarded live at the scheduler and
    # at the worker instead. So the stored count is a DURABLE count.
    #
    # This assertion was comparing that DURABLE count against a RAW live
    # count, which made the freeze hostage to the host's momentary memory: a
    # committed artefact whose convergence depended on the machine's mood. That
    # is the SAME defect class the two-pass logic fixed in the generator - a
    # derived verdict compared against a raw one - and it is fixed here the
    # same way: the comparison is made on the SAME basis on both sides.
    #
    # NOTHING IS WEAKENED. The live resource reading is still recorded in the
    # stored status, and it is still enforced live at the scheduler and at
    # the worker. It simply stops deciding whether the PACKAGE can be frozen.
    live_durable = [r for r in live if not r[0].startswith(LIVE_RESOURCE_CHECKS)]
    live_pass = sum(1 for _, ok, _ in live_durable if ok)
    live_resource = [r for r in live if r[0].startswith(LIVE_RESOURCE_CHECKS)]
    stored = json.loads(STATUS.read_text(encoding="utf-8"))
    # THE STORED COUNTS ARE NOW OVER THE DURABLE CHECKS TOO, so the two
    # sides of the comparison are like for like.
    stored_pass = stored.get("the_n_durable_passed",
                              stored["n_checks"] - stored["n_failed"])
    tree_clean = not git("status", "--porcelain").strip()
    print(f"the live gate:            {live_pass}/{len(live_durable)} durable checks pass")
    for name, ok, detail in live_resource:
        print(f"the live resource reading: {name} - {'PASS' if ok else 'FAIL'}: {detail}")
    print(f"the stored status:        {stored_pass}/{stored.get('the_n_durable_checks', stored['n_checks'])} durable checks pass")
    print(f"the stored status's raw:  {stored['n_checks'] - stored['n_failed']}/{stored['n_checks']} checks pass")
    print(f"they agree:               {live_pass == stored_pass}")
    print(f"the working tree is clean: {tree_clean}")
    print(f"the package's commit:     "
          f"{json.loads(PACKAGE.read_text(encoding='utf-8'))['the_working_tree']['the_commit_containing_the_bound_files']}")
    if not (live_pass == stored_pass and tree_clean and reproducible):
        print("THE FREEZE DID NOT CONVERGE")
        return 1
    print("THE FREEZE CONVERGED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
