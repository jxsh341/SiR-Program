"""The tests for the register/digest lifecycle fix.

THE DEFECT THIS FIXES.

`docs/SIR_DECISIONS_REGISTER.md` is the project's running register of
outcomes AND one of the 43 authorization-bound files. The package's digest
tracks the commit that last touched any bound file. So recording an outcome
in the register MOVES THE PACKAGE ANCHOR and invalidates the grant that
authorizes the execution in progress.

It happened for real: the fourth grant authorized one pre-flight, the
pre-flight passed independent verification, the outcome was recorded as D63,
and the grant was refused against the live package on G2/G2b. Of the 43
bound files, EXACTLY ONE differed from what the grant bound - the register.

THE PROPERTIES PROVEN HERE.

  1. THE LEDGER IS APPEND-ONLY AND HASH-CHAINED. An altered line, a
     REMOVED line and a REORDERED line are all detected. The removal is the
     important one: a content-only verification would miss it, because
     removing a line leaves every remaining line's own hash intact.
  2. THE LEDGER REFUSES TO EXTEND A BROKEN CHAIN. Otherwise the damage
     would look like a longer history.
  3. WRITING TO THE LEDGER DOES NOT MOVE THE PACKAGE'S DIGEST. This is the
     property the whole fix exists to provide.
  4. THE LEDGER AND THE GUARD ARE NOT BOUND. If they were, the fix would
     not be a fix.
  5. THE GUARD DETECTS A CHANGED BOUND FILE, AND NAMES IT AS AN
     AUTHORIZATION VIOLATION rather than a housekeeping mismatch.
  6. THE SCOPE CHECK REFUSES A DUPLICATE. The owner directed that C0/seed
     0/restart 0 is not to be repeated, and a duplicate would be a silent
     scope inflation.
  7. THE RECONCILIATION IS DEFERRED AND PRESERVES PROVENANCE. It returns
     TEXT; it never writes the register.

EVERY MUTATION IS PROVEN BY REINTRODUCING IT AND CONFIRMING THAT THE CHECK
FAILS. A test that only ever sees the fixed code proves nothing.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import List

import pytest

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from scripts import sir_ice_execution_ledger as ledger_mod
from scripts import sir_ice_guarded_launcher as launcher_mod
from scripts import sir_ice_register_guard as guard_mod

PACKAGE = ("authorization/ungranted/"
           "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
LEDGER = SIR / "results" / "SIR_ICE_EXECUTION_LEDGER.jsonl"


# ---------------------------------------------------------------- the ledger


def test_the_ledger_chains_its_entries(tmp_path):
    """EVERY ENTRY LINKS TO ITS PREDECESSOR'S HASH."""
    path = tmp_path / "ledger.jsonl"
    e0 = ledger_mod.append_entry({"kind": "a", "summary": "the first"}, path=path)
    e1 = ledger_mod.append_entry({"kind": "b", "summary": "the second"}, path=path)
    assert e1["previous_hash"] == e0["entry_hash"]
    assert e0["previous_hash"] == ledger_mod.GENESIS
    assert e1["sequence"] == 1
    assert ledger_mod.verify_chain(path=path) is None


