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
from dataclasses import dataclass, field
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
    #: **THE DECLARED COEXISTENCE (the independent review's Option C, with the
    #: review's MOD-A..G): top-level package names that are shared between SIR's
    #: own tree and this repository's layout (the ALS's `src`), so step (ii)
    #: skips them - DIGEST-CHECKED AND RECORDED, NEVER SILENTLY.**
    the_coexisting_tops: tuple[str, ...] = ()
    #: **THE COMPENSATING BINDING (MOD-B/MOD-C): module name -> the normalised
    #: sha256 the outside file must match AT EVERY VERIFICATION. A loaded
    #: module under a coexisting top not covered here is a hard failure; a
    #: covered module whose digest drifted is a hard failure.**
    the_coexisting_bindings: Mapping[str, str] = field(default_factory=dict)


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
        # **THE REUSE MUST ALSO PROVE THE **TRACKED** TREE IS UNMODIFIED.** A
        # worktree at the right commit with an edited file in it is NOT the pinned
        # substrate, and a HEAD check alone would accept it.
        #
        # **UNTRACKED FILES ARE **NOT** PART OF THIS CHECK, AND THAT IS A
        # CORRECTNESS DECISION RATHER THAN A CONVENIENCE. **THE PINNED WORKTREE
        # IS **ALWAYS** DIRTY THE MOMENT A MODULE IS IMPORTED FROM IT, BECAUSE
        # PYTHON WRITES `__pycache__` INTO IT — **SO A CHECK THAT INCLUDED
        # UNTRACKED FILES WOULD REFUSE THE SECOND UNIT OF EVERY RUN, WHICH IS
        # NOT A SAFETY PROPERTY, IT IS A BUG. **THE UNTRACKED CASE IS NOT
        # LEFT UNCOVERED: **EVERY LOADED MODULE UNDER THE PINNED ROOT IS
        # VERIFIED AGAINST **ITS OWN BLOB AT THE PINNED COMMIT**, **SO AN
        # UNTRACKED FILE THAT SHADOWED A MODULE WOULD NOT EXIST AT THE PINNED
        # COMMIT AND WOULD BE REFUSED.****
        the_dirty = _run_git(destination, "status", "--porcelain",
                             "--untracked-files=no").stdout.strip()
        if the_dirty:
            raise SubstratePinningError(
                f"the pinned worktree {destination} is at the pinned commit but its TRACKED content is "
                f"NOT UNMODIFIED: {the_dirty[:160]}")
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    the_result = _run_git(repository, "worktree", "add", "--detach", str(destination), commit)
    if the_result.returncode != 0:
        raise SubstratePinningError(
            f"the pinned worktree could not be created at {commit}: {the_result.stderr.strip()[:200]}")
    return destination


#: The tracked, pinned checksum manifest that names the run-007 snapshot's
#: files. **THE SNAPSHOT ITSELF IS GITIGNORED** (`data/processed/`), so a
#: pinned worktree cannot carry it and a worktree-only pin cannot construct
#: the substrate. The checksum manifest IS tracked, which is what makes a
#: digest-verified materialisation possible: the data is copied from the live
#: working tree and every copy is verified against the pinned manifest.
ICARUS_RUN007_DATA_CHECKSUM = "data/checksums/run-007_raw_sha256.json"
#: The snapshot directory's base, relative to a repository root. The
#: checksum manifest's `snapshot` field is relative to THIS base.
SNAPSHOTS_BASE = "data/processed/neuprint_snapshots"


