"""SiR reusable infrastructure — **THE CONTENT-ADDRESSED ARTEFACT STORE**.

**WHY THIS EXISTS (2026-12-12, MEASURED):**

The substrate's data has an identity but no storage boundary. The files live in
the Icarus repository's **untracked** `data/` tree, inside a **mutable working
tree**, and the code pin cannot reach them (a git worktree contains the
committed code and none of the untracked data).

**THE STORE GIVES THAT DATA **A LOCATION WHOSE IDENTITY IS ITS CONTENT** —**

```text
<store>/<dataset>/<aggregate-digest>/
    data/processed/neuprint_snapshots/run-007/connectivity_matrix_signed.npz
    data/processed/neuprint_snapshots/run-007/connectivity_nodes.npy
    data/processed/neuprint_snapshots/wp6c_grn_seeds.json
    identity.json
```

**THE DIRECTORY IS NAMED BY THE AGGREGATE DIGEST OF ITS CONTENTS, **SO **THE
PATH **IS** THE IDENTITY, **AND A STORE DIRECTORY WITH A DIFFERENT NAME **IS A
DIFFERENT DATASET.****

**THE **REPOSITORY-SHAPED** LAYOUT IS DELIBERATE: **THE INTEGRATION's
DATA-READING FUNCTIONS TAKE A `repo` ARGUMENT AND DERIVE THE DATA PATHS FROM
IT, **SO **A STORE DIRECTORY **CAN BE PASSED AS THE `repo` **FOR THE DATA**
WHILE **THE PINNED WORKTREE **REMAINS ON `sys.path` FOR THE CODE.****
**THAT SEPARATION IS EXACTLY WHAT THE EXECUTION PATH NEEDS, **AND **IT IS **NOT**
A CHANGE TO THE FROZEN PACKAGE.**

**WHAT IT DOES NOT DO:**

- **IT DOES NOT MOVE ANYTHING. **THE SOURCE FILES STAY WHERE THEY ARE; **THE
  STORE IS A **COPY** OF THE OBSERVED CLOSURE, **AND THE SOURCE IS **NOT**
  DELETED OR MODIFIED.**
- **IT DOES NOT COPY WHAT THE EXECUTION DOES NOT READ.** **THE CLOSURE WAS
  MEASURED — **3 FILES, 1,079,929 BYTES** — **AND THE STORE CONTAINS EXACTLY
  THOSE.**
- **IT DOES NOT CLAIM IMMUTABILITY IT CANNOT ESTABLISH. **ON A HOST WHERE THE
  DIRECTORY CANNOT BE MOUNTED READ-ONLY, **THE STORE'S VERDICT IS **"READ-ONLY
  FILES, DIGEST-VERIFIED**", **NOT "IMMUTABLE**" — **AND IT SAYS SO.**
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from infrastructure.sir_data_identity import (
    DataIdentityError,
    _the_aggregate_digest,
    _the_location_verdict,
    raw_sha256,
)

__all__ = [
    "StoreError",
    "prepare_store",
    "verify_store",
    "the_store_verdict",
]


class StoreError(RuntimeError):
    """Raised when the store does not hold what it claims. **Always fail closed.**"""


def _the_read_only(the_path: Path, the_read_only: bool) -> None:
    """**SET **OR CLEAR** THE FILESYSTEM's READ-ONLY ATTRIBUTE.****
    **ON WINDOWS THIS IS THE `FILE_ATTRIBUTE_READONLY` BIT; **ON POSIX IT IS
    THE OWNER's WRITE BIT."""
    try:
        the_attributes = getattr(the_path.stat(), "st_file_attributes", None)
    except OSError:
        the_attributes = None
    if the_attributes is not None:
        import ctypes
        the_kernel32 = ctypes.windll.kernel32
        # **SETTING THE READ-ONLY ATTRIBUTE MEANS **OR**-ING THE BIT IN; **THE
        # FIRST VERSION OF THIS FUNCTION DID IT **BACKWARDS** (CLEARING THE BIT
        # WHEN ASKED TO SET IT), **AND **THE STORE's VERDICT CAUGHT IT.**
        the_new_attributes = (the_attributes | 0x1) if the_read_only else (the_attributes & ~0x1)
        if the_kernel32.SetFileAttributesW(str(the_path), the_new_attributes) == 0:
            raise StoreError(f"the filesystem refused to set the read-only attribute on {the_path}")
    else:
        the_path.chmod(0o444 if the_read_only else 0o644)