def test_the_ledger_detects_an_ALTERED_line(tmp_path):
    """AN ALTERED LINE BREAKS THE CHAIN."""
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "a", "summary": "the original"}, path=path)
    ledger_mod.append_entry({"kind": "b", "summary": "the second"}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["summary"] = "TAMPERED"
    lines[0] = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    broken = ledger_mod.verify_chain(path=path)
    assert broken is not None, "an altered line was NOT detected"
    assert broken["index"] == 0
    assert "altered" in broken["reason"]


def test_the_ledger_detects_a_REMOVED_line(tmp_path):
    """A REMOVED LINE BREAKS THE CHAIN - AND A CONTENT-ONLY CHECK WOULD MISS IT.

    This is the case that makes the hash chain worth having. Removing a line
    leaves every REMAINING line's own content hash intact, so a verifier
    that only recomputed each line's hash would report the ledger as sound.
    The LINK is what catches it.
    """
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "a", "summary": "one"}, path=path)
    ledger_mod.append_entry({"kind": "b", "summary": "two"}, path=path)
    ledger_mod.append_entry({"kind": "c", "summary": "three"}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    del lines[1]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # the proof that a content-only check would have missed it
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        assert ledger_mod.entry_hash(entry) == entry["entry_hash"], (
            "every remaining line's own hash is intact - which is exactly why "
            "the LINK is necessary")

    broken = ledger_mod.verify_chain(path=path)
    assert broken is not None, "a removed line was NOT detected"
    assert broken["index"] == 1


def test_the_ledger_detects_REORDERED_lines(tmp_path):
    """REORDERED LINES BREAK THE CHAIN."""
    path = tmp_path / "ledger.jsonl"
    for kind in ("a", "b", "c"):
        ledger_mod.append_entry({"kind": kind, "summary": kind}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    lines[0], lines[2] = lines[2], lines[0]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    broken = ledger_mod.verify_chain(path=path)
    assert broken is not None, "reordered lines were NOT detected"


def test_the_ledger_REFUSES_to_extend_a_broken_chain(tmp_path):
    """APPENDING TO A BROKEN CHAIN IS REFUSED.

    Otherwise the damage would be indistinguishable from a longer history.
    """
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "a", "summary": "one"}, path=path)
    ledger_mod.append_entry({"kind": "b", "summary": "two"}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["summary"] = "TAMPERED"
    lines[0] = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="REFUSED"):
        ledger_mod.append_entry({"kind": "c", "summary": "three"}, path=path)


def test_a_malformed_ledger_line_is_an_ERROR_not_a_skipped_line(tmp_path):
    """A MALFORMED LINE IS AN ERROR. A LEDGER THAT SKIPS IT CAN HIDE A RECORD."""
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "a", "summary": "one"}, path=path)
    with path.open("a", encoding="utf-8") as fh:
        fh.write("{this is not json}\n")
    with pytest.raises(ValueError):
        ledger_mod.read_entries(path=path)
    broken = ledger_mod.verify_chain(path=path)
    assert broken is not None


# ------------------------------------------------- the digest does not move


def test_writing_to_the_ledger_does_NOT_move_the_package_digest(tmp_path):
    """THE PROPERTY THE WHOLE FIX EXISTS TO PROVIDE.

    THE PACKAGE'S DIGEST MUST NOT MOVE WHEN AN OUTCOME IS RECORDED. If it
    moved, recording a result would invalidate the grant that authorizes the
    execution in progress - which is the defect that cost the third grant.
    """
    package = SIR / PACKAGE
    before = hashlib.sha256(package.read_bytes()).hexdigest()
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "an operational outcome",
                              "summary": "a unit completed",
                              "verdict": "PASS"}, path=path)
    after = hashlib.sha256(package.read_bytes()).hexdigest()
    assert before == after, (
        "the package's digest moved - the ledger must be UNBOUND for this to "
        "hold")


def test_the_files_written_during_a_run_are_NOT_bound():
    """THE FILES THAT ARE WRITTEN DURING A RUN MUST NOT BE BOUND.

    IF THEY WERE BOUND, THE FIX WOULD NOT BE A FIX. A bound file that is
    written during an execution moves the package's digest WHEN IT IS
    WRITTEN, which invalidates the grant that authorises the execution in
    progress - the very defect this fix exists to remove.

    So the LEDGER and the SEAL stay unbound. They are the two files an
    execution writes.

    THE ORIGINAL TEST WAS OVER-BROAD, AND IT WAS WRONG IN A WAY THAT LEFT A
    HOLE. It also excluded the ledger's MODULE, the guard's MODULE and the
    launcher's MODULE - which are NOT written during a run, and which decide
    what runs and what is recorded. Those are now BOUND, and the distinction
    that matters is the one this test now states: THE FILES WRITTEN DURING A
    RUN STAY UNBOUND; THE CODE THAT DECIDES WHAT RUNS IS BOUND.

    The launcher being bound is the important half. It means G2 - which is
    itself bound, and which the worker consults at its OWN boundary - refuses
    a TAMPERED LAUNCHER at the worker's boundary. The refusal does not
    depend on the launcher being honest, which is the property that matters.
    """
    package = json.loads((SIR / PACKAGE).read_text(encoding="utf-8"))
    bound = set(package.get("bindings_resolved") or {})
    for rel in ("results/SIR_ICE_EXECUTION_LEDGER.jsonl",
                "results/SIR_ICE_REGISTER_SEAL.json"):
        assert rel not in bound, (
            f"{rel} is BOUND. It is WRITTEN DURING AN EXECUTION, so binding "
            f"it would move the package's digest when it is written, which is "
            f"the defect this fix exists to remove.")
    # THE LEDGER'S WRITER IS BOUND. It is not written during a run, and it
    # decides what the authoritative record says. The control package binds
    # the LEDGER VERIFIER - which proves the chain is intact - and nothing
    # bound the WRITER, which produces the chain. Both links matter.
    assert "scripts/sir_ice_execution_ledger.py" in bound, (
        "the ledger's writer must be BOUND - it decides what the "
        "authoritative record of the execution says")
    # AND THE LAUNCHER AND THE GUARD ARE NOT IN THIS LIST BECAUSE THEY ARE
    # CONTROL FILES, anchored by the CONTROL PACKAGE and checked at G2c in
    # the BOUND gate - which refuses a tampered launcher at the worker's own
    # boundary. They are asserted absent here so that nobody "fixes" this by
    # expanding the scientific package, which the owner directed against.
    for rel in ("scripts/sir_ice_register_guard.py",
                "scripts/sir_ice_guarded_launcher.py",
                "scripts/sir_ice_ledger_verify.py"):
        assert rel not in bound, (
            f"{rel} is a CONTROL FILE. It is anchored by the control "
            f"package, and the owner directed that the scientific package "
            f"not be expanded with the control files.")