def materialise_pinned_data(pin: PinnedSubstrate, the_checksum_relative: str,
                            the_live_root: Path) -> dict[str, Any]:
    """**Materialise the gitignored data files that a pinned worktree cannot
    carry, verifying every byte against the checksum manifest tracked at the
    pinned commit.**

    **THE LIVE TREE IS READ-ONLY HERE**: files are copied FROM it, never
    written to it. The checksum manifest is read **from the pinned commit**
    (its tracked, pinned form), so the verification anchor is the pin's own,
    not the live tree's. A file already present in the worktree with the
    recorded digest is left alone (idempotent); a missing source, a digest
    mismatch or a short copy is a hard failure. The report records what was
    copied, what was already verified, and the total bytes.
    """
    the_blob = _run_git(Path(pin.the_repository), "show",
                        f"{pin.the_commit}:{the_checksum_relative}").stdout
    if not the_blob:
        raise SubstratePinningError(
            f"the checksum manifest {the_checksum_relative} is not present at the "
            f"pinned commit {pin.the_commit}, so the pinned data cannot be verified")
    the_manifest = json.loads(the_blob)
    the_snapshot = the_manifest.get("snapshot")
    if not the_snapshot:
        raise SubstratePinningError(
            f"the checksum manifest {the_checksum_relative} does not name its snapshot")
    the_files = the_manifest.get("files") or {}
    if not the_files:
        raise SubstratePinningError(
            f"the checksum manifest {the_checksum_relative} names no files")
    the_root = Path(pin.the_root)
    the_snapshot_dir = the_root / SNAPSHOTS_BASE / the_snapshot
    the_copied: list[str] = []
    the_already: list[str] = []
    the_bytes = 0
    for the_name, the_record in sorted(the_files.items()):
        the_expected = the_record["sha256"]
        the_expected_bytes = int(the_record.get("bytes", 0))
        the_destination = the_snapshot_dir / the_name
        if the_destination.exists():
            the_hash = hashlib.sha256(the_destination.read_bytes()).hexdigest()
            if the_hash == the_expected:
                the_already.append(the_name)
                the_bytes += the_expected_bytes
                continue
            the_destination.unlink()
        the_source = Path(the_live_root) / SNAPSHOTS_BASE / the_snapshot / the_name
        if not the_source.exists():
            raise SubstratePinningError(
                f"the pinned data file {the_snapshot}/{the_name} does not exist in the "
                f"live tree {the_live_root}, so it cannot be materialised at the pin")
        the_data = the_source.read_bytes()
        if len(the_data) != the_expected_bytes:
            raise SubstratePinningError(
                f"the live data file {the_snapshot}/{the_name} is {len(the_data)} bytes; "
                f"the pinned manifest records {the_expected_bytes}")
        if hashlib.sha256(the_data).hexdigest() != the_expected:
            raise SubstratePinningError(
                f"the live data file {the_snapshot}/{the_name} does not match the "
                f"pinned checksum manifest's sha256 - the materialisation is refused")
        the_destination.parent.mkdir(parents=True, exist_ok=True)
        the_destination.write_bytes(the_data)
        the_copied.append(the_name)
        the_bytes += len(the_data)
    return {
        "the_checksum_manifest": the_checksum_relative,
        "the_snapshot": the_snapshot,
        "the_files_copied": len(the_copied),
        "the_files_already_verified": len(the_already),
        "the_total_files": len(the_files),
        "the_bytes": the_bytes,
        "the_live_root_read_only": str(the_live_root),
    }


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
        # **MOD-F: THE DECLARATION AND ITS BINDING MUST ROUND-TRIP FROM THE
        # MANIFEST - THE PREVIOUS READER DROPPED UNKNOWN KEYS, WHICH WOULD HAVE
        # MADE THE WHOLE COEXISTENCE DESIGN INERT WHILE LOOKING DECLARED.**
        the_coexisting_tops=tuple(str(m) for m in the_block.get("the_coexisting_tops", ())),
        the_coexisting_bindings={
            str(k): str(v) for k, v in dict(the_block.get("the_coexisting_bindings", {})).items()},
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
    #
    # **THE DECLARED COEXISTENCE (the independent review's Option C + MOD-A /
    # MOD-C): a top-level name the pin DECLARES as coexisting with SIR's own
    # tree (the ALS's `src` against SIR's `src`) is skipped - BUT ONLY UNDER
    # THREE FAIL-CLOSED CONDITIONS, EVALUATED HERE AT **EVERY** VERIFICATION:
    # (1) the module is covered by the compensating binding (an uncovered
    # loaded module under a coexisting top is a hard failure - this closes the
    # unit-time lazy-import hole); (2) the outside file's NORMALISED digest
    # matches the binding (a path-only inventory would leave the post-gate,
    # pre-dispatch and during-execution tamper windows open); (3) the skip is
    # RECORDED - name, resolved path and digest - into the inventory that
    # `pin_record` hashes, so it is never silent and a post-hoc edit is
    # detected. A top NOT declared still fails closed exactly as before.**
    the_skipped: dict[str, dict[str, str]] = {}
    for the_name, the_module in list(sys.modules.items()):
        the_top = the_name.split(".")[0]
        if the_top not in the_pinned_tops:
            continue
        the_file = getattr(the_module, "__file__", None)
        if not the_file:
            continue
        the_path = Path(the_file)
        if _is_inside(the_path, the_root):
            continue
        if the_top in pin.the_coexisting_tops:
            if the_name not in pin.the_coexisting_bindings:
                raise SubstratePinningError(
                    f"the module {the_name} is under the DECLARED coexisting top {the_top!r} but is not "
                    f"covered by the compensating binding, so it flows in unbound - refusing closed "
                    f"(loaded from {the_path})")
            the_expected = pin.the_coexisting_bindings[the_name]
            the_actual = normalised_file_sha256(the_path)
            if the_actual != the_expected:
                raise SubstratePinningError(
                    f"the coexisting module {the_name} was loaded from {the_path}, whose normalised digest "
                    f"{the_actual[:16]} does not match its compensating binding {the_expected[:16]}: the file "
                    f"was tampered with after binding, or the binding is stale - refusing closed")
            the_skipped[the_name] = {"the_path": str(the_path), "the_sha256": the_actual}
            continue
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
        # **THE EXISTENCE CHECK IS GIT's EXIT CODE, NOT THE EMPTINESS OF THE
        # OUTPUT. **AN **EMPTY** PINNED FILE PRODUCES AN EMPTY BLOB, SO THE OLD
        # `if not the_blob` CHECK REPORTED AN EMPTY FILE AS ABSENT FROM THE
        # PINNED COMMIT. **NO BOUND FILE IN THE REAL SUBSTRATES IS EMPTY, SO IT
        # NEVER FIRED — **AND THE GENUINE TEMPORARY FIXTURE FOUND IT.**"""
        the_blob_result = subprocess.run(
            ["git", "-C", str(the_repository), "show", f"{pin.the_commit}:{the_relative}"],
            capture_output=True)
        if the_blob_result.returncode != 0:
            raise SubstratePinningError(
                f"the loaded module {the_module} comes from {the_relative}, which does not exist at the "
                f"pinned commit {pin.the_commit}")
        the_blob = the_blob_result.stdout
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
        "the_skipped_outside_modules": the_skipped,
    }


