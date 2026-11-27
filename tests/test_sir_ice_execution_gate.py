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
        "authorisation_flags": {"experimental_execution_authorized": False},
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
        "authorisation_flags": {"experimental_execution_authorized": True},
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
        "authorisation_flags": {"experimental_execution_authorized": True},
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
    results = gate.check_working_tree_clean()
    # this repository carries the quarantine record and the scratch probes, so
    # the live tree IS dirty; the check must therefore report a refusal.
    assert not all(ok for _, ok, _ in results)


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
    reachable from the live results tree."""
    live = SIR / "results" / "sir_ice_runs"
    assert not live.exists(), "the unauthorized cell-runs are still in the live tree"
    quarantine = SIR / "results" / "sir_ice_runs_QUARANTINE_UNAUTHORIZED_2026-11-27"
    assert quarantine.exists()
    record = json.loads((quarantine / "QUARANTINE_RECORD.json").read_text(encoding="utf-8"))
    assert record["n_cell_runs"] == 6
    assert record["severity"].startswith("HIGH")
    assert len(list(quarantine.glob("*/C*/cell_run.json"))) == 6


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