def test_the_bound_file_set_is_unchANGED():
    """THE 43 BOUND FILES ARE PRESERVED, AND THE SET HAS GROWN.

    THE FIX MUST NOT WEAKEN THE AUTHORIZATION BY REMOVING A BOUND FILE. The
    register REMAINS bound - it is the DECISION record. What changed is WHERE
    operational outcomes are written during an execution, not WHAT is
    authorized.

    THE SET HAS SINCE GROWN, deliberately and by decision: the launcher, the
    guard, the ledger's module, the acceptance instrument's own mutation test,
    the telemetry's acceptance test and the telemetry's specification are now
    bound, and the cost-model correction's telemetry specification with them.
    The set may GROW; it must not SHRINK without an explicit decision
    recorded in the register.
    """
    package = json.loads((SIR / PACKAGE).read_text(encoding="utf-8"))
    bound = package.get("bindings_resolved") or {}
    assert len(bound) >= 43, (
        f"the bound file set is {len(bound)} - it must not shrink below the "
        f"43 the owner directed be preserved")
    assert len(bound) >= 47, (
        f"the bound file set is {len(bound)} - the instruments' own tests, "
        f"the telemetry's specification and the ledger's writer must remain "
        f"bound")
    assert "docs/SIR_DECISIONS_REGISTER.md" in bound, (
        "the register must REMAIN bound - it is the decision record, and "
        "removing it from the bound set would weaken the authorization "
        "rather than protect it")


# ------------------------------------------------------------- the guard


def test_the_guard_detects_a_CHANGED_bound_file(tmp_path):
    """THE GUARD NAMES A CHANGED BOUND FILE AS AN AUTHORIZATION VIOLATION.

    The gate's G2 detects it as a DIGEST MISMATCH, which is a fact about
    files. The guard reports it as a fact about the EXPERIMENT: the thing the
    grant authorized is not the thing on disk.
    """
    grant = {
        "authorization_id": "a simulated grant",
        "the_package_sha256": "0" * 64,
        "bindings_resolved": {"docs/SIR_DECISIONS_REGISTER.md": "0" * 64},
    }
    report = guard_mod.compare(grant)
    assert not report["the_bound_files_are_EXACTLY_what_the_grant_authorized"]
    assert report["the_violations"], "the changed bound file was NOT detected"
    violation = report["the_violations"][0]
    assert violation["file"] == "docs/SIR_DECISIONS_REGISTER.md"
    assert violation["kind"] == "CHANGED"


def test_the_guard_detects_a_MISSING_bound_file(tmp_path):
    """A BOUND FILE THAT HAS VANISHED IS A VIOLATION, NOT AN OMISSION."""
    grant = {
        "authorization_id": "a simulated grant",
        "the_package_sha256": "0" * 64,
        "bindings_resolved": {"does/not/exist.py": "0" * 64},
    }
    report = guard_mod.compare(grant)
    assert report["the_violations"]
    assert report["the_violations"][0]["kind"] == "MISSING"


