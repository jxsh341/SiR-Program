"""Tests for the FRESH successor authorization package and the gate's binding.

    pytest tests/test_sir_ice_successor_package.py

WHAT IS TESTED, AND WHY EACH TEST EXISTS:

  * the package GRANTS NOTHING. Every execution flag is false and the status
    says so. This is the single most important property of the whole
    milestone: the package is a package, not a grant, and the gate must
    refuse execution against it.
  * the package is INTERNALLY CONSISTENT. The 2026-11-26 record was refused
    for exactly this failure - its location_note said it granted no authority
    while its status said GRANTED - and the new record must not repeat it.
  * EVERY BOUND DIGEST VERIFIES against the live file, and there are no
    unresolved bindings. A binding that resolves to a file which has since
    changed is a refusal, never a rebind.
  * the gate is BOUND TO THE FRESH PACKAGE, and the old record is preserved
    unmodified beside it. The old grant must not be extended or rebound.
  * the gate status is GENERATED from the live gate, never hand-written, and
    its verdict is DERIVED: PASS only if every check passes.
  * the WORKER refuses against the ungranted package and creates nothing.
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

from prototypes.sir_ice_execution_gate import (  # noqa: E402
    AUTH_RECORD, GATE_RECORD, _resolve_binding_path, check_bound_digests,
    check_execution_gate, check_working_tree_clean, gate_failures,
)
from prototypes.sir_ice_harness import DEFAULT_CONFIG  # noqa: E402

OLD_RECORD = (SIR / "authorization/ungranted/"
              "sir_integrated_cognitive_experiment_execution_2026-11-26.json")


def _record():
    return json.loads(AUTH_RECORD.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# The package grants nothing
# ---------------------------------------------------------------------------

def test_the_gate_is_bound_to_the_successor_package():
    assert AUTH_RECORD.name.endswith("successor_2026-11-27.json")
    assert AUTH_RECORD.exists()


def test_no_execution_flag_is_true():
    """The package is a PACKAGE. Every execution permission is false until
    the owner grants it."""
    flags = _record()["authorisation_flags"]
    for flag in ("implementation_authorized", "execution_authorized",
                 "experimental_execution_authorized", "experiment_execution_authorized",
                 "learning_run_authorized", "training_authorized"):
        assert flags.get(flag) is False, f"{flag} must not be true"


def test_the_status_says_it_is_not_authorized():
    status = str(_record()["status"]).upper()
    assert "AWAITING" in status
    assert "NOT AUTHORIZED" in status
    assert "GRANTED" not in status.replace("NOT AUTHORIZED", "")


def test_the_authorization_kind_says_it_is_not_yet_granted():
    kind = str(_record()["authorization_kind"]).upper()
    assert "NOT YET GRANTED" in kind


def test_the_owner_grant_verbatim_is_absent():
    """A package awaiting approval carries no grant text. If a grant is
    transcribed into the package, the package becomes the grant and the
    owner's own act is bypassed."""
    assert _record().get("owner_grant_verbatim") is None
    assert _record().get("approved_at") is None
    assert _record().get("approved_by") is None


def test_the_never_true_flags_are_all_false():
    flags = _record()["authorisation_flags"]
    for flag in ("als_modification_authorized", "icarus_modification_authorized",
                 "frozen_slic_change_authorized", "production_change_authorized",
                 "inference_semantics_change_authorized",
                 "preregistered_endpoint_change_authorized", "rescoring_authorized",
                 "successor_experiment_authorized", "calibration_probe_authorized",
                 "evaluation_answer_key_access_authorized"):
        assert flags.get(flag) is False, f"{flag} must never be true"


# ---------------------------------------------------------------------------
# The record is internally consistent
# ---------------------------------------------------------------------------

def test_the_record_does_not_contradict_itself():
    """The failure that refused the 2026-11-26 record: a location_note that
    says it grants no authority, with a status that says GRANTED."""
    record = _record()
    note = str(record.get("location_note", ""))
    status = str(record.get("status", "")).upper()
    assert not ("grants no authority" in note and "GRANTED" in status)
    # and the note does say it grants no authority
    assert "grants no authority" in note


