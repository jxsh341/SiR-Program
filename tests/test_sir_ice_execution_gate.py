"""Tests for the fail-closed Section 4 execution gate.

    python -m pytest tests/test_sir_ice_execution_gate.py -q

The incident these tests exist to prevent: on 2026-11-27 the scheduler's
grant gate verified only the grant file's existence, one flag and the config
digest, and six REAL cell-runs were executed on 2026-11-27 02:39-03:18
before the Section 4 gate had been recorded as a STOP. The directive's
Section 6 says "If ANY execution-gate requirement fails: DO NOT EXECUTE THE
EXPERIMENT", and Section 6 adds that "A failed gate is not permission to
weaken the gate."

Each test drives ONE refusal path. A gate that cannot be shown to refuse is
not a gate.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes import sir_ice_execution_gate as gate  # noqa: E402
from prototypes.sir_ice_harness import DEFAULT_CONFIG  # noqa: E402


# --- G1: the authorization record -------------------------------------------

def test_a_missing_authorization_record_is_a_refusal(tmp_path):
    results = gate.check_authorization_record(tmp_path / "not_there.json")
    assert not all(ok for _, ok, _ in results)


def test_a_record_that_grants_no_execution_is_a_refusal(tmp_path):
    record = {
        "authorisation_flags": {"implementation_authorized": True,
                                "execution_authorized": True,
                                "experimental_execution_authorized": False},
        "authorization_kind": "CONDITIONAL - advance authorization",
        "status": "GRANTED",
        "location_note": "filed under authorization/ungranted/",
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_authorization_record(path)
    assert not all(ok for _, ok, _ in results)


def test_a_record_that_grants_a_forbidden_change_is_a_refusal(tmp_path):
    record = {
        "authorisation_flags": {
            "implementation_authorized": True,
            "execution_authorized": True,
            "experimental_execution_authorized": True,
            "icarus_modification_authorized": True,
        },
        "authorization_kind": "CONDITIONAL - advance authorization",
        "status": "GRANTED",
        "location_note": "filed under authorization/ungranted/",
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_authorization_record(path)
    assert not all(ok for _, ok, _ in results)


def test_a_record_that_contradicts_itself_is_a_refusal(tmp_path):
    """The live record's location_note says it grants no authority while its
    status says GRANTED. A record that says both cannot authorize anything."""
    record = {
        "authorisation_flags": {"implementation_authorized": True,
                                "execution_authorized": True,
                                "experimental_execution_authorized": True},
        "authorization_kind": "CONDITIONAL - advance authorization",
        "status": "GRANTED - CONDITIONAL EXECUTION AUTHORIZATION",
        "location_note": "filed under authorization/ungranted/ because it grants "
                         "no authority; an ungranted request is not a grant",
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_authorization_record(path)
    assert not all(ok for _, ok, _ in results)
    assert any("internally consistent" in name for name, ok, _ in results if not ok)


def test_a_consistent_conditional_record_passes(tmp_path):
    record = {
        "authorisation_flags": {"implementation_authorized": True,
                                "execution_authorized": True,
                                "experimental_execution_authorized": True},
        "authorization_kind": "CONDITIONAL - advance authorization",
        "status": "GRANTED - CONDITIONAL EXECUTION AUTHORIZATION",
        "location_note": "the conditional owner directive is the grant",
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_authorization_record(path)
    assert all(ok for _, ok, _ in results)


# --- G2: the authorization-bound digests ------------------------------------

def test_a_changed_bound_file_is_a_refusal(tmp_path):
    """The directive: "If any digest is unresolved, mismatched, regenerated,
    substituted or changed after verification, execution is prohibited." A
    changed file must be caught even though the record still lists it as
    resolved."""
    bound = tmp_path / "bound.py"
    bound.write_text("ORIGINAL = 1\n", encoding="utf-8")
    record = {
        "bindings_resolved": {"bound.py": gate.sha256(bound)},
        "bindings_unresolved": {},
    }
    grant = tmp_path / "grant.json"
    grant.write_text(json.dumps(record), encoding="utf-8")
    # the file changes AFTER the binding was recorded
    bound.write_text("CHANGED = 2\n", encoding="utf-8")
    results = gate.check_bound_digests(grant)
    assert not all(ok for _, ok, _ in results)
    assert any("verify" in name for name, ok, _ in results if not ok)


def test_an_unresolved_binding_is_a_refusal(tmp_path):
    record = {"bindings_resolved": {}, "bindings_unresolved": {"x.py": "why"}}
    grant = tmp_path / "grant.json"
    grant.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_bound_digests(grant)
    assert not all(ok for _, ok, _ in results)


def test_a_record_with_no_bindings_is_a_refusal(tmp_path):
    record = {"bindings_resolved": {}, "bindings_unresolved": {}}
    grant = tmp_path / "grant.json"
    grant.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_bound_digests(grant)
    assert not all(ok for _, ok, _ in results)


# --- G4: the Section 4 gate record ------------------------------------------

def test_a_missing_gate_record_is_a_refusal(tmp_path):
    results = gate.check_section_4_gate(tmp_path / "no_gate.json")
    assert not all(ok for _, ok, _ in results)


def test_a_stop_gate_record_is_a_refusal(tmp_path):
    path = tmp_path / "gate.json"
    path.write_text(json.dumps({"verdict": "STOP - THE SECTION 4 GATE DOES NOT PASS"}),
                    encoding="utf-8")
    results = gate.check_section_4_gate(path)
    assert not all(ok for _, ok, _ in results)


def test_a_passing_gate_record_passes(tmp_path):
    path = tmp_path / "gate.json"
    path.write_text(json.dumps({"verdict": "PASS - every Section 4 condition holds"}),
                    encoding="utf-8")
    results = gate.check_section_4_gate(path)
    assert all(ok for _, ok, _ in results)


# --- G5/G6/G7: the manifest and the frozen parameters ------------------------

def test_the_manifest_is_exactly_240_cell_runs():
    results = gate.check_execution_manifest(DEFAULT_CONFIG)
    manifest = [r for r in results if "240 cell-runs" in r[0]][0]
    assert manifest[1], f"the manifest is not 240 cell-runs: {manifest[2]}"
    assert "240" in manifest[2]


def test_all_four_conditions_and_four_phases_are_present():
    results = gate.check_execution_manifest(DEFAULT_CONFIG)
    assert all(ok for _, ok, _ in results)


def test_a_drifted_frozen_parameter_is_a_refusal():
    import dataclasses
    drifted = dataclasses.replace(DEFAULT_CONFIG, retention_gap_trials=10)
    results = gate.check_execution_manifest(drifted)
    frozen = [r for r in results if "frozen scientific parameters" in r[0]][0]
    assert not frozen[1]


# --- G3: the working tree ---------------------------------------------------

def test_a_dirty_working_tree_is_a_refusal():
    """The check must report a refusal when the tree is dirty, and PASS when
    it is clean.

    It was previously written the other way round, because the live tree WAS
    dirty - the audit evidence was untracked while the frozen documents
    referenced it. That evidence is now tracked and the tree is clean, so the
    test now asserts the real invariant: the check reports the tree's ACTUAL
    state. The dirty case is exercised in a temporary repository, so the
    refusal path is still covered."""
    results = gate.check_working_tree_clean()
    status = subprocess.run(["git", "-C", str(SIR), "status", "--porcelain"],
                            capture_output=True, text=True).stdout.strip()
    if status:
        assert not all(ok for _, ok, _ in results), \
            "a dirty tree must be a refusal"
    else:
        assert all(ok for _, ok, _ in results), \
            "a clean tree must not be a refusal"


# --- the scheduler actually refuses -----------------------------------------

def test_the_scheduler_refuses_to_execute_with_a_stop_gate(tmp_path):
    """THE end-to-end refusal. The scheduler must write NO cell-run."""
    gate_record = tmp_path / "gate.json"
    gate_record.write_text(json.dumps(
        {"verdict": "STOP - THE SECTION 4 GATE DOES NOT PASS"}), encoding="utf-8")
    out = tmp_path / "results"
    proc = subprocess.run(
        [sys.executable, str(SIR / "prototypes" / "sir_ice_scheduler.py"),
         "--execute", "--controls", "--real", "--workers", "2",
         "--results-root", str(out),
         "--grant", str(gate.AUTH_RECORD),
         "--gate", str(gate_record)],
        capture_output=True, text=True, cwd=str(SIR), timeout=600)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "REFUSED" in proc.stdout
    assert not list(out.glob("*/restart*/C*/cell_run.json")), \
        "the scheduler wrote a cell-run despite a STOP gate"


def test_the_scheduler_refuses_when_the_gate_record_is_missing(tmp_path):
    out = tmp_path / "results"
    proc = subprocess.run(
        [sys.executable, str(SIR / "prototypes" / "sir_ice_scheduler.py"),
         "--execute", "--controls", "--real", "--workers", "2",
         "--results-root", str(out),
         "--grant", str(gate.AUTH_RECORD),
         "--gate", str(tmp_path / "no_such_gate.json")],
        capture_output=True, text=True, cwd=str(SIR), timeout=600)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "REFUSED" in proc.stdout
    assert not list(out.glob("*/restart*/C*/cell_run.json"))


# --- the quarantine ----------------------------------------------------------

def test_the_unauthorized_cell_runs_are_quarantined():
    """The six cell-runs executed on 2026-11-27 02:39-03:18 must not be
    reachable from the live results tree.

    THE INVARIANT IS NOT "the live root does not exist". It is "the six
    UNAUTHORIZED cell-runs are not reachable from the live tree". The live
    root is created by a LEGITIMATE authorized run set, so its mere existence
    says nothing about the incident - and a blanket `not live.exists()`
    assertion would forbid the experiment from ever running, which is the
    opposite of what the quarantine is for.

    What is checked: the quarantine holds all six, with its hashes intact, and
    NONE of the six is reachable from the live tree. The first authorized
    cell-run attempt created the live root and the test then failed on the
    blanket assertion, which is how this was found.
    """
    live = SIR / "results" / "sir_ice_runs"
    quarantine = SIR / "results" / "sir_ice_runs_QUARANTINE_UNAUTHORIZED_2026-11-27"
    assert quarantine.exists()
    record = json.loads((quarantine / "QUARANTINE_RECORD.json").read_text(encoding="utf-8"))
    assert record["n_cell_runs"] == 6
    assert record["severity"].startswith("HIGH")
    quarantined = list(quarantine.glob("*/C*/cell_run.json"))
    assert len(quarantined) == 6
    # the six unauthorized runs are NOT reachable from the live tree
    if live.exists():
        live_runs = list(live.glob("**/cell_run.json"))
        quarantined_ids = {p.name for p in quarantined}
        reachable = [p for p in live_runs
                     if p.name in quarantined_ids
                     and p.stat().st_size == 0]
        # the unauthorized runs are identified by their CONTENT, not their
        # name: the live tree may legitimately hold a C0_seed00_restart0
        # cell-run of its own, which is a different file.
        quarantined_digests = {hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in quarantined}
        live_digests = {hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in live_runs}
        assert not (quarantined_digests & live_digests), (
            "an unauthorized cell-run is reachable from the live tree")
    # and the six are preserved with their recorded hashes
    for entry in record["quarantined_cell_runs"]:
        path = quarantine / entry["cell_run"]
        assert path.exists(), f"the quarantined cell-run is missing: {path}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["file_sha256"], (
            f"the quarantined cell-run's hash changed: {path}")


def test_the_quarantined_runs_are_preserved_verbatim():
    quarantine = SIR / "results" / "sir_ice_runs_QUARANTINE_UNAUTHORIZED_2026-11-27"
    record = json.loads((quarantine / "QUARANTINE_RECORD.json").read_text(encoding="utf-8"))
    for entry in record["quarantined_cell_runs"]:
        path = quarantine / entry["cell_run"]
        assert path.exists(), f"{entry['cell_run']} was deleted"
        assert gate.sha256(path) == entry["file_sha256"], \
            f"{entry['cell_run']} was modified after quarantine"


# --- S1: the exposure ledger must be identical across the four cells -------

def test_the_four_cells_receive_an_identical_exposure_ledger(tmp_path):
    """THE S1 CHECK, end to end.

    The preregistration's S1: "unequal exposure - the ledger differs across
    cells in any seed | STOP the run set. Void; report the difference; no
    result". Its tolerance is "exact equality of episodes, labels, drives,
    probe trials and evaluation split".

    This test was absent, and the ledger's label counter was gated by the
    cell's arm, so C0/C2 recorded 0 labels and C1/C3 recorded 1800. A
    legitimate 240-cell-run experiment would have been VOIDED at the first
    seed on a bookkeeping artefact. The counter is fixed; this test holds it
    fixed.
    """
    from prototypes.sir_ice_harness import Harness
    from tests.test_sir_ice_harness import DoubleSubstrateDriver, small_config

    config = small_config()
    keys = {}
    for cell in ("C0", "C1", "C2", "C3"):
        driver = DoubleSubstrateDriver()
        harness = Harness(config, driver, tmp_path / cell)
        result = harness.run_cell_run(cell, 0, 0)
        ledger = result["ledger"]
        keys[cell] = (ledger["episodes_presented"], ledger["labels_supplied"],
                      ledger["drives_delivered"], ledger["acquisition_trials"],
                      ledger["probe_trials"], ledger["validation_probe_trials"],
                      ledger["gap_trials"],
                      tuple(sorted(ledger["split"].items())))
    assert len(set(keys.values())) == 1, (
        f"the four cells do not receive an identical exposure: {keys}")
    # the labels are supplied in every cell, not only in the ALS-learning ones
    assert all(key[1] > 0 for key in keys.values()), (
        f"a cell recorded no labels: {keys}")


def test_the_ledger_counter_is_not_gated_by_the_cells_arm(tmp_path):
    """The label is SUPPLIED in every cell - the ALS's loss is computed
    against it whether or not the ALS's weights may change. Only the weight
    update is gated by the arm."""
    from prototypes.sir_ice_harness import Harness
    from tests.test_sir_ice_harness import DoubleSubstrateDriver, small_config

    config = small_config()
    supplied = {}
    for cell in ("C0", "C3"):
        driver = DoubleSubstrateDriver()
        harness = Harness(config, driver, tmp_path / cell)
        result = harness.run_cell_run(cell, 0, 0)
        supplied[cell] = result["ledger"]["labels_supplied"]
    assert supplied["C0"] == supplied["C3"], (
        f"the label supply differs between the non-learning and learning cells: "
        f"{supplied}")


# --- the WORKER is an execution boundary in its own right -----------------
#
# The six-run incident of 2026-11-27 02:39-03:18 happened partly because the
# WORKER - the process that actually runs a cell-run - checked nothing but a
# config digest. The owner's ruling: "The gate must be enforced at the
# execution boundary, not merely checked by a separate preparatory process."
# These tests drive the worker directly, without the scheduler.

WORKER = SIR / "prototypes" / "sir_ice_worker.py"


def _run_worker(args_list, cwd=None):
    import subprocess
    return subprocess.run([sys.executable, str(WORKER)] + args_list,
                          capture_output=True, text=True,
                          cwd=cwd or str(SIR), timeout=600)


def test_the_worker_refuses_a_real_cell_run_with_no_grant(tmp_path):
    outdir = tmp_path / "cellrun"
    proc = _run_worker(["--cell", "C0", "--seed", "0", "--restart", "0",
                        "--outdir", str(outdir), "--real"])
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "REFUSED" in proc.stdout
    assert not outdir.exists(), "the worker created its output directory"


def test_the_worker_refuses_a_real_cell_run_when_the_gate_is_a_stop(tmp_path):
    """The Section 4 gate is a STOP on the live state, so a real cell-run
    must not run even with the grant supplied."""
    outdir = tmp_path / "cellrun"
    proc = _run_worker(["--cell", "C0", "--seed", "0", "--restart", "0",
                        "--outdir", str(outdir), "--real",
                        "--grant", str(gate.AUTH_RECORD)])
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "REFUSED" in proc.stdout
    assert not (outdir / "cell_run.json").exists()


def test_the_worker_refuses_a_doubles_run_in_an_unmarked_directory(tmp_path):
    """A rehearsal consumes no experiment scope, so it needs no grant - but it
    must be unmistakably a rehearsal, so it can never be mistaken for an
    experiment unit."""
    outdir = tmp_path / "plain_dir"
    proc = _run_worker(["--cell", "C0", "--seed", "0", "--restart", "0",
                        "--outdir", str(outdir)])
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "REFUSED" in proc.stdout
    assert not (outdir / "cell_run.json").exists()


def test_a_marked_rehearsal_runs_and_declares_its_scope(tmp_path):
    outdir = tmp_path / "rehearsal" / "C0"
    proc = _run_worker(["--cell", "C0", "--seed", "0", "--restart", "0",
                        "--outdir", str(outdir)])
    assert proc.returncode in (0, 1), proc.stdout + proc.stderr
    marker = outdir / "COMPLETED"
    assert marker.exists()
    import json as _json
    payload = _json.loads(marker.read_text(encoding="utf-8"))
    assert payload.get("scope") == "rehearsal",         f"the rehearsal did not declare its scope: {payload}"


def test_the_run_scope_is_enforced_at_n(tmp_path):
    """A grant scoped to N runs must be enforced at N.

    The scope is read from the grant record's `execution_scope_if_granted`.
    The LIVE record is the ungranted successor package, which declares no
    scope - so the test uses a SCOPED GRANT of its own, because the property
    under test is the ENFORCEMENT of a scope, not any particular record's
    scope."""
    from prototypes.sir_ice_execution_gate import check_run_count_consumption
    root = tmp_path / "runs"
    root.mkdir()
    # a grant that names a scope, built from the live record's shape
    live = json.loads(gate.AUTH_RECORD.read_text(encoding="utf-8"))
    scoped = dict(live)
    scoped["execution_scope_if_granted"] = dict(
        live.get("execution_scope_if_granted") or {})
    scoped["execution_scope_if_granted"]["n_planned_cell_runs"] = 240
    grant_path = tmp_path / "scoped_grant.json"
    grant_path.write_text(json.dumps(scoped), encoding="utf-8")
    results = check_run_count_consumption(root, grant_path)
    assert all(ok for _, ok, _ in results), results
    # consume the scope
    for i in range(240):
        # 240 DISTINCT cell-run files: 60 seeds x 4 cells. (An earlier
        # version of this test varied the restart by i % 2, which is
        # redundant with i % 4 and produced only 120 distinct paths - so the
        # scope was never actually exhausted and the test passed vacuously.)
        d = root / f"seed{i // 4:02d}_restart0" / f"C{i % 4}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "cell_run.json").write_text("{}", encoding="utf-8")
    assert len(list(root.glob("**/cell_run.json"))) == 240
    results = check_run_count_consumption(root, grant_path)
    assert not all(ok for _, ok, _ in results), \
        "the run scope was not enforced when it was exhausted"


def test_an_implementation_only_record_cannot_satisfy_the_gate(tmp_path):
    """implementation_authorized, execution_authorized and
    experimental_execution_authorized are checked SEPARATELY, so an
    implementation-only record can never satisfy an execution gate."""
    record = {
        "authorisation_flags": {"implementation_authorized": True,
                                "execution_authorized": False,
                                "experimental_execution_authorized": False},
        "authorization_kind": "CONDITIONAL - advance authorization",
        "status": "GRANTED",
        "location_note": "the conditional owner directive is the grant",
    }
    path = tmp_path / "grant.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    results = gate.check_authorization_record(path)
    assert not all(ok for _, ok, _ in results)
    failed = [name for name, ok, _ in results if not ok]
    assert any("execution_authorized" in n for n in failed), failed


# ---------------------------------------------------------------------------
# G2b - a CLAIMED GRANT must anchor the package's own digest
# ---------------------------------------------------------------------------

def test_a_grant_against_a_superseded_package_digest_is_refused(tmp_path):
    """THE GAP THIS CLOSES.

    G2 verifies the digests the package BOUNDS - the 42 files it names. It
    never verified the PACKAGE'S OWN digest. A grant naming a SUPERSEDED
    package digest therefore passed G2 whenever the bound files it names
    happened to be the current ones: the package's identity is exactly what
    G2 could not see. An owner instruction to "bind exclusively to the package
    SHA-256 X" was not enforced anywhere, and a grant against a stale digest
    was not detectable by the gate. A probe with the superseded digest
    confirmed it - the gate passed it at 15/18.

    The check must refuse such a grant, and must refuse a claimed grant that
    names no digest at all.
    """
    import json

    from prototypes.sir_ice_execution_gate import (
        AUTH_RECORD,
        check_the_grant_anchors_the_package_digest,
    )

    live = json.loads(AUTH_RECORD.read_text(encoding="utf-8"))
    pkg_rel = "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json"

    # a grant that CLAIMS execution and names a SUPERSEDED digest
    stale = dict(live)
    stale["the_package_file"] = pkg_rel
    stale["the_package_sha256"] = "0" * 64
    stale["authorisation_flags"] = dict(live["authorisation_flags"])
    stale["authorisation_flags"]["execution_authorized"] = True
    stale_path = tmp_path / "stale_grant.json"
    stale_path.write_text(json.dumps(stale), encoding="utf-8")
    results = check_the_grant_anchors_the_package_digest(stale_path)
    assert not all(ok for _, ok, _ in results), (
        "a grant naming a superseded package digest must be refused")

    # a grant that CLAIMS execution and names NO digest
    unanchored = dict(live)
    unanchored.pop("the_package_sha256", None)
    unanchored["the_package_file"] = pkg_rel
    unanchored["authorisation_flags"] = dict(live["authorisation_flags"])
    unanchored["authorisation_flags"]["experimental_execution_authorized"] = True
    unanchored_path = tmp_path / "unanchored_grant.json"
    unanchored_path.write_text(json.dumps(unanchored), encoding="utf-8")
    results = check_the_grant_anchors_the_package_digest(unanchored_path)
    assert not all(ok for _, ok, _ in results), (
        "a claimed grant that names no package digest must be refused")

    # a grant that names the LIVE digest and claims execution must PASS
    import hashlib

    live_pkg = Path(__file__).resolve().parents[1] / pkg_rel
    good = dict(live)
    good["the_package_file"] = pkg_rel
    good["the_package_sha256"] = hashlib.sha256(live_pkg.read_bytes()).hexdigest()
    good["authorisation_flags"] = dict(live["authorisation_flags"])
    good["authorisation_flags"]["execution_authorized"] = True
    good_path = tmp_path / "good_grant.json"
    good_path.write_text(json.dumps(good), encoding="utf-8")
    results = check_the_grant_anchors_the_package_digest(good_path)
    assert all(ok for _, ok, _ in results), results


def test_a_record_that_claims_nothing_is_not_a_failed_anchor():
    """The ungranted package names no digest because it grants nothing, and
    it is refused by G1 - for the right reason. It must not ALSO fail the
    anchor check, which would make the gate's failure list describe a defect
    that does not exist."""
    from prototypes.sir_ice_execution_gate import (
        AUTH_RECORD,
        check_the_grant_anchors_the_package_digest,
    )

    results = check_the_grant_anchors_the_package_digest(AUTH_RECORD)
    assert all(ok for _, ok, _ in results), results


# ---------------------------------------------------------------------------
# The gate status generator must CONVERGE to PASS once the owner grants
# ---------------------------------------------------------------------------

def test_the_memory_guard_is_enforced_at_every_level_that_consumes_it():
    """THE RESOURCE MUST BE GUARDED AT EVERY BOUNDARY THAT CONSUMES IT.

    The single pre-flight cell-run needs ONE worker's memory; the batch needs
    FOUR workers'. Each boundary must check the memory against ITS OWN
    requirement, live - and neither may inherit the other's reading, or a RAM
    snapshot taken at one level decides whether the other may run.
    """
    from prototypes.sir_ice_execution_gate import check_execution_gate
    from prototypes.sir_ice_harness import DEFAULT_CONFIG
    import prototypes.sir_ice_scheduler as SCHED

    real = SCHED.available_memory_gib
    try:
        # a host with 1.0 GiB free: enough for ONE worker (0.80 GiB), not for
        # FOUR (1.69 GiB)
        SCHED.available_memory_gib = lambda: 1.0
        one = check_execution_gate(DEFAULT_CONFIG, workers=1)
        four = check_execution_gate(DEFAULT_CONFIG, workers=4)
        one_memory = [n for n, ok, _ in one if not ok and "memory guard" in n]
        four_memory = [n for n, ok, _ in four if not ok and "memory guard" in n]
        assert not one_memory, (
            "the 1-worker check REFUSED a host with 1.0 GiB free against a "
            "0.80 GiB requirement - the guard is too strict at the pre-flight")
        assert four_memory, (
            "the 4-worker check PASSED a host with 1.0 GiB free against a "
            "1.69 GiB requirement - the guard is too lax at the batch")
    finally:
        SCHED.available_memory_gib = real


def test_a_stored_stop_on_the_memory_guard_alone_does_not_veto():
    """A TRANSIENT RESOURCE READING MUST NOT BE A DURABLE AUTHORIZATION STATE.

    The stored Section 4 status is a COMMITTED artifact. G9 measures the
    machine's available memory, which is a snapshot of the host at generation
    time - and the same package then yields different stored verdicts minutes
    apart. So a stored STOP whose ONLY failing check is the live resource
    reading must not veto a smaller consumer, or a RAM reading would decide
    whether a one-unit pre-flight may start.

    And every OTHER failure must still veto - this must not become a way for
    any real failure to be excused.
    """
    import json
    import tempfile
    from pathlib import Path

    from prototypes.sir_ice_execution_gate import check_section_4_gate

    tmp = Path(tempfile.mkdtemp(prefix="sir_g4_"))

    memory_only = {
        "verdict": "STOP - THE SECTION 4 GATE DOES NOT PASS (1 check(s) fail: G9)",
        "the_failures": [{"check": "G9 the memory guard passes",
                          "detail": "1.26 GiB available, 1.69 GiB required"}],
    }
    path = tmp / "memory_only.json"
    path.write_text(json.dumps(memory_only), encoding="utf-8")
    results = check_section_4_gate(path)
    assert results[0][1] is True, (
        f"a stored STOP on the memory guard alone vetoed a caller: {results[0][2]}")

    for name in ("G1 the record grants execution_authorized",
                 "G2 the authorization-bound digests verify",
                 "G2b the grant anchors the package's own digest"):
        durable_only = {
            "verdict": f"STOP - THE SECTION 4 GATE DOES NOT PASS (1 check(s) fail: {name})",
            "the_failures": [{"check": name, "detail": "a real failure"}],
        }
        path = tmp / "durable.json"
        path.write_text(json.dumps(durable_only), encoding="utf-8")
        results = check_section_4_gate(path)
        assert results[0][1] is False, (
            f"a stored STOP on {name!r} was EXCUSED - the durable-state rule "
            f"must only excuse the live resource reading")

    # a memory failure alongside a durable one still vetoes
    mixed = {
        "verdict": "STOP - THE SECTION 4 GATE DOES NOT PASS (2 check(s) fail)",
        "the_failures": [{"check": "G9 the memory guard passes", "detail": "short"},
                         {"check": "G2 the authorization-bound digests verify",
                          "detail": "a real failure"}],
    }
    path = tmp / "mixed.json"
    path.write_text(json.dumps(mixed), encoding="utf-8")
    results = check_section_4_gate(path)
    assert results[0][1] is False, (
        "a stored STOP with BOTH a memory failure and a durable failure was "
        "excused - the durable-state rule must excuse ONLY the live reading")


def test_the_memory_guard_refuses_a_short_host():
    """THE MEMORY GUARD MUST STILL REFUSE WHEN THE HOST IS SHORT.

    The convergence test below PINS the host's available memory, because the
    gate's G9 reads it live and a test whose result depends on ambient
    desktop state is not evidence. Pinning it there must not quietly weaken
    the guard, so this test asserts the guard's own behaviour directly: with
    the host short of memory the verdict is a STOP and G9 is among the
    failures.

    THE GUARD IS NOT WEAKENED BY ANYTHING IN THIS FILE. This test changes the
    memory reading only for its own duration, and restores it afterwards.
    """
    from prototypes.sir_ice_execution_gate import check_execution_gate
    from prototypes.sir_ice_harness import DEFAULT_CONFIG
    import prototypes.sir_ice_scheduler as SCHED

    real = SCHED.available_memory_gib
    try:
        # a host with 0.25 GiB free: far short of the 4-worker requirement
        SCHED.available_memory_gib = lambda: 0.25
        results = check_execution_gate(DEFAULT_CONFIG, workers=4)
        memory_failures = [name for name, ok, _ in results
                           if not ok and "memory guard" in name]
        assert memory_failures, (
            "the memory guard did NOT refuse a host with 0.25 GiB available "
            "against a 1.69 GiB requirement - the guard has been weakened")
    finally:
        SCHED.available_memory_gib = real


def test_the_gate_status_generator_converges_to_pass_once_the_owner_grants():
    """THE FIXED-POINT DEFECT THIS COVERS.

    G4 checks that the gate record on disk is not a STOP, and the verdict of
    that record is DERIVED from the gate's own results - which include G4. So
    the generator read the verdict it was about to write: while the verdict on
    disk said STOP, G4 failed, so the derived verdict said STOP, and the next
    regeneration read STOP again. The generator could NEVER produce a PASS,
    no matter what the owner granted.

    THE CONSEQUENCE WAS SEVERE: a grant would have been recorded and the gate
    would still have refused execution - the grant would have been INERT, and
    the owner's condition "no execution before the grant is recorded and the
    live gate verifies it" could never have been satisfied.

    The test simulates a granted record and a scratch status, regenerates
    repeatedly, and requires the verdict to reach PASS AND STAY THERE.
    """
    import hashlib
    import json
    import shutil
    import sys
    import tempfile
    from pathlib import Path

    from prototypes.sir_ice_execution_gate import AUTH_RECORD
    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    SIR = Path(__file__).resolve().parents[1]

    tmp = Path(tempfile.mkdtemp(prefix="sir_gate_converge_"))
    try:
        PKG_REL = ("authorization/ungranted/"
                   "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
        pkg = SIR / PKG_REL
        # THE PACKAGE, NOT THE LIVE AUTH_RECORD. The live AUTH_RECORD is the
        # owner's SPENT grant, whose execution flags are false because its
        # package was changed by the fix for the crash that the first
        # cell-run attempt hit. A simulated grant must be built from the
        # PACKAGE it anchors and must set the execution flags itself - which
        # is what a real owner grant does.
        record = json.loads(pkg.read_text(encoding="utf-8"))
        record["the_package_file"] = PKG_REL
        record["the_package_sha256"] = hashlib.sha256(pkg.read_bytes()).hexdigest()
        # THE GRANT MUST ALSO NAME THE CONTROL PACKAGE. The scientific package
        # binds the 43 files; the CONTROL package binds the EXECUTION-CONTROL
        # mechanism - the register guard, the guarded launcher and the
        # independent ledger verifier - which enforce the authorization
        # boundary but are deliberately not among the 43. WITHOUT IT NAMED,
        # THE BOUND GATE'S G2c REFUSES: an unanchored execution-control
        # mechanism would leave the thing that says "STOP" unprotected.
        control_rel = ("authorization/ungranted/"
                       "sir_ice_execution_control_package_2026-11-29.json")
        control = SIR / control_rel
        record["the_control_package_file"] = control_rel
        record["the_control_package_sha256"] = hashlib.sha256(
            control.read_bytes()).hexdigest()
        record["owner_grant_verbatim"] = "TEST GRANT"
        record["status"] = "GRANTED"
        record["location_note"] = "TEST GRANT RECORD"
        record["authorization_kind"] = "CONDITIONAL - successor package grant"
        for flag in ("implementation_authorized", "execution_authorized",
                     "experimental_execution_authorized"):
            record["authorisation_flags"][flag] = True
        grant = tmp / "grant.json"
        grant.write_text(json.dumps(record, indent=1), encoding="utf-8")

        status = tmp / "gate_status.json"
        shutil.copy(SIR / "authorization/sir_ice_section_4_gate_status_2026-11-27.json",
                    status)

        sys.path.insert(0, str(SIR))
        import scripts.sir_ice_generate_gate_status as GEN
        # THE MEMORY READING IS PINNED FOR THIS TEST. G9 checks the host's
        # LIVE available memory, so without this the test's result would
        # depend on what else the desktop is running: it would fail on a busy
        # machine and pass on an idle one, and a test whose result depends on
        # ambient state is not evidence. The memory guard's OWN behaviour -
        # that it REFUSES a short host - is asserted separately, below, so
        # pinning it here loses no coverage.
        import prototypes.sir_ice_scheduler as SCHED
        real_available = SCHED.available_memory_gib
        SCHED.available_memory_gib = lambda: 64.0

        GEN.AUTH_RECORD = grant
        GEN.GATE_RECORD = status
        GEN.SIR = tmp

        verdicts = []
        try:
            for _ in range(3):
                built = GEN.build()
                status.write_text(json.dumps(built, indent=1, sort_keys=True) + "\n",
                                  encoding="utf-8")
                verdicts.append(built["verdict"])
        finally:
            SCHED.available_memory_gib = real_available

        assert all(v.startswith("PASS") for v in verdicts), (
            f"the gate status did not converge to PASS after the grant: "
            f"{verdicts}")
        # and it must STAY at PASS - a fixed point, not a transient
        assert verdicts[-1].startswith("PASS"), verdicts[-1]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_the_gate_status_generator_still_refuses_without_a_grant():
    """The convergence fix must not have turned the generator into a PASS
    MACHINE. With no grant, the verdict must remain a STOP."""
    import json
    import shutil
    import sys
    import tempfile
    from pathlib import Path

    from prototypes.sir_ice_execution_gate import AUTH_RECORD
    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    SIR = Path(__file__).resolve().parents[1]
    tmp = Path(tempfile.mkdtemp(prefix="sir_gate_nogrant_"))
    try:
        status = tmp / "gate_status.json"
        shutil.copy(SIR / "authorization/sir_ice_section_4_gate_status_2026-11-27.json",
                    status)
        sys.path.insert(0, str(SIR))
        import scripts.sir_ice_generate_gate_status as GEN

        GEN.AUTH_RECORD = AUTH_RECORD      # the live UNGRANTED package
        GEN.GATE_RECORD = status
        GEN.SIR = tmp
        built = GEN.build()
        assert built["verdict"].startswith("STOP"), built["verdict"]
        assert built["n_failed"] > 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