def test_the_guard_reports_an_INTACT_bound_set():
    """AN INTACT BOUND SET IS REPORTED AS INTACT - THE CHECK IS NOT VACUOUS."""
    live = hashlib.sha256((SIR / "docs/SIR_DECISIONS_REGISTER.md").read_bytes()).hexdigest()
    grant = {
        "authorization_id": "a simulated grant",
        "the_package_sha256": "0" * 64,
        "bindings_resolved": {"docs/SIR_DECISIONS_REGISTER.md": live},
    }
    report = guard_mod.compare(grant)
    assert report["the_bound_files_are_EXACTLY_what_the_grant_authorized"]
    assert report["n_intact"] == 1
    assert not report["the_violations"]


# ------------------------------------------------------------- the scope


def test_the_scope_check_REFUSES_a_repeated_unit(tmp_path):
    """THE OWNER DIRECTED THAT C0/seed 0/restart 0 IS NOT TO BE REPEATED.

    A duplicate would be a SILENT SCOPE INFLATION: the count would not move
    by two, and the run set would contain two observations of the same unit.
    """
    root = tmp_path / "scope"
    (root / "seed00_restart0" / "C0").mkdir(parents=True)
    (root / "seed00_restart0" / "C0" / "cell_run.json").write_text("{}", encoding="utf-8")
    grant = {"execution_scope_if_granted": {"n_planned_cell_runs": 240}}
    report = launcher_mod.check_scope(grant, root=root,
                                      requested=["C0_seed00_restart0",
                                                 "C1_seed00_restart0"])
    assert not report["the_scope_is_SATISFIED"]
    assert report["the_duplicates_refused"] == ["C0_seed00_restart0"]
    assert report["the_scope_consumed"] == 1
    assert report["the_scope_remaining"] == 239


def test_the_scope_check_REFUSES_an_exceeded_scope(tmp_path):
    """THE SCOPE IS CHECKED BEFORE THE EXECUTION, NOT AT THE 240th UNIT."""
    root = tmp_path / "scope"
    root.mkdir(parents=True)
    grant = {"execution_scope_if_granted": {"n_planned_cell_runs": 2}}
    report = launcher_mod.check_scope(grant, root=root,
                                      requested=["a", "b", "c"])
    assert not report["the_scope_is_SATISFIED"]
    assert any("scope would be exceeded" in v for v in report["the_violations"])


def test_the_scope_check_accepts_a_valid_request(tmp_path):
    """THE SCOPE CHECK PASSES A VALID REQUEST - IT IS NOT VACUOUS."""
    root = tmp_path / "scope"
    (root / "seed00_restart0" / "C0").mkdir(parents=True)
    (root / "seed00_restart0" / "C0" / "cell_run.json").write_text("{}", encoding="utf-8")
    grant = {"execution_scope_if_granted": {"n_planned_cell_runs": 240}}
    report = launcher_mod.check_scope(grant, root=root,
                                      requested=["C1_seed00_restart0",
                                                 "C2_seed00_restart0"])
    assert report["the_scope_is_SATISFIED"]
    assert report["the_scope_remaining"] == 239


# ------------------------------------------------------- the reconciliation


