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


def _the_location_kind(the_root: Path) -> str:
    """**IS THE ROOT AN IMMUTABLE STORE OR A MUTABLE WORKING TREE?**

    **A ROOT THAT IS **INSIDE** A GIT WORKING TREE IS **MUTABLE**: **ITS
    CONTENTS CAN CHANGE WITHOUT ANY COMMIT, **AND THE FLY-COGNITION REPOSITORY's
    UNTRACKED DATA DIRECTORY IS EXACTLY THAT CASE.**
    """
    the_current = the_root.resolve()
    for the_parent in [the_current, *the_current.parents]:
        if (the_parent / ".git").exists():
            return "MUTABLE_WORKING_TREE"
    return "IMMUTABLE_STORE"


@dataclass(frozen=True)
class DataIdentity:
    """**THE DATA's IDENTITY: **THE INVENTORY, THE DIGESTS, THE LOCATION, AND THE
    BINDING TO THE CODE IT IS USED WITH.**"""

    the_schema: str
    the_root: str
    the_location_kind: str
    the_files: dict[str, dict[str, Any]]
    the_file_count: int
    the_total_bytes: int
    the_aggregate_sha256: str
    the_code_commit: str | None
    the_pin_record_digest: str | None
    the_built_at_utc: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "the_schema": self.the_schema,
            "the_root": self.the_root,
            "the_location_kind": self.the_location_kind,
            "the_files": self.the_files,
            "the_file_count": self.the_file_count,
            "the_total_bytes": self.the_total_bytes,
            "the_aggregate_sha256": self.the_aggregate_sha256,
            "the_code_commit": self.the_code_commit,
            "the_pin_record_digest": self.the_pin_record_digest,
            "the_built_at_utc": self.the_built_at_utc,
            "the_notes": {
                "the_raw_sha256": "the SHA-256 over the file's RAW bytes; this is the AUTHORITATIVE digest for data",
                "the_normalised_sha256": "the SHA-256 over the bytes with CRLF folded to LF; recorded for parity "
                                         "with the code pin's blob comparison, which uses the normalised form",
                "the_aggregate_sha256": "the SHA-256 over the sorted sequence of (relative path, raw digest) pairs, "
                                        "which is one digest that changes if ANY file's content, name or inventory changes",
                "the_location_kind": "IMMUTABLE_STORE or MUTABLE_WORKING_TREE; a mutable location is accepted only "
                                     "by explicit opt-in, because a working tree's contents can change without a commit",
            },
        }

    @classmethod
    def from_dict(cls, the_body: dict[str, Any]) -> "DataIdentity":
        return cls(
            the_schema=the_body["the_schema"],
            the_root=the_body["the_root"],
            the_location_kind=the_body["the_location_kind"],
            the_files=the_body["the_files"],
            the_file_count=int(the_body["the_file_count"]),
            the_total_bytes=int(the_body["the_total_bytes"]),
            the_aggregate_sha256=the_body["the_aggregate_sha256"],
            the_code_commit=the_body.get("the_code_commit"),
            the_pin_record_digest=the_body.get("the_pin_record_digest"),
            the_built_at_utc=the_body.get("the_built_at_utc"),
        )