def _the_writable(the_path: Path) -> bool:
    """**CAN **THIS PROCESS **WRITE** THE FILE? **THE STORE's VERIFIER MUST
    ESTABLISH THIS, **NOT INFER IT.**

    **THE FIRST ATTEMPT USED `os.access(path, os.W_OK)`, **WHICH WAS WRONG ON
    WINDOWS: **IT REPORTS THE **ACL**, **NOT **THE FILE'S READ-ONLY ATTRIBUTE,
    **SO **A READ-ONLY FILE STILL REPORTED AS WRITABLE.****

    **THE CAPABILITY IS NOW TESTED DIRECTLY: **THE FILE IS **OPENED FOR
    WRITING** — **WHICH IS EXACTLY THE CAPABILITY IN QUESTION** — **AND
    IMMEDIATELY CLOSED **WITHOUT WRITING ANYTHING**.**** **THE CONTENT IS
    UNCHANGED, **AND **ON WINDOWS THE READ-ONLY ATTRIBUTE MAKES THE OPEN FAIL
    WITH `PermissionError`, **WHICH IS THE ANSWER WE WANT."""
    try:
        the_handle = os.open(str(the_path), os.O_WRONLY)
    except OSError:
        return False
    os.close(the_handle)
    return True


def _the_read_only_attribute(the_path: Path) -> bool:
    """**DOES THE FILESYSTEM MARK THE PATH READ-ONLY?****
    **ON WINDOWS THIS IS THE `FILE_ATTRIBUTE_READONLY` BIT; **ON POSIX IT IS
    **THE ABSENCE OF THE OWNER's WRITE BIT."""
    try:
        the_attributes = getattr(the_path.stat(), "st_file_attributes", None)
    except OSError:
        return False
    if the_attributes is not None:
        return bool(the_attributes & 0x1)
    return not os.access(the_path, os.W_OK)