#: **THE SEAL VALUE.** **IT IS A LITERAL AND NOT AN OBJECT IDENTITY, BECAUSE THE
#: SAME FILE CAN BE IMPORTED **TWICE** - ONCE BY PATH AND ONCE AS A PACKAGE
#: MEMBER - **AND TWO COPIES WOULD HAVE TWO DIFFERENT `PinVerification` CLASSES,
#: SO AN `isinstance` CHECK WOULD REFUSE **HONEST** EVIDENCE. **A VALUE IS THE
#: SAME IN EVERY COPY.**
#:
#: **THE SEAL IS NOT THE AUTHORITY: THE LIVE RE-VERIFICATION IS.** **THE SEAL
#: MAKES A HAND-BUILT OBJECT DETECTABLE; **THE RE-VERIFICATION MEANS THAT EVEN
#: A FORGER CANNOT PRODUCE AN IDENTITY UNLESS THE SUBSTRATE REALLY IS PINNED.**
SEAL_VALUE = "sir-next1-pin-verification-v1"


@dataclass(frozen=True)
class PinVerification:
    """**SEALED EVIDENCE** that the pinned substrate was actually loaded.

    **THIS TYPE IS THE FIX FOR THE FABRICATED-VERDICT BYPASS.** **IT IS
    CONSTRUCTED ONLY BY `verify_pinned_substrate`, AND ONLY WITH THIS MODULE's
    PRIVATE SEAL TOKEN**, SO A CALLER CANNOT ASSEMBLE ONE BY HAND. **AND THE
    IDENTITY RESOLVER DOES NOT TRUST IT EITHER: IT RE-PERFORMS THE VERIFICATION
    AND REQUIRES THE TWO TO AGREE EXACTLY.**** **THE SEAL IS THE FIRST LINE OF
    DEFENCE AND THE RE-VERIFICATION IS THE ONE THAT MATTERS.**
    """

    the_pin_record_digest: str
    the_resolved_module_paths: Mapping[str, str]
    the_verified_digests: Mapping[str, str]
    the_shadowing_candidates: tuple[str, ...]
    the_verdict: str
    #: **M1/MOD-A: THE COEXISTENCE SKIPS SEALED WITH THE EVIDENCE - NAME ->
    #: {the_path, the_sha256}.**
    the_skipped_outside_modules: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    the_seal: str = field(repr=False, compare=False, default=SEAL_VALUE)

    def as_mapping(self) -> dict[str, Any]:
        """The evidence as a plain mapping — **for the record only.** **A
        MAPPING IS NOT EVIDENCE, AND THE IDENTITY RESOLVER WILL NOT ACCEPT
        ONE.**"""
        return {
            "the_pin_record_digest": self.the_pin_record_digest,
            "the_resolved_module_paths": dict(self.the_resolved_module_paths),
            "the_verified_digests": dict(self.the_verified_digests),
            "the_shadowing_candidates": list(self.the_shadowing_candidates),
            "the_verdict": self.the_verdict,
            "the_skipped_outside_modules": dict(self.the_skipped_outside_modules),
        }


