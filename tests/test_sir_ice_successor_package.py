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
    for rel in ("scripts/sir_ice_verify_cell_run.py",
                "scripts/sir_ice_execution_ledger.py",
                "tests/test_sir_ice_preflight_verifier.py",
                "tests/test_sir_ice_telemetry.py",
                "docs/SIR_ICE_PHASE_TELEMETRY_SPECIFICATION.md"):
        assert rel in resolved, (
            f"{rel} must be bound - it can otherwise change without moving "
            "the package's digest, and therefore without requiring a fresh "
            "grant")

    # THE LAUNCHER AND THE GUARD ARE CONTROL FILES, and they are anchored by
    # the CONTROL PACKAGE, which the grant names and the BOUND gate checks at
    # G2c. They are deliberately NOT in the scientific package - the owner
    # directed that it not be expanded with them - and that is asserted here
    # so the reasoning cannot be lost.
    for rel in ("scripts/sir_ice_guarded_launcher.py",
                "scripts/sir_ice_register_guard.py",
                "scripts/sir_ice_ledger_verify.py"):
        assert rel not in resolved, (
            f"{rel} is a CONTROL FILE and is anchored by the control package "
            f"at G2c. Binding it here would expand the scientific package "
            f"against the owner's explicit direction.")


def test_the_bound_set_has_not_shrunk():
    """THE BOUND SET MAY GROW, BUT IT MUST NOT SHRINK.

    A binding that is quietly removed is a hole opened without a decision
    being recorded. The count is asserted with a floor at the current size,
    so a removal is caught rather than discovered later.
    """
    resolved = _record().get("bindings_resolved") or {}
    assert len(resolved) >= 47, (
        f"the bound set has {len(resolved)} files; it must not shrink below "
        "47 without an explicit decision recorded in the register")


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