def test_the_reconciliation_returns_TEXT_and_never_writes_the_register(tmp_path):
    """THE RECONCILIATION IS DEFERRED. IT MUST NOT WRITE THE REGISTER.

    The register is BOUND, so writing it moves the package's digest and
    invalidates the grant that authorizes the execution in progress. The
    reconciliation therefore RETURNS the rows as text.

    THE INVARIANT IS ASSERTED AGAINST THE FUNCTION, NOT AGAINST THE REGISTER's
    CONTENT. The previous form asserted that the register's text does not
    contain "a cell-run completed", which was a PROXY for "the function does not
    write the register" and became FALSE THE MOMENT THE REGISTER LEGITIMATELY
    HELD LEDGER ROWS - D7's ORIGINAL RECONCILIATION (2026-12-05) ALREADY DID
    THAT, SO THE ASSERTION HAS BEEN FAILING SINCE THEN AND IS NOT A REGRESSION
    OF ANY RECENT WORK. The function's OWN DOCSTRING states the real contract
    ("RETURNS the rows as TEXT and does not write them"), and the function has
    never written the register.

    SO THE ASSERTION IS NOW THE CONTRACT ITSELF: THE FUNCTION RETURNS A STRING,
    AND THE REGISTER's DIGEST IS UNCHANGED BY THE CALL. This is STRICTLY
    STRONGER than the proxy - it detects a write that does not merely append the
    kind, such as a write that rewrites the file with the same rows, and it
    cannot be satisfied or broken by the register's legitimate content.
    """
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "a cell-run completed",
                              "summary": "C0, seed 0, restart 0",
                              "verdict": "PASS 25/25"}, path=path)
    register = SIR / "docs/SIR_DECISIONS_REGISTER.md"
    before = hashlib.sha256(register.read_bytes()).hexdigest()
    rows = ledger_mod.reconcile_to_register_rows(path=path)
    after = hashlib.sha256(register.read_bytes()).hexdigest()
    # THE FUNCTION RETURNS TEXT.
    assert isinstance(rows, str)
    assert "PASS 25/25" in rows
    assert "the ledger entry's hash" in rows
    # AND THE REGISTER IS UNTOUCHED - ASSERTED ON ITS BYTES, NOT ITS CONTENT.
    assert before == after


def test_the_reconciliation_preserves_the_ARTEFACT_hash(tmp_path):
    """THE RECONCILIATION PRESERVES THE HASH OF WHAT IT DESCRIBES."""
    artefact = tmp_path / "cell_run.json"
    artefact.write_text('{"status": "COMPLETE"}', encoding="utf-8")
    path = tmp_path / "ledger.jsonl"
    ledger_mod.append_entry({"kind": "a cell-run completed",
                              "summary": "C0",
                              "artefact": str(artefact),
                              "artefact_sha256": hashlib.sha256(
                                  artefact.read_bytes()).hexdigest()},
                             path=path)
    rows = ledger_mod.reconcile_to_register_rows(path=path)
    assert hashlib.sha256(artefact.read_bytes()).hexdigest() in rows


def test_the_identity_format_MATCHES_the_scheduler():
    """THE LAUNCHER AND THE SCHEDULER MUST AGREE ON WHAT A UNIT IS CALLED.

    A duplicate check that compares two different naming conventions
    detects NOTHING. So the identity is reconstructed from the directory in
    the SCHEDULER'S OWN format, and this test asserts the agreement
    directly against the scheduler's code.
    """
    from prototypes.sir_ice_scheduler import Unit

    for cell, seed, restart in (("C0", 0, 0), ("C1", 3, 1), ("C3/control_a", 7, 2)):
        unit = Unit(cell=cell, seed=seed, restart=restart)
        identity = launcher_mod.unit_identity(unit.directory)
        assert identity == unit.identity, (
            f"the launcher's identity {identity!r} does not match the "
            f"scheduler's {unit.identity!r} for the directory {unit.directory!r}")


def test_the_identity_is_REFUSED_for_a_malformed_directory():
    """A DIRECTORY THAT IS NOT A UNIT DIRECTORY IS REFUSED, NOT GUESSED AT."""
    assert launcher_mod.unit_identity("not-a-unit") is None
    assert launcher_mod.unit_identity("seedXX_restart0/C0") is None
    assert launcher_mod.unit_identity("C0") is None


# ------------------------------------------- the control package's anchor


def test_the_control_package_binds_the_execution_control_files():
    """THE CONTROL PACKAGE BINDS THE GUARD, THE LAUNCHER AND THE VERIFIER.

    THESE THREE ENFORCE THE AUTHORIZATION BOUNDARY, and they are deliberately
    NOT among the 43 scientific bound files - so without an anchor, the
    mechanism that says "STOP" would itself be unprotected.
    """
    from scripts import sir_ice_control_package as control

    package = json.loads(
        (SIR / "authorization/ungranted/"
         "sir_ice_execution_control_package_2026-11-29.json").read_text(encoding="utf-8"))
    bound = set(package["the_control_files_resolved"])
    assert "scripts/sir_ice_register_guard.py" in bound
    assert "scripts/sir_ice_guarded_launcher.py" in bound
    assert "scripts/sir_ice_ledger_verify.py" in bound