def prepare_store(the_store_root: Path | str, the_source_root: Path | str, *,
                  the_closure: Iterable[str], the_dataset: str,
                  the_code_commit: str, the_pin_record_digest: str,
                  the_code_tag: str | None = None,
                  the_read_only: bool = True) -> dict[str, Any]:
    """**COPY **THE OBSERVED CLOSURE** INTO A CONTENT-ADDRESSED STORE, **WRITE
    ITS IDENTITY, **AND **MAKE THE FILES READ-ONLY.**

    **THE RETURNED RECORD NAMES **THE STORE DIRECTORY**, **WHICH IS NAMED BY
    THE AGGREGATE DIGEST — **SO **THE CALLER MUST **USE **THAT PATH**, **NOT
    A PATH IT CHOSE.**
    """
    the_store = Path(the_store_root)
    the_source = Path(the_source_root)
    if not the_source.is_dir():
        raise StoreError(f"the source root does not exist: {the_source}")
    the_closure = sorted(the_closure)
    if not the_closure:
        raise StoreError("the closure is empty: there is nothing to store")

    # **(1) THE CONTENT, MEASURED **BEFORE **ANY COPY.**
    the_records: dict[str, dict[str, Any]] = {}
    the_total = 0
    for the_relative in the_closure:
        the_source_file = the_source / the_relative
        if not the_source_file.is_file():
            raise StoreError(f"the closure file is absent from the source: {the_relative}")
        the_size = the_source_file.stat().st_size
        the_total += the_size
        the_records[the_relative] = {
            "the_raw_sha256": raw_sha256(the_source_file),
            "the_bytes": the_size,
        }
    the_aggregate = _the_aggregate_digest(the_records)

    # **(2) THE STORE DIRECTORY, **NAMED BY THE AGGREGATE — **AND **THE STORE IS
    # **WRITE-ONCE.****
    # **THE REVIEWER's CORRECTION (2026-12-12): "**PREPARE_STORE: CREATE A NEW
    # STORE; REFUSE TO OVERWRITE AN EXISTING DIGEST-ADDRESSED STORE.**" **THE
    # EARLIER VERSION CLEARED THE READ-ONLY ATTRIBUTE ON EXISTING FILES, COPIED
    # OVER THEM, **AND REWROTE `identity.json` — **SO **THE PREPARATION ROUTINE
    # **COULD REPLACE THE CONTENTS OF AN EXISTING STORE. **THE STORE IS NOW
    # **WRITE-ONCE**, **AND **THE VERIFICATION IS A SEPARATE, READ-ONLY
    # OPERATION.**
    the_target = the_store / the_dataset / the_aggregate
    if the_target.exists():
        raise StoreError(
            f"the content-addressed store {the_target} already exists and preparation refuses to overwrite it. "
            f"VERIFY it instead; if it fails verification, PRESERVE it for investigation and prepare a "
            f"replacement under a different store root")
    the_target.mkdir(parents=True, exist_ok=False)
    for the_relative in the_closure:
        the_destination = the_target / the_relative
        the_destination.parent.mkdir(parents=True, exist_ok=True)
        if the_destination.exists():
            raise StoreError(f"the store is write-once and {the_destination} already exists")
        shutil.copy2(the_source / the_relative, the_destination)
        the_actual = raw_sha256(the_destination)
        if the_actual != the_records[the_relative]["the_raw_sha256"]:
            raise StoreError(f"the copied file does not match its source digest: {the_relative}")

    # **(3) THE IDENTITY, **IN THE STORE.
    the_identity = {
        "the_schema": "sir-artefact-store-identity-v1",
        "the_dataset": the_dataset,
        "the_aggregate_sha256": the_aggregate,
        "the_source_root": str(the_source.resolve()),
        "the_files": the_records,
        "the_file_count": len(the_records),
        "the_total_bytes": the_total,
        "the_code_commit": the_code_commit,
        "the_code_tag": the_code_tag,
        "the_pin_record_digest": the_pin_record_digest,
        "the_store_path": str(the_target),
        "the_read_only": the_read_only,
        "the_notes": {
            "the_store_directory": "the directory is named by the aggregate digest of its contents, so the path "
                                    "IS the identity and a directory with a different name is a different dataset",
            "the_layout": "the files are stored at their source-relative paths, so the store directory can be "
                          "passed as the `repo` argument of the integration's data-reading functions while the "
                          "pinned worktree remains on sys.path for the code",
            "the_binding": (
                "the store binds the substrate code COMMIT **AND** **THE TAG**, **THE PIN RECORD's "
                "DIGEST, **AND **THE AGGREGATE DIGEST OF ITS OWN CONTENTS. **THE NEXT PACKAGE MUST "
                "BIND **THE TAG **AND** THE COMMIT **TOGETHER** — **THE TAG NAME ALONE IS NEVER THE "
                "IDENTITY**"),
            "the_write_once": "the store is write-once: preparation refuses to overwrite an existing "
                              "digest-addressed store, and verification never changes a file, an attribute or a "
                              "content. A store that fails verification is PRESERVED for investigation and a "
                              "replacement is prepared elsewhere",
            "the_immutability": "the files carry the filesystem's read-only attribute and the digests are "
                                "verified independently; a fully immutable LOCATION requires a host on which the "
                                "directory can be mounted read-only, and the verifier reports which of the two it "
                                "has established",
        },
    }
    # **THE IDENTITY FILE IS READ-ONLY FROM A PREVIOUS PREPARATION, **AND **A
    # READ-ONLY FILE CANNOT BE REWRITTEN — **SO **THE ATTRIBUTE IS CLEARED FOR
    # THE WRITE **AND **SET AGAIN BELOW.**** **WITHOUT THIS, RE-PREPARING THE
    # STORE — **WHICH THE VERIFICATION SCRIPT DOES EVERY TIME** — FAILS.**
    the_identity_path = the_target / "identity.json"
    if the_identity_path.exists():
        raise StoreError(f"the store is write-once and {the_identity_path} already exists")
    the_identity_path.write_text(
        json.dumps(the_identity, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    # **(4) THE READ-ONLY ATTRIBUTE, **AND **THE VERIFICATION OF IT.
    for the_relative in the_closure:
        _the_read_only(the_target / the_relative, the_read_only)
    _the_read_only(the_target / "identity.json", the_read_only)
    the_verdict = the_store_verdict(the_target, the_identity)
    return {
        "the_store_path": str(the_target),
        "the_aggregate_sha256": the_aggregate,
        "the_file_count": len(the_records),
        "the_total_bytes": the_total,
        "the_verdict": the_verdict,
    }


def the_store_verdict(the_target: Path, the_identity: dict[str, Any]) -> dict[str, Any]:
    """**ESTABLISH, **DO NOT INFER**, **WHAT THE STORE'S LOCATION ACTUALLY
    GUARANTEES.**

    **THE VERDICT IS GRADED, **AND **IT IS THE SAME GRADING THE DATA IDENTITY
    USES:**

    | The verdict | The evidence |
    |---|---|
    | **`IMMUTABLE_STORE`** | **The directory is not writable by this process **AND** no file in it is writable **AND** the directory carries the read-only attribute** |
    | **`READ_ONLY_FILES_DIGEST_VERIFIED`** | **Every file is read-only to this process **AND** the digests verify **BUT** the directory itself is writable — **which on Windows is the normal case, **BECAUSE WINDOWS IGNORES THE DIRECTORY's READ-ONLY ATTRIBUTE FOR PERMISSION PURPOSES** |
    | **`MUTABLE`** | **The files are writable by this process** |
    """
    the_location = _the_location_verdict(the_target)
    the_writable_files = [the_relative for the_relative in the_identity["the_files"]
                          if _the_writable(the_target / the_relative)]
    the_read_only_files = sum(1 for the_relative in the_identity["the_files"]
                              if _the_read_only_attribute(the_target / the_relative))
    if not the_writable_files:
        the_kind = "READ_ONLY_FILES_DIGEST_VERIFIED"
        if the_location["the_kind"] == "IMMUTABLE_STORE":
            the_kind = "IMMUTABLE_STORE"
    else:
        the_kind = "MUTABLE"
    return {
        "the_kind": the_kind,
        "the_files_that_are_writable": len(the_writable_files),
        "the_files_that_carry_the_read_only_attribute": the_read_only_files,
        "the_file_count": the_identity["the_file_count"],
        "the_directory_is_writable_by_this_process":
            the_location["the_directory_is_writable_by_this_process"],
        "the_directory_carries_the_read_only_attribute":
            the_location["the_directory_carries_the_read_only_attribute"],
        "the_evidence": (
            "the verdict is established from this process's actual write access to the files and from the "
            "filesystem's own attributes. On Windows the directory's read-only attribute does not prevent writes, "
            "so a store on such a host is READ_ONLY_FILES_DIGEST_VERIFIED and not IMMUTABLE_STORE — and the "
            "digests are verified independently on every use, which is what detects a replaced file"),
    }


def verify_store(the_target: Path | str, *, the_code_commit: str | None = None,
                 the_pin_record_digest: str | None = None,
                 the_code_tag: str | None = None,
                 the_aggregate_sha256: str | None = None,
                 the_execution_identity: dict[str, Any] | None = None) -> dict[str, Any]:
    """**VERIFY THE STORE, **READ-ONLY. **THIS FUNCTION **NEVER** CHANGES A
    FILE, **A CONTENT, **AN ATTRIBUTE **OR **A TIMESTAMP.****

    **THE SEPARATION THE REVIEWER ASKED FOR (2026-12-12): "**VERIFY_STORE:
    READ-ONLY VERIFICATION; NEVER CHANGE ATTRIBUTES OR CONTENTS.**"** **SO **THE
    STORE's LIFECYCLE IS AUDITABLE: **PREPARATION CREATES, **VERIFICATION ONLY
    LOOKS, **AND **A STORE THAT FAILS VERIFICATION **IS PRESERVED FOR
    INVESTIGATION** RATHER THAN REPLACED.**

    **THE CHECKS:**

    1. **THE IDENTITY FILE EXISTS **AND **IS THE SCHEMA THIS VERIFIER KNOWS.**
    2. **THE STORE DIRECTORY's NAME **IS **THE AGGREGATE DIGEST** OF ITS
       CONTENTS — **SO **A STORE DIRECTORY WITH A DIFFERENT NAME **IS A
       DIFFERENT DATASET, **AND **IT IS REFUSED.**
    3. **THE INVENTORY IS EXACT** — **NO MISSING FILE, **NO EXTRA FILE.**
    4. **EVERY FILE's RAW DIGEST MATCHES.**
    5. **THE AGGREGATE, **RECOMPUTED FROM THE INVENTORY, **MATCHES.**
    6. **THE BINDING, **WHEN SUPPLIED.**
    7. **THE LOCATION's VERDICT, **REPORTED — **NOT ASSUMED.**
    8. **THE EXECUTION IDENTITY, **WHEN SUPPLIED — **AND **THIS IS THE CHECK
       THE REVIEWER INSISTED ON: "**THE VERIFIER MUST COMPARE THOSE VALUES
       AGAINST THE EXECUTION IDENTITY, NOT MERELY CHECK THAT THE STORE AGREES
       WITH ITS OWN `identity.json`.**"** **SO **THE STORE's COMMIT, TAG, PIN
       RECORD DIGEST AND DATA AGGREGATE ARE COMPARED AGAINST **THE IDENTITY
       THAT IS RUNNING**, **AND **ANY FIELD THE IDENTITY DOES **NOT** CARRY IS
       REPORTED AS **MISSING**, **NOT AS PASSED.**
    """
    the_path = Path(the_target)
    the_identity_path = the_path / "identity.json"
    if not the_identity_path.exists():
        raise StoreError(f"the store has no identity.json: {the_path}")
    the_identity = json.loads(the_identity_path.read_text(encoding="utf-8"))
    if the_identity.get("the_schema") != "sir-artefact-store-identity-v1":
        raise StoreError(f"the store's identity schema is {the_identity.get('the_schema')!r} and this verifier "
                         f"requires 'sir-artefact-store-identity-v1'")
    the_records = the_identity["the_files"]
    the_present = {p.relative_to(the_path).as_posix() for p in the_path.rglob("*")
                   if p.is_file() and p.name != "identity.json"}
    the_expected = set(the_records)
    the_missing = sorted(the_expected - the_present)
    the_extra = sorted(the_present - the_expected)
    if the_missing:
        raise StoreError(f"{len(the_missing)} stored file(s) are missing, the first is {the_missing[0]}")
    if the_extra:
        raise StoreError(f"{len(the_extra)} file(s) in the store are not in its identity, the first is "
                         f"{the_extra[0]}: this is not the dataset that was stored")
    for the_relative in sorted(the_records):
        the_actual = raw_sha256(the_path / the_relative)
        if the_actual != the_records[the_relative]["the_raw_sha256"]:
            raise StoreError(f"the stored file {the_relative} does not match its bound digest: "
                             f"{the_actual[:16]} != {the_records[the_relative]['the_raw_sha256'][:16]}")
    the_recomputed = _the_aggregate_digest(the_records)
    if the_recomputed != the_identity["the_aggregate_sha256"]:
        raise StoreError("the store's aggregate digest does not match a recomputation from its inventory")
    if the_path.name != the_identity["the_aggregate_sha256"]:
        raise StoreError(
            f"the store directory is named {the_path.name} but its contents aggregate to "
            f"{the_identity['the_aggregate_sha256']}: the path must be the identity")
    if the_code_commit is not None and the_identity["the_code_commit"] != the_code_commit:
        raise StoreError(f"the store is bound to the code commit {the_identity['the_code_commit'][:12]} but the "
                         f"execution is using {the_code_commit[:12]}")
    if the_pin_record_digest is not None and the_identity["the_pin_record_digest"] != the_pin_record_digest:
        raise StoreError(f"the store is bound to a different pin record than the one in force")
    if the_code_tag is not None and the_identity.get("the_code_tag") != the_code_tag:
        raise StoreError(f"the store is bound to the code tag {the_identity.get('the_code_tag')!r} but the "
                         f"execution is using {the_code_tag!r}")
    if the_aggregate_sha256 is not None and the_identity["the_aggregate_sha256"] != the_aggregate_sha256:
        raise StoreError(f"the store's aggregate digest does not match the one the execution is bound to")
    the_binding = _the_binding_report(the_identity, the_execution_identity)
    the_verdict = the_store_verdict(the_path, the_identity)
    return {
        "the_verdict": "STORED",
        "the_store_path": str(the_path),
        "the_aggregate_sha256": the_identity["the_aggregate_sha256"],
        "the_file_count": the_identity["the_file_count"],
        "the_total_bytes": the_identity["the_total_bytes"],
        "the_location_verdict": the_verdict,
        "the_binding_report": the_binding,
        "the_verification_is_read_only": True,
    }


def _the_binding_report(the_identity: dict[str, Any],
                         the_execution_identity: dict[str, Any] | None) -> dict[str, Any]:
    """**COMPARE THE STORE's BINDING AGAINST **THE EXECUTION IDENTITY**, **AND
    REPORT EVERY FIELD AS **MATCH**, **MISMATCH** **OR **MISSING** — **NEVER AS
    A SILENT PASS.****

    **THE REVIEWER's POINT: **THE STORE MUST BE BOUND INTO THE EXECUTION
    IDENTITY, **AND **UNTIL THE NEXT PACKAGE DOES THAT, **THE BINDING IS
    **INTERIM** — **SO **THIS REPORT **SAYS SO** RATHER THAN LETTING A READER
    ASSUME THE BINDING IS COMPLETE.**
    """
    the_fields = ("the_code_commit", "the_code_tag", "the_pin_record_digest")
    if the_execution_identity is None:
        return {
            "the_state": "NOT_COMPARED",
            "the_note": "no execution identity was supplied, so the store's binding was not compared against "
                        "the identity that is running",
            "the_fields": {},
        }
    the_pin = (the_execution_identity.get("the_pinned_substrate") or {})
    the_data = (the_execution_identity.get("the_substrate_data") or {})
    the_expected = {
        "the_code_commit": the_pin.get("the_commit"),
        "the_code_tag": the_pin.get("the_tag"),
        "the_pin_record_digest": the_pin.get("the_record_digest"),
    }
    the_report = {}
    for the_field in the_fields:
        the_wanted = the_expected.get(the_field)
        the_have = the_identity.get(the_field)
        if the_wanted is None:
            the_report[the_field] = {"the_state": "MISSING",
                                     "the_note": "the execution identity does not carry this field, so the "
                                                 "store's value cannot be compared against it"}
        elif the_wanted == the_have:
            the_report[the_field] = {"the_state": "MATCH", "the_value": the_have}
        else:
            the_report[the_field] = {"the_state": "MISMATCH", "the_store": the_have, "the_identity": the_wanted}
    # **THE DATA AGGREGATE: **THE EXECUTION IDENTITY MUST CARRY IT, **OR **THE
    # **CODE/DATA BINDING IS INCOMPLETE** — **WHICH IS **THE STATE TODAY.**
    the_wanted_aggregate = the_data.get("the_aggregate_sha256")
    if the_wanted_aggregate is None:
        the_report["the_data_aggregate_sha256"] = {
            "the_state": "MISSING",
            "the_note": "the execution identity carries no substrate-data aggregate digest, so the store is NOT "
                        "bound into the execution identity: the code/data binding is INCOMPLETE and the next "
                        "package must carry it"}
    elif the_wanted_aggregate == the_identity["the_aggregate_sha256"]:
        the_report["the_data_aggregate_sha256"] = {"the_state": "MATCH",
                                                   "the_value": the_wanted_aggregate}
    else:
        the_report["the_data_aggregate_sha256"] = {"the_state": "MISMATCH",
                                                    "the_store": the_identity["the_aggregate_sha256"],
                                                    "the_identity": the_wanted_aggregate}
    the_states = {the_field: the_report[the_field]["the_state"] for the_field in the_report}
    the_report["the_state"] = ("COMPLETE" if all(s == "MATCH" for s in the_states.values())
                               else "INCOMPLETE")
    return the_report
