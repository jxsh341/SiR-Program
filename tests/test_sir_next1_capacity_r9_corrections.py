"""THE R9 FOCUSED REGRESSION TESTS FOR THE THREE TRUST-BOUNDARY DEFECTS.

**EVERY TEST HERE RUNS NO WORKLOAD, CREATES NO WORKER, SUBMITS NO TASK,
CONSUMES NO NEXT-1 UNIT AND TOUCHES NEITHER SUBSTRATE.**

**THE THREE DEFECTS, AND THE TEST THAT PINS EACH.** THE FIRST TWO WERE FOUND
BY THE OWNER's INDEPENDENT INSPECTION OF THE PINNED IMPLEMENTATION; THE THIRD
WAS EXPOSED BY CORRECTING THE SECOND:

| Defect | The test |
|---|---|
| 1. A missing journal can be silently recreated during an append, resetting the recorded length and erasing the previous spend | `test_a_deleted_journal_is_refused_on_append`, `test_a_deleted_journal_does_not_reset_the_recorded_spend`, `test_a_deleted_journal_fails_full_verification` |
| 2. Provisioning does not fail if permission protection fails | `test_provisioning_aborts_when_the_protection_cannot_be_applied`, `test_a_failed_provisioning_leaves_no_store_behind` |
| 3. The anchor write drops the `the_protection` record, so runtime enforcement of the recorded protection requirement is impossible | `test_the_protection_record_survives_an_anchor_write`, `test_the_verifier_refuses_a_store_whose_recorded_protection_failed`, `test_the_verifier_refuses_a_store_with_no_protection_record` |
| 4. An empty or unrecognisable icacls listing is treated as protection verified — the parse establishes nothing, the unapproved list is empty, and the old code reported `the_applied=True` | `test_an_empty_icacls_listing_is_refused`, `test_a_whitespace_only_icacls_listing_is_refused`, `test_an_unrecognisable_icacls_listing_is_refused`, `test_an_acl_listing_with_no_trusted_principal_is_refused`, `test_a_legitimate_acl_listing_still_passes` |

**THE FIRST DEFECT WAS A REAL RESET PATH.** `the_trust_journal_read` REPORTS
`the_intact=True` FOR A MISSING JOURNAL, AND THE OLD GUARD REFUSED ONLY WHEN
THE JOURNAL WAS **BOTH** INVALID **AND** PRESENT. **SO A DELETED JOURNAL
PASSED THE GUARD AND THE WRITE REBUILT IT FROM EMPTY** — RESETTING THE
RECORDED LENGTH AND ERASING THE PREVIOUS SPEND FROM THE PROTECTED SIDE.

**THE THIRD DEFECT WAS FOUND BY MEASURING, NOT BY INFERENCE:** WHILE TRACING
THE OWNER's SECOND CORRECTION, THE STATE REWRITE IN `the_anchor_write` WAS
FOUND TO REPLACE THE WHOLE STATE DICT, **DISCARDING `the_protection`**. SO
THE OWNER's REQUIRED "RUNTIME VERIFICATION ENFORCES THE RECORDED PROTECTION
REQUIREMENT" COULD NOT BE IMPLEMENTED WITHOUT ALSO CARRYING THE RECORD
FORWARD.

**THE VERIFIER CHECKS THE PROTECTION READ-ONLY.** IT MUST NOT RE-APPLY THE
ACL, BECAUSE **A VERIFIER THAT WRITES CAN NEVER DETECT THAT THE PROTECTION
WAS REMOVED — IT SILENTLY RESTORES IT.** SO `the_trust_store_protection_check`
READS THE CURRENT ACCESS AND REFUSES IF ANY UNAPPROVED PRINCIPAL CAN REACH
THE STORE.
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
def the_store(tmp_path, monkeypatch):
    """**A PROVISIONED PROTECTED TRUST STORE, IN A TEMPORARY DIRECTORY.**

    **THE ENV VARIABLE IS SET SO THE ENFORCEMENT MODULE RESOLVES THE STORE
    THERE RATHER THAN AT THE WORKSTATION's REAL LOCATION**, SO THE TESTS
    NEVER TOUCH THE REAL STORE AND NEVER INTERFERE WITH EACH OTHER.
    """
    the_root = tmp_path / "the_protected_store"
    monkeypatch.setenv(enf.THE_TRUST_STORE_ENVIRONMENT, str(the_root))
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


def the_spend(the_ledger, the_store, the_count=1, the_digest=THE_DIGEST):
    """SPEND `the_count` EXECUTIONS THROUGH THE REAL LEDGER PATH.

    **THE ENTRY MUST CARRY `the_kind: "the_execution_reserved"`**, BECAUSE
    THE C13 SEMANTICS CORRECTION COUNTS **ONLY RESERVED AND COMMITTED
    WORKLOAD EXECUTIONS** AS SPEND. A BARE ENTRY WITHOUT A KIND IS RECORDED
    IN THE ANCHOR JOURNAL BUT **COUNTS AS ZERO SPEND** — SO A HELPER THAT
    OMITS THE KIND PRODUCES SPEND-COUNTING ASSERTIONS THAT FAIL **FALSELY**,
    WHICH IS EXACTLY WHAT THE FIRST RUN OF THIS FILE DID.
    """
    for the_index in range(the_count):
        enf.the_ledger_append(
            the_ledger, {"the_kind": "the_execution_reserved",
                          "the_execution_id": f"the_execution_{the_index}"},
            the_store, the_digest)


# ==========================================================================
# DEFECT 1: A MISSING JOURNAL MUST BE REFUSED, NOT TREATED AS EMPTY.
# ==========================================================================
def test_a_deleted_journal_is_refused_on_append(the_store, the_ledger):
    """**A DELETED JOURNAL MUST NOT BE SILENTLY REBUILT FROM EMPTY.**

    **THE OLD GUARD REFUSED ONLY WHEN THE JOURNAL WAS BOTH INVALID **AND**
    PRESENT, AND `the_trust_journal_read` REPORTS `the_intact=True` FOR A
    MISSING JOURNAL — SO THE DELETION PASSED THE GUARD AND THE WRITE
    PROCEEDED FROM AN EMPTY JOURNAL.**
    """
    the_spend(the_ledger, the_store, the_count=1)
    assert enf.the_trust_journal_path(the_store).exists()

    enf.the_trust_journal_path(the_store).unlink()
    assert not enf.the_trust_journal_path(the_store).exists()

    with pytest.raises(enf.the_LedgerUnverifiable) as the_error:
        enf.the_anchor_write(the_store, THE_DIGEST, str(the_ledger),
                              THE_OTHER_DIGEST, 99, 99)
    the_reason = str(the_error.value)
    assert "cannot be verified" in the_reason, the_reason


def test_a_deleted_journal_does_not_reset_the_recorded_spend(the_store,
                                                              the_ledger):
    """**THE REFUSED WRITE MUST NOT RESET THE PROTECTED ACCOUNTING STATE.**

    **THIS IS THE ACTUAL HARM IN DEFECT 1: THE OLD CODE REBUILT THE JOURNAL
    FROM EMPTY AND WROTE A STATE WITH A RESET LENGTH, SO THE PREVIOUS SPEND
    WAS ERASED FROM THE PROTECTED SIDE.**
    """
    the_spend(the_ledger, the_store, the_count=3)
    the_before = enf.the_trust_state_read(the_store)["the_record"]
    assert the_before["the_journal_length"] == 3, the_before
    assert the_before["the_anchor_writes"] == 3, the_before

    enf.the_trust_journal_path(the_store).unlink()
    with pytest.raises(enf.the_LedgerUnverifiable):
        enf.the_anchor_write(the_store, THE_DIGEST, str(the_ledger),
                              THE_OTHER_DIGEST, 99, 99)

    the_after = enf.the_trust_state_read(the_store)["the_record"]
    assert the_after["the_journal_length"] == 3, the_after
    assert the_after["the_anchor_writes"] == 3, the_after


def test_a_deleted_journal_fails_full_verification(the_store, the_ledger):
    """**THE WHOLE STORE MUST ALSO FAIL VERIFICATION WITH A DELETED
    JOURNAL.** THE STATE RECORD WITNESSES THE LENGTH, SO A DELETED JOURNAL
    DISAGREES WITH IT."""
    the_spend(the_ledger, the_store, the_count=2)
    enf.the_trust_journal_path(the_store).unlink()
    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is False, the_verify
    assert the_verify["the_reason"], the_verify


def test_the_spend_is_still_counted_after_a_deleted_journal(the_store,
                                                             the_ledger):
    """**THE ALLOWANCE MUST STILL BE SPENT AFTER THE DELETION — THE REFUSAL
    IS NOT A RESET.** THE LEDGER's SPEND IS COUNTED FROM THE PROTECTED SIDE,
    AND THE PROTECTED SIDE STILL WITNESSES THE THREE ENTRIES."""
    the_spend(the_ledger, the_store, the_count=3)
    enf.the_trust_journal_path(the_store).unlink()
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_spent_executions"] == 3, the_state
    assert the_state["the_remaining"] == 18, the_state


# ==========================================================================
# DEFECT 2: PROVISIONING MUST ABORT IF THE PROTECTION CANNOT BE APPLIED.
# ==========================================================================
def test_provisioning_aborts_when_the_protection_cannot_be_applied(
        tmp_path, monkeypatch):
    """**A STORE THAT IS NOT PERMISSION-PROTECTED IS NOT A TRUST STORE, SO
    THE PROVISIONING MUST ABORT RATHER THAN PRODUCE ONE.**

    **THE OLD CODE CALLED `the_protect_trust_store` AND PROCEEDED REGARDLESS
    OF THE `the_applied` FLAG, SO IT PRODUCED A STORE THAT LOOKED
    PROVISIONED BUT WAS NOT PROTECTED.**
    """
    the_root = tmp_path / "the_unprotected_store"
    monkeypatch.setenv(enf.THE_TRUST_STORE_ENVIRONMENT, str(the_root))

    def the_failed_protection(the_target):
        return {"the_applied": False, "the_method": "the_windows_acl",
                "the_detail": "the simulated protection failure"}

    monkeypatch.setattr(enf, "the_protect_trust_store", the_failed_protection)
    the_result = enf.the_provision_trust_store(the_root)

    assert the_result["the_provisioned"] is False, the_result
    assert the_result["the_identity"] == "", the_result
    assert the_result["the_protection"]["the_applied"] is False, the_result
    assert "ABORTED" in the_result["the_reason"], the_result


def test_a_failed_provisioning_leaves_no_store_behind(tmp_path, monkeypatch):
    """**A FAILED PROVISIONING MUST LEAVE NO ROOT RECORD, NO STATE FILE AND
    NO JOURNAL.** A HALF-PROVISIONED STORE WOULD CONSUME THE STORE's IDENTITY
    WITHOUT EVER HAVING BEEN PROTECTED."""
    the_root = tmp_path / "the_unprotected_store"
    monkeypatch.setenv(enf.THE_TRUST_STORE_ENVIRONMENT, str(the_root))

    def the_failed_protection(the_target):
        return {"the_applied": False, "the_method": "the_windows_acl",
                "the_detail": "the simulated protection failure"}

    monkeypatch.setattr(enf, "the_protect_trust_store", the_failed_protection)
    enf.the_provision_trust_store(the_root)

    assert not enf.the_trust_root_path(the_root).exists()
    assert not enf.the_trust_state_path(the_root).exists()
    assert not enf.the_trust_journal_path(the_root).exists()
    assert not the_root.exists(), "the empty store directory was left behind"


def test_a_corrected_provisioning_after_a_failure_gets_a_fresh_identity(
        tmp_path, monkeypatch):
    """**AFTER A FAILED PROVISIONING, A CORRECTED ONE MUST SUCCEED.** THE
    FAILED ATTEMPT MUST NOT HAVE CONSUMED THE STORE's IDENTITY."""
    the_root = tmp_path / "the_store"
    monkeypatch.setenv(enf.THE_TRUST_STORE_ENVIRONMENT, str(the_root))

    def the_failed_protection(the_target):
        return {"the_applied": False, "the_method": "the_windows_acl",
                "the_detail": "the simulated protection failure"}

    monkeypatch.setattr(enf, "the_protect_trust_store", the_failed_protection)
    the_failed = enf.the_provision_trust_store(the_root)
    assert the_failed["the_provisioned"] is False, the_failed

    monkeypatch.undo()
    the_succeeded = enf.the_provision_trust_store(the_root)
    assert the_succeeded["the_provisioned"] is True, the_succeeded
    assert the_succeeded["the_identity"], the_succeeded
    assert enf.the_trust_store_verify(the_root)["the_intact"] is True