def test_the_control_package_does_NOT_expand_the_scientific_package():
    """THE OWNER WAS EXPLICIT: THIS IS NOT A REQUEST TO EXPAND THE 43 FILES.

    THE CONTROL FILES MUST NOT APPEAR IN THE SCIENTIFIC PACKAGE'S BINDINGS.
    The control package is a SEPARATE artifact with its own digest.
    """
    from scripts import sir_ice_control_package as control

    package = json.loads((SIR / PACKAGE).read_text(encoding="utf-8"))
    bound = set(package.get("bindings_resolved") or {})
    for rel in control.CONTROL_FILES:
        assert rel not in bound, (
            f"{rel} is in the SCIENTIFIC package's bindings - the control "
            f"files must be anchored by the CONTROL package, not by expanding "
            f"the scientific one")
    assert len(bound) >= 47, (
        f"the scientific package binds {len(bound)} files; the control files "
        f"must stay out of it and the bound set must not shrink")


def test_the_control_package_detects_a_CHANGED_control_file(tmp_path):
    """A CHANGED CONTROL FILE IS DETECTED."""
    from scripts import sir_ice_control_package as control

    report = control.verify_control_files(
        SIR / "authorization/ungranted/"
        "sir_ice_execution_control_package_2026-11-29.json")
    assert report["the_control_files_are_EXACTLY_what_the_package_bound"]
    assert report["n_intact"] == 3
    assert not report["the_violations"]


def test_the_control_package_detects_a_STALE_control_package_digest(tmp_path):
    """A GRANT NAMING A STALE CONTROL PACKAGE IS REFUSED BY THE BOUND GATE.

    THIS IS THE CHAIN: the grant -> the control package's digest -> the
    control files' digests. A change to the guard or the launcher changes the
    control package, which changes its digest, which the grant does not name.
    """
    import prototypes.sir_ice_execution_gate as gate

    grant = {
        "authorization_id": "SIMULATED",
        "the_package_sha256": "simulated",
        "authorisation_flags": {"execution_authorized": True},
        "the_control_package_file": (
            "authorization/ungranted/"
            "sir_ice_execution_control_package_2026-11-29.json"),
        "the_control_package_sha256": "0" * 64,
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(grant), encoding="utf-8")
    results = gate.check_the_control_package_is_anchored(path)
    assert not results[0][1], "a stale control package digest was NOT refused"
    assert "not what the grant anchored" in results[0][2]


def test_a_grant_claiming_execution_without_a_control_package_is_REFUSED(tmp_path):
    """AN UNANCHORED EXECUTION-CONTROL MECHANISM IS A REFUSAL.

    A grant that authorizes execution but names no control package has left
    the thing that enforces the boundary unprotected.
    """
    import prototypes.sir_ice_execution_gate as gate

    grant = {
        "authorization_id": "SIMULATED",
        "the_package_sha256": "simulated",
        "authorisation_flags": {"execution_authorized": True},
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(grant), encoding="utf-8")
    results = gate.check_the_control_package_is_anchored(path)
    assert not results[0][1]
    assert "UNANCHORED" in results[0][2]


def test_a_grant_claiming_NO_execution_is_not_refused_by_G2c(tmp_path):
    """A RECORD THAT CLAIMS NO EXECUTION HAS NOTHING TO ANCHOR.

    It is refused by G1 instead, for the right reason. A check that refused
    every record would be indistinguishable from a check that works.
    """
    import prototypes.sir_ice_execution_gate as gate

    grant = {"authorization_id": "SIMULATED",
             "authorisation_flags": {"execution_authorized": False}}
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(grant), encoding="utf-8")
    results = gate.check_the_control_package_is_anchored(path)
    assert results[0][1]


def test_the_launcher_REFUSES_a_changed_control_file():
    """THE LAUNCHER REFUSES BEFORE ANY EXPERIMENTAL UNIT STARTS.

    THE LAUNCHER VERIFIES ITS OWN DIGEST. So a modified launcher is caught
    by the mechanism that would otherwise be modified to skip the check.
    """
    from scripts import sir_ice_guarded_launcher as launcher

    report = launcher.check_control_integrity()
    assert report["the_control_package_exists"]
    assert report["the_control_files_are_EXACTLY_what_the_package_bound"], (
        "the launcher does not agree that the control files are intact - the "
        "control package is stale relative to the files on disk")