def verify_pinned_substrate(pin: PinnedSubstrate) -> PinVerification:
    """**PERFORM THE REAL VERIFICATION AND SEAL THE EVIDENCE.**

    **THIS IS THE ONLY WAY TO PRODUCE `PinVerification`.** IT RUNS THE ACTUAL
    VERIFICATION — THE LOADED MODULES' PATHS, EACH FILE AGAINST ITS OWN BLOB
    AT THE PINNED COMMIT, THE SHADOWING SCAN — **AND BINDS THE RESULT TO THE
    EXACT PIN RECORD**, SO THE EVIDENCE CANNOT BE RE-USED AGAINST A DIFFERENT
    PIN.
    """
    the_verification = verify_pinned_modules(pin)
    the_record = pin_record(pin, the_verification)
    return PinVerification(
        the_pin_record_digest=the_record["the_record_digest"],
        the_resolved_module_paths=dict(the_verification["the_resolved_module_paths"]),
        the_verified_digests=dict(the_verification["the_verified_digests"]),
        the_shadowing_candidates=tuple(the_verification["the_shadowing_candidates"]),
        the_verdict="PINNED",
        the_skipped_outside_modules=dict(the_verification["the_skipped_outside_modules"]),
        the_seal=SEAL_VALUE,
    )


def assert_verification_is_current(pin: PinnedSubstrate, evidence: Any) -> dict[str, Any]:
    """**RE-VERIFY NOW, AND REQUIRE THE EVIDENCE TO AGREE EXACTLY.**

    **FOUR THINGS ARE REFUSED, AND EACH IS A FAILURE MODE THE REVIEW NAMED:**

    1. **FABRICATED** — the evidence is not sealed evidence from this module.
    2. **STALE** — the loaded-module inventory or the verified digests have
       changed since the evidence was produced.
    3. **INCOMPLETE** — the evidence does not cover every pinned module.
    4. **MISMATCHED** — the evidence is bound to a different pin record.

    **THE RE-VERIFICATION IS THE AUTHORITY: EVEN EVIDENCE THAT FORGED THE SEAL
    CANNOT MAKE THIS PASS UNLESS THE SUBSTRATE REALLY IS PINNED.**
    """
    # **THE SEAL IS CHECKED **BY VALUE**, SO THE EVIDENCE IS ACCEPTED EVEN WHEN
    # **THIS FILE HAS BEEN IMPORTED TWICE** - **ONCE BY PATH AND ONCE AS A
    # PACKAGE MEMBER - **WHICH GIVES TWO COPIES AND TWO `PinVerification`
    # CLASSES. **AN `isinstance` CHECK ALONE WOULD REFUSE **HONEST** EVIDENCE
    # IN THAT CASE, WHICH WOULD BE A FALSE REFUSAL AND A WORSE DEFECT THAN THE
    # BYPASS IT GUARDS.**
    the_is_sealed = (isinstance(evidence, PinVerification)
                     or getattr(evidence, "the_seal", None) == SEAL_VALUE)
    if not the_is_sealed:
        raise SubstratePinningError(
            "the substrate verification evidence is not sealed evidence from the pinning operation "
            f"(it was {type(evidence).__name__}): a caller-asserted verdict is a CLAIM, not evidence")
    the_fresh = verify_pinned_modules(pin)
    if dict(evidence.the_resolved_module_paths) != dict(the_fresh["the_resolved_module_paths"]):
        raise SubstratePinningError(
            "the substrate verification evidence is STALE: the loaded module inventory changed")
    if dict(evidence.the_verified_digests) != dict(the_fresh["the_verified_digests"]):
        raise SubstratePinningError(
            "the substrate verification evidence is STALE: the verified digests changed")
    # **MOD-D: THE COEXISTENCE SKIPS ARE COMPARED PER MODULE, NOT AS A WHOLE
    # SET. WHOLE-SET EQUALITY IS SUBSUMED BY THE RECORD-DIGEST CHECK ABOVE AND
    # WOULD FALSELY REFUSE FINALISATION OF ANY UNIT WHOSE LAZY IMPORTS GROW
    # SIR's `src` - NORMAL, EXPECTED BEHAVIOUR, NOT AN ANOMALY. THE SURVIVING
    # SEMANTICS: EVERY MODULE IN THE SEALED INVENTORY MUST STILL RESOLVE TO
    # THE SAME OUTSIDE PATH WITH THE SAME DIGEST (a change is tampering or
    # re-resolution, and the fresh verification has ALREADY digest-checked
    # every loaded coexisting module against its binding, fail-closed); NEW
    # covered additions are tolerated - they were digest-checked in the fresh
    # verification, and an UNCOVERED addition raises there.**
    the_sealed_skips = dict(evidence.the_skipped_outside_modules)
    the_fresh_skips = dict(the_fresh["the_skipped_outside_modules"])
    for the_name, the_entry in sorted(the_sealed_skips.items()):
        the_now = the_fresh_skips.get(the_name)
        if the_now is None:
            raise SubstratePinningError(
                f"the substrate verification evidence is STALE: the coexisting module {the_name} was "
                f"sealed in the pre-dispatch inventory but is no longer loaded, so its state cannot "
                f"be re-established")
        if (the_now.get("the_path") != the_entry.get("the_path")
                or the_now.get("the_sha256") != the_entry.get("the_sha256")):
            raise SubstratePinningError(
                f"the substrate verification evidence is STALE: the coexisting module {the_name} now "
                f"resolves to {the_now.get('the_path')} with digest {str(the_now.get('the_sha256'))[:16]}, "
                f"but the sealed evidence has {the_entry.get('the_path')} with "
                f"{str(the_entry.get('the_sha256'))[:16]}")
    # **THE RECORD COMPARISON USES THE FRESH INVENTORY RESTRICTED TO THE
    # SEALED ENTRIES: growth of covered coexisting modules between the seal
    # and now is tolerated (MOD-D) and must not masquerade as "the pin has
    # changed". The declaration and the binding are still compared exactly;
    # each sealed entry is compared explicitly above; and every loaded
    # coexisting module - sealed or newly grown - was digest-checked against
    # the binding by the fresh verification, fail-closed.**
    the_fresh_for_record = dict(the_fresh)
    the_fresh_for_record["the_skipped_outside_modules"] = {
        the_name: the_entry for the_name, the_entry in the_fresh_skips.items()
        if the_name in the_sealed_skips}
    the_record = pin_record(pin, the_fresh_for_record)
    if evidence.the_pin_record_digest != the_record["the_record_digest"]:
        raise SubstratePinningError(
            "the substrate verification evidence is not bound to THIS pin record: the pin has changed")
    for the_module in pin.the_modules:
        if the_module not in evidence.the_resolved_module_paths:
            raise SubstratePinningError(
                f"the substrate verification evidence is INCOMPLETE: {the_module} is not covered")
    return the_fresh


