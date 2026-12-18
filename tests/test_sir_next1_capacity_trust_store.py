"""THE C14 FOCUSED REGRESSION TESTS FOR THE PROTECTED TRUST STORE.

**THE DEFECT THESE TESTS PIN:**

> The anchor and the ledger shared the same storage location. If the ENTIRE
> ledger directory was deleted, both the ledger and its anchor disappeared.
> The verifier then saw an empty ledger with no anchor and accepted it as a
> first invocation.

**THE FIX:** THE ANCHOR IS AN APPEND-ONLY, HASH-CHAINED JOURNAL IN A
SEPARATELY PROVISIONED, PERMISSION-PROTECTED TRUST STORE **OUTSIDE THE LEDGER
DIRECTORY AND OUTSIDE THE REPOSITORY**, AND **THE STORE IS NEVER CREATED BY
THE RUNTIME**, SO **A MISSING STORE IS A REFUSAL, NEVER A FRESH ALLOWANCE.**

**EVERY TEST HERE RUNS NO WORKLOAD, CREATES NO WORKER, SUBMITS NO TASK,
CONSUMES NO NEXT-1 UNIT AND TOUCHES NEITHER SUBSTRATE.**
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parent.parent
for the_dir in (SIR, SIR / "scripts"):
    if str(the_dir) not in sys.path:
        sys.path.insert(0, str(the_dir))

import sir_next1_capacity_enforcement as enf  # noqa: E402

THE_DIGEST = "a" * 64
THE_OTHER_DIGEST = "b" * 64


@pytest.fixture()
def the_store(tmp_path):
    """A PROVISIONED PROTECTED TRUST STORE IN A TEMPORARY DIRECTORY."""
    the_root = tmp_path / "the_protected_store"
    the_result = enf.the_provision_trust_store(the_root)
    assert the_result["the_provisioned"] is True, the_result
    assert the_result["the_identity"], the_result
    return the_root


@pytest.fixture()
def the_ledger(tmp_path):
    """A LEDGER BESIDE AN OUTPUT ROOT, IN ITS OWN DIRECTORY."""
    the_ledger_dir = tmp_path / "the_output_execution_ledger"
    the_ledger_dir.mkdir(parents=True)
    return the_ledger_dir / f"the_execution_ledger_{THE_DIGEST}.jsonl"


def the_spend(the_ledger, the_store, the_count=3, the_digest=THE_DIGEST):
    """SPEND `the_count` EXECUTIONS THROUGH THE REAL LEDGER PATH."""
    for the_index in range(the_count):
        enf.the_ledger_append(the_ledger, {
            "the_kind": "the_execution_reserved",
            "the_execution_id": f"01-{the_index:03d}",
            "the_index": the_index,
        }, the_store, the_digest)


# ==========================================================================
# THE WHOLE-LEDGER-DIRECTORY DELETION CASE — THE DEFECT ITSELF
# ==========================================================================
def test_deleting_the_whole_ledger_directory_is_detected(the_store, the_ledger):
    """**THE DEFECT: DELETING THE ENTIRE LEDGER DIRECTORY MUST BE DETECTED.**

    **BEFORE THE FIX, THE ANCHOR LIVED IN THAT DIRECTORY, SO DELETING IT
    DELETED BOTH, AND THE VERIFIER ACCEPTED THE EMPTY LEDGER AS A FIRST
    INVOCATION.** NOW THE ANCHOR IS IN THE PROTECTED STORE, SO THE STORE
    STILL RECORDS THE SPEND, AND THE VERIFIER REFUSES.
    """
    the_spend(the_ledger, the_store, the_count=3)
    # **THE VERIFIER ACCEPTS THE STATE BEFORE THE DELETION.**
    the_before = enf.the_ledger_verify(the_ledger, the_store, THE_DIGEST)
    assert the_before["the_intact"] is True, the_before
    assert the_before["the_verifiable"] is True, the_before
    assert the_before["the_spent"] == 3, the_before

    # **THE DELETION.** THE WHOLE DIRECTORY GOES, NOT JUST A FILE.
    shutil.rmtree(the_ledger.parent)
    assert not the_ledger.parent.exists()

    # **THE VERIFIER MUST REFUSE.** IT MUST NOT ACCEPT THE EMPTY LEDGER AS A
    # FIRST INVOCATION.
    the_after = enf.the_ledger_verify(the_ledger, the_store, THE_DIGEST)
    assert the_after["the_intact"] is False, the_after
    assert the_after["the_verifiable"] is False, the_after
    assert "anchor" in the_after["the_reason"].lower(), the_after
    # **AND THE PROTECTED ANCHOR STILL RECORDS THE SPEND.** THE EVIDENCE
    # SURVIVED THE DELETION OF THE LEDGER DIRECTORY.
    the_anchor = enf.the_anchor_read(the_store, THE_DIGEST)
    assert the_anchor is not None
    assert the_anchor["the_spent"] == 3, the_anchor


def test_the_spend_is_counted_from_the_protected_anchor_not_the_ledger(
        the_store, the_ledger):
    """**THE ALLOWANCE IS COUNTED FROM THE PROTECTED SIDE.**

    **THE LEDGER IS THE DELETABLE SIDE AND THE ANCHOR IS THE PROTECTED SIDE,
    SO THE SPEND THAT THE GATE ACTS ON MUST COME FROM THE ANCHOR.**
    """
    the_spend(the_ledger, the_store, the_count=5)
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_spent_executions"] == 5, the_state
    assert the_state["the_remaining"] == 16, the_state
    assert the_state["the_exhausted"] is False, the_state

    # **NOW THE LEDGER DIRECTORY IS DELETED.** THE SPEND MUST STILL BE FIVE,
    # **NOT ZERO**, BECAUSE THE ALLOWANCE IS COUNTED FROM THE PROTECTED
    # ANCHOR. **THIS IS WHAT PREVENTS A DELETION FROM RESTORING A FULL
    # ALLOWANCE.**
    shutil.rmtree(the_ledger.parent)
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_spent_executions"] == 5, the_state
    assert the_state["the_remaining"] == 16, the_state
    # **AND THE STATE IS UNVERIFIABLE, SO THE GATE REFUSES IT RATHER THAN
    # ACTING ON IT.**
    assert the_state["the_verifiable"] is False, the_state


def test_deleting_the_ledger_directory_does_not_reset_the_allowance(
        the_store, the_ledger):
    """**A DELETION MUST NOT RESET THE ALLOWANCE TO TWENTY-ONE.**"""
    the_spend(the_ledger, the_store, the_count=21)
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_exhausted"] is True, the_state
    assert the_state["the_remaining"] == 0, the_state

    shutil.rmtree(the_ledger.parent)
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_spent_executions"] == 21, the_state
    assert the_state["the_remaining"] == 0, the_state
    assert the_state["the_exhausted"] is True, the_state


# ==========================================================================
# THE ANCHOR LIVES OUTSIDE THE LEDGER DIRECTORY
# ==========================================================================
def test_the_anchor_lives_outside_the_ledger_directory(the_store, the_ledger):
    """**THE ANCHOR MUST NOT LIVE BESIDE THE LEDGER.**"""
    the_spend(the_ledger, the_store, the_count=1)
    the_journal = enf.the_trust_journal_path(the_store)
    assert the_journal.exists()
    # **THE JOURNAL IS NOT INSIDE THE LEDGER DIRECTORY.**
    assert the_journal.parent != the_ledger.parent
    assert the_store not in the_ledger.parent.parents
    assert the_store != the_ledger.parent
    # **AND THE ANCHOR IS DERIVED FROM THE PROTECTED JOURNAL, NOT FROM A
    # SIBLING FILE OF THE LEDGER.**
    the_siblings = list(the_ledger.parent.glob("*"))
    assert the_ledger in the_siblings
    assert not any(the_name.name.endswith(".anchor.json")
                   for the_name in the_siblings), the_siblings


def test_the_store_is_outside_the_repository_and_the_output_tree(
        the_store, the_ledger):
    """**THE PROTECTED STORE IS OUTSIDE THE REPOSITORY AND THE OUTPUT TREE.**

    **THE OUTPUT TREE IS DELETABLE ENGINEERING OUTPUT, SO THE ACCOUNTING
    EVIDENCE MUST NOT LIVE IN IT.**
    """
    assert SIR.resolve() not in the_store.resolve().parents
    assert the_store.resolve() != SIR.resolve()
    assert the_ledger.parent.resolve() not in the_store.resolve().parents


# ==========================================================================
# EXPLICIT INITIALIZATION: A MISSING STORE IS A REFUSAL, NOT A FRESH ALLOWANCE
# ==========================================================================
def test_a_missing_store_is_refused_not_a_fresh_allowance(tmp_path, the_ledger):
    """**AN UNPROVISIONED STORE MUST REFUSE THE RUN.**

    **THIS IS THE INITIALIZATION REQUIREMENT.** IF A MISSING STORE WERE
    ACCEPTED AS A FIRST INVOCATION, THEN DELETING THE STORE WOULD SILENTLY
    RESTORE A FULL ALLOWANCE — EXACTLY THE CONFUSION THE STORE EXISTS TO
    REMOVE.
    """
    the_absent = tmp_path / "the_absent_store"
    # **THE WRITE REFUSED BECAUSE THE STORE WAS NEVER PROVISIONED.**
    with pytest.raises(enf.the_LedgerUnverifiable):
        the_spend(the_ledger, the_absent, the_count=1)
    assert not enf.the_trust_root_path(the_absent).exists()

    the_verify = enf.the_ledger_verify(the_ledger, the_absent, THE_DIGEST)
    assert the_verify["the_intact"] is False, the_verify
    assert the_verify["the_verifiable"] is False, the_verify
    assert "not provisioned" in the_verify["the_reason"].lower(), the_verify


def test_the_runtime_never_creates_the_store(tmp_path, the_ledger):
    """**NO RUNTIME CALL CREATES THE PROTECTED STORE.**

    **THE STORE IS CREATED ONLY BY `the_provision_trust_store`, WHICH IS A
    DELIBERATE, SEPARATE ACT.** A LEDGER APPEND AGAINST AN ABSENT STORE MUST
    NOT BRING IT INTO EXISTENCE.
    """
    the_absent = tmp_path / "the_absent_store"
    with pytest.raises(enf.the_LedgerUnverifiable):
        enf.the_ledger_append(the_ledger, {
            "the_kind": "the_execution_reserved",
            "the_execution_id": "01-000",
        }, the_absent, THE_DIGEST)
    assert not the_absent.exists()


def test_provisioning_is_refused_over_an_existing_store(the_store):
    """**A RE-PROVISION IS A DELIBERATE ACT THAT MUST NOT HAPPEN BY
    ACCIDENT.**"""
    the_before = enf.the_trust_root_identity(the_store)[0]
    the_result = enf.the_provision_trust_store(the_store)
    assert the_result["the_provisioned"] is False, the_result
    assert "already provisioned" in the_result["the_reason"].lower(), the_result
    # **AND THE IDENTITY IS UNCHANGED.**
    assert enf.the_trust_root_identity(the_store)[0] == the_before


def test_a_deleted_and_reprovisioned_store_gets_a_different_identity(the_store):
    """**THE IDENTITY IS WHAT MAKES A RE-PROVISION DETECTABLE.**

    **A STORE THAT IS DELETED AND RE-PROVISIONED GETS A DIFFERENT IDENTITY,
    SO AN AUTHORITY THAT NAMED THE OLD ONE IS INVALIDATED RATHER THAN
    SILENTLY REGAINING A FRESH ALLOWANCE.**
    """
    the_before = enf.the_trust_root_identity(the_store)[0]
    shutil.rmtree(the_store)
    the_result = enf.the_provision_trust_store(the_store)
    assert the_result["the_provisioned"] is True, the_result
    the_after = enf.the_trust_root_identity(the_store)[0]
    assert the_after != the_before


# ==========================================================================
# THE PROTECTED STORE's OWN INTEGRITY
# ==========================================================================
def test_truncating_the_protected_journal_is_detected(the_store, the_ledger):
    """**A SUFFIX TRUNCATION OF THE PROTECTED JOURNAL IS DETECTED.**

    **A HASH CHAIN ALONE CANNOT DETECT IT, BECAUSE A PREFIX OF A VALID CHAIN
    IS A VALID CHAIN.** THE STORE's STATE RECORD WITNESSES THE JOURNAL's
    EXACT LENGTH AND HEAD, AND THAT IS WHAT DETECTS IT.
    """
    the_spend(the_ledger, the_store, the_count=4)
    assert enf.the_trust_store_verify(the_store)["the_intact"] is True

    the_journal = enf.the_trust_journal_path(the_store)
    the_lines = the_journal.read_text(encoding="utf-8").splitlines()
    the_journal.write_text("\n".join(the_lines[:-2]) + "\n", encoding="utf-8")

    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is False, the_verify
    assert "truncated" in the_verify["the_reason"].lower(), the_verify


def test_altering_the_protected_journal_is_detected(the_store, the_ledger):
    """**AN ALTERED PROTECTED JOURNAL IS DETECTED.**"""
    the_spend(the_ledger, the_store, the_count=3)
    the_journal = enf.the_trust_journal_path(the_store)
    the_lines = the_journal.read_text(encoding="utf-8").splitlines()
    the_entry = json.loads(the_lines[1])
    the_entry["the_spent"] = 999
    the_lines[1] = json.dumps(the_entry, sort_keys=True, separators=(",", ":"))
    the_journal.write_text("\n".join(the_lines) + "\n", encoding="utf-8")
    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is False, the_verify
    assert "altered" in the_verify["the_reason"].lower(), the_verify


def test_deleting_the_protected_state_is_detected(the_store, the_ledger):
    """**A MISSING STATE RECORD IS DETECTED.**"""
    the_spend(the_ledger, the_store, the_count=2)
    enf.the_trust_state_path(the_store).unlink()
    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is False, the_verify


def test_altering_the_protected_root_record_is_detected(the_store):
    """**AN ALTERED ROOT RECORD INVALIDATES THE STORE's IDENTITY.**"""
    the_before = enf.the_trust_root_identity(the_store)[0]
    the_root_path = enf.the_trust_root_path(the_store)
    the_record = json.loads(the_root_path.read_text(encoding="utf-8"))
    the_record["the_store_instance_id"] = "f" * 64
    the_root_path.write_text(json.dumps(the_record), encoding="utf-8")
    the_after, the_error = enf.the_trust_root_identity(the_store)
    assert the_after == ""
    assert "altered" in the_error.lower(), the_error
    assert the_before != ""


