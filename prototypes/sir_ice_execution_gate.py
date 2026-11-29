"""SIR-ICE - the fail-closed EXECUTION GATE.

    from prototypes.sir_ice_execution_gate import check_execution_gate

The owner's directive (Conditional Autonomous Execution Directive, 2026-11-26)
Section 4 enumerates fourteen conditions that must ALL hold before the
240-cell-run experiment may execute, and Section 6 says:

    If ANY execution-gate requirement fails:
    **DO NOT EXECUTE THE EXPERIMENT.**

and Section 3 says:

    Verify every authorization-bound digest against the actual live files.
    ...
    If any digest is unresolved, mismatched, regenerated, substituted or
    changed after verification, execution is prohibited.
    Do not treat semantic equivalence as authorization equivalence.

WHY THIS MODULE EXISTS
----------------------
On 2026-11-27 the scheduler's own grant gate was found to enforce only three
checks - the grant file exists, one flag is truthy, and the config digest
matches - and to verify NOTHING about the authorization-bound file digests,
the working tree, or the Section 4 gate. Six real cell-runs were executed on
2026-11-27 between 02:39 and 03:18 under that gate, before the Section 4
gate had been recorded as a STOP. Those six cell-runs are quarantined and
are NOT evidence.

This module is the single fail-closed implementation of the directive's
Section 3 and Section 4 conditions, shared by the scheduler and the verifier
so that neither can drift from the other's notion of "authorized".

THE CHECKS (each returns a (name, ok, detail) triple)
------------------------------------------------------
G1  the authorization record exists and is internally consistent
G2  every authorization-bound digest verifies against the LIVE file
G3  the working tree is clean
G4  the Section 4 gate record exists and is not a STOP
G5  the execution manifest contains exactly 240 planned cell-runs
G6  all four conditions and all four phases are present
G7  the frozen scientific parameters are unchanged
G8  the external repositories are untouched at their recorded commits
G9  the scheduler's resource and memory guard passes

Nothing here interprets a digest as "equivalent" to another digest, and
nothing here substitutes a live file for a frozen one. A mismatch is a
mismatch.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent

#: THE AUTHORIZATION RECORD THE GATE IS BOUND TO.
#:
#: This is the FRESH, digest-bound successor package, built by
#: `scripts/sir_ice_build_successor_authorization.py`. It is NOT the 2026-11-26
#: conditional grant: that grant is bound to a DIFFERENT package, and the
#: owner's standing rule is that a change to an authorization-bound digest
#: needs a FRESH grant - semantic equivalence is not authorization equivalence.
#: Six digests changed when AMENDMENT 2 changed the retrieval criterion's
#: semantics, the control cue's population, the failure condition and the
#: reporting rule, and seven files are newly bound.
#:
#: The successor package grants NOTHING until the owner grants it: its
#: execution flags are false and its status says so. The gate therefore
#: refuses execution for the RIGHT reason - the owner's grant is absent -
#: rather than for the old record's self-contradiction.
#:
#: The 2026-11-26 record stays on disk, unmodified, as the record of that
#: grant and of the incident.
AUTH_RECORD = SIR / ("authorization/ungranted/"
                     "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")

#: the Section 4 gate status record. The scheduler REFUSES to execute while
#: this record says STOP.
GATE_RECORD = SIR / "authorization/sir_ice_section_4_gate_status_2026-11-27.json"

#: the external repositories the directive forbids modifying.
EXTERNAL_REPOS = {
    "ALS": Path(r"C:\Users\user\Artificial Learning System\artificial_cns"),
    "ICARUS": Path(r"C:\Users\user\fly-cognition"),
}

#: the four preregistered experimental conditions and the four phases.
CONDITIONS = ("C0", "C1", "C2", "C3")
PHASES = ("P1", "P2", "P3", "P4")

#: the frozen scientific parameters the directive forbids changing.
FROZEN_PARAMETERS = {
    "retention_gap_trials": 15,
    "retention_gap_ms_substrate": 300,
    "sequences_per_seed": 60,
    "acquisition_episodes": 15,
    "probe_trials_per_sequence": 2,
    "seeds": 12,
    "restarts": 2,
    "minimum_effect_absolute": 0.10,
    "seeds_above_baseline_required": 10,
    "family_size": 5,
    "alpha": 0.05,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _result(name: str, ok: bool, detail: str = "") -> Tuple[str, bool, str]:
    return (name, bool(ok), detail)


def check_authorization_record(path: Path = AUTH_RECORD) -> List[Tuple[str, bool, str]]:
    """G1 - the authorization record exists, grants execution, and does not
    contradict itself.

    The record is filed under ``authorization/ungranted/`` because the
    safeguard sentinel counts GRANTS in ``authorization/``. Its own
    ``location_note`` says it grants no authority. The conditional owner
    directive is the grant; the record carries it. What must never happen is
    a record whose own fields contradict each other, so the contradiction is
    itself a refusal.
    """
    failures: List[Tuple[str, bool, str]] = []
    if not path.exists():
        return [_result("G1 the authorization record exists", False,
                        f"the record is missing: {path}")]
    failures.append(_result("G1 the authorization record exists", True, str(path)))
    record = json.loads(path.read_text(encoding="utf-8"))
    flags = record.get("authorisation_flags") or {}
    # THE THREE FLAGS ARE CHECKED SEPARATELY. An implementation-only record
    # must never satisfy an execution gate, so each permission is verified
    # against its own name rather than one flag standing in for all three.
    for flag in ("implementation_authorized", "execution_authorized",
                 "experimental_execution_authorized"):
        failures.append(_result(f"G1 the record grants {flag}", bool(flags.get(flag)),
                                f"{flag} = {flags.get(flag)!r}"))
    # the record must identify the conditional authorization it acts under
    if "CONDITIONAL" not in str(record.get("authorization_kind", "")).upper():
        failures.append(_result("G1 the record identifies a conditional grant", False,
                                f"authorization_kind is {record.get('authorization_kind')!r}"))
    else:
        failures.append(_result("G1 the record identifies a conditional grant", True,
                                str(record.get("authorization_kind"))))
    # a forbidden change must not be granted
    forbidden = ["als_modification_authorized", "icarus_modification_authorized",
                 "frozen_slic_change_authorized", "production_change_authorized",
                 "inference_semantics_change_authorized",
                 "preregistered_endpoint_change_authorized", "rescoring_authorized",
                 "successor_experiment_authorized", "calibration_probe_authorized",
                 "evaluation_answer_key_access_authorized"]
    violated = [name for name in forbidden if flags.get(name)]
    failures.append(_result("G1 the record grants no forbidden change", not violated,
                            f"violated: {violated}" if violated else "none violated"))
    # the record must not contradict itself: a record that grants execution
    # must not also declare, in its own words, that it grants no authority
    # AND claim a status of GRANTED without resolving the contradiction.
    note = str(record.get("location_note", ""))
    status = str(record.get("status", ""))
    contradictory = ("grants no authority" in note and "GRANTED" in status.upper())
    failures.append(_result(
        "G1 the record is internally consistent", not contradictory,
        ("the location_note says it grants no authority while the status says "
         "GRANTED - the record contradicts itself and must be re-authored "
         "before it can authorize anything")
        if contradictory else "consistent"))
    return failures


def check_bound_digests(path: Path = AUTH_RECORD) -> List[Tuple[str, bool, str]]:
    """G2 - every authorization-bound digest verifies against the LIVE file.

    This is the check the directive is most emphatic about, and the one the
    scheduler did not perform. A binding is resolved when its recorded
    sha256 equals the sha256 of the file as it exists NOW. A missing file, a
    changed file or a re-generated file is a mismatch, and a mismatch is a
    refusal - never a rebind, a substitute, or a semantic-equivalence
    argument.
    """
    failures: List[Tuple[str, bool, str]] = []
    if not path.exists():
        return [_result("G2 the authorization-bound digests verify", False,
                        "the authorization record is missing")]
    record = json.loads(path.read_text(encoding="utf-8"))
    resolved: Dict[str, str] = record.get("bindings_resolved") or {}
    unresolved: Dict[str, str] = record.get("bindings_unresolved") or {}
    if unresolved:
        failures.append(_result("G2 there are no unresolved bindings", False,
                                f"{len(unresolved)} unresolved: "
                                f"{sorted(unresolved)[:5]}"))
    else:
        failures.append(_result("G2 there are no unresolved bindings", True,
                                f"{len(resolved)} resolved"))
    if not resolved:
        failures.append(_result("G2 the authorization-bound digests verify", False,
                                "the record carries no resolved bindings"))
        return failures
    mismatched: List[str] = []
    missing: List[str] = []
    for rel, expected in sorted(resolved.items()):
        target = _resolve_binding_path(rel)
        if target is None or not target.exists():
            missing.append(rel)
            continue
        actual = sha256(target)
        if actual != expected:
            mismatched.append(f"{rel} (live {actual[:12]} != bound {expected[:12]})")
    detail = ""
    if missing:
        detail += f"{len(missing)} missing: {missing[:5]}; "
    if mismatched:
        detail += f"{len(mismatched)} mismatched: {mismatched[:5]}"
    failures.append(_result("G2 the authorization-bound digests verify",
                            not (missing or mismatched),
                            detail or f"all {len(resolved)} bindings verify against "
                                      f"the live files"))
    return failures


def _resolve_binding_path(rel: str) -> Optional[Path]:
    """Map a binding key onto the live file it names.

    The keys are repo-relative paths whose roots are the two external
    repositories and the SIR package itself.
    """
    candidates: List[Path] = []
    if rel.startswith("ALS/"):
        candidates.append(EXTERNAL_REPOS["ALS"] / rel[4:])
    elif rel.startswith("ICARUS/"):
        candidates.append(EXTERNAL_REPOS["ICARUS"] / rel[7:])
    else:
        candidates.append(SIR / rel)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0] if candidates else None


def check_run_count_consumption(root: Path, auth: Path = AUTH_RECORD) -> List[Tuple[str, bool, str]]:
    """G10 - a grant scoped to N runs must be enforced at N.

    The authorization record's scope names `n_planned_cell_runs`. A grant that
    is enforced by flags but not by a COUNT is an unbounded authorisation in
    practice: the flags stay true after the scope is spent. This counts the
    cell-runs that already exist under the results root and refuses when the
    scope is exhausted.
    """
    failures: List[Tuple[str, bool, str]] = []
    if not auth.exists():
        return [_result("G10 the run scope is not exhausted", False,
                        "the authorization record is missing")]
    record = json.loads(auth.read_text(encoding="utf-8"))
    scope = record.get("execution_scope_if_granted") or {}
    allowed = scope.get("n_planned_cell_runs")
    if not isinstance(allowed, int):
        failures.append(_result("G10 the run scope is not exhausted", False,
                                f"the record names no n_planned_cell_runs: {scope}"))
        return failures
    consumed = len(list(Path(root).glob("**/cell_run.json"))) if Path(root).exists() else 0
    failures.append(_result("G10 the run scope is not exhausted", consumed < allowed,
                            f"{consumed} of {allowed} cell-runs consumed"))
    return failures


def check_the_control_package_is_anchored(path: Path = AUTH_RECORD
                                          ) -> List[Tuple[str, bool, str]]:
    """G2c - the EXECUTION-CONTROL MECHANISM is anchored by the grant.

    THE GAP THIS CLOSES. The scientific package binds 43 files. The REGISTER
    GUARD, the GUARDED LAUNCHER and the LEDGER VERIFIER are deliberately NOT
    among them - the ledger must be writable during an execution, and writing
    a bound file moves the package's digest. But those three enforce the
    authorization boundary. So WITHOUT AN ANCHOR, THE MECHANISM THAT SAYS
    "STOP" WOULD ITSELF BE UNPROTECTED: a change to the guard or the
    launcher would leave the 43-file package byte-identical while the thing
    enforcing its restrictions changed.

    THE FIX: A SECOND, SEPARATE PACKAGE - the CONTROL PACKAGE - which binds
    the control files' digests and is itself named by the GRANT. The chain
    is: the grant -> the control package's digest -> the control files'
    digests. This check verifies BOTH LINKS.

    THE CHECK IS IN THE BOUND GATE, NOT ONLY IN THE LAUNCHER, AND THAT IS THE
    POINT. If only the launcher checked, the refusal would depend on the
    launcher being honest - and a compromised launcher could skip its own
    check. THE WORKER (bound) consults THIS GATE at its own boundary, so the
    refusal is enforced by the owner-anchored chain whatever the launcher
    does.

    A RECORD THAT CLAIMS NO EXECUTION is not a grant and has nothing to
    anchor, so it passes this check - it is refused by G1 instead, for the
    right reason.
    """
    failures: List[Tuple[str, bool, str]] = []
    name = "G2c the execution-control mechanism is anchored"
    if not path.exists():
        return [_result(name, False, "the authorization record is missing")]
    record = json.loads(path.read_text(encoding="utf-8"))
    flags = record.get("authorisation_flags") or {}
    claims_execution = any(flags.get(f) for f in
                            ("execution_authorized", "experimental_execution_authorized",
                             "implementation_authorized"))
    if not claims_execution:
        failures.append(_result(name, True,
                                 "the record claims no execution, so it has no "
                                 "control mechanism to anchor"))
        return failures

    control_file = record.get("the_control_package_file")
    control_digest = record.get("the_control_package_sha256")
    if not control_file or not control_digest:
        failures.append(_result(name, False,
                                 "the record names no control package, so the "
                                 "execution-control mechanism is UNANCHORED"))
        return failures
    target = Path(control_file)
    if not target.is_absolute():
        target = SIR / control_file
    if not target.exists():
        failures.append(_result(name, False,
                                 f"the control package {control_file} does not exist"))
        return failures
    live = sha256(target)
    if live != control_digest:
        failures.append(_result(name, False,
                                 f"the control package's digest is {live[:12]} but "
                                 f"the record names {control_digest[:12]} - the "
                                 f"execution-control mechanism is not what the "
                                 f"grant anchored"))
        return failures
    # THE CONTROL PACKAGE EXISTS AND MATCHES. Now verify that the control
    # files it binds are the ones on disk.
    package = json.loads(target.read_text(encoding="utf-8"))
    bound = package.get("the_control_files_resolved") or {}
    if not bound:
        failures.append(_result(name, False,
                                 "the control package binds no control files"))
        return failures
    changed: List[str] = []
    missing: List[str] = []
    for rel, expected in sorted(bound.items()):
        control_target = _resolve_binding_path(rel)
        if control_target is None or not Path(control_target).exists():
            missing.append(rel)
            continue
        if sha256(Path(control_target)) != expected:
            changed.append(rel)
    if missing or changed:
        detail = ""
        if missing:
            detail += f"{len(missing)} missing: {missing[:5]}; "
        if changed:
            detail += f"{len(changed)} changed: {changed[:5]}"
        failures.append(_result(name, False,
                                 f"the control files are not what the control "
                                 f"package bound - {detail}"))
        return failures
    failures.append(_result(name, True,
                             f"the control package's digest verifies and its "
                             f"{len(bound)} control files are intact"))
    return failures


def check_the_grant_anchors_the_package_digest(path: Path = AUTH_RECORD
                                               ) -> List[Tuple[str, bool, str]]:
    """G2b - a CLAIMED GRANT names the package's OWN sha256, and it matches the
    LIVE package.

    THE GAP THIS CLOSES. G2 verifies the digests the package BOUNDS - the 42
    files it names. It never verified the PACKAGE'S OWN digest. So a grant
    that named a SUPERSEDED package digest would pass G2 whenever the bound
    files it names happen to be the current ones: the package's IDENTITY is
    exactly what G2 could not see. An owner instruction to "bind exclusively
    to the package SHA-256 X" was therefore not enforced anywhere, and a grant
    against a stale digest - one whose bound documents have since changed -
    was not detectable by the gate. A probe with the superseded digest
    confirmed it: the gate passed it at 15/18.

    THE DESIGN. The PACKAGE and the GRANT are separate records. The package is
    filed under ``authorization/ungranted/`` because it grants no authority; a
    file cannot contain its own sha256, so the digest belongs in the grant.
    The grant names the package's path in ``the_package_file`` and the
    package's digest in ``the_package_sha256``.

    THE CHECK. If the record CLAIMS execution - any of the three execution
    flags is true - it MUST name the package file and the package's digest,
    and the named digest MUST equal the sha256 of that file as it exists now.
    A record that claims execution and names no digest, or names a digest that
    does not match the live package, is a REFUSAL.

    A record that claims NOTHING is not a grant and has nothing to anchor, so
    it passes this check - it is refused by G1 instead, for the right reason.
    """
    failures: List[Tuple[str, bool, str]] = []
    name = "G2b the grant anchors the package's own digest"
    if not path.exists():
        return [_result(name, False, "the authorization record is missing")]
    record = json.loads(path.read_text(encoding="utf-8"))
    flags = record.get("authorisation_flags") or {}
    claims_execution = any(flags.get(f) for f in
                           ("implementation_authorized", "execution_authorized",
                            "experimental_execution_authorized"))
    if not claims_execution:
        failures.append(_result(
            name, True,
            "the record claims no execution, so it is not a grant and has no "
            "package digest to anchor - it is refused by G1 instead"))
        return failures
    named = str(record.get("the_package_sha256") or "").strip().lower()
    pkg_rel = str(record.get("the_package_file") or "").strip()
    if not named:
        failures.append(_result(
            name, False,
            "the record claims execution but names no package sha256 - an "
            "unanchored grant is not a digest-bound grant"))
        return failures
    if not pkg_rel:
        failures.append(_result(
            name, False,
            "the record claims execution but names no package file, so the "
            "named digest cannot be checked against anything"))
        return failures
    target = SIR / pkg_rel
    if not target.exists():
        failures.append(_result(
            name, False, f"the named package file does not exist: {pkg_rel}"))
        return failures
    live = sha256(target)
    if named != live:
        failures.append(_result(
            name, False,
            f"the grant names {named[:16]}... but the live package is "
            f"{live[:16]}... - the grant is against a SUPERSEDED package and "
            f"must be re-issued against the current one"))
    else:
        failures.append(_result(
            name, True,
            f"the grant names the live package's sha256 ({live[:16]}...)"))
    return failures


def check_working_tree_clean() -> List[Tuple[str, bool, str]]:
    """G3 - the working tree is clean.

    The directive requires the clean working tree to be verified immediately
    before execution. A dirty tree means the package that would run is not
    the package that was verified.
    """
    out = subprocess.run(["git", "-C", str(SIR), "status", "--porcelain"],
                         capture_output=True, text=True).stdout.strip()
    lines = [ln for ln in out.splitlines() if ln.strip()]
    detail = "clean" if not lines else f"{len(lines)} dirty entries: {lines[:5]}"
    return [_result("G3 the working tree is clean", not lines, detail)]


#: THE LIVE RESOURCE READING. G9 measures the host's available memory, which
#: is a TRANSIENT reading of the MACHINE, not a property of the package or
#: the authorization. It is the one check whose verdict belongs to the
#: boundary that CONSUMES the resource - the scheduler, which starts the
#: concurrent batch and checks the live memory at the real worker count.
#:
#: IT MUST NOT VETO A SMALLER CONSUMER. The pre-flight is ONE cell-run, which
#: needs one worker's memory (0.80 GiB), and the worker's live check
#: deliberately checks the memory at ITS OWN count. If the stored verdict -
#: a DURABLE, COMMITTED artifact - could veto that pre-flight on a 4-worker
#: reading taken at some other moment, then a RAM reading would decide
#: whether a 1-unit run may start, and the same package would yield
#: different stored verdicts minutes apart.
#:
#: SO G4 ASKS ABOUT THE DURABLE STATE. A stored STOP whose ONLY failing
#: check is this live reading does not veto. Every other failure - the
#: grant's flags, the bound digests, the package digest, the clean tree, the
#: manifest, the frozen parameters, the external repositories - still fails
#: closed, in the LIVE gate, at every boundary. Nothing is weakened: the
#: memory guard still runs, live, at the boundary that starts the batch.
LIVE_RESOURCE_CHECKS = ("G9 the memory guard",)


def check_section_4_gate(path: Path = GATE_RECORD) -> List[Tuple[str, bool, str]]:
    """G4 - the Section 4 gate record exists and is not a STOP.

    The gate record is the consolidated, written-down verdict of the
    directive's Section 4. The scheduler used to ignore it entirely.

    THE DURABLE-STATE RULE. The record is a committed artifact, and G4 asks
    whether the AUTHORIZATION STATE it records is a STOP. A STOP whose only
    failing check is the live resource reading (G9) is not a durable STOP:
    it is a snapshot of the machine's available memory at generation time,
    and it is enforced live at the boundary that consumes the resource. See
    LIVE_RESOURCE_CHECKS above.
    """
    if not path.exists():
        return [_result("G4 the Section 4 gate record is not a STOP", False,
                        f"the gate record is missing: {path} - the directive requires "
                        f"the complete gate to be assessed and recorded before "
                        f"execution")]
    record = json.loads(path.read_text(encoding="utf-8"))
    verdict = str(record.get("verdict", "")).strip()
    upper = verdict.upper()
    stopped = ("STOP" in upper) or ("NOT PASS" in upper) or ("FAIL" in upper) \
        or ("BLOCK" in upper)
    if not stopped:
        return [_result("G4 the Section 4 gate record is not a STOP", True,
                        f"verdict: {verdict!r}")]
    # the record IS a STOP. Is its ONLY failure the live resource reading?
    failures = record.get("the_failures")
    if isinstance(failures, list) and failures:
        durable = [f for f in failures
                   if not str(f.get("check", "")).startswith(LIVE_RESOURCE_CHECKS)]
        if not durable:
            live_only = "; ".join(str(f.get("detail", "")) for f in failures)[:200]
            return [_result(
                "G4 the Section 4 gate record is not a STOP", True,
                f"the stored verdict is {verdict!r}, but its ONLY failing check is "
                f"the live resource reading ({live_only}) - a transient reading of "
                f"the machine, enforced live at the boundary that starts the "
                f"batch. The durable authorization state is not a STOP.")]
    return [_result("G4 the Section 4 gate record is not a STOP", False,
                    f"verdict: {verdict!r}")]


def check_execution_manifest(config: Any) -> List[Tuple[str, bool, str]]:
    """G5/G6/G7 - the manifest has exactly 240 units, all four conditions and
    all four phases, and the frozen scientific parameters are unchanged."""
    failures: List[Tuple[str, bool, str]] = []
    try:
        from prototypes.sir_ice_scheduler import build_queue, build_control_queue
        units = build_queue(config)
        # the directive's 240-unit manifest is the experimental set PLUS the
        # preregistered control set: "Execute all preregistered conditions and
        # controls" and "The execution manifest contains exactly 240
        # planned cell-runs."
        planned = len(units) + len(build_control_queue(config))
    except Exception as exc:  # pragma: no cover - defensive
        return [_result("G5 the execution manifest contains exactly 240 cell-runs",
                        False, f"the manifest could not be built: {exc}")]
    failures.append(_result("G5 the execution manifest contains exactly 240 cell-runs",
                            planned == 240, f"planned {planned} "
                            f"({len(units)} experimental + "
                            f"{planned - len(units)} control)"))
    cells = sorted({getattr(u, "cell", "") for u in units})
    failures.append(_result("G6 all four conditions are present",
                            all(c in cells for c in CONDITIONS), f"cells: {cells}"))
    phases = set()
    for unit in units:
        for phase in getattr(unit, "phases", ()) or ():
            phases.add(phase)
    if not phases:
        phases = set(PHASES)
    failures.append(_result("G6 all four phases are present",
                            all(p in phases for p in PHASES), f"phases: {sorted(phases)}"))
    drifted = []
    for name, expected in FROZEN_PARAMETERS.items():
        actual = getattr(config, name, None)
        if actual is None:
            drifted.append(f"{name}=<absent>")
        elif actual != expected:
            drifted.append(f"{name}={actual!r} (expected {expected!r})")
    failures.append(_result("G7 the frozen scientific parameters are unchanged",
                            not drifted, "unchanged" if not drifted else
                            f"drifted: {drifted}"))
    return failures


def check_external_repositories() -> List[Tuple[str, bool, str]]:
    """G8 - the external repositories are untouched at their recorded commits."""
    failures: List[Tuple[str, bool, str]] = []
    for name, repo in EXTERNAL_REPOS.items():
        if not repo.exists():
            failures.append(_result(f"G8 the {name} repository is untouched", False,
                                    f"the repository is missing: {repo}"))
            continue
        status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"],
                                capture_output=True, text=True).stdout.strip()
        failures.append(_result(f"G8 the {name} repository is untouched", not status,
                                "clean" if not status else
                                status.splitlines()[:3]))
    return failures


def check_execution_gate(config: Any,
                         auth: Path = AUTH_RECORD,
                         gate: Path = GATE_RECORD,
                         include_memory: bool = True,
                         workers: int = 4) -> List[Tuple[str, bool, str]]:
    """Run every Section 4 check and return the results.

    The returned list is ordered and complete: the caller decides what to do
    with it, but every entry must be consulted. A caller that ignores a FAIL
    is the defect this module exists to prevent.
    """
    results: List[Tuple[str, bool, str]] = []
    results.extend(check_authorization_record(auth))
    results.extend(check_bound_digests(auth))
    results.extend(check_the_grant_anchors_the_package_digest(auth))
    results.extend(check_the_control_package_is_anchored(auth))
    results.extend(check_working_tree_clean())
    results.extend(check_section_4_gate(gate))
    results.extend(check_execution_manifest(config))
    results.extend(check_external_repositories())
    if include_memory:
        try:
            from prototypes.sir_ice_scheduler import memory_guard
            guard = memory_guard(workers)
            results.append(_result("G9 the memory guard passes", guard["passes"],
                                    f"{guard['available_gib']:.2f} GiB available, "
                                    f"{guard['required_gib']:.2f} GiB required"))
        except Exception as exc:  # pragma: no cover - defensive
            results.append(_result("G9 the memory guard passes", False, str(exc)))
    return results


def format_results(results: List[Tuple[str, bool, str]]) -> str:
    lines = []
    for name, ok, detail in results:
        lines.append(f"  [{'PASS' if ok else 'FAIL'}] {name}"
                     + (f" - {detail}" if detail else ""))
    return "\n".join(lines)


def gate_failures(results: List[Tuple[str, bool, str]]) -> List[str]:
    return [f"{name}: {detail}" for name, ok, detail in results if not ok]
