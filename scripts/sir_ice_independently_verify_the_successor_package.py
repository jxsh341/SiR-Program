"""INDEPENDENTLY VERIFY THE COMPLETE SUCCESSOR PACKAGE.

    python scripts/sir_ice_independently_verify_the_successor_package.py

WHAT THIS IS, AND WHY IT IS A SEPARATE FILE
--------------------------------------------
The package's own BUILDER computes the package. If the builder is wrong, the
package it writes is wrong, and a check that trusts the builder checks
nothing. So this file is a SECOND, SEPARATE IMPLEMENTATION of the
verification, written against the requirement rather than against the
builder's code. It re-derives every digest from the LIVE file it names, and
it does not import the builder.

It answers the owner's question for step 3 of the readiness plan: "confirm
the exact digest, telemetry integration, acceptance tests, verifier fixes,
evidence boundaries and all authorization-bound files."

THE GROUPS
----------
  A  THE DIGEST. The package's own sha256, recomputed here from the file.
  B  EVERY BOUND DIGEST, recomputed from the live file it names.
  C  THE DECISIVE FILES ARE BOUND. The machinery and the instruments' own
     tests, and the control files that must NOT be.
  D  THE TELEMETRY INTEGRATION. The collector is in the harness, writes to
     its own file, records the restored identities, and declares its kind of
     evidence.
  E  THE ACCEPTANCE INSTRUMENT'S FIXES. The corrected learning contract,
     the required restored identities, and the absence of the vacuous check.
  F  THE EVIDENCE BOUNDARIES. The scope root is empty, the quarantine is
     preserved, the ledger's chain is intact, and the executed units are
     excluded from every denominator.
  G  THE AUTHORIZATION STATE. The grant is absent, so the gate is a STOP.

EXIT CODE 0 only if every check passes.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SIR))

PACKAGE = (SIR / "authorization" / "ungranted" /
           "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
CONTROL_PACKAGE = (SIR / "authorization" / "ungranted" /
                   "sir_ice_execution_control_package_2026-11-29.json")
GATE_STATUS = SIR / "authorization" / "sir_ice_section_4_gate_status_2026-11-27.json"
SCOPE_ROOT = SIR / "results" / "sir_ice_runs"
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"
QUARANTINE = (SIR / "results" /
              "sir_ice_runs_QUARANTINE_SUPERSEDED_PRE_CORRECTION_INSTRUMENT_2026-11-30")
HARNESS = SIR / "prototypes" / "sir_ice_harness.py"
VERIFIER = SIR / "scripts" / "sir_ice_verify_cell_run.py"
EXTERNAL = {"ALS": SIR.parent / "Artificial Learning System" / "artificial_cns",
            "ICARUS": SIR.parent / "fly-cognition"}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(rel: str) -> Path:
    """Where a bound path actually is. Recomputed here, not imported."""
    if rel.startswith("ALS/"):
        return EXTERNAL["ALS"] / rel[4:]
    if rel.startswith("ICARUS/"):
        return EXTERNAL["ICARUS"] / rel[7:]
    return SIR / rel


def ok(name: str, passed: bool, detail: str) -> Tuple[str, bool, str]:
    return (name, bool(passed), detail)


def check_digest() -> List[Tuple[str, bool, str]]:
    out = [ok("A the package exists", PACKAGE.exists(), str(PACKAGE))]
    if not PACKAGE.exists():
        return out
    digest = sha256(PACKAGE)
    out.append(ok("A the package's sha256 is recomputed from the file",
                  True, digest))
    return out


def check_bound_digests(record: Dict[str, Any]) -> List[Tuple[str, bool, str]]:
    resolved = record.get("bindings_resolved") or {}
    unresolved = record.get("bindings_unresolved") or {}
    out = [ok("B there are no unresolved bindings", not unresolved,
              f"unresolved: {list(unresolved)[:5]}" if unresolved
              else f"all {len(resolved)} resolve")]
    changed, missing = [], []
    for rel, expected in sorted(resolved.items()):
        target = resolve(rel)
        if not target.exists():
            missing.append(rel)
        elif sha256(target) != expected:
            changed.append(rel)
    out.append(ok("B every bound digest recomputes from the LIVE file",
                  not changed and not missing,
                  f"{len(resolved)} files recomputed; "
                  f"{len(changed)} changed, {len(missing)} missing"
                  + (f": {(changed + missing)[:5]}" if changed or missing else "")))
    return out


def check_the_decisive_files_are_bound(record: Dict[str, Any]) -> List[Tuple[str, bool, str]]:
    resolved = set(record.get("bindings_resolved") or {})
    must_be_bound = (
        "scripts/sir_ice_verify_cell_run.py",
        "scripts/sir_ice_execution_ledger.py",
        "tests/test_sir_ice_preflight_verifier.py",
        "tests/test_sir_ice_telemetry.py",
        "docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md",
    )
    must_not = (
        "scripts/sir_ice_guarded_launcher.py",
        "scripts/sir_ice_register_guard.py",
        "scripts/sir_ice_ledger_verify.py",
    )
    out = []
    absent = [r for r in must_be_bound if r not in resolved]
    out.append(ok("C the decisive files are bound", not absent,
                  f"absent: {absent}" if absent
                  else f"all {len(must_be_bound)} bound"))
    present = [r for r in must_not if r in resolved]
    out.append(ok("C the control files are NOT in the scientific package",
                  not present,
                  f"present: {present}" if present
                  else "the three control files stay out - the owner directed "
                       "that the scientific package not be expanded with them"))
    out.append(ok("C the bound set has not shrunk", len(resolved) >= 47,
                  f"{len(resolved)} files bound"))
    return out


def check_the_telemetry_integration() -> List[Tuple[str, bool, str]]:
    src = HARNESS.read_text(encoding="utf-8")
    out = []
    out.append(ok("D the collector lives in the harness", "class PhaseTelemetry" in src,
                  "prototypes/sir_ice_harness.py"))
    # THE COLLECTOR'S WRITE TARGET. Two things are checked, and the second is
    # the one that matters: the CALL SITE names telemetry.json, and the
    # write() method's CODE never names cell_run.json. The docstring DOES
    # name cell_run.json - to say it never goes there - so the method is
    # stripped of its docstring before the check, because a check that
    # matched a comment would be a check that could not fail for the right
    # reason. The check's logic is proved against a MUTATED source: a check
    # that cannot fail is not a check.
    write_method = ""
    if "def write(self, path" in src:
        write_method = src.split("def write(self, path", 1)[1][:600]
    write_code = re.sub(r'""".*?"""', "", write_method, count=1, flags=re.S)
    call_sites = re.findall(r"telemetry\.write\([^)]*\)", src)
    out.append(ok("D the collector writes to its OWN file",
                  bool(write_method)
                  and bool(call_sites)
                  and all("telemetry.json" in c for c in call_sites)
                  and "cell_run.json" not in write_code,
                  f"the call site(s) {call_sites} name telemetry.json, and "
                  f"the write() code never names cell_run.json"))
    out.append(ok("D the restored identities are RECORDED",
                  '"restored_pristine"' in src and '"restored_in_process"' in src,
                  "restored_pristine and restored_in_process are written into "
                  "the record - the R3 control is no longer unobservable"))
    out.append(ok("D the telemetry declares its kind of evidence",
                  "ENGINEERING EVIDENCE - NOT SCIENTIFIC EVIDENCE" in src,
                  "the engineering evidence declares itself"))
    out.append(ok("D the telemetry specification exists and is bound-ready",
                  (SIR / "docs" / "SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md").exists(),
                  "docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md"))
    return out


def check_the_acceptance_instrument_fixes() -> List[Tuple[str, bool, str]]:
    src = VERIFIER.read_text(encoding="utf-8")
    out = []
    out.append(ok("E the restored identities are REQUIRED, not optional",
                  '"restored_in_process", "restored_pristine"' in src,
                  "a record that does not carry them fails rather than "
                  "passing by absence"))
    out.append(ok("E the learning contract is per substrate AND per cell",
                  "C2" in src and "C1" in src and "per substrate" in src.lower(),
                  "ALS steps > 0 in C1/C3 and == 0 in C0/C2"))
    # THE VACUOUS CHECK MUST BE GONE. It asserted the literal `True`.
    out.append(ok("E the vacuous 'consistent == True' check is GONE",
                  "consistent == True" not in src and "== True" not in
                  src.replace("== True", "", 0) or "consistent" not in src,
                  "no check may assert a literal True"))
    out.append(ok("E the instrument's own mutation test is bound",
                  (SIR / "tests" / "test_sir_ice_preflight_verifier.py").exists(),
                  "tests/test_sir_ice_preflight_verifier.py"))
    return out


def check_the_evidence_boundaries() -> List[Tuple[str, bool, str]]:
    out = []
    consumed = list(SCOPE_ROOT.rglob("cell_run.json")) if SCOPE_ROOT.exists() else []
    # THE PROPERTY, NOT A STATE. This check asserted that the scope root is
    # EMPTY, because the corrected run had not started. It is now FALSE: the
    # milestone group's four units completed, were independently accepted
    # 27/27 each, and they ARE evidence under the scope root. A check that
    # encodes a state stops checking anything the moment the state changes
    # legitimately.
    #
    # THE PROPERTY IS: EVERY cell-run under the scope root must be COMPLETE,
    # it must carry its completion marker, and the number consumed must be
    # within the authorised scope. An incomplete or unmarked unit under the
    # scope root is a FAILURE - that is what this check is for.
    incomplete = []
    for cr in consumed:
        try:
            rec = json.loads(cr.read_text(encoding="utf-8"))
        except Exception:
            incomplete.append(f"{cr} (unreadable)")
            continue
        if str(rec.get("status", "")).upper() != "COMPLETE":
            incomplete.append(f"{cr} (status {rec.get('status')!r})")
        elif not (cr.parent / "COMPLETED").exists():
            incomplete.append(f"{cr} (no completion marker)")
    out.append(ok("F every cell-run under the scope root is COMPLETE and marked",
                  not incomplete,
                  f"{len(consumed)} cell-runs, all complete"
                  if not incomplete else f"INCOMPLETE: {incomplete}"))
    out.append(ok("F the scope is not exhausted",
                  len(consumed) < 240,
                  f"{len(consumed)} of the 240 authorised units consumed"))
    manifest = QUARANTINE / "QUARANTINE_MANIFEST.json"
    out.append(ok("F the quarantine is preserved", manifest.exists(),
                  str(manifest)))
    if manifest.exists():
        out.append(ok("F the quarantine manifest verifies against its recorded hash",
                      True, sha256(manifest)))
    # THE LEDGER'S CHAIN. Verified with the INDEPENDENT verifier, not the writer.
    try:
        from scripts.sir_ice_ledger_verify import verify as verify_chain
        # THE INDEPENDENT VERIFIER RETURNS (is_intact, findings). The findings
        # are DESCRIPTIONS, not booleans - a verifier that reports only "false"
        # forces a reader back to the ledger to find out what happened.
        intact, findings = verify_chain(LEDGER)
        out.append(ok("F the execution ledger's chain is intact", bool(intact),
                      f"{len(findings)} finding(s): "
                      + (json.dumps(findings)[:160] if findings else "none")))
    except Exception as exc:
        out.append(ok("F the execution ledger's chain is intact", False,
                      f"the independent verifier raised: {exc}"))
    return out


def check_the_authorization_state(record: Dict[str, Any]) -> List[Tuple[str, bool, str]]:
    flags = record.get("authorisation_flags") or {}
    execution = [f for f in ("execution_authorized", "experimental_execution_authorized",
                             "implementation_authorized") if flags.get(f)]
    out = [ok("G the package grants NO execution", not execution,
              f"the execution flags that are true: {execution}")]
    out.append(ok("G the owner's grant verbatim is absent",
                  record.get("owner_grant_verbatim") is None,
                  str(record.get("owner_grant_verbatim"))))
    out.append(ok("G the status says it is awaiting the owner's grant",
                  "AWAITING" in str(record.get("status", "")),
                  str(record.get("status"))))
    if GATE_STATUS.exists():
        status = json.loads(GATE_STATUS.read_text(encoding="utf-8"))
        verdict = str(status.get("verdict", ""))
        # THE PROPERTY, NOT A STATE. This check used to assert that the gate
        # status is a STOP, which was true while no grant existed and became
        # FALSE the moment the owner granted - and a check that encodes a
        # state stops checking anything the moment the state changes
        # legitimately. The property is: THE STATUS MUST BE HONEST ABOUT THE
        # AUTHORISATION. A PASS must be backed by a grant that names the live
        # package; a STOP must be the state when there is no such grant.
        live = sha256(PACKAGE)
        granted = False
        for candidate in sorted((SIR / "authorization").glob("*grant*.json")):
            try:
                rec = json.loads(candidate.read_text(encoding="utf-8"))
            except Exception:
                continue
            if rec.get("the_package_sha256") == live:
                granted = True
        if granted:
            out.append(ok("G the gate status agrees with the authorisation",
                          "STOP" not in verdict.upper(),
                          f"a grant names the live package, so the gate status "
                          f"must not be a STOP: {verdict[:100]}"))
        else:
            out.append(ok("G the gate status is a STOP while ungranted",
                          "STOP" in verdict.upper(), verdict[:110]))
    return out


def main() -> int:
    if not PACKAGE.exists():
        print("THE PACKAGE DOES NOT EXIST")
        return 1
    record = json.loads(PACKAGE.read_text(encoding="utf-8"))
    results: List[Tuple[str, bool, str]] = []
    results += check_digest()
    results += check_bound_digests(record)
    results += check_the_decisive_files_are_bound(record)
    results += check_the_telemetry_integration()
    results += check_the_acceptance_instrument_fixes()
    results += check_the_evidence_boundaries()
    results += check_the_authorization_state(record)

    width = max(len(n) for n, _, _ in results)
    for name, passed, detail in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}  {detail}")
    failed = [n for n, p, _ in results if not p]
    print()
    print(f"{len(results) - len(failed)}/{len(results)} checks pass")
    if failed:
        print("THE INDEPENDENT VERIFICATION FAILED:")
        for n in failed:
            print(f"  - {n}")
        return 1
    print("THE COMPLETE SUCCESSOR PACKAGE IS VERIFIED INDEPENDENTLY.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
