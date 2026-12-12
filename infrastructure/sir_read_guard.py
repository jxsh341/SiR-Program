"""SiR reusable infrastructure — **THE RUNTIME READ GUARD**.

**WHY THIS EXISTS (2026-12-12, MEASURED):**

The data identity's completeness argument is only as good as the claim that
**the inventory covers what the execution actually reads.** A directory listing
cannot establish that: **the identity would be describing a directory, and the
execution would be reading a closure.**

**THE CLOSURE WAS MEASURED BY TRACING A REAL LOAD, AND IT IS FAR SMALLER THAN
THE DIRECTORY: **THE ICARUS SUBSTRATE READS **EXACTLY TWO FILES** —
`connectivity_matrix_signed.npz` (914,698 bytes) **AND
`connectivity_nodes.npy` (161,288 bytes) — **1,075,986 BYTES IN TOTAL**, OUT
OF A `run-007` DIRECTORY OF 1,078 FILES AND 212 MB, **AND OUT OF A 654 MB
SNAPSHOTS TREE OF 5,136 FILES.****

**THIS MODULE MAKES THAT MEASUREMENT REUSABLE AND ENFORCEABLE:**

- **`record_read_closure(...)` RUNS A CALLABLE WITH THE READS OBSERVED, **AND
  RETURNS **THE OBSERVED CLOSURE** — **WHICH IS HOW THE INVENTORY's SCOPE
  SHOULD BE ESTABLISHED IN THE FIRST PLACE.**
- **`the_read_guard(...)` FAILS CLOSED **AT RUN TIME** WHEN **ANY** FILE UNDER
  A GUARDED PREFIX **THAT IS NOT IN THE BOUND IDENTITY** IS OPENED — **SO A
  COMPLETENESS FAILURE IS AN INCIDENT **DURING** THE EXECUTION, **NOT A
  DISCOVERY AFTERWARDS.**

**AND THE COVERAGE IS **BOUNDED, **NOT **IMPLIED** (2026-12-12, THE REVIEWER's
CORRECTION): **THE GUARD COVERS THE **PYTHON-LEVEL** FILE-READING APIs —**
`builtins.open`, `io.open` **AND** `os.open` — **WHICH COVERS
`Path.read_text`/`read_bytes`, `numpy.load`, `zipfile`, `pickle`, `json` **AND**
`pandas`.**

**IT DOES **NOT** COVER: **A NATIVE EXTENSION OPENING A FILE THROUGH **THE C
RUNTIME** (A COMPILED `.pyd`/`.so` CALLING `fopen` DIRECTLY **IS INVISIBLE TO
IT**), **A MEMORY-MAPPED REGION**, **OR **ANOTHER PROCESS's ACCESS.****

**SO THE GUARD IS **ONE** CONTROL AND **NOT **THE ONLY ONE: **THE STORE's
INDEPENDENT DIGEST VERIFICATION **AND** THE READ-ONLY ATTRIBUTE **ARE **THE
COMPLEMENTARY CONTROLS, **AND **THE CLOSURE IS **A PYTHON-LEVEL OBSERVATION** —
**NOT** A CLAIM ABOUT EVERY WAY A BYTE COULD BE READ.**

**THE REVIEWER's PRINCIPLE APPLIES HERE TOO: **DO NOT CONFIRM THE BUILDER's
ASSUMPTIONS — **OBSERVE WHAT THE EXECUTION DID.**
"""

from __future__ import annotations

import builtins
import contextlib
import io
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

__all__ = [
    "ReadGuardError",
    "ReadObservation",
    "record_read_closure",
    "the_read_guard",
    "the_observed_paths",
]


class ReadGuardError(RuntimeError):
    """Raised when the execution reads a file the bound identity does not cover."""


@dataclass
class ReadObservation:
    """**WHAT THE EXECUTION ACTUALLY OPENED.**"""

    the_reads: dict[str, int] = field(default_factory=dict)
    the_guarded_prefixes: tuple[str, ...] = ()

    def the_paths(self) -> list[str]:
        return sorted(self.the_reads)

    def the_bytes_read(self) -> int:
        the_total = 0
        for the_path in self.the_reads:
            try:
                the_total += Path(the_path).stat().st_size
            except OSError:
                pass
        return the_total


def _the_resolve(the_path: Any) -> str:
    try:
        return str(Path(the_path).resolve())
    except (OSError, TypeError, ValueError):
        return str(the_path)


def _the_under(the_resolved: str, the_prefixes: Iterable[str]) -> bool:
    for the_prefix in the_prefixes:
        if the_resolved == the_prefix or the_resolved.startswith(the_prefix.rstrip("\\/") + os.sep):
            return True
    return False