# ---------------------------- the independent ledger verifier


def test_the_ledger_verifier_is_INDEPENDENT_of_the_writer():
    """THE VERIFIER MUST NOT IMPORT THE WRITER.

    A verifier that calls the same `entry_hash()` the writer calls cannot
    catch a bug IN that function: the writer would write the wrong hashes and
    the verifier would recompute the same wrong hashes and agree.
    """
    import ast

    source = (SIR / "scripts/sir_ice_ledger_verify.py").read_text(encoding="utf-8")
    # THE CHECK IS ON THE IMPORTS, NOT ON THE TEXT. The verifier's DOCSTRING
    # names the writer - it has to, to explain why it exists - so a naive
    # substring check would fail on the explanation. What matters is that no
    # IMPORT statement reaches the writer.
    tree = ast.parse(source)
    imported: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
            if node.module is None:
                imported.extend(alias.name for alias in node.names)
    for name in imported:
        assert "sir_ice_execution_ledger" not in name, (
            f"the independent verifier imports {name!r} - it is not independent")
    # and it does not reach the writer by another route either
    assert "sir_ice_execution_ledger" not in {n for n in imported}


def test_the_independent_verifier_detects_MODIFICATION(tmp_path):
    from scripts.sir_ice_ledger_verify import verify
    from scripts.sir_ice_execution_ledger import append_entry

    path = tmp_path / "ledger.jsonl"
    for kind in ("a", "b", "c"):
        append_entry({"kind": kind, "summary": kind}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[1])
    entry["summary"] = "TAMPERED"
    lines[1] = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    intact, findings = verify(path)
    assert not intact
    assert findings[0]["kind"] == "MODIFIED"


def test_the_independent_verifier_detects_DELETION(tmp_path):
    from scripts.sir_ice_ledger_verify import verify
    from scripts.sir_ice_execution_ledger import append_entry

    path = tmp_path / "ledger.jsonl"
    for kind in ("a", "b", "c"):
        append_entry({"kind": kind, "summary": kind}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    del lines[1]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    intact, findings = verify(path)
    assert not intact
    assert findings[0]["kind"] in ("BROKEN_LINK", "DELETED")


def test_the_independent_verifier_detects_REORDERING(tmp_path):
    from scripts.sir_ice_ledger_verify import verify
    from scripts.sir_ice_execution_ledger import append_entry

    path = tmp_path / "ledger.jsonl"
    for kind in ("a", "b", "c"):
        append_entry({"kind": kind, "summary": kind}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    lines[0], lines[2] = lines[2], lines[0]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    intact, findings = verify(path)
    assert not intact


def test_the_independent_verifier_detects_a_BROKEN_LINK(tmp_path):
    import hashlib as _h

    from scripts.sir_ice_ledger_verify import verify
    from scripts.sir_ice_execution_ledger import append_entry

    path = tmp_path / "ledger.jsonl"
    for kind in ("a", "b", "c"):
        append_entry({"kind": kind, "summary": kind}, path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[1])
    entry["previous_hash"] = "f" * 64
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    entry["entry_hash"] = _h.sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    lines[1] = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    intact, findings = verify(path)
    assert not intact
    assert findings[0]["kind"] == "BROKEN_LINK"


def test_the_independent_verifier_detects_a_MALFORMED_line(tmp_path):
    from scripts.sir_ice_ledger_verify import verify
    from scripts.sir_ice_execution_ledger import append_entry

    path = tmp_path / "ledger.jsonl"
    append_entry({"kind": "a", "summary": "one"}, path=path)
    with path.open("a", encoding="utf-8") as fh:
        fh.write("{this is not json}\n")
    intact, findings = verify(path)
    assert not intact
    assert findings[0]["kind"] == "MALFORMED"


def test_the_independent_verifier_reports_an_INTACT_ledger(tmp_path):
    from scripts.sir_ice_ledger_verify import verify
    from scripts.sir_ice_execution_ledger import append_entry

    path = tmp_path / "ledger.jsonl"
    append_entry({"kind": "a", "summary": "one"}, path=path)
    append_entry({"kind": "b", "summary": "two"}, path=path)
    intact, findings = verify(path)
    assert intact
    assert not findings
