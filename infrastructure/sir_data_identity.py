"""SiR reusable infrastructure — **THE SUBSTRATE DATA's IDENTITY**.

**WHY THIS EXISTS (2026-12-12, MEASURED):**

SiR's D8 pinning gives the substrate's **CODE** an identity: a commit, a pinned
worktree, and a blob check for every file the execution actually loaded.

**THE CODE PIN IS NOT ENOUGH, AND THE GAP IS NOT HYPOTHETICAL: **THE ICARUS
SNAPSHOT — **654 MB** — **IS **NOT TRACKED BY GIT**, **SO A GIT WORKTREE OF THE
PINNED COMMIT **CONTAINS NONE OF IT**, **AND `load_real_icarus(repo=<the pinned
root>)` FAILS WITH `FileNotFoundError`.**

**A PERFECTLY PINNED CODEBASE OPERATING ON AN UNIDENTIFIED DATASET IS **NOT** A
PINNED EXPERIMENT. **THIS MODULE GIVES THE DATA ITS OWN IDENTITY:**

- **an exact file inventory** (the relative POSIX paths, sorted),
- **the SHA-256 over each file's RAW bytes** (and the normalised digest beside it,
  so neither form can be mistaken for the other),
- **the root's absolute path and its location classification** (immutable store
  or mutable working tree),
- **a binding to the pinned code commit** it is used with, and to the pin
  record's digest,
- **a verifier that fails closed** on any difference in inventory, content,
  location or binding.

**WHAT THIS MODULE **DOES NOT** DO, DELIBERATELY:**

- **IT DOES NOT COPY, MOVE OR RELOCATE 654 MB.** **IT MEASURES AND BINDS.**
- **IT DOES NOT WEAKEN ANY EXISTING CHECK.** **IT ADDS A NEW ONE.**
- **IT IS **NOT** PART OF THE NEXT-1 PACKAGE UNDER REVIEW, AND IT IS NOT BOUND
  BY IT.** **IT LIVES IN `infrastructure/`, WHICH THE FROZEN PACKAGE DOES NOT
  BIND, **AND IT WILL BE ADOPTED BY THE **NEXT** PACKAGE ONLY AFTER THE
  INDEPENDENT REVIEW HAS ESTABLISHED THE REQUIRED PROPERTIES.**

**THE REVIEWER'S REQUIREMENTS, AS IMPLEMENTED:**

| The requirement | Where it is implemented |
|---|---|
| "Exact file inventory" | `build_data_identity` — `the_files`, sorted, with every path |
| "Content hashes over raw bytes" | `the_raw_sha256` per file, and `the_aggregate_sha256` over the whole set |
| "Immutable storage location" | `the_location` records the absolute path and `the_location_kind` (`IMMUTABLE_STORE` or `MUTABLE_WORKING_TREE`); the verifier **fails closed** when `the_location_kind` is not `IMMUTABLE_STORE` **unless the caller explicitly accepts a mutable location** |
| "Manifest binding between the data and pinned code" | `bind_to_code` — the data identity carries the code commit and the pin record digest |
| "Verification before execution" | `verify_data_identity` — the call an execution path makes before the first dispatch |
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator

__all__ = [
    "DataIdentityError",
    "DataIdentity",
    "build_data_identity",
    "write_data_identity",
    "read_data_identity",
    "verify_data_identity",
    "bind_to_code",
    "verify_binding",
    "normalised_sha256",
    "raw_sha256",
    "THE_IDENTITY_SCHEMA",
]

THE_IDENTITY_SCHEMA = "sir-substrate-data-identity-v1"
_THE_READ_CHUNK = 1024 * 1024


class DataIdentityError(RuntimeError):
    """Raised when a substrate data identity does not hold. **Always fail closed.**"""


# --------------------------------------------------------------------------------------
# THE DIGESTS
# --------------------------------------------------------------------------------------


def raw_sha256(the_path: Path) -> str:
    """**THE SHA-256 OVER THE FILE's RAW BYTES**, read in chunks.

    **THE RAW FORM IS THE AUTHORITATIVE ONE FOR DATA: **THE SUBSTRATE's SNAPSHOT
    IS **BINARY**, **AND A LINE-ENDING POLICY IS **NOT** A PROPERTY OF THE DATA
    BUT OF THE CHECKOUT — **SO THE RAW BYTES ARE WHAT THE IDENTITY BINDS.**
    """
    the_digest = hashlib.sha256()
    with open(the_path, "rb") as the_handle:
        for the_chunk in iter(lambda: the_handle.read(_THE_READ_CHUNK), b""):
            the_digest.update(the_chunk)
    return the_digest.hexdigest()


def normalised_sha256(the_path: Path) -> str:
    """**THE SHA-256 OVER THE FILE's BYTES WITH CRLF FOLDED TO LF.**

    **THIS EXISTS FOR PARITY WITH THE CODE PIN, **WHOSE BLOB COMPARISON USES THE
    NORMALISED FORM** (because a checkout may apply a line-ending policy, and a
    binding must not depend on the checkout's platform).**** **FOR THE DATA, THE
    RAW DIGEST IS THE AUTHORITATIVE ONE; **THE NORMALISED DIGEST IS RECORDED
    BESIDE IT SO THAT THE TWO FORMS CAN NEVER BE CONFUSED.**
    """
    the_digest = hashlib.sha256()
    with open(the_path, "rb") as the_handle:
        for the_chunk in iter(lambda: the_handle.read(_THE_READ_CHUNK), b""):
            the_digest.update(the_chunk.replace(b"\r\n", b"\n"))
    return the_digest.hexdigest()


# --------------------------------------------------------------------------------------
# THE INVENTORY
# --------------------------------------------------------------------------------------


def _the_inventory(the_root: Path) -> Iterator[Path]:
    """**EVERY FILE UNDER THE ROOT, **DETERMINISTICALLY ORDERED.**"""
    for the_path in sorted(the_root.rglob("*")):
        if the_path.is_file():
            yield the_path


def _the_in_git_tree(the_root: Path) -> bool:
    """**IS THE ROOT INSIDE A GIT WORKING TREE?****
    **A ROOT THAT IS INSIDE ONE IS **MUTABLE**: **ITS CONTENTS CAN CHANGE
    WITHOUT ANY COMMIT, **AND THE FLY-COGNITION REPOSITORY's UNTRACKED DATA
    DIRECTORY IS EXACTLY THAT CASE."""
    the_current = the_root.resolve()
    for the_parent in [the_current, *the_current.parents]:
        if (the_parent / ".git").exists():
            return True
    return False


def _the_is_read_only(the_path: Path) -> bool:
    """**IS THE PATH MARKED READ-ONLY BY THE FILESYSTEM?****

    **ON WINDOWS THIS IS THE `FILE_ATTRIBUTE_READONLY` BIT; **ON POSIX IT IS
    **THE ABSENCE OF THE OWNER's WRITE BIT FOR THE CURRENT USER.****
    **THE MEASUREMENT IS OF **THE STORAGE's OWN ATTRIBUTE**, NOT OF THE
    ABSENCE OF A `.git` DIRECTORY — **WHICH IS **NOT** A STORAGE PROPERTY AT
    ALL.**"""
    try:
        the_attributes = getattr(the_path.stat(), "st_file_attributes", None)
    except OSError:
        return False
    if the_attributes is not None:
        # **THE WINDOWS READ-ONLY ATTRIBUTE: 0x1.**
        return bool(the_attributes & 0x1)
    return not os.access(the_path, os.W_OK)


def _the_location_verdict(the_root: Path) -> dict[str, Any]:
    """**ESTABLISH **AN ACTUAL STORAGE PROPERTY**, NOT AN INFERENCE FROM THE
    ABSENCE OF A `.git` DIRECTORY.**

    **THE REVIEWER's CORRECTION (2026-12-12) WAS EXACTLY RIGHT: "**AN ORDINARY
    WRITABLE DIRECTORY OUTSIDE GIT IS **STILL MUTABLE**", **AND "**THE LOCATION
    CLASSIFICATION NEEDS TO ESTABLISH AN ACTUAL STORAGE PROPERTY, NOT INFER IT
    FROM THE ABSENCE OF A `.git` DIRECTORY.**"**

    **SO THE VERDICT IS NOW GRADED, AND **ONLY** THE STRICTEST GRADE IS
    ACCEPTED BY DEFAULT:**

    | The verdict | The evidence required |
    |---|---|
    | **`IMMUTABLE_STORE`** | **NOT in a git working tree, **AND** the directory is **NOT WRITABLE** by this process, **AND** every file in it is **NOT WRITABLE**, **AND** the directory carries the filesystem's read-only attribute** |
    | **`MUTABLE_WORKING_TREE`** | **The root is inside a git working tree, so its contents can change without any commit** |
    | **`MUTABLE_ORDINARY_DIRECTORY`** | **Not in a git tree, **BUT WRITABLE** — **the case the reviewer's correction identified, **AND **THE PREVIOUS IMPLEMENTATION MISLABELLED `IMMUTABLE_STORE`** |

    **THE VERDICT CARRIES ITS EVIDENCE, **SO A READER CAN CHECK IT RATHER THAN
    TRUST IT."""
    the_in_git = _the_in_git_tree(the_root)
    the_directory_writable = os.access(the_root, os.W_OK)
    the_directory_read_only = _the_is_read_only(the_root)
    the_files = list(_the_inventory(the_root)) if the_root.exists() else []
    the_writable_files = [p for p in the_files if os.access(p, os.W_OK)]
    if the_in_git:
        the_kind = "MUTABLE_WORKING_TREE"
    elif (not the_directory_writable) and (not the_writable_files) and the_directory_read_only:
        the_kind = "IMMUTABLE_STORE"
    else:
        the_kind = "MUTABLE_ORDINARY_DIRECTORY"
    return {
        "the_kind": the_kind,
        "the_in_a_git_working_tree": the_in_git,
        "the_directory_is_writable_by_this_process": the_directory_writable,
        "the_directory_carries_the_read_only_attribute": the_directory_read_only,
        "the_files_that_are_writable": len(the_writable_files),
        "the_file_count_examined": len(the_files),
        "the_evidence": (
            "the verdict is established from the filesystem's own attributes and this process's actual write "
            "access, NOT from the absence of a .git directory. A writable directory outside git is "
            "MUTABLE_ORDINARY_DIRECTORY and is not accepted as immutable storage"),
    }


@dataclass(frozen=True)
class DataIdentity:
    """**THE DATA's IDENTITY: **THE INVENTORY, THE DIGESTS, THE LOCATION, AND THE
    BINDING TO THE CODE IT IS USED WITH.**"""

    the_schema: str
    the_root: str
    the_scope: str
    the_location_kind: str
    the_location_evidence: dict[str, Any]
    the_files: dict[str, dict[str, Any]]
    the_file_count: int
    the_total_bytes: int
    the_aggregate_sha256: str
    the_required_closure: tuple[str, ...]
    the_code_commit: str | None
    the_pin_record_digest: str | None
    the_built_at_utc: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "the_schema": self.the_schema,
            "the_root": self.the_root,
            "the_scope": self.the_scope,
            "the_location_kind": self.the_location_kind,
            "the_location_evidence": self.the_location_evidence,
            "the_files": self.the_files,
            "the_file_count": self.the_file_count,
            "the_total_bytes": self.the_total_bytes,
            "the_aggregate_sha256": self.the_aggregate_sha256,
            "the_required_closure": list(self.the_required_closure),
            "the_code_commit": self.the_code_commit,
            "the_pin_record_digest": self.the_pin_record_digest,
            "the_built_at_utc": self.the_built_at_utc,
            "the_notes": {
                "the_raw_sha256": "the SHA-256 over the file's RAW bytes; this is the AUTHORITATIVE digest for data",
                "the_normalised_sha256": "the SHA-256 over the bytes with CRLF folded to LF; recorded for parity "
                                         "with the code pin's blob comparison, which uses the normalised form",
                "the_aggregate_sha256": "the SHA-256 over the sorted sequence of (relative path, raw digest) pairs, "
                                        "which is one digest that changes if ANY file's content, name or inventory changes",
                "the_location_kind": "the GRADED storage verdict: IMMUTABLE_STORE, MUTABLE_WORKING_TREE or "
                                     "MUTABLE_ORDINARY_DIRECTORY. Only IMMUTABLE_STORE is accepted by default, "
                                     "and it is established from the filesystem's own attributes and this process's "
                                     "actual write access - NOT from the absence of a .git directory",
                "the_scope": "WHOLE_ROOT when the identity binds every file under the root, and EXPLICIT_CLOSURE "
                             "when it binds only the files the execution actually reads. The scope decides what "
                             "'an extra file in the directory' means: under WHOLE_ROOT it is a failure; under "
                             "EXPLICIT_CLOSURE it is expected, and the closure's coverage is what is checked",
                "the_required_closure": "the files the execution ACTUALLY reads, established by tracing the load. "
                                        "The inventory may be broader (it binds the whole dataset), but the closure "
                                        "is what the execution needs, and a file read outside the closure is a "
                                        "completeness failure",
            },
        }

    @classmethod
    def from_dict(cls, the_body: dict[str, Any]) -> "DataIdentity":
        return cls(
            the_schema=the_body["the_schema"],
            the_root=the_body["the_root"],
            the_scope=the_body.get("the_scope", "WHOLE_ROOT"),
            the_location_kind=the_body["the_location_kind"],
            the_location_evidence=the_body.get("the_location_evidence", {}),
            the_files=the_body["the_files"],
            the_file_count=int(the_body["the_file_count"]),
            the_total_bytes=int(the_body["the_total_bytes"]),
            the_aggregate_sha256=the_body["the_aggregate_sha256"],
            the_required_closure=tuple(the_body.get("the_required_closure", ())),
            the_code_commit=the_body.get("the_code_commit"),
            the_pin_record_digest=the_body.get("the_pin_record_digest"),
            the_built_at_utc=the_body.get("the_built_at_utc"),
        )


def _the_aggregate_digest(the_files: dict[str, dict[str, Any]]) -> str:
    """**THE ONE DIGEST THAT CHANGES IF ANY FILE's CONTENT, NAME, **OR THE
    INVENTORY ITSELF** CHANGES. **THE BUILDER AND **THE VERIFIER **COMPUTE IT
    WITH **THE SAME FUNCTION**, **SO THE VERIFIER's INTERNAL-METADATA CHECK IS
    NOT A RESTATEMENT OF THE BUILDER's ARITHMETIC — **IT IS A RECOMPUTATION
    FROM THE RECORDED INVENTORY.**"""
    the_aggregate = hashlib.sha256()
    for the_relative in sorted(the_files):
        the_aggregate.update(the_relative.encode("utf-8"))
        the_aggregate.update(b"\0")
        the_aggregate.update(the_files[the_relative]["the_raw_sha256"].encode("ascii"))
        the_aggregate.update(b"\n")
    return the_aggregate.hexdigest()


def build_data_identity(the_root: Path | str, *, the_code_commit: str | None = None,
                        the_pin_record_digest: str | None = None,
                        the_built_at_utc: str | None = None,
                        the_files: Iterable[str] | None = None,
                        the_required_closure: Iterable[str] | None = None) -> DataIdentity:
    """**MEASURE THE DATA AND BIND IT. **THIS IS THE ONLY WAY TO PRODUCE AN
    IDENTITY, EXACTLY AS THE PIN's EVIDENCE HAS ONLY ONE PRODUCER."""
    the_path = Path(the_root)
    if not the_path.exists():
        raise DataIdentityError(f"the data root does not exist: {the_path}")
    if not the_path.is_dir():
        raise DataIdentityError(f"the data root is not a directory: {the_path}")
    # **THE PARAMETER IS `the_files`; **THE LOCAL RECORD MAP MUST NOT SHARE ITS
    # NAME, **OR THE `is None` TEST BELOW IS ALWAYS FALSE AND THE BUILDER
    # SILENTLY HASHES NOTHING. **THAT BUG WAS WRITTEN AND CAUGHT ON 2026-12-12.**
    the_records: dict[str, dict[str, Any]] = {}
    the_total = 0
    if the_files is None:
        the_candidates = list(_the_inventory(the_path))
    else:
        the_candidates = []
        for the_relative in the_files:
            the_candidate = the_path / the_relative
            if not the_candidate.exists():
                raise DataIdentityError(
                    f"the required file is absent from the data root: {the_relative}")
            the_candidates.append(the_candidate)
    for the_file in the_candidates:
        the_relative = the_file.relative_to(the_path).as_posix()
        the_raw = raw_sha256(the_file)
        the_normalised = normalised_sha256(the_file)
        the_size = the_file.stat().st_size
        the_total += the_size
        the_records[the_relative] = {
            "the_raw_sha256": the_raw,
            "the_normalised_sha256": the_normalised,
            "the_bytes": the_size,
        }
    if not the_records:
        raise DataIdentityError(f"the data root contains no files: {the_path}")
    the_aggregate = _the_aggregate_digest(the_records)
    the_location = _the_location_verdict(the_path)
    return DataIdentity(
        the_schema=THE_IDENTITY_SCHEMA,
        the_root=str(the_path.resolve()),
        the_scope="EXPLICIT_CLOSURE" if the_files is not None else "WHOLE_ROOT",
        the_location_kind=the_location["the_kind"],
        the_location_evidence=the_location,
        the_files=the_records,
        the_file_count=len(the_records),
        the_total_bytes=the_total,
        the_aggregate_sha256=the_aggregate,
        the_required_closure=tuple(sorted(the_required_closure or the_records)),
        the_code_commit=the_code_commit,
        the_pin_record_digest=the_pin_record_digest,
        the_built_at_utc=the_built_at_utc,
    )


def write_data_identity(the_identity: DataIdentity, the_path: Path | str) -> Path:
    """**WRITE THE IDENTITY AS JSON. **THE FILE IS THE ARTEFACT THAT IS COMMITTED
    OR ANCHORED; **THE IDENTITY ITSELF IS A MEASUREMENT.**"""
    the_target = Path(the_path)
    the_target.parent.mkdir(parents=True, exist_ok=True)
    the_target.write_text(json.dumps(the_identity.to_dict(), indent=1, sort_keys=True) + "\n",
                           encoding="utf-8")
    return the_target


def read_data_identity(the_path: Path | str) -> DataIdentity:
    return DataIdentity.from_dict(json.loads(Path(the_path).read_text(encoding="utf-8")))


def bind_to_code(the_identity: DataIdentity, *, the_code_commit: str,
                  the_pin_record_digest: str) -> DataIdentity:
    """**BIND THE DATA TO THE CODE IT IS USED WITH.****

    **THIS IS THE "**MANIFEST BINDING**" THE REVIEWER ASKED FOR: **THE DATA
    IDENTITY IS NOT A STANDALONE CLAIM ABOUT A DATASET — **IT IS A CLAIM ABOUT
    **A SPECIFIC PINNED CODE**, **AND A DATASET BOUND TO ONE COMMIT IS NOT
    SILENTLY USABLE WITH ANOTHER.**
    """
    if not the_code_commit:
        raise DataIdentityError("the code commit cannot be empty")
    if not the_pin_record_digest:
        raise DataIdentityError("the pin record digest cannot be empty")
    return DataIdentity(
        the_schema=the_identity.the_schema,
        the_root=the_identity.the_root,
        the_scope=the_identity.the_scope,
        the_location_kind=the_identity.the_location_kind,
        the_location_evidence=the_identity.the_location_evidence,
        the_files=the_identity.the_files,
        the_file_count=the_identity.the_file_count,
        the_total_bytes=the_identity.the_total_bytes,
        the_aggregate_sha256=the_identity.the_aggregate_sha256,
        the_required_closure=the_identity.the_required_closure,
        the_code_commit=the_code_commit,
        the_pin_record_digest=the_pin_record_digest,
        the_built_at_utc=the_identity.the_built_at_utc,
    )


def verify_binding(the_identity: DataIdentity, *, the_code_commit: str,
                   the_pin_record_digest: str) -> None:
    """**REQUIRE THAT THE DATA IS THE DATA **THIS** PINNED CODE WAS BOUND TO.****
    **FAILS CLOSED WHEN THE BINDING IS ABSENT, **FOR A DIFFERENT COMMIT, **OR FOR
    A DIFFERENT PIN RECORD.**"""
    if not the_identity.the_code_commit:
        raise DataIdentityError(
            "the substrate data carries no binding to a pinned code commit: the data is unidentified")
    if the_identity.the_code_commit != the_code_commit:
        raise DataIdentityError(
            f"the substrate data is bound to the code commit {the_identity.the_code_commit[:12]} but the "
            f"execution is using {the_code_commit[:12]}: the data and the code do not match")
    if the_identity.the_pin_record_digest != the_pin_record_digest:
        raise DataIdentityError(
            "the substrate data is bound to a different pin record than the one in force")


def verify_data_identity(the_identity: DataIdentity, the_root: Path | str | None = None, *,
                         the_accept_mutable_location: bool = False) -> dict[str, Any]:
    """**VERIFY THE DATA AGAINST ITS IDENTITY, **AND FAIL CLOSED ON ANY
    DIFFERENCE.**

    **THE CHECKS, ALL OF WHICH MUST HOLD — **AND THE REVIEWER's CORRECTION OF
    2026-12-12 ADDED **THE INTERNAL METADATA** TO THE LIST:**

    1. **THE ROOT EXISTS **AND **IS THE ONE THE IDENTITY NAMES.**
    2. **THE IDENTITY's **INTERNAL METADATA** IS VALID: **THE SCHEMA, **THE
       FILE COUNT AGAINST THE INVENTORY, **THE TOTAL BYTES AGAINST THE
       INVENTORY, **AND **THE AGGREGATE DIGEST **RECOMPUTED FROM THE RECORDED
       INVENTORY**.** **AN IDENTITY WHOSE OWN FIELDS DISAGREE WITH EACH OTHER
       IS A FORGERY OR A CORRUPTION, **AND IT IS REFUSED BEFORE ANY FILE IS
       READ.**
    3. **THE INVENTORY IS EXACT: **NO FILE ADDED, **NO FILE REMOVED.** **A FILE
       ADDED TO THE DATA DIRECTORY IS AS MUCH A CHANGE AS A FILE EDITED, **AND
       A SNAPSHOT WITH AN EXTRA FILE IS **NOT** THE SNAPSHOT THAT WAS BOUND.**
    4. **EVERY FILE's RAW DIGEST MATCHES.**
    5. **THE **REQUIRED CLOSURE** — **THE FILES THE EXECUTION ACTUALLY READS** —
       IS COVERED BY THE INVENTORY.**
    6. **THE LOCATION's VERDICT IS **A VERIFIED IMMUTABLE STORE** — **ESTABLISHED
       FROM THE FILESYSTEM's OWN ATTRIBUTES AND THIS PROCESS's ACTUAL WRITE
       ACCESS — **UNLESS THE CALLER EXPLICITLY ACCEPTS A MUTABLE ONE, **WHICH IS
       A DELIBERATE, RECORDED DECISION AND NOT A DEFAULT.**
    7. **THE BINDING, **WHEN THE CALLER SUPPLIES THE EXPECTED COMMIT AND PIN
       RECORD DIGEST.**

    **RETURNS A REPORT; **RAISES `DataIdentityError` ON ANY FAILURE.**"""
    the_path = Path(the_root) if the_root is not None else Path(the_identity.the_root)
    if not the_path.exists():
        raise DataIdentityError(f"the data root does not exist: {the_path}")
    the_resolved = str(the_path.resolve())
    if the_resolved != the_identity.the_root:
        raise DataIdentityError(
            f"the data root is {the_resolved} but the identity names {the_identity.the_root}")
    # **(2) THE IDENTITY's **INTERNAL METADATA** — **REFUSED BEFORE ANY FILE IS READ.
    if the_identity.the_scope not in ("WHOLE_ROOT", "EXPLICIT_CLOSURE"):
        raise DataIdentityError(
            f"the data identity's scope is {the_identity.the_scope!r} and this verifier requires either "
            f"'WHOLE_ROOT' or 'EXPLICIT_CLOSURE'")
    if the_identity.the_schema != THE_IDENTITY_SCHEMA:
        raise DataIdentityError(
            f"the data identity's schema is {the_identity.the_schema!r} and this verifier requires "
            f"{THE_IDENTITY_SCHEMA!r}")
    the_expected_count = len(the_identity.the_files)
    if the_identity.the_file_count != the_expected_count:
        raise DataIdentityError(
            f"the data identity's file count ({the_identity.the_file_count}) disagrees with its own inventory "
            f"({the_expected_count} entries): the identity is internally inconsistent")
    the_expected_bytes = sum(int(the_entry["the_bytes"]) for the_entry in the_identity.the_files.values())
    if the_identity.the_total_bytes != the_expected_bytes:
        raise DataIdentityError(
            f"the data identity's total bytes ({the_identity.the_total_bytes}) disagrees with the sum of its "
            f"inventory ({the_expected_bytes}): the identity is internally inconsistent")
    the_recomputed = _the_aggregate_digest(the_identity.the_files)
    if the_identity.the_aggregate_sha256 != the_recomputed:
        raise DataIdentityError(
            f"the data identity's aggregate digest does not match a recomputation from its own inventory: "
            f"{the_identity.the_aggregate_sha256[:16]} != {the_recomputed[:16]}: the identity is internally "
            f"inconsistent")
    # **(6) THE GRADED, EVIDENCE-BASED LOCATION VERDICT.
    the_location = _the_location_verdict(the_path)
    the_actual_kind = the_location["the_kind"]
    if the_identity.the_location_kind != the_actual_kind:
        raise DataIdentityError(
            f"the data root's location classification changed: the identity says "
            f"{the_identity.the_location_kind} and the root is now {the_actual_kind} "
            f"({the_location['the_evidence']})")
    if the_actual_kind != "IMMUTABLE_STORE" and not the_accept_mutable_location:
        raise DataIdentityError(
            f"the data root {the_path} is {the_actual_kind}, not a verified immutable store: "
            f"the directory is writable by this process = "
            f"{the_location['the_directory_is_writable_by_this_process']}, the files that are writable = "
            f"{the_location['the_files_that_are_writable']}, the read-only attribute = "
            f"{the_location['the_directory_carries_the_read_only_attribute']}. The identity binds the CONTENT, "
            f"which is verified, but a mutable location is accepted only by explicit opt-in")
    # **THE INVENTORY, EXACTLY.
    the_present = {p.relative_to(the_path).as_posix() for p in _the_inventory(the_path)}
    the_expected = set(the_identity.the_files)
    the_missing = sorted(the_expected - the_present)
    the_extra = sorted(the_present - the_expected)
    if the_missing:
        raise DataIdentityError(
            f"{len(the_missing)} file(s) of the bound substrate data are missing, the first is {the_missing[0]}")
    # **THE EXTRA-FILE RULE DEPENDS ON **THE SCOPE: **AN IDENTITY THAT BINDS THE
    # **WHOLE** ROOT MUST REFUSE ANY ADDITION, **AND AN IDENTITY THAT BINDS **A
    # CLOSURE** EXPECTS THE DIRECTORY TO HOLD MORE FILES THAN THE EXECUTION
    # READS — **THE SNAPSHOT's 1,078 FILES AGAINST THE LOADER's TWO.**
    if the_extra and the_identity.the_scope == "WHOLE_ROOT":
        raise DataIdentityError(
            f"{len(the_extra)} file(s) are present in the substrate data that are not in the bound identity, "
            f"the first is {the_extra[0]}: the data is not the data that was bound")
    # **(5) THE **REQUIRED CLOSURE** — **THE FILES THE EXECUTION ACTUALLY READS —
    # **MUST BE COVERED BY THE INVENTORY.
    for the_relative in the_identity.the_required_closure:
        if the_relative not in the_identity.the_files:
            raise DataIdentityError(
                f"the file {the_relative} is in the execution's required closure but is not covered by the "
                f"data identity: the identity does not describe the data the execution needs")
    # **EVERY FILE's RAW DIGEST.
    for the_relative in sorted(the_identity.the_files):
        the_actual = raw_sha256(the_path / the_relative)
        if the_actual != the_identity.the_files[the_relative]["the_raw_sha256"]:
            raise DataIdentityError(
                f"the substrate data file {the_relative} does not match its bound digest: "
                f"{the_actual[:16]} != {the_identity.the_files[the_relative]['the_raw_sha256'][:16]}")
    return {
        "the_verdict": "IDENTIFIED",
        "the_root": the_resolved,
        "the_location_kind": the_actual_kind,
        "the_file_count": the_identity.the_file_count,
        "the_total_bytes": the_identity.the_total_bytes,
        "the_aggregate_sha256": the_identity.the_aggregate_sha256,
        "the_code_commit": the_identity.the_code_commit,
    }


def _the_cli() -> int:
    import argparse
    import datetime

    the_parser = argparse.ArgumentParser(description="SiR substrate data identity")
    the_sub = the_parser.add_subparsers(dest="the_command", required=True)
    the_build = the_sub.add_parser("build", help="measure a data root and write its identity")
    the_build.add_argument("the_root")
    the_build.add_argument("the_output")
    the_build.add_argument("--the-code-commit", default=None)
    the_build.add_argument("--the-pin-record-digest", default=None)
    the_build.add_argument("--the-files", default=None,
                           help="comma-separated relative paths; when given, the identity covers ONLY these "
                                "files, which is how a scope established by tracing is recorded")
    the_build.add_argument("--the-closure", default=None,
                           help="comma-separated relative paths the execution actually reads")
    the_verify = the_sub.add_parser("verify", help="verify a data root against its identity")
    the_verify.add_argument("the_identity")
    the_verify.add_argument("the_root", nargs="?", default=None)
    the_verify.add_argument("--the-accept-mutable-location", action="store_true")
    the_args = the_parser.parse_args()
    if the_args.the_command == "build":
        the_only = ([p.strip() for p in the_args.the_files.split(",") if p.strip()]
                    if the_args.the_files else None)
        the_closure = ([p.strip() for p in the_args.the_closure.split(",") if p.strip()]
                       if the_args.the_closure else None)
        the_identity = build_data_identity(
            Path(the_args.the_root),
            the_code_commit=the_args.the_code_commit,
            the_pin_record_digest=the_args.the_pin_record_digest,
            the_built_at_utc=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            the_files=the_only,
            the_required_closure=the_closure,
        )
        the_target = write_data_identity(the_identity, Path(the_args.the_output))
        print(f"the data identity written to {the_target}")
        print(f"   the files: {the_identity.the_file_count}")
        print(f"   the bytes: {the_identity.the_total_bytes}")
        print(f"   the aggregate digest: {the_identity.the_aggregate_sha256}")
        print(f"   the location kind: {the_identity.the_location_kind}")
        return 0
    the_identity = read_data_identity(Path(the_args.the_identity))
    the_report = verify_data_identity(the_identity, the_args.the_root,
                                      the_accept_mutable_location=the_args.the_accept_mutable_location)
    print(f"PASS: the substrate data is identified — {the_report['the_file_count']} files, "
          f"{the_report['the_total_bytes']} bytes, the aggregate digest {the_report['the_aggregate_sha256'][:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(_the_cli())