@contextlib.contextmanager
def _the_tracer(the_prefixes: tuple[str, ...], the_sink: dict[str, int],
                the_refuse: Callable[[str], None] | None) -> Iterator[None]:
    """**PATCH `open` AND `os.open` FOR THE DURATION OF THE BLOCK, **AND
    RESTORE THEM EVEN IF THE BLOCK RAISES.**"""
    the_open = builtins.open
    the_io_open = io.open
    the_os_open = os.open

    def the_traced_open(the_file, *the_args, **the_kwargs):
        the_resolved = _the_resolve(the_file)
        if _the_under(the_resolved, the_prefixes):
            the_sink[the_resolved] = the_sink.get(the_resolved, 0) + 1
            if the_refuse is not None:
                the_refuse(the_resolved)
        return the_open(the_file, *the_args, **the_kwargs)

    def the_traced_io_open(the_file, *the_args, **the_kwargs):
        # **`Path.read_bytes()` AND `Path.read_text()` CALL **`io.open` BY NAME**,
        # **SO PATCHING `builtins.open` ALONE DOES **NOT** SEE THEM. **THIS WAS
        # **A REAL HOLE** IN THE GUARD, FOUND BY THE TEST THAT FAILED TO RAISE.**
        the_resolved = _the_resolve(the_file)
        if _the_under(the_resolved, the_prefixes):
            the_sink[the_resolved] = the_sink.get(the_resolved, 0) + 1
            if the_refuse is not None:
                the_refuse(the_resolved)
        return the_io_open(the_file, *the_args, **the_kwargs)

    def the_traced_os_open(the_path, the_flags, *the_args, **the_kwargs):
        the_resolved = _the_resolve(the_path)
        if _the_under(the_resolved, the_prefixes):
            the_sink[the_resolved] = the_sink.get(the_resolved, 0) + 1
            if the_refuse is not None:
                the_refuse(the_resolved)
        return the_os_open(the_path, the_flags, *the_args, **the_kwargs)

    builtins.open = the_traced_open
    io.open = the_traced_io_open
    os.open = the_traced_os_open
    try:
        yield
    finally:
        builtins.open = the_open
        io.open = the_io_open
        os.open = the_os_open


def record_read_closure(the_callable: Callable[[], Any], *,
                         the_guarded_prefixes: Iterable[Path | str]) -> ReadObservation:
    """**RUN A CALLABLE **AND OBSERVE** EVERY FILE IT OPENS UNDER THE GUARDED
    PREFIXES. **THIS IS HOW THE INVENTORY's SCOPE IS ESTABLISHED — **BY
    OBSERVATION, **NOT BY LISTING A DIRECTORY.**"""
    the_prefixes = tuple(str(Path(p).resolve()) for p in the_guarded_prefixes)
    the_sink: dict[str, int] = {}
    with _the_tracer(the_prefixes, the_sink, None):
        the_callable()
    return ReadObservation(the_reads=the_sink, the_guarded_prefixes=the_prefixes)


def the_read_guard(the_identity: Any, *, the_guarded_prefixes: Iterable[Path | str] | None = None,
                   the_root: Path | str | None = None):
    """**A CONTEXT MANAGER THAT FAILS CLOSED ON ANY READ **OUTSIDE** THE BOUND
    IDENTITY.**

    **THE ALLOWED SET IS **THE IDENTITY's INVENTORY**, **RESOLVED AGAINST THE
    IDENTITY's ROOT** — **SO A FILE READ **OUTSIDE** THE ROOT, **OR INSIDE IT
    BUT NOT IN THE INVENTORY, **IS REFUSED.**

    **THE USE IS:**

    ```python
    with the_read_guard(the_identity, the_guarded_prefixes=[the_repo]):
        the_substrate = load_real_icarus(repo=the_repo)
    ```
    """
    the_identity_root = Path(the_root) if the_root is not None else Path(the_identity.the_root)
    the_prefixes = tuple(str(Path(p).resolve()) for p in (the_guarded_prefixes or [the_identity_root]))
    the_allowed = {str((the_identity_root / the_relative).resolve())
                   for the_relative in the_identity.the_files}

    def the_refuse(the_resolved: str) -> None:
        if the_resolved not in the_allowed:
            raise ReadGuardError(
                f"the execution read {the_resolved}, which is not covered by the bound substrate data "
                f"identity: the data identity does not describe everything the execution needs")

    @contextlib.contextmanager
    def the_guard():
        the_sink: dict[str, int] = {}
        with _the_tracer(the_prefixes, the_sink, the_refuse):
            yield ReadObservation(the_reads=the_sink, the_guarded_prefixes=the_prefixes)

    return the_guard()
