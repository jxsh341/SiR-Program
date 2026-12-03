"""THE POST-EXECUTION RECONCILIATION READINESS SCRIPT.

Run this when the execution ends. It performs the three reconciliations the
programme requires, in code, and reports a verdict:

  1. THE SEAL: recompute every bound file's digest against the seal taken at
     execution start, so a bound file that moved during the run is detected.
  2. THE LEDGER: verify the hash chain, and reconcile the ledger's per-unit
     entries against the completed records on disk (no missing units, no
     duplicates, every artefact hash matching the live file).
  3. THE SCOPE: confirm every unit that carries a completed cell-run has its
     independent acceptance check re-run, and report the pass/fail counts.

THE RULES IT ENFORCES
---------------------
- A bound file that moved during the run is a FAILURE, not a footnote.
- A ledger entry whose recomputed hash differs is a FAILURE.
- A completed unit with no ledger entry, or a ledger entry with no completed
  unit, is a FAILURE.
- An artefact whose hash differs from the ledger's is a FAILURE.
- A completed unit that fails independent acceptance is a FAILURE.
- The script is READ-ONLY: it changes nothing.
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

SIR = Path(r"C:\Users\user\SIR program")
SCOPE = SIR / "results" / "sir_ice_runs"
SEAL_PATH = SIR / "results" / "SIR_ICE_REGISTER_SEAL.json"
LEDGER_PATH = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"
VERIFY = SIR / "scripts" / "sir_ice_verify_cell_run.py"
PY = sys.executable


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def the_entry_hash(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True,
                                      separators=(",", ":")).encode()).hexdigest()


def main():
    failures = []
    report = {"the_date": time.strftime("%Y-%m-%d"), "the_checks": {}}

    print("== 1. THE SEAL: EVERY BOUND FILE, RECOMPUTED ==")
    seal = json.loads(SEAL_PATH.read_text(encoding="utf-8"))
    bound = seal.get("the_bound_files_digests_at_seal_time", {})
    missing, changed = [], []
    # The bound paths are repo-relative and may point into EXTERNAL
    # repositories (ALS/, ICARUS/), so resolve them exactly as the gate does.
    sys.path.insert(0, str(SIR / "prototypes"))
    import sir_ice_execution_gate as the_gate
    for rel, digest in bound.items():
        p = the_gate._resolve_binding_path(rel)
        if p is None or not p.exists():
            missing.append(rel)
        elif sha256(p) != digest:
            changed.append(rel)
    report["the_checks"]["the_seal"] = {
        "bound_files": len(bound),
        "missing": missing,
        "changed": changed,
    }
    print(f"   the bound files: {len(bound)} | the missing: {len(missing)} | the changed: {len(changed)}")
    if missing:
        failures.append(f"{len(missing)} bound files are missing")
    if changed:
        failures.append(f"{len(changed)} bound files CHANGED during the run")

    print("\n== 2. THE LEDGER: THE CHAIN AND THE SCOPE RECONCILIATION ==")
    entries = [json.loads(l) for l in LEDGER_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    prev = None
    linked = True
    bad_hash = 0
    for e in entries:
        if prev is not None and e.get("previous_hash") != prev:
            linked = False
        body = {k: v for k, v in e.items() if k != "entry_hash"}
        if the_entry_hash(body) != e.get("entry_hash"):
            bad_hash += 1
        prev = e.get("entry_hash")
    print(f"   the ledger entries: {len(entries)} | the chain linked: {linked} | "
          f"the entries whose recomputed hash differs: {bad_hash}")
    if not linked:
        failures.append("the ledger's hash chain is broken")
    if bad_hash:
        failures.append(f"{bad_hash} ledger entries have a mismatched hash")

    completed = []
    for d in sorted(SCOPE.iterdir()):
        if not d.is_dir():
            continue
        for c in sorted(d.iterdir()):
            if c.is_dir() and (c / "COMPLETED").exists():
                completed.append(c)
    unit_entries = [e for e in entries if e.get("kind") == "a cell-run completed"]
    ledger_paths = {str(Path(e["artefact"]).as_posix()) for e in unit_entries}
    disk_paths = {str(c.relative_to(SIR).as_posix() + "/cell_run.json") for c in completed}
    print(f"   the ledger's unit entries: {len(unit_entries)} | the completed units on disk: {len(completed)}")
    only_ledger = sorted(ledger_paths - disk_paths)
    only_disk = sorted(disk_paths - ledger_paths)
    if only_ledger:
        failures.append(f"{len(only_ledger)} ledger entries have no completed unit")
    if only_disk:
        failures.append(f"{len(only_disk)} completed units have no ledger entry")
    report["the_checks"]["the_ledger"] = {
        "entries": len(entries),
        "chain_linked": linked,
        "hash_mismatches": bad_hash,
        "only_in_ledger": only_ledger,
        "only_on_disk": only_disk,
    }

    bad_artefacts = []
    for e in unit_entries:
        p = SIR / e["artefact"]
        if not p.exists():
            bad_artefacts.append((e["artefact"], "missing"))
        elif sha256(p) != e["artefact_sha256"]:
            bad_artefacts.append((e["artefact"], "hash differs"))
    if bad_artefacts:
        failures.append(f"{len(bad_artefacts)} ledger artefact hashes do not match the live files")
    report["the_checks"]["the_artefacts"] = bad_artefacts
    print(f"   the artefact hash mismatches: {len(bad_artefacts)}")

    print("\n== 3. THE INDEPENDENT ACCEPTANCE, RE-RUN ==")
    acceptance = []
    for c in completed:
        seed = c.parent.name.split("_")[0].replace("seed", "")
        r = subprocess.run([PY, str(VERIFY), "--cellrun", str(c / "cell_run.json"),
                            "--cell", c.name, "--seed", seed],
                           capture_output=True, text=True, timeout=900, cwd=str(SIR))
        passed = sum(1 for l in r.stdout.splitlines() if "[PASS]" in l)
        failed = [l for l in r.stdout.splitlines() if "[FAIL]" in l]
        acceptance.append({
            "unit": f"{c.parent.name}/{c.name}",
            "checks_passed": passed,
            "exit_code": r.returncode,
            "failures": failed,
        })
        print(f"   {c.parent.name}/{c.name}: {passed} checks PASS | the exit code {r.returncode}")
        if r.returncode != 0 or failed:
            failures.append(f"{c.parent.name}/{c.name} failed independent acceptance")
    report["the_checks"]["the_acceptance"] = acceptance

    report["the_verdict"] = "READY TO RECONCILE" if not failures else "NOT READY - RECONCILIATION FAILURES"
    report["the_failures"] = failures
    out = SIR / "results" / "SIR_ICE_RECONCILIATION_READINESS.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n== THE VERDICT: {report['the_verdict']} ==")
    if failures:
        for f in failures:
            print(f"   !! {f}")
    print(f"   the full report: {out}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
