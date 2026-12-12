"""The NEXT-1 reviewer handover check.

**WHAT THIS IS.** A single command that regenerates, from the repository alone,
the evidence an independent reviewer is asked to check. **IT VERIFIES, IT DOES
NOT ASSERT** — every number it prints is recomputed from the files, so a
reviewer can confirm the package's claims rather than trust them.

**WHAT IT DELIBERATELY DOES NOT DO.** It does not run an experiment, it does
not write to the repository, and it does not read the live external
repositories' working trees as if they were the pinned substrate. **The
distinction between the two is the point of item 6 below.**

Run it from the repository root:

    env -u PYTHONPATH -u PYTHONNOUSERSITE \\
        "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \\
        "C:/Users/user/SIR program/scripts/sir_next1_reviewer_handover_check.py"
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
PROTOCOL = SIR / "docs" / "SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"
MANIFEST = SIR / "authorization" / "ungranted" / "sir_next1_preregistration_manifest.json"
CLOSED = SIR / "authorization" / "ungranted" / "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json"
COST = SIR / "results" / "sir_next1_design" / "NEXT1_COST_ESTIMATE.json"
HISTORICAL = SIR / "results" / "sir_ice_runs"

TEST_FILES = (
    "tests/test_sir_next1_execution_identity.py",
    "tests/test_sir_next1_substrate_pinning.py",
    "tests/test_sir_next1_substrate_compatibility.py",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *args], capture_output=True, text=True).stdout.strip()


def section(title: str) -> None:
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def main() -> int:
    the_failures: list[str] = []

    # 1. THE DIGEST.
    section("1. THE PROTOCOL DIGEST UNDER REVIEW")
    the_digest = sha256(PROTOCOL)
    the_manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    print(f"   the protocol file:      {PROTOCOL.relative_to(SIR)}")
    print(f"   the recomputed digest:  {the_digest}")
    print(f"   the manifest's digest:  {the_manifest['the_protocol_digest']}")
    print(f"   they agree:             {the_digest == the_manifest['the_protocol_digest']}")
    if the_digest != the_manifest["the_protocol_digest"]:
        the_failures.append("the manifest's protocol digest does not match the protocol on disk")
    print(f"   the manifest's digest:  {sha256(MANIFEST)}")
    print(f"   the inputs commit:      {the_manifest['the_commit_containing_the_inputs']}")
    print(f"   the bound inputs:       {len(the_manifest['the_inputs'])}")
    for the_relative, the_record in sorted(the_manifest["the_inputs"].items()):
        the_path = SIR / the_relative
        the_ok = the_path.exists() and sha256(the_path) == the_record["the_sha256"]
        if not the_ok:
            the_failures.append(f"a bound input does not match its recorded digest: {the_relative}")
    print(f"   every bound input matches its recorded digest: {not the_failures}")

    # 2. THE DESIGN.
    section("2. THE 336-UNIT DESIGN AND THE DETERMINISM AUDIT")
    the_matrix = the_manifest["the_matrix"]
    print(f"   the seeds:              {the_matrix['the_seeds']}")
    print(f"   the restarts:           {the_matrix['the_restarts']}")
    print(f"   the core units:         {the_matrix['the_core_units']}")
    print(f"   the arm units:          {the_matrix['the_arm_units']}")
    print(f"   the floor units:        {the_matrix['the_dissociation_floor_units']}")
    print(f"   the audit units:        {the_matrix['the_reproducibility_audit_units']}")
    print(f"   the total:              {the_matrix['the_total_units']}")
    the_sum = (the_matrix["the_core_units"] + the_matrix["the_arm_units"]
               + the_matrix["the_dissociation_floor_units"] + the_matrix["the_reproducibility_audit_units"])
    print(f"   the arithmetic:         {the_matrix['the_core_units']} + {the_matrix['the_arm_units']}"
          f" + {the_matrix['the_dissociation_floor_units']} + {the_matrix['the_reproducibility_audit_units']}"
          f" = {the_sum} (the manifest says {the_matrix['the_total_units']})")
    if the_sum != the_matrix["the_total_units"]:
        the_failures.append("the manifest's unit arithmetic does not add up")
    print(f"   the determinism rule:   {the_matrix['the_determinism_rule']}")
    the_cost = json.loads(COST.read_text(encoding="utf-8"))
    print(f"   the cost (reference):   {the_cost['the_totals']['the_reference_single_worker_h']} h")
    print(f"   the cost (compiled):    {the_cost['the_totals']['the_compiled_single_worker_h']} h (a MODEL)")
    print(f"   the cost's unit count:  {the_cost['the_matrix']['the_total_units']}")

    # 3. THE D8 IMPLEMENTATION.
    section("3. THE D8 IMPLEMENTATION AND ITS TESTS")
    for the_name, the_block in sorted(the_manifest.get("the_pinned_substrate", {}).items()):
        print(f"   the {the_name}: the commit {the_block['the_commit']}")
        print(f"      the repository: {the_block['the_repository']}")
        print(f"      the worktree:   {the_block['the_root']}")
        print(f"      the files:      {len(the_block['the_files'])} blob digests")
        print(f"      the modules:    {', '.join(the_block['the_modules'])}")
    the_test_total = 0
    for the_relative in TEST_FILES:
        the_path = SIR / the_relative
        the_tree = ast.parse(the_path.read_text(encoding="utf-8"))
        the_names = [n.name for n in the_tree.body
                     if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
        the_test_total += len(the_names)
        print(f"   the {the_relative}: {len(the_names)} tests")
    print(f"   the TOTAL integrity tests: {the_test_total}")

    # 4. THE HISTORICAL RESTART MEASUREMENT, RECOMPUTED.
    section("4. THE RESTART MEASUREMENT, RECOMPUTED FROM THE HISTORICAL ARTEFACTS")
    the_groups: dict[tuple, dict] = {}
    the_files = sorted(HISTORICAL.rglob("cell_run.json"))
    for the_file in the_files:
        the_record = json.loads(the_file.read_text(encoding="utf-8"))
        the_key = (the_record.get("cell"), the_record.get("control"), the_record.get("seed"))
        the_groups.setdefault(the_key, {})[the_record.get("restart")] = the_record
    the_pairs = {k: v for k, v in the_groups.items() if len(v) == 2}
    the_identical = 0
    for the_key, the_restarts in the_pairs.items():
        the_0, the_1 = the_restarts[0], the_restarts[1]
        the_same = (the_0.get("endpoints") == the_1.get("endpoints")
                    and json.dumps(the_0.get("receipts", {}), sort_keys=True)
                    == json.dumps(the_1.get("receipts", {}), sort_keys=True))
        if the_same:
            the_identical += 1
    print(f"   the historical artefacts:   {len(the_files)} cell_run.json files")
    print(f"   the (cell, control, seed) groups with both restarts: {len(the_pairs)}")
    print(f"   the groups whose restarts are IDENTICAL on every endpoint and on the receipts: "
          f"{the_identical}/{len(the_pairs)}")
    if the_identical != len(the_pairs):
        the_failures.append("the historical restart pairs are NOT all identical, contrary to the claim")

    # 5. THE FROZEN STATE.
    section("5. THE FROZEN STATE: THE CLOSED SiR-ICE PACKAGE IS UNTOUCHED")
    the_closed = json.loads(CLOSED.read_text(encoding="utf-8"))
    the_mismatched = []
    for the_relative, the_expected in the_closed["bindings_resolved"].items():
        if the_relative.startswith("ALS/"):
            the_path = Path(r"C:\Users\user\Artificial Learning System\artificial_cns") / the_relative.split("/", 1)[1]
        elif the_relative.startswith("ICARUS/"):
            the_path = Path(r"C:\Users\user\fly-cognition") / the_relative.split("/", 1)[1]
        else:
            the_path = SIR / the_relative
        if not the_path.exists() or sha256(the_path) != the_expected:
            the_mismatched.append(the_relative)
    the_sir_side = [r for r in the_mismatched if not r.startswith(("ALS/", "ICARUS/"))]
    print(f"   the closed package's bound files: {len(the_closed['bindings_resolved'])}")
    print(f"   the SIR-side bound files that do not match: {len(the_sir_side)} {the_sir_side}")
    print(f"   the external files that do not match (the live Icarus tree has advanced): "
          f"{[r for r in the_mismatched if r.startswith(('ALS/', 'ICARUS/'))]}")
    print(f"   the closed package's digest: {sha256(CLOSED)}")
    if the_sir_side:
        the_failures.append(f"a SIR-side bound file of the closed package does not match: {the_sir_side}")
    the_ledger = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"
    if the_ledger.exists():
        the_entries = sum(1 for _ in the_ledger.open(encoding="utf-8"))
        print(f"   the ledger entries: {the_entries}")

    # 6. THE TWO DISTINCTIONS.
    section("6. THE TWO DISTINCTIONS A REVIEWER MUST NOT CONFLATE")
    print("   (a) PINNED-SUBSTRATE INTEGRITY vs LIVE-REPOSITORY CLEANLINESS")
    print("       The pinned substrate is the worktree at the pinned commit: the digest")
    print("       recorded for NEXT-1 is the BLOB digest at that commit, and a file's")
    print("       digest is compared after its line endings are normalised, so it is")
    print("       platform-independent.")
    print("       The live repository is whatever happens to be checked out in")
    print("       C:/Users/user/fly-cognition. It has advanced past the pinned commit.")
    print("       A live-tree mismatch is NOT evidence that the pinned substrate is")
    print("       wrong, and a clean live tree is NOT evidence that a unit ran against")
    print("       a known implementation.")
    print("       The Git-level cleanliness of the SiR repository and the digest-level")
    print("       integrity of the bound files are SEPARATE checks: git status can be")
    print("       clean while a CRLF/LF difference breaks a digest binding, which is")
    print("       exactly what happened during the build and was repaired by")
    print("       reconstructing the exact bound bytes.")
    print()
    print("   (b) A MECHANICALLY IMPLEMENTED D8 IS NOT AN INDEPENDENTLY APPROVED D8")
    for the_key, the_value in sorted(the_manifest.get("the_open_decisions", {}).items()):
        if the_key.startswith("the_D1") or the_key.startswith("the_D8"):
            print(f"       the {the_key}: {str(the_value)[:220]}")

    section("THE RESULT")
    if the_failures:
        for the_failure in the_failures:
            print(f"   FAIL: {the_failure}")
        return 1
    print("   PASS: every recomputed value matches the package's claims.")
    print("   **THIS CHECK VERIFIES THE PACKAGE'S INTERNAL CONSISTENCY. IT IS NOT")
    print("   INDEPENDENT REVIEW, AND IT IS NOT AN EXECUTION AUTHORIZATION.**")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