# ==========================================================================
# THE ANCHOR IS BOUND TO ITS LEDGER
# ==========================================================================
def test_the_anchor_is_bound_to_its_ledger(the_store, tmp_path):
    """**AN ANCHOR WRITTEN FOR ONE LEDGER CANNOT VOUCH FOR ANOTHER.**"""
    the_ledger = tmp_path / "the_output_execution_ledger" / "the_ledger.jsonl"
    the_other = tmp_path / "the_other_execution_ledger" / "the_ledger.jsonl"
    the_spend(the_ledger, the_store, the_count=2)
    # **THE SAME AUTHORITY DIGEST, A DIFFERENT LEDGER PATH.**
    the_verify = enf.the_ledger_verify(the_other, the_store, THE_DIGEST)
    assert the_verify["the_intact"] is False, the_verify
    assert "bound to the ledger" in the_verify["the_reason"], the_verify


def test_each_authority_has_its_own_allowance(the_store, tmp_path):
    """**A RENEWED AUTHORITY GETS ITS OWN ALLOWANCE.**"""
    the_first = tmp_path / "the_first" / "the_ledger.jsonl"
    the_second = tmp_path / "the_second" / "the_ledger.jsonl"
    the_spend(the_first, the_store, the_count=3, the_digest=THE_DIGEST)
    the_spend(the_second, the_store, the_count=1, the_digest=THE_OTHER_DIGEST)
    the_first_state = enf.the_ledger_state(the_first, 21, the_store,
                                            THE_DIGEST)
    the_second_state = enf.the_ledger_state(the_second, 21, the_store,
                                             THE_OTHER_DIGEST)
    assert the_first_state["the_spent_executions"] == 3, the_first_state
    assert the_second_state["the_spent_executions"] == 1, the_second_state