def test_the_gate_reports_the_record_as_consistent():
    results = check_execution_gate(DEFAULT_CONFIG, auth=AUTH_RECORD,
                                   gate=GATE_RECORD, include_memory=False)
    consistency = [r for r in results if "internally consistent" in r[0]]
    assert consistency, "the gate must have an internal-consistency check"
    assert consistency[0][1] is True, consistency[0][2]


# ---------------------------------------------------------------------------
# The bindings verify
# ---------------------------------------------------------------------------

def test_every_bound_digest_verifies_against_the_live_file():
    results = check_bound_digests(AUTH_RECORD)
    failing = [r for r in results if not r[1]]
    assert not failing, failing


def test_there_are_no_unresolved_bindings():
    assert _record().get("bindings_unresolved") == {}


def test_the_package_binds_a_meaningful_number_of_files():
    resolved = _record().get("bindings_resolved") or {}
    assert len(resolved) >= 30


def test_the_amendment_and_the_implementation_are_bound():
    """The files the successor design depends on must be IN the package."""
    resolved = _record().get("bindings_resolved") or {}
    for rel in ("SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_2.md",
                "prototypes/sir_ice_harness.py",
                "prototypes/sir_ice_analyser.py",
                "prototypes/sir_ice_execution_gate.py",
                "prototypes/sir_ice_worker.py",
                "tests/test_sir_ice_amendment_2.py"):
        assert rel in resolved, f"{rel} must be bound"


def test_the_execution_machinery_and_the_instruments_own_tests_are_bound():
    """THE DECISIVE FILES MUST BE BOUND. This is a regression guard.

    Each of these could previously change WITHOUT moving the package's digest,
    which meant the change would not require a fresh grant - and that is the
    whole point of the binding. They are asserted here so the gap cannot
    reopen silently, which is the only way a gap like this stays closed.

      * THE GUARDED LAUNCHER - it EXECUTES and RECORDS. A launcher that is
        not bound is a launcher whose digest can change without moving the
        package's digest, so a modified launcher could seal differently, run
        differently, or record differently, all under a grant that names a
        package the modification never touched. It is bound NOW, so G2 - which
        is itself bound, and which the worker consults at its own boundary -
        refuses a tampered launcher at the worker's boundary. The refusal does
        not depend on the launcher being honest.

      * THE REGISTER GUARD - it takes the seal.

      * THE ACCEPTANCE INSTRUMENT'S OWN MUTATION TEST - it is the proof that
        the verifier can FAIL. An instrument whose failure behaviour is
        unbound is an instrument whose failure behaviour can be changed after
        a grant without the gate noticing. D65 recorded this gap explicitly
        and left it open.

      * THE TELEMETRY'S ACCEPTANCE TEST - the proof that the collector does
        not change the evidence.

      * THE TELEMETRY'S SPECIFICATION - a specification that can be rewritten
        after a grant is a description of the implementation rather than a
        constraint on it.
    """
    resolved = _record().get("bindings_resolved") or {}
    for rel in ("scripts/sir_ice_guarded_launcher.py",
                "scripts/sir_ice_register_guard.py",
                "scripts/sir_ice_verify_cell_run.py",
                "tests/test_sir_ice_preflight_verifier.py",
                "tests/test_sir_ice_telemetry.py",
                "docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md"):
        assert rel in resolved, (
            f"{rel} must be bound - it can otherwise change without moving "
            "the package's digest, and therefore without requiring a fresh "
            "grant")


def test_the_bound_set_has_not_shrunk():
    """THE BOUND SET MAY GROW, BUT IT MUST NOT SHRINK.

    A binding that is quietly removed is a hole opened without a decision
    being recorded. The count is asserted with a floor at the current size,
    so a removal is caught rather than discovered later.
    """
    resolved = _record().get("bindings_resolved") or {}
    assert len(resolved) >= 48, (
        f"the bound set has {len(resolved)} files; it must not shrink below "
        "48 without an explicit decision recorded in the register")