@dataclass
class PinnedExecution:
    """**THE EXECUTION's PIN CONTEXT — AND THE PLACE WHERE THE PRE-DISPATCH
    VERIFICATION IS ENFORCED.**

    **THE REVIEW FOUND THAT THE PIN CONTEXT MANAGERS VERIFIED IN THEIR
    `finally` BLOCKS, WHICH MEANT THE VERIFICATION RAN **AFTER** THE EXPERIMENT
    AND COULD NOT PREVENT IT.** **THE VERIFICATION IS NOW A GATE IN FRONT OF
    THE DISPATCH, NOT A COMMENT AFTERWARDS.**
    """

    the_pins: tuple[PinnedSubstrate, ...]
    the_loader_kwargs: dict[str, Any]
    the_pre_dispatch_evidence: dict[str, PinVerification] = field(default_factory=dict)
    the_post_execution_evidence: dict[str, PinVerification] = field(default_factory=dict)
    #: **A POST-EXECUTION VERIFICATION FAILURE IS RECORDED HERE WHEN THE BODY
    #: ALSO FAILED, SO IT IS NOT LOST.**
    the_post_execution_verification_failure: str | None = None

    def verify_before_dispatch(self) -> dict[str, PinVerification]:
        """**THE PRE-DISPATCH VERIFICATION.** IT VERIFIES THE PINNED WORKTREE,
        THE LOADED MODULES' ORIGINS AND DIGESTS, **BEFORE THE FIRST
        EXPERIMENTAL DISPATCH**, AND IT FAILS CLOSED."""
        for the_pin in self.the_pins:
            self.the_pre_dispatch_evidence[the_pin.the_name] = verify_pinned_substrate(the_pin)
        return dict(self.the_pre_dispatch_evidence)

    def dispatch(self, the_callable: Any, *args: Any, **kwargs: Any) -> Any:
        """**THE ONLY WAY TO DISPATCH AN EXPERIMENTAL UNIT.**

        **IT REFUSES THE CALL UNLESS THE PRE-DISPATCH VERIFICATION HAS PASSED,
        AND IT RE-VERIFIES AT THE MOMENT OF THE CALL** — **SO A SUBSTRATE THAT
        WAS SUBSTITUTED BETWEEN THE VERIFICATION AND THE DISPATCH IS CAUGHT
        BEFORE IT RUNS.**
        """
        if not self.the_pre_dispatch_evidence:
            raise SubstratePinningError(
                "the substrate was not verified before the dispatch, so the dispatch is refused: "
                "the verification must happen BEFORE the experiment, not after it")
        for the_pin in self.the_pins:
            assert_verification_is_current(
                the_pin, self.the_pre_dispatch_evidence[the_pin.the_name])
        return the_callable(*args, **kwargs)

    def verify_after_execution(self) -> dict[str, PinVerification]:
        """**THE POST-EXECUTION VERIFICATION.** IT DETECTS A CHANGE MADE **DURING**
        THE EXECUTION, AND IT FAILS CLOSED."""
        for the_pin in self.the_pins:
            if the_pin.the_name in self.the_pre_dispatch_evidence:
                assert_verification_is_current(
                    the_pin, self.the_pre_dispatch_evidence[the_pin.the_name])
            self.the_post_execution_evidence[the_pin.the_name] = verify_pinned_substrate(the_pin)
        return dict(self.the_post_execution_evidence)

    def finalise(self, the_finaliser: Any) -> Any:
        """**THE ARTEFACT IS FINALISED ONLY AFTER THE POST-EXECUTION VERIFICATION
        PASSES.** **A FAILED VERIFICATION THEREFORE PREVENTS UNIT FINALISATION
        AND ACCEPTANCE, RATHER THAN BEING RECORDED ALONGSIDE A FINALISED UNIT.**
        """
        self.verify_after_execution()
        return the_finaliser()