# ==========================================================================
# THE CROSS-PROCESS LOCK STILL WORKS, AND IT LIVES IN THE PROTECTED STORE
# ==========================================================================
def test_two_processes_cannot_write_the_ledger_at_once(the_store, the_ledger):
    """**THE CROSS-PROCESS LOCK SURVIVES THE MOVE INTO THE PROTECTED STORE.**"""
    the_spend(the_ledger, the_store, the_count=1)
    with enf.the_TrustStoreLock(the_store):
        the_child = subprocess.run(
            [sys.executable, "-c",
             "import sys\n"
             f"sys.path.insert(0, {str(SIR / 'scripts')!r})\n"
             "import sir_next1_capacity_enforcement as enf\n"
             "from pathlib import Path\n"
             f"the_store = Path({str(the_store)!r})\n"
             f"the_ledger = Path({str(the_ledger)!r})\n"
             "try:\n"
             "    enf.the_ledger_append(the_ledger, "
             "{'the_kind': 'the_execution_reserved',"
             " 'the_execution_id': '01-999'}, the_store, 'a' * 64)\n"
             "    print('WROTE')\n"
             "except Exception as the_error:\n"
             "    print('REFUSED', type(the_error).__name__)\n"],
            capture_output=True, text=True, timeout=60)
    the_output = the_child.stdout.strip()
    assert "REFUSED" in the_output, (
        f"the second writer was not refused; it said {the_output!r}. "
        f"stderr: {the_child.stderr[-500:]!r}")
    assert enf.the_ledger_spent_count(the_ledger) == 1