def _the_current_authorisation_record():
    """THE GRANT IF THERE IS ONE THAT NAMES THE LIVE PACKAGE, ELSE THE PACKAGE.

    The gate's verdict depends on WHICH record it is asked about, and the
    owner's grant is a SEPARATE record from the package it authorises. So a
    test that describes the gate's state must ask about the RIGHT record -
    and it must not encode a state that has legitimately changed.
    """
    package = SIR / ("authorization/ungranted/"
                     "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
    live = hashlib.sha256(package.read_bytes()).hexdigest()
    for grant in sorted((SIR / "authorization").glob("*grant*.json")):
        try:
            record = json.loads(grant.read_text(encoding="utf-8"))
        except Exception:
            continue
        if record.get("the_package_sha256") == live:
            return grant
    return package


def test_the_gate_status_agrees_with_the_live_gate():
    """THE DECISIVE END-TO-end PROPERTY, IN WHATEVER STATE THE
    AUTHORISATION IS IN.

    This test used to assert that the status is a STOP, because no grant
    existed. When the owner grants, that assertion becomes FALSE - and a
    test that encodes a state rather than a property stops testing anything
    the moment the state changes legitimately.

    THE PROPERTY IS THE RIGHT ONE: THE STORED STATUS MUST AGREE WITH THE
    LIVE GATE, asked about the CURRENT authorisation record. A stored
    verdict that disagrees with the live gate is a record that describes
    something that is no longer true - and the freeze's convergence
    assertion exists for exactly that.
    """
    from prototypes.sir_ice_execution_gate import check_execution_gate
    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    record = _the_current_authorisation_record()
    live = check_execution_gate(DEFAULT_CONFIG, auth=record, gate=GATE_RECORD)
    live_failed = [n for n, ok, _ in live if not ok]
    stored_failed = [c["check"] for c in status["the_checks"] if not c["pass"]]
    assert sorted(live_failed) == sorted(stored_failed), (
        f"the stored status and the live gate disagree. the live gate's "
        f"failures: {live_failed}; the stored ones: {stored_failed}. The "
        f"record asked about: {record.name}")


def test_the_gate_status_names_the_grant_absence_or_the_grant_presence():
    """A STOP MUST NAME WHY IT STOPS. A PASS MUST BE BACKED BY A GRANT.

    The test used to assert that the failures name the missing grant, which
    was true while no grant existed and became FALSE the moment the owner
    granted. The property is the right one: WHATEVER the state, the status
    must be honest about it - a STOP names the grant's absence, and a PASS
    is backed by a grant that names the live package.
    """
    status = json.loads(GATE_RECORD.read_text(encoding="utf-8"))
    failures = " ".join(f["check"] + " " + f["detail"]
                        for f in status["the_failures"])
    if status["the_failures"]:
        assert "STOP" in status["verdict"].upper()
        assert "execution_authorized" in failures, (
            "a STOP must name the grant's absence, so a reader knows what to "
            f"do about it. the failures: {status['the_failures']}")
    else:
        assert "PASS" in status["verdict"].upper()
        record = _the_current_authorisation_record()
        assert record.name != ("sir_integrated_cognitive_experiment_execution_"
                               "successor_2026-11-27.json"), (
            "the gate PASSES but the record it was asked about is the "
            "ungranted PACKAGE - a PASS with no grant behind it")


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


# ---------------------------------------------------------------------------
# THE LAUNCHER'S INTEGRITY, PROVED
# ---------------------------------------------------------------------------

def test_a_tampered_launcher_is_refused_by_the_bound_gate(tmp_path):
    """THE OWNER'S QUESTION, ANSWERED WITH A TEST.

    THE LAUNCHER IS NOT IN THE SCIENTIFIC PACKAGE, and that is correct: it is
    a CONTROL FILE, and the owner directed that the scientific package not be
    expanded with the control files. But leaving it unbound is only safe if
    its integrity is anchored SOMEWHERE - and it is, through the chain

        the grant -> the control package's digest -> the control files' digests

    with the check in the BOUND GATE at G2c. The worker consults that gate at
    its OWN boundary, so the refusal is enforced by the owner-anchored chain
    whatever the launcher itself does.

    THIS TEST PROVES THE CHAIN, by tampering with each link and showing the
    bound gate refuses. A test that only asserted "the launcher is not bound"
    would leave the owner's actual question - "is the guarded launcher's
    integrity assured?" - unanswered.
    """
    from prototypes.sir_ice_execution_gate import (
        check_the_control_package_is_anchored,
    )

    control_package = (SIR / "authorization" / "ungranted" /
                       "sir_ice_execution_control_package_2026-11-29.json")
    control_digest = hashlib.sha256(control_package.read_bytes()).hexdigest()

    # A GRANT-SHAPED RECORD: it claims execution, and it names the control
    # package and its digest. This is what a real grant looks like to G2c.
    def a_grant_record(named_control_digest: str,
                       named_control_file: str = None) -> Path:
        record = {
            "authorisation_flags": {"execution_authorized": True},
            "the_control_package_file": named_control_file or str(control_package),
            "the_control_package_sha256": named_control_digest,
        }
        path = tmp_path / "grant.json"
        path.write_text(json.dumps(record, indent=1), encoding="utf-8")
        return path

    # 1. THE HONEST CHAIN PASSES.
    ok = check_the_control_package_is_anchored(a_grant_record(control_digest))
    assert all(r[1] for r in ok), ok

    # 2. A TAMPERED LAUNCHER IS REFUSED. The control package is rebuilt with
    #    a DIFFERENT digest for the launcher - which is exactly what a
    #    modified launcher on disk would produce - and the grant still names
    #    the original control package. The chain breaks at the first link.
    tampered = json.loads(control_package.read_text(encoding="utf-8"))
    tampered["the_control_files_resolved"]["scripts/sir_ice_guarded_launcher.py"] = "0" * 64
    tampered_file = tmp_path / "tampered_control_package.json"
    tampered_file.write_text(json.dumps(tampered, indent=1), encoding="utf-8")
    broken = check_the_control_package_is_anchored(
        a_grant_record(control_digest, str(tampered_file)))
    assert not all(r[1] for r in broken), (
        "a control package that does not match the grant's digest was ACCEPTED")
    assert "not what the grant anchored" in broken[0][2], broken[0][2]

    # 3. AND THE SECOND LINK IS CHECKED TOO: the control files' digests are
    #    compared against the files ON DISK. Here the grant names the
    #    tampered package (so the first link passes) and the second link must
    #    refuse, because the package's launcher digest does not match the
    #    launcher on disk. THIS IS THE CASE THAT CATCHES A LAUNCHER MODIFIED
    #    ON DISK.
    tampered_digest = hashlib.sha256(tampered_file.read_bytes()).hexdigest()
    refused = check_the_control_package_is_anchored(
        a_grant_record(tampered_digest, str(tampered_file)))
    assert not all(r[1] for r in refused), (
        "a control package whose launcher digest does not match the launcher "
        "on disk was ACCEPTED")
    assert "control files are not what the control package bound" in refused[0][2], \
        refused[0][2]
    assert "scripts/sir_ice_guarded_launcher.py" in refused[0][2], refused[0][2]