# ==========================================================================
# DEFECT 3: THE PROTECTION RECORD MUST SURVIVE, AND BE ENFORCED.
# ==========================================================================
def test_the_protection_record_survives_an_anchor_write(the_store, the_ledger):
    """**THE `the_protection` RECORD MUST SURVIVE AN ANCHOR WRITE.**

    **THE OLD STATE REWRITE REPLACED THE WHOLE STATE DICT, SO THE PROTECTION
    RECORD WAS LOST ON THE FIRST ANCHOR WRITE — WHICH WOULD MAKE THE
    OWNER's REQUIRED "RUNTIME VERIFICATION ENFORCES THE RECORDED PROTECTION
    REQUIREMENT" IMPOSSIBLE, BECAUSE THERE WOULD BE NO RECORD TO ENFORCE.**
    """
    the_spend(the_ledger, the_store, the_count=1)
    the_state = enf.the_trust_state_read(the_store)["the_record"]
    assert "the_protection" in the_state, sorted(the_state)
    assert the_state["the_protection"]["the_applied"] is True, the_state
    assert the_state["the_protection"]["the_method"], the_state


def test_the_verifier_refuses_a_store_whose_recorded_protection_failed(
        the_store, the_ledger):
    """**A STATE THAT RECORDS THAT THE PROTECTION WAS NOT APPLIED MUST BE
    REFUSED.** THE OWNER's REQUIREMENT IS THAT RUNTIME VERIFICATION ENFORCES
    THE RECORDED PROTECTION REQUIREMENT RATHER THAN MERELY VERIFYING THE
    STATE's DIGEST."""
    the_spend(the_ledger, the_store, the_count=1)
    the_path = enf.the_trust_state_path(the_store)
    the_record = json.loads(the_path.read_text(encoding="utf-8"))
    the_record["the_protection"]["the_applied"] = False
    the_body = {the_key: the_value for the_key, the_value
                in the_record.items() if the_key != "the_state_digest"}
    the_record["the_state_digest"] = enf.the_trust_body_digest(the_body)
    the_path.write_text(json.dumps(the_record, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")

    # **THE DIGEST IS VALID, SO THIS IS A SEMANTIC TAMPER, NOT A DIGEST
    # BREAK — AND THE DIGEST ALONE WOULD NOT CATCH IT.**
    assert enf.the_trust_state_read(the_store)["the_intact"] is True
    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is False, the_verify
    assert "protection" in the_verify["the_reason"], the_verify


def test_the_verifier_refuses_a_store_with_no_protection_record(the_store,
                                                                 the_ledger):
    """**A STATE WITH NO PROTECTION RECORD AT ALL MUST BE REFUSED.** A STORE
    THAT WAS NEVER PROTECTED MUST NOT PASS AS ONE."""
    the_spend(the_ledger, the_store, the_count=1)
    the_path = enf.the_trust_state_path(the_store)
    the_record = json.loads(the_path.read_text(encoding="utf-8"))
    the_record.pop("the_protection", None)
    the_body = {the_key: the_value for the_key, the_value
                in the_record.items() if the_key != "the_state_digest"}
    the_record["the_state_digest"] = enf.the_trust_body_digest(the_body)
    the_path.write_text(json.dumps(the_record, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")

    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is False, the_verify
    assert "protection" in the_verify["the_reason"], the_verify


def test_the_protection_check_reads_and_does_not_write(the_store):
    """**THE PROTECTION CHECK MUST READ, NOT WRITE.**

    **A VERIFIER THAT RE-APPLIES THE ACL CAN NEVER DETECT THAT THE
    PROTECTION WAS REMOVED — IT SILENTLY RESTORES IT.** SO THE CHECK READS
    THE CURRENT ACCESS. **THIS TEST MEASURES THAT THE CHECK DOES NOT CHANGE
    THE STORE's ACL**, BY COMPARING THE ACL BEFORE AND AFTER.
    """
    if os.name != "nt":
        pytest.skip("the Windows ACL comparison is the platform-specific case")
    the_before = subprocess.run(["icacls", str(the_store)],
                                 capture_output=True, text=True).stdout
    the_check = enf.the_trust_store_protection_check(the_store)
    the_after = subprocess.run(["icacls", str(the_store)],
                                capture_output=True, text=True).stdout
    assert the_check["the_applied"] is True, the_check
    assert the_before == the_after, "the protection check MUTATED the ACL"


def test_the_protection_check_refuses_an_unapproved_principal(the_store):
    """**A PRINCIPAL OTHER THAN THE OWNER, THE SYSTEM AND THE
    ADMINISTRATORS MUST BE DETECTED.** THAT IS THE PROPERTY THE STORE EXISTS
    FOR: THE ACCOUNTING EVIDENCE MUST NOT BE REWRITTEN BY ANOTHER ACCOUNT OR
    BY A ROUTINE CLEANUP."""
    if os.name != "nt":
        pytest.skip("the Windows ACL case is the platform-specific one")
    the_user = os.environ.get("USERNAME", "").strip()
    the_result = subprocess.run(
        ["icacls", str(the_store), "/grant", f"{the_user}:(OI)(CI)F"],
        capture_output=True, text=True)
    # **GRANT `Everyone` READ, WHICH IS AN UNAPPROVED PRINCIPAL.**
    subprocess.run(["icacls", str(the_store), "/grant", "*S-1-1-0:(OI)(CI)F"],
                   capture_output=True, text=True)
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_applied"] is False, the_check
    assert the_check["the_unapproved"], the_check


# ==========================================================================
# THE NORMAL PATH IS UNCHANGED.
# ==========================================================================
def test_the_normal_path_still_works(the_store, the_ledger):
    """**THE ORDINARY CASE MUST STILL SUCCEED.** A CORRECTION THAT BREAKS
    THE HAPPY PATH IS NOT A CORRECTION."""
    the_spend(the_ledger, the_store, the_count=3)
    the_verify = enf.the_trust_store_verify(the_store)
    assert the_verify["the_intact"] is True, the_verify
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_spent_executions"] == 3, the_state
    assert the_state["the_remaining"] == 18, the_state


def test_the_exact_twenty_one_execution_ceiling_still_holds(the_store,
                                                             the_ledger):
    """**THE CEILING IS UNCHANGED BY THE CORRECTIONS.**"""
    the_spend(the_ledger, the_store, the_count=21)
    the_state = enf.the_ledger_state(the_ledger, 21, the_store, THE_DIGEST)
    assert the_state["the_spent_executions"] == 21, the_state
    assert the_state["the_remaining"] == 0, the_state
    assert enf.the_ledger_is_exhausted(the_ledger, 21) is True


# ==========================================================================
# DEFECT 4: A PARSE THAT ESTABLISHES NOTHING IS A REFUSAL, NEVER A PASS.
# ==========================================================================
def _the_icacls_listing(the_path, *the_principals):
    """**A SYNTHETIC icacls LISTING IN THE REAL OUTPUT's SHAPE.**

    **THE REAL LISTING's FIRST LINE CARRIES THE PATH**, AND EACH FURTHER
    LINE IS `PRINCIPAL:(PERMISSIONS)`.
    """
    the_lines = [str(the_path)] + [
        f"{the_principal}:(OI)(CI)(F)" for the_principal in the_principals]
    return "\n".join(the_lines) + "\n"


def _the_fake_icacls(monkeypatch, the_stdout, the_returncode=0):
    """**REPLACE `icacls` WITH A SUCCESSFUL CALL RETURNING `the_stdout`.

    **THE FAIL-OPEN CASE IS EXACTLY THIS: `icacls` EXITS 0 WITH OUTPUT THAT
    PARSES TO NOTHING.** THE REAL SPAWN IS REPLACED SO THE PARSE IS EXERCISED
    AGAINST OUTPUT THE REAL TOOL WOULD NOT NORMALLY PRODUCE BUT MUST BE
    SURVIVED.
    """
    import types
    monkeypatch.setattr(
        enf.subprocess, "run",
        lambda *the_args, **the_kwargs: types.SimpleNamespace(
            returncode=the_returncode, stdout=the_stdout, stderr=""))


@pytest.mark.skipif(
    os.name != "nt",
    reason="the synthetic icacls listings exercise the WINDOWS ACL branch; "
           "the POSIX branch has its own counterparts below (F1, R9.2)")
def test_an_empty_icacls_listing_is_refused(the_store, monkeypatch):
    """**icacls EXITS 0 WITH EMPTY OUTPUT: THE PARSE ESTABLISHES NOTHING.**

    **THE OLD CODE PARSED ZERO PRINCIPALS, SAW AN EMPTY UNAPPROVED LIST, AND
    REPORTED `the_applied=True` — "NOTHING DETECTED" MISTAKEN FOR
    "PROTECTION VERIFIED".**
    """
    _the_fake_icacls(monkeypatch, "")
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_applied"] is False, the_check
    assert "NO parseable principals" in the_check["the_detail"], the_check


@pytest.mark.skipif(
    os.name != "nt",
    reason="the synthetic icacls listings exercise the WINDOWS ACL branch")
def test_a_whitespace_only_icacls_listing_is_refused(the_store, monkeypatch):
    """**WHITESPACE-ONLY OUTPUT IS EQUALLY UNESTABLISHED.**"""
    _the_fake_icacls(monkeypatch, "   \n\t\n")
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_applied"] is False, the_check
    assert "NO parseable principals" in the_check["the_detail"], the_check


@pytest.mark.skipif(
    os.name != "nt",
    reason="the synthetic icacls listings exercise the WINDOWS ACL branch")
def test_an_unrecognisable_icacls_listing_is_refused(the_store, monkeypatch):
    """**PROSE WITHOUT A SINGLE `PRINCIPAL:(PERMISSIONS)` LINE ESTABLISHES
    NO ACL, EVEN THOUGH icacls EXITED 0.**"""
    _the_fake_icacls(monkeypatch,
                     "the requested information is not available\n")
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_applied"] is False, the_check
    assert "NO parseable principals" in the_check["the_detail"], the_check


@pytest.mark.skipif(
    os.name != "nt",
    reason="the synthetic icacls listings exercise the WINDOWS ACL branch")
def test_an_acl_listing_with_no_trusted_principal_is_refused(the_store,
                                                              monkeypatch):
    """**A LISTING WHOSE PRINCIPALS ARE ALL UNAPPROVED ESTABLISHES NO
    TRUSTED PRINCIPAL — THE STORE's OWNERSHIP CANNOT BE ESTABLISHED, SO THE
    PROTECTION IS NOT VERIFIED.**"""
    _the_fake_icacls(monkeypatch, _the_icacls_listing(the_store, "Everyone"))
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_applied"] is False, the_check
    assert "NONE of the trusted principals" in the_check["the_detail"], \
        the_check
    assert the_check["the_unapproved"] == ["Everyone"], the_check


@pytest.mark.skipif(
    os.name != "nt",
    reason="the synthetic icacls listings exercise the WINDOWS ACL branch")
def test_a_legitimate_acl_listing_still_passes(the_store, monkeypatch):
    """**THE LEGITIMATE SHAPE — THE SYSTEM, THE ADMINISTRATORS AND THE
    OWNER, NO ONE ELSE — STILL PASSES.** A CORRECTION THAT REFUSES THE
    HEALTHY ACL IS NOT A CORRECTION."""
    the_user = os.environ.get("USERNAME", "the_owner")
    _the_fake_icacls(monkeypatch, _the_icacls_listing(
        the_store, "NT AUTHORITY\\SYSTEM", "BUILTIN\\Administrators",
        f"DESKTOP\\{the_user}"))
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_applied"] is True, the_check
    assert the_check["the_unapproved"] == [], the_check


@pytest.mark.skipif(
    os.name == "nt",
    reason="the POSIX counterparts run only where the mode branch is taken")
def test_the_posix_branch_refuses_an_unprotected_store(the_store,
                                                        monkeypatch):
    """**THE POSIX COUNTERPART OF THE WINDOWS REFUSALS (F1, R9.2).**

    **ON POSIX THE BRANCH READS THE DIRECTORY MODE AND MUST ESTABLISH
    `0o700` — A MODE THAT CANNOT BE ESTABLISHED IS A REFUSAL, NEVER A PASS.**
    """
    the_store.chmod(0o755)
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_method"] == "the_posix_mode", the_check
    assert the_check["the_applied"] is False, the_check
    assert "0o755" in the_check["the_detail"], the_check


@pytest.mark.skipif(
    os.name == "nt",
    reason="the POSIX counterparts run only where the mode branch is taken")
def test_the_posix_branch_accepts_a_protected_store(the_store, monkeypatch):
    """**AND THE PROTECTED MODE STILL PASSES — THE POSITIVE COUNTERPART.**"""
    the_store.chmod(0o700)
    the_check = enf.the_trust_store_protection_check(the_store)
    assert the_check["the_method"] == "the_posix_mode", the_check
    assert the_check["the_applied"] is True, the_check


def test_the_corrections_create_no_output_root_and_no_workload(tmp_path,
                                                                monkeypatch):
    """**THE CORRECTIONS TOUCH NOTHING OUTSIDE THE STORE.** NO WORKLOAD, NO
    WORKER, NO TASK, NO NEXT-1 UNIT, NO OUTPUT ROOT, NO SUBSTRATE."""
    the_root = tmp_path / "the_store"
    monkeypatch.setenv(enf.THE_TRUST_STORE_ENVIRONMENT, str(the_root))
    enf.the_provision_trust_store(the_root)
    the_contents = sorted(the_name.name for the_name in the_root.iterdir())
    assert the_contents == [
        "the_anchor_journal.jsonl", "the_trust_root.json",
        "the_trust_state.json"], the_contents
    assert not any(the_name.name.startswith("the_output")
                   for the_name in tmp_path.iterdir())