def test_the_lock_lives_in_the_protected_store(the_store, the_ledger):
    """**THE LOCK MUST NOT LIVE BESIDE THE DELETABLE LEDGER.**

    **A LOCK BESIDE A DELETABLE LEDGER IS A LOCK THAT A DELETION RELEASES.**
    """
    the_lock = enf.the_trust_lock_path(the_store)
    assert the_lock.parent == the_store
    assert the_lock.parent != the_ledger.parent


# ==========================================================================
# THE PROTECTION IS APPLIED AND RECORDED
# ==========================================================================
def test_the_store_is_permission_protected(the_store):
    """**THE PROTECTION IS APPLIED AND RECORDED, NOT ASSUMED.**"""
    the_state = enf.the_trust_state_read(the_store)
    assert the_state["the_intact"] is True, the_state
    the_protection = the_state["the_record"].get("the_protection", {})
    assert the_protection.get("the_applied") is True, the_protection
    assert the_protection.get("the_method"), the_protection


def test_the_provisioning_creates_no_output_root_and_no_workload(tmp_path):
    """**PROVISIONING IS NOT A WORKLOAD, NOT AN OUTPUT ROOT AND NOT A
    SUBSTRATE CHANGE.**"""
    the_root = tmp_path / "the_store"
    the_before = sorted(the_name.name for the_name in tmp_path.iterdir())
    the_result = enf.the_provision_trust_store(the_root)
    assert the_result["the_provisioned"] is True, the_result
    # **ONLY THE STORE DIRECTORY WAS CREATED.**
    the_after = sorted(the_name.name for the_name in tmp_path.iterdir())
    assert the_after == sorted(the_before + ["the_store"]), the_after
    # **AND THE STORE CONTAINS NO LEDGER, NO OUTPUT AND NO WORKLOAD.**
    the_contents = sorted(the_name.name for the_name in the_root.iterdir())
    assert the_contents == [
        "the_anchor_journal.jsonl", "the_trust_root.json",
        "the_trust_state.json"], the_contents


# ==========================================================================
# THE ENVIRONMENT VARIABLE RESOLUTION
# ==========================================================================
def test_the_store_is_resolved_from_the_environment(tmp_path, monkeypatch):
    """**THE STORE's LOCATION IS EXPLICITLY CONFIGURABLE AND
    ENVIRONMENT-RESOLVED.**"""
    the_configured = tmp_path / "the_configured_store"
    monkeypatch.setenv("SIR_NEXT1_CAPACITY_TRUST_STORE", str(the_configured))
    assert enf.the_trust_store_root() == the_configured.resolve()