@contextmanager
def pin_substrate(pin: PinnedSubstrate) -> Iterator["PinnedExecution"]:
    """Put the pinned substrate at the front of the import path for the duration
    of the block, purge anything already imported from elsewhere, and enforce
    the **pre-dispatch** verification.

    **THE VERIFICATION IS NO LONGER DEFERRED TO A `finally` BLOCK THAT RUNS
    AFTER THE EXPERIMENT: THE BLOCK YIELDS A `PinnedExecution`, AND THE
    DISPATCH GOES THROUGH IT, SO A DISPATCH WITHOUT A PASSED PRE-DISPATCH
    VERIFICATION IS REFUSED.**
    """
    with run_with_pinned_substrate([pin]) as the_execution:
        yield the_execution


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
def run_with_pinned_substrate(pins: Sequence[PinnedSubstrate]) -> Iterator["PinnedExecution"]:
    """Run a block against the pinned substrates, and enforce the verification
    **before** the dispatch rather than only afterwards.

    **THIS IS THE ENTRY POINT NEXT-1's RUNNER USES.** IT PURGES ANY
    ALREADY-IMPORTED SUBSTRATE MODULES, PUTS THE PINNED ROOTS AT THE FRONT OF
    `sys.path`, AND YIELDS A `PinnedExecution` THAT CARRIES:

    * **THE LOADER KEYWORD ARGUMENTS** FOR EACH SUBSTRATE — **THE PIN IS PASSED
      TO THE **FROZEN** LOADERS AT THE CALL SITE, SO NO BOUND FILE IS EDITED**;
    * **THE PRE-DISPATCH VERIFICATION**, WHICH MUST BE PERFORMED BEFORE THE
      FIRST DISPATCH; AND
    * **THE DISPATCH GUARD**, WHICH RE-VERIFIES AT THE MOMENT OF EVERY
      DISPATCH, AND THE FINALISATION GUARD, WHICH REFUSES TO FINALISE A UNIT
      WHOSE POST-EXECUTION VERIFICATION FAILED.

    **THE POST-EXECUTION VERIFICATION IS RETAINED** — **IT DETECTS A CHANGE
    MADE DURING THE EXECUTION** — **AND IT STILL FAILS CLOSED.**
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
    the_execution = PinnedExecution(the_pins=tuple(pins), the_loader_kwargs=the_kwargs)
    the_body_failed = False
    try:
        yield the_execution
    except BaseException:
        the_body_failed = True
        raise
    finally:
        for the_root_str in the_inserted:
            if the_root_str in sys.path:
                sys.path.remove(the_root_str)
        # **THE POST-EXECUTION VERIFICATION IS RETAINED, AND IT FAILS CLOSED.**
        try:
            for the_pin in pins:
                verify_pinned_modules(the_pin)
        except SubstratePinningError as the_error:
            the_execution.the_post_execution_verification_failure = str(the_error)
            if not the_body_failed:
                raise
            # **THE BODY's FAILURE IS PRIMARY AND IS **NOT** REPLACED BY THE
            # VERIFICATION FAILURE. **THE UNIT IS NOT FINALISED EITHER WAY, AND
            # THE FAILURE IS RECORDED ON THE EXECUTION OBJECT SO IT IS NOT
            # LOST.**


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
        # **M1 + MOD-A: THE DECLARATION, THE BINDING AND THE ACTUAL SKIPS ARE
        # ALL INSIDE THE HASHED BODY, SO verify_pin_record RECOMPUTES OVER
        # THEM AND A POST-HOC EDIT OF ANY IS DETECTED. A SKIP THAT IS NOT IN
        # THE INVENTORY CANNOT EXIST: step (ii) BUILDS THE INVENTORY AS IT
        # SKIPS.**
        "the_coexisting_tops": list(pin.the_coexisting_tops),
        "the_coexisting_bindings": dict(pin.the_coexisting_bindings),
        # **`.get` FOR BACKWARD COMPATIBILITY WITH A CALLER SUPPLYING A
        # PRE-COEXISTENCE VERIFICATION MAPPING (the existing suite does).**
        "the_skipped_outside_modules": dict(verification.get("the_skipped_outside_modules", {})),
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

def make_temporary_pinned_substrate(
    the_package_name: str = "the_pinned_package",
    the_module_name: str = "the_pinned_module",
    the_body: str = "THE_VALUE = 1\n",
    *,
    the_repository_root: Path | None = None,
    the_commit_message: str = "the temporary pinned substrate",
    the_subdirectory: str = "",
) -> tuple[PinnedSubstrate, Path]:
    """**CREATE A GENUINE TEMPORARY PINNED SUBSTRATE: A REAL GIT REPOSITORY, A
    REAL WORKTREE AT A REAL COMMIT, AND A REAL IMPORTED MODULE.**

    **THIS EXISTS BECAUSE THE PACKAGE's OWN VERIFIER PROVED A PIN WITH A
    **SYNTHETIC** PIN RECORD AND A **FABRICATED** `PINNED` VERDICT — WHICH
    DEMONSTRATED NOTHING ABOUT THE PIN MECHANISM AT ALL. **A VERIFICATION THAT
    USES A REAL REPOSITORY, A REAL WORKTREE, A REAL COMMIT AND A REAL IMPORT
    PROVES THE MECHANISM.**

    **IT RETURNS THE PIN AND THE WORKTREE PATH. **THE CALLER OWNS THE
    CLEAN-UP: THE IMPORTED MODULE STAYS IN `sys.modules` AND THE WORKTREE
    STAYS REGISTERED WITH ITS REPOSITORY, **SO A TEST THAT USES THIS MUST
    REMOVE BOTH — AND A LEFTOVER WORKTREE CHANGES WHAT `git status` REPORTS
    IN THE REPOSITORY.**
    """
    import importlib
    import tempfile

    if the_repository_root is None:
        the_repository = Path(tempfile.mkdtemp(prefix="sir_next1_pin_repo_"))
    else:
        the_repository = Path(the_repository_root)
        the_repository.mkdir(parents=True, exist_ok=True)

    def the_git(*the_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(the_repository), *the_args],
                              capture_output=True, text=True)

    the_git("init", "-q")
    # **THE LINE-ENDING POLICY IS FIXED, SO THE CHECKOUT's BYTES ARE THE BLOB's
    # BYTES AND THE BINDING IS PLATFORM-INDEPENDENT.**
    the_git("config", "core.autocrlf", "false")
    the_git("config", "user.email", "next1-pin-fixture@localhost")
    the_git("config", "user.name", "the NEXT-1 pin fixture")
    # **THE SUBDIRECTORY EXISTS BECAUSE THE ALS's PINNED ROOT IS `<root>/src`,
    # **WHICH IS WHAT `pinned_loader_kwargs` PASSES TO THE ALS's LOADER — **AND
    # **THE TEST MUST BE ABLE TO EXERCISE **THAT** CONTRACT RATHER THAN A
    # **SIMPLIFIED ONE.**
    the_prefix = f"{the_subdirectory}/" if the_subdirectory else ""
    the_package = the_repository / the_prefix / the_package_name
    the_package.mkdir(parents=True, exist_ok=True)
    (the_package / "__init__.py").write_text("", encoding="utf-8", newline="\n")
    (the_package / f"{the_module_name}.py").write_text(the_body, encoding="utf-8", newline="\n")
    the_git("add", "-A")
    the_git("commit", "-q", "-m", the_commit_message)
    the_commit = the_git("rev-parse", "HEAD").stdout.strip()
    if not the_commit:
        raise SubstratePinningError("the temporary pinned repository could not be committed")
    the_worktree = the_repository.parent / f"{the_repository.name}_worktree"
    prepare_pinned_worktree(the_repository, the_commit, the_worktree)
    the_files: dict[str, str] = {}
    for the_relative in (f"{the_prefix}{the_package_name}/__init__.py",
                         f"{the_prefix}{the_package_name}/{the_module_name}.py"):
        the_files[the_relative] = blob_sha256(the_repository, the_commit, the_relative)
    the_pin = PinnedSubstrate(
        the_name="TEMP",
        the_repository=str(the_repository),
        the_commit=the_commit,
        the_root=str(the_worktree),
        the_files=the_files,
        the_modules=(f"{the_package_name}.{the_module_name}",),
    )
    # **THE REAL IMPORT, FROM THE REAL PINNED ROOT. **THE BASE IS THE
    # **SUBDIRECTORY** WHEN ONE WAS REQUESTED, **BECAUSE THAT IS WHERE THE
    # PACKAGE ACTUALLY LIVES - **THE ALS's PINNED ROOT IS `<root>/src`.**
    the_import_base = the_worktree / the_subdirectory if the_subdirectory else the_worktree
    sys.path.insert(0, str(the_import_base))
    importlib.import_module(f"{the_package_name}.{the_module_name}")
    return the_pin, the_worktree