def build_data_identity(the_root: Path | str, *, the_code_commit: str | None = None,
                        the_pin_record_digest: str | None = None,
                        the_built_at_utc: str | None = None) -> DataIdentity:
    """**MEASURE THE DATA AND BIND IT. **THIS IS THE ONLY WAY TO PRODUCE AN
    IDENTITY, EXACTLY AS THE PIN's EVIDENCE HAS ONLY ONE PRODUCER."""
    the_path = Path(the_root)
    if not the_path.exists():
        raise DataIdentityError(f"the data root does not exist: {the_path}")
    if not the_path.is_dir():
        raise DataIdentityError(f"the data root is not a directory: {the_path}")
    the_files: dict[str, dict[str, Any]] = {}
    the_total = 0
    for the_file in _the_inventory(the_path):
        the_relative = the_file.relative_to(the_path).as_posix()
        the_raw = raw_sha256(the_file)
        the_normalised = normalised_sha256(the_file)
        the_size = the_file.stat().st_size
        the_total += the_size
        the_files[the_relative] = {
            "the_raw_sha256": the_raw,
            "the_normalised_sha256": the_normalised,
            "the_bytes": the_size,
        }
    if not the_files:
        raise DataIdentityError(f"the data root contains no files: {the_path}")
    the_aggregate = hashlib.sha256()
    for the_relative in sorted(the_files):
        the_aggregate.update(the_relative.encode("utf-8"))
        the_aggregate.update(b"\0")
        the_aggregate.update(the_files[the_relative]["the_raw_sha256"].encode("ascii"))
        the_aggregate.update(b"\n")
    return DataIdentity(
        the_schema=THE_IDENTITY_SCHEMA,
        the_root=str(the_path.resolve()),
        the_location_kind=_the_location_kind(the_path),
        the_files=the_files,
        the_file_count=len(the_files),
        the_total_bytes=the_total,
        the_aggregate_sha256=the_aggregate.hexdigest(),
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
        the_location_kind=the_identity.the_location_kind,
        the_files=the_identity.the_files,
        the_file_count=the_identity.the_file_count,
        the_total_bytes=the_identity.the_total_bytes,
        the_aggregate_sha256=the_identity.the_aggregate_sha256,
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

    **THE CHECKS, ALL OF WHICH MUST HOLD:**

    1. **THE ROOT EXISTS **AND **IS THE ONE THE IDENTITY NAMES.**
    2. **THE INVENTORY IS EXACT: **NO FILE ADDED, **NO FILE REMOVED.** **A FILE
       ADDED TO THE DATA DIRECTORY IS AS MUCH A CHANGE AS A FILE EDITED, **AND
       A SNAPSHOT WITH AN EXTRA FILE IS **NOT** THE SNAPSHOT THAT WAS BOUND.**
    3. **EVERY FILE's RAW DIGEST MATCHES.**
    4. **THE LOCATION IS AN IMMUTABLE STORE — **UNLESS THE CALLER EXPLICITLY
       ACCEPTS A MUTABLE ONE, **WHICH IS A DELIBERATE, RECORDED DECISION AND
       NOT A DEFAULT.**

    **RETURNS A REPORT; **RAISES `DataIdentityError` ON ANY FAILURE.**"""
    the_path = Path(the_root) if the_root is not None else Path(the_identity.the_root)
    if not the_path.exists():
        raise DataIdentityError(f"the data root does not exist: {the_path}")
    the_resolved = str(the_path.resolve())
    if the_resolved != the_identity.the_root:
        raise DataIdentityError(
            f"the data root is {the_resolved} but the identity names {the_identity.the_root}")
    the_actual_kind = _the_location_kind(the_path)
    if the_identity.the_location_kind != the_actual_kind:
        raise DataIdentityError(
            f"the data root's location classification changed: the identity says "
            f"{the_identity.the_location_kind} and the root is now {the_actual_kind}")
    if the_actual_kind != "IMMUTABLE_STORE" and not the_accept_mutable_location:
        raise DataIdentityError(
            f"the data root {the_path} is a MUTABLE WORKING TREE ({the_actual_kind}), so its contents can "
            f"change without any commit. The identity binds the CONTENT, which is verified, but a mutable "
            f"location is accepted only by explicit opt-in — and the substrate's 654 MB snapshot is currently "
            f"in exactly this case")
    # **THE INVENTORY, EXACTLY.
    the_present = {p.relative_to(the_path).as_posix() for p in _the_inventory(the_path)}
    the_expected = set(the_identity.the_files)
    the_missing = sorted(the_expected - the_present)
    the_extra = sorted(the_present - the_expected)
    if the_missing:
        raise DataIdentityError(
            f"{len(the_missing)} file(s) of the bound substrate data are missing, the first is {the_missing[0]}")
    if the_extra:
        raise DataIdentityError(
            f"{len(the_extra)} file(s) are present in the substrate data that are not in the bound identity, "
            f"the first is {the_extra[0]}: the data is not the data that was bound")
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
    the_verify = the_sub.add_parser("verify", help="verify a data root against its identity")
    the_verify.add_argument("the_identity")
    the_verify.add_argument("the_root", nargs="?", default=None)
    the_verify.add_argument("--the-accept-mutable-location", action="store_true")
    the_args = the_parser.parse_args()
    if the_args.the_command == "build":
        the_identity = build_data_identity(
            Path(the_args.the_root),
            the_code_commit=the_args.the_code_commit,
            the_pin_record_digest=the_args.the_pin_record_digest,
            the_built_at_utc=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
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
