"""D8 — the pinned substrate.

**THE PROBLEM THIS EXISTS TO SOLVE.** The SiR repository reached into the
external substrates through **hard-coded paths to their live working trees**,
and the Icarus repository has since advanced. The consequence was measured: the
live tree dropped the window constants the SiR M1 code imports, so eight SiR
test modules stopped collecting, and thirteen further substrate tests changed
behaviour. **A repository bound to a moving external HEAD is not an execution
environment; it is a coin toss.**

**THE FIVE PROPERTIES D8 REQUIRES, AND WHERE EACH IS ENFORCED HERE.**

1. **The manifest identifies the exact pinned substrate commit.**
   `pinned_substrate_from_manifest` reads it from the package manifest, and
   `verify_pinned_modules` re-reads it from the repository, so a manifest that
   names a commit the repository does not have fails.
2. **The execution process resolves imports from that pinned worktree.**
   `prepare_pinned_worktree` creates the worktree at the pinned commit, and
   `pin_substrate` puts it at the front of `sys.path` **and purges any
   already-imported substrate modules**, because a module cached in
   `sys.modules` is invisible to `sys.path` and would silently keep the live
   implementation.
3. **No live external path can silently override the pinned implementation.**
   `verify_pinned_modules` checks the **file each loaded module actually came
   from**, and compares its digest with the pinned blob's digest. A live path
   that won the import is caught by the path check; a live path that won by
   being loaded first is caught by the purge plus the digest check.
4. **The actual loaded implementation is recorded.** `pin_record` reports the
   pinned root, the pinned commit, the per-file digests, the resolved module
   paths, and the shadowing scan. **The record is of what was loaded, not of
   what was intended** — which is the distinction F7 exists to enforce.
5. **A mismatch causes a hard execution failure.** `SubstratePinningError` is
   raised, and the identity module converts it into an
   `IdentityEstablishmentError`, so the unit is **not produced at all**.

**THE DIGESTS ARE PLATFORM-INDEPENDENT.** The pinned digest is the digest of
the **blob** at the pinned commit, and the loaded file is compared after
**normalising its line endings**, because the Icarus repository's policy
(`core.autocrlf=true`) means a checkout's bytes differ from the blob's bytes
while the code is identical. This is the mixed binding form the audit found in
the closed package, and it is not reproduced here.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

#: The environment variables that point the execution path at a pinned
#: worktree. **The defaults in the execution path are unchanged**, so a run that
#: sets nothing behaves exactly as it always has.
PINNED_ICARUS_ROOT_ENV = "SIR_NEXT1_PINNED_ICARUS_ROOT"
PINNED_ALS_SRC_ENV = "SIR_NEXT1_PINNED_ALS_SRC"

#: Where a pinned worktree is created. **It is outside both repositories**, so
#: creating it never dirties either tree.
PINNED_WORKTREE_PARENT = Path(r"C:\Users\user\.sir_next1_pins")


class SubstratePinningError(RuntimeError):
    """Raised when the substrate is not the pinned one, or cannot be shown to be.

    **This is the hard-failure path.** A caller that catches this and proceeds
    to write a unit has defeated D8, exactly as catching an
    `IdentityEstablishmentError` and proceeding would have defeated F7.
    """


@dataclass(frozen=True)
class PinnedSubstrate:
    """One substrate, pinned to one commit, with the digests that prove it."""

    the_name: str
    the_repository: str
    the_commit: str
    the_root: str
    #: relative path -> the sha256 of the **blob** at the pinned commit
    the_files: Mapping[str, str]
    #: the module names that must resolve inside the pinned root
    the_modules: tuple[str, ...]


def _run_git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def blob_sha256(repo: Path, commit: str, relative: str) -> str:
    """The sha256 of a file's **blob** at a commit — the platform-independent
    form. **A checkout's bytes can differ from the blob's bytes** (the Icarus
    repository's `core.autocrlf=true` means it does), so the blob is what a
    binding must be written against."""
    the_result = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{relative}"],
                                capture_output=True)
    if the_result.returncode != 0:
        raise SubstratePinningError(
            f"the pinned file {relative} does not exist at {commit} in {repo}")
    return hashlib.sha256(the_result.stdout).hexdigest()


def normalised_file_sha256(path: Path) -> str:
    """The sha256 of a file on disk **with its line endings normalised to LF**.

    **This is how a loaded file is compared with a blob digest.** The code must
    match exactly; only the line-ending convention may differ, and it is
    recorded rather than ignored."""
    the_data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(the_data).hexdigest()


def prepare_pinned_worktree(repository: Path, commit: str, destination: Path) -> Path:
    """Create (or reuse) a worktree at the pinned commit, and prove it is there.

    **Reuse is verified, not assumed**: an existing worktree at the wrong
    commit is a hard failure, not a silently re-pointed directory."""
    repository = Path(repository)
    destination = Path(destination)
    if destination.exists():
        the_head = _run_git(destination, "rev-parse", "HEAD").stdout.strip()
        if the_head != commit:
            raise SubstratePinningError(
                f"the pinned worktree {destination} is at {the_head!r}, not the pinned commit {commit!r}")
        # **THE REUSE MUST ALSO PROVE THE TREE IS UNMODIFIED.** A worktree at the
        # right commit with an edited file in it is NOT the pinned substrate, and
        # a HEAD check alone would accept it.
        the_dirty = _run_git(destination, "status", "--porcelain").stdout.strip()
        if the_dirty:
            raise SubstratePinningError(
                f"the pinned worktree {destination} is at the pinned commit but is NOT CLEAN: {the_dirty[:160]}")
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    the_result = _run_git(repository, "worktree", "add", "--detach", str(destination), commit)
    if the_result.returncode != 0:
        raise SubstratePinningError(
            f"the pinned worktree could not be created at {commit}: {the_result.stderr.strip()[:200]}")
    return destination


def pinned_substrate_from_manifest(manifest_path: Path, name: str) -> PinnedSubstrate:
    """Read one substrate's pin out of the package manifest.

    **The manifest is the single source of the pin**, so the commit, the root
    and the digests cannot disagree with one another."""
    the_manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    the_block = the_manifest.get("the_pinned_substrate", {}).get(name)
    if not isinstance(the_block, Mapping):
        raise SubstratePinningError(
            f"the manifest does not pin the {name} substrate: the_pinned_substrate.{name} is absent")
    for the_key in ("the_repository", "the_commit", "the_root", "the_files", "the_modules"):
        if the_key not in the_block:
            raise SubstratePinningError(
                f"the manifest's {name} pin is incomplete: {the_key} is absent")
    return PinnedSubstrate(
        the_name=name,
        the_repository=str(the_block["the_repository"]),
        the_commit=str(the_block["the_commit"]),
        the_root=str(the_block["the_root"]),
        the_files={str(k): str(v) for k, v in dict(the_block["the_files"]).items()},
        the_modules=tuple(str(m) for m in the_block["the_modules"]),
    )


def purge_substrate_modules(modules: Sequence[str]) -> tuple[str, ...]:
    """Remove the substrate's modules from `sys.modules`, so the next import
    comes from `sys.path` rather than from a cache.

    **THIS IS THE SILENT-OVERRIDE DEFECT.** A module imported earlier from the
    live tree stays the live tree no matter what `sys.path` says afterwards,
    and `import fly.plasticity` would hand back the cached live module without
    a word. **The purge is what makes the path check meaningful.**
    """
    the_purged: list[str] = []
    for the_module in modules:
        for the_name in [the_module] + [the_part for the_part in list(sys.modules)
                                         if the_part.startswith(f"{the_module}.")]:
            if the_name in sys.modules:
                del sys.modules[the_name]
                the_purged.append(the_name)
    return tuple(the_purged)


def _the_source_relative(the_path: Path, the_root: Path) -> str:
    """The repository-relative path of a loaded file, **including the case where
    the loader used a byte-code cache** (`__pycache__/foo.cpython-311.pyc` maps
    back to `foo.py`, which is the file the pinned commit actually binds)."""
    the_parts = list(the_path.relative_to(the_root).parts)
    if the_parts and the_parts[-1].endswith((".pyc", ".pyo")):
        the_stem = the_parts[-1].split(".")[0] + ".py"
        the_parts = [the_stem if the_part == the_parts[-1] else the_part for the_part in the_parts]
    return "/".join(the_parts)


def _is_inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError):
        return False


def verify_pinned_modules(pin: PinnedSubstrate) -> dict[str, Any]:
    """Verify that what was loaded IS the pinned substrate. **Raise on any
    mismatch.**

    * **The path check**: every named module must have been loaded from inside
      the pinned root. A module loaded from the live tree fails here.
    * **The digest check**: every pinned file's normalised digest must equal
      the pinned blob's digest. A file that was edited in place fails here,
      even though it sits in the right directory.
    * **The shadowing scan**: any other `sys.path` entry that could supply the
      same module is reported, so an override is visible in the record even
      when it did not win.
    """
    the_root = Path(pin.the_root)
    if not the_root.exists():
        raise SubstratePinningError(f"the pinned root does not exist: {the_root}")
    the_resolved: dict[str, str] = {}
    for the_module in pin.the_modules:
        the_loaded = sys.modules.get(the_module)
        if the_loaded is None:
            raise SubstratePinningError(
                f"the pinned module {the_module} was never imported, so its implementation "
                "cannot be shown to be the pinned one")
        the_file = getattr(the_loaded, "__file__", None)
        if not the_file:
            raise SubstratePinningError(
                f"the pinned module {the_module} has no file, so its origin cannot be established")
        the_path = Path(the_file)
        if not _is_inside(the_path, the_root):
            raise SubstratePinningError(
                f"the module {the_module} was loaded from {the_path}, which is OUTSIDE the pinned "
                f"root {the_root}: a live path has overridden the pinned implementation")
        the_resolved[the_module] = str(the_path)
    the_digests: dict[str, str] = {}
    for the_relative, the_expected in sorted(pin.the_files.items()):
        the_path = the_root / the_relative
        if not the_path.exists():
            raise SubstratePinningError(
                f"the pinned file is absent from the pinned root: {the_relative}")
        the_actual = normalised_file_sha256(the_path)
        if the_actual != the_expected:
            raise SubstratePinningError(
                f"the pinned file {the_relative} does not match the pinned commit's blob: "
                f"{the_actual[:16]} != {the_expected[:16]}")
        the_digests[the_relative] = the_actual
    # **EVERY MODULE ACTUALLY LOADED FROM THE PINNED ROOT IS VERIFIED AGAINST
    # **ITS OWN BLOB AT THE PINNED COMMIT**, NOT ONLY AGAINST THE ENUMERATED
    # LIST. THE ENUMERATED FILES ARE THE MINIMUM BINDING; **THE FILES THE
    # EXECUTION ACTUALLY LOADS ARE THE ONES THAT MATTER, AND A PIN THAT ONLY
    # CHECKS A LIST CANNOT CATCH AN EDIT TO A FILE IT DID NOT THINK TO LIST.**
    #
    # **THIS WAS A REAL DEFECT, FOUND BY THE SECOND COLD REVIEW: THE LOOP BELOW
    # ITERATED `the_resolved`, WHICH IS BUILT **ONLY** FROM `pin.the_modules`,
    # SO A MODULE THE EXECUTION LOADED BUT THE MANIFEST DID NOT ENUMERATE WAS
    # NEVER BLOB-CHECKED. **THE PROVEN BYPASS: PIN A PACKAGE LISTING ONLY THE
    # TOP MODULE AND ITS `__init__.py`, IMPORT A SUBMODULE, EDIT THE
    # SUBMODULE IN PLACE, AND THE VERIFICATION PASSED. THE CONCRETE INSTANCE:
    # `fly/dynamics/__init__.py` IS LOADED AS THE PARENT OF THE ENUMERATED
    # `fly.dynamics.lif`, AND AN IN-PLACE EDIT TO IT WAS NOT CAUGHT.**
    the_repository = Path(pin.the_repository)
    the_pinned_tops = {the_name.split(".")[0] for the_name in pin.the_modules}
    the_pinned_tops |= {Path(the_relative).parts[0] for the_relative in pin.the_files
                        if Path(the_relative).parts}
    # **(i) EVERY MODULE LOADED FROM THE PINNED ROOT IS COLLECTED - **WHETHER OR
    # **NOT IT WAS ENUMERATED.**
    the_loaded_from_the_root: dict[str, str] = {}
    for the_name, the_module in list(sys.modules.items()):
        if the_module is None:
            continue
        the_file = getattr(the_module, "__file__", None)
        if not the_file:
            continue
        the_path = Path(the_file)
        if _is_inside(the_path, the_root):
            the_loaded_from_the_root[the_name] = str(the_path)
    # **(ii) A MODULE UNDER A PINNED PACKAGE NAME THAT CAME FROM **OUTSIDE** THE
    # **PINNED ROOT IS A SHADOW THAT WON, AND IT FAILS CLOSED.**
    for the_name, the_module in list(sys.modules.items()):
        if the_name.split(".")[0] not in the_pinned_tops:
            continue
        the_file = getattr(the_module, "__file__", None)
        if not the_file:
            continue
        the_path = Path(the_file)
        if not _is_inside(the_path, the_root):
            raise SubstratePinningError(
                f"the module {the_name} is under a pinned package name but was loaded from {the_path}, "
                f"which is OUTSIDE the pinned root {the_root}: a live path has overridden the pinned "
                f"implementation")
    # **(iii) EACH LOADED FILE IS COMPARED WITH **ITS OWN BLOB AT THE PINNED
    # **COMMIT** - **THE FILE'S CONTENT, NOT ITS NAME ON A LIST.**
    the_checked: set[str] = set()
    for the_module, the_resolved_path in sorted(the_loaded_from_the_root.items()):
        the_relative = _the_source_relative(Path(the_resolved_path), the_root)
        if the_relative in the_checked:
            continue
        the_checked.add(the_relative)
        the_blob = subprocess.run(["git", "-C", str(the_repository), "show", f"{pin.the_commit}:{the_relative}"],
                                  capture_output=True).stdout
        if not the_blob:
            raise SubstratePinningError(
                f"the loaded module {the_module} comes from {the_relative}, which does not exist at the "
                f"pinned commit {pin.the_commit}")
        the_expected = hashlib.sha256(the_blob.replace(b"\r\n", b"\n")).hexdigest()
        the_actual = normalised_file_sha256(Path(the_resolved_path))
        if the_actual != the_expected:
            raise SubstratePinningError(
                f"the loaded module {the_module} does not match its blob at the pinned commit: "
                f"{the_actual[:16]} != {the_expected[:16]}")
        the_digests[the_relative] = the_actual
    the_shadowing: list[str] = []
    for the_entry in sys.path:
        if not the_entry:
            continue
        the_candidate = Path(the_entry)
        for the_module in pin.the_modules:
            if _is_inside(the_candidate, the_root):
                continue
            if (the_candidate / the_module.replace(".", "/") / "__init__.py").exists():
                the_shadowing.append(f"{the_entry} (could supply {the_module})")
    return {
        "the_resolved_module_paths": the_resolved,
        "the_verified_digests": the_digests,
        "the_shadowing_candidates": sorted(set(the_shadowing)),
    }


@contextmanager
def pin_substrate(pin: PinnedSubstrate) -> Iterator[PinnedSubstrate]:
    """Put the pinned substrate at the front of the import path for the duration
    of the block, purge anything already imported from elsewhere, and verify
    afterwards that the pinned implementation is what ran."""
    the_root = Path(pin.the_root)
    the_purged = purge_substrate_modules(pin.the_modules)
    the_inserted = str(the_root) not in sys.path
    if the_inserted:
        sys.path.insert(0, str(the_root))
    try:
        yield pin
    finally:
        if the_inserted and str(the_root) in sys.path:
            sys.path.remove(str(the_root))
        # **THE VERIFICATION IS NOT OPTIONAL AND NOT DEFERRED TO THE CALLER.**
        verify_pinned_modules(pin)


def pinned_loader_kwargs(pin: PinnedSubstrate) -> dict[str, Any]:
    """The keyword arguments that bind a **frozen** loader to the pinned root.

    **THE FROZEN LOADERS ARE ALREADY PARAMETERISABLE**, WHICH IS WHY D8 DOES NOT
    REQUIRE EDITING ANY BOUND FILE:

    * `src/integration/icarus_real.py` -> `load_real_icarus(repo=...)`;
    * `src/integration/als_real.py` -> its loader takes `repo=...` and inserts it
      at the front of `sys.path` itself.

    **SO THE PIN IS APPLIED BY THE RUNNER PASSING THE PINNED ROOT, AND THE TWO
    BOUND FILES OF THE CLOSED SiR-ICE PACKAGE REMAIN BIT-IDENTICAL TO WHAT WAS
    FROZEN.** THAT MATTERS: editing them would have broken the closed package's
    48-file binding, and the audit's whole point is that frozen evidence is not
    rewritten to make a new experiment look stronger.
    """
    the_root = Path(pin.the_root)
    if pin.the_name == "ICARUS":
        return {"repo": the_root}
    return {"repo": the_root / "src"}


@contextmanager
def run_with_pinned_substrate(pins: Sequence[PinnedSubstrate]) -> Iterator[dict[str, Any]]:
    """Run a block against the pinned substrates, and prove it afterwards.

    **THIS IS THE ENTRY POINT NEXT-1's RUNNER USES.** It purges any
    already-imported substrate modules, puts the pinned roots at the front of
    `sys.path`, yields the loader keyword arguments for each substrate, and
    then verifies that what was loaded IS what was pinned.
    """
    the_kwargs: dict[str, Any] = {}
    the_inserted: list[str] = []
    the_purged: list[str] = []
    for the_pin in pins:
        the_purged.extend(purge_substrate_modules(the_pin.the_modules))
        the_root = Path(the_pin.the_root)
        the_root_str = str(the_root)
        if the_root_str not in sys.path:
            sys.path.insert(0, the_root_str)
            the_inserted.append(the_root_str)
        the_kwargs[the_pin.the_name] = pinned_loader_kwargs(the_pin)
    try:
        yield the_kwargs
    finally:
        for the_root_str in the_inserted:
            if the_root_str in sys.path:
                sys.path.remove(the_root_str)
        # **THE VERIFICATION IS NOT OPTIONAL AND NOT DEFERRED TO THE CALLER.**
        for the_pin in pins:
            verify_pinned_modules(the_pin)


def pin_record(pin: PinnedSubstrate, verification: Mapping[str, Any]) -> dict[str, Any]:
    """The record of **what was loaded**, bound into the unit's envelope.

    **It reports the resolved module paths and the verified digests** — not the
    intended root and not the configuration — because a configuration
    declaration is not proof of execution identity, and the same is true of a
    pin."""
    the_body = {
        "the_schema": "sir-next1-pinned-substrate-v1",
        "the_name": pin.the_name,
        "the_repository": pin.the_repository,
        "the_commit": pin.the_commit,
        "the_root": pin.the_root,
        "the_files": dict(pin.the_files),
        "the_modules": list(pin.the_modules),
        "the_resolved_module_paths": dict(verification["the_resolved_module_paths"]),
        "the_verified_digests": dict(verification["the_verified_digests"]),
        "the_shadowing_candidates": list(verification["the_shadowing_candidates"]),
        "the_verdict": "PINNED",
    }
    the_body["the_record_digest"] = hashlib.sha256(
        json.dumps(the_body, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    return the_body


def verify_pin_record(record: Mapping[str, Any]) -> None:
    """Re-verify a pin record's own digest, so a post-hoc edit is detected."""
    the_copy = {k: v for k, v in record.items() if k != "the_record_digest"}
    the_expected = hashlib.sha256(
        json.dumps(the_copy, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    if record.get("the_record_digest") != the_expected:
        raise SubstratePinningError(
            "the pinned-substrate record's digest does not recompute: the record was edited after the fact")