def test_the_changed_digests_are_recorded_as_changed():
    """The owner's standing rule: a changed authorization-bound digest means
    STOP and needs a FRESH grant. The package must SAY which digests
    changed."""
    changed = _record()["the_digests_that_changed_since_the_2026_11_26_grant"]
    assert changed["changed"], "the changed digests must be recorded"
    assert "prototypes/sir_ice_harness.py" in changed["changed"]
    assert changed["added"], "the newly bound files must be recorded"
    assert "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_2.md" in changed["added"]


def test_the_old_record_is_preserved_and_unmodified():
    """The 2026-11-26 grant must not be extended, rebound or rewritten. It
    stays on disk as the record of that grant and of the incident."""
    assert OLD_RECORD.exists()
    old = json.loads(OLD_RECORD.read_text(encoding="utf-8"))
    # its own self-contradiction is preserved as-is: the gate refused it for
    # that reason and the record is the evidence of that
    assert old["status"].upper().startswith("GRANTED")
    assert "grants no authority" in old["location_note"]
    # and it is NOT the record the gate is bound to
    assert OLD_RECORD != AUTH_RECORD


# ---------------------------------------------------------------------------
# The gate status is generated, and its verdict is derived
# ---------------------------------------------------------------------------

def test_the_gate_status_is_generated_not_hand_written():
    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    assert status.get("generated_by") == "scripts/sir_ice_generate_gate_status.py"
    assert "the_verdict_is_generated" in status


def test_the_gate_status_records_every_check():
    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    assert status["n_checks"] == len(status["the_checks"])
    assert status["n_checks"] >= 15


def test_the_gate_status_verdict_is_derived_from_the_checks():
    """PASS only if every check passes. While the package is ungranted, the
    verdict MUST be a STOP, and the record must name the failing checks."""
    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    failed = [c for c in status["the_checks"] if not c["pass"]]
    verdict = status["verdict"].upper()
    if failed:
        assert "STOP" in verdict
    else:
        assert "PASS" in verdict
        assert "STOP" not in verdict


def test_the_gate_status_stops_while_the_package_is_ungranted():
    """The decisive end-to-end property: the ungranted package means the
    gate refuses."""
    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    assert "STOP" in status["verdict"].upper()


def test_the_gate_status_names_the_missing_grant():
    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    failures = " ".join(f["check"] + " " + f["detail"]
                        for f in status["the_failures"])
    assert "execution_authorized" in failures


# ---------------------------------------------------------------------------
# The gate refuses, at the worker boundary
# ---------------------------------------------------------------------------

def test_the_gate_refuses_against_the_ungranted_package():
    results = check_execution_gate(DEFAULT_CONFIG, auth=AUTH_RECORD,
                                   gate=GATE_RECORD, include_memory=False)
    failures = gate_failures(results)
    assert failures, "the gate must refuse an ungranted package"
    joined = " ".join(failures)
    assert "execution_authorized" in joined


def test_the_working_tree_is_clean():
    """G3. The package's digests are only meaningful against a clean tree."""
    results = check_working_tree_clean()
    assert results[0][1] is True, results[0][2]


def test_the_worker_refuses_and_creates_nothing():
    """THE WORKER IS THE PROCESS THAT ACTUALLY RUNS A CELL-RUN. It must
    refuse against the ungranted package, exit non-zero, and create no
    output at all."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        outdir = Path(tmp) / "probe" / "C3_seed00_restart0"
        proc = subprocess.run(
            [sys.executable, "prototypes/sir_ice_worker.py",
             "--cell", "C3", "--seed", "0", "--restart", "0",
             "--outdir", str(outdir),
             "--grant", str(AUTH_RECORD), "--real"],
            capture_output=True, text=True, cwd=str(SIR))
        assert proc.returncode != 0, "the worker must exit non-zero on a refusal"
        assert "REFUSED" in proc.stdout
        assert not outdir.exists(), "a refused cell-run must create nothing"
        assert not list(outdir.parent.iterdir()) if outdir.parent.exists() else True
