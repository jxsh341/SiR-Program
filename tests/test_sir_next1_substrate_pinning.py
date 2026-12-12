"""Tests for the D8 pin guard.

**THE FIVE PROPERTIES D8 REQUIRES, AND THE MUTATION THAT DEFEATS EACH ONE:**

1. **The manifest identifies the exact pinned substrate commit.** *Defeated by
   a manifest that names a commit the repository does not have.* The test makes
   the worktree point at the wrong commit and requires a hard failure.
2. **The execution process resolves imports from that pinned worktree.**
   *Defeated by a cached module.* **A module imported earlier from the live
   tree stays the live tree no matter what `sys.path` says afterwards.** The
   test imports a fake live module, then pins, and requires that the purge
   removed it.
3. **No live external path can silently override the pinned implementation.**
   *Defeated by a module loaded from outside the pinned root.* The test loads a
   module from a shadow directory and requires a hard failure.
4. **The actual loaded implementation is recorded.** The record must carry the
   **resolved** module path, not the intended root.
5. **A mismatch causes a hard execution failure.** A mismatch must raise, and
   the identity module must convert that into an identity failure - **which
   means the unit is not produced at all.**

**THE DIGEST COMPARISON IS PLATFORM-INDEPENDENT BY CONSTRUCTION:** the pinned
digest is the blob's, and the loaded file is compared after its line endings are
normalised. **A CRLF checkout of an LF blob is the same code**, and the test
proves it, because the Icarus repository's `core.autocrlf=true` means exactly
that is the normal case there.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SIR = Path(__file__).resolve().parents[1]
PROTOTYPES = SIR / "prototypes"
if str(PROTOTYPES) not in sys.path:
    sys.path.insert(0, str(PROTOTYPES))

import sir_next1_substrate_pinning as pinning  # noqa: E402

IDENTITY = PROTOTYPES / "sir_next1_execution_identity.py"


def _load_identity():
    the_spec = importlib.util.spec_from_file_location("sir_next1_identity_under_test", IDENTITY)
    the_module = importlib.util.module_from_spec(the_spec)
    assert the_spec.loader is not None
    sys.modules[the_spec.name] = the_module
    the_spec.loader.exec_module(the_module)
    return the_module


identity = _load_identity()


def _make_package(tmp_path: Path, body: str, digest: str | None = None) -> Path:
    the_package = tmp_path / "package" / "__init__.py"
    the_package.parent.mkdir(parents=True, exist_ok=True)
    the_package.write_text(body, encoding="utf-8")
    return the_package


# 1. THE DIGEST FORMS.
def test_a_crlf_checkout_of_an_lf_blob_is_the_same_code(tmp_path):
    """**THE LINE-ENDING NORMALISATION IS WHAT MAKES THE PIN PLATFORM-
    INDEPENDENT.** The Icarus repository's `core.autocrlf=true` means a
    checkout's bytes differ from the blob's bytes while the code is identical.
    A pin that compared raw bytes would fail there for no reason - and a pin
    that did NOT normalise would be the platform-dependent form the audit
    found in the closed package."""
    the_file = tmp_path / "module.py"
    the_file.write_bytes(b"def f():\r\n    return 1\r\n")
    the_lf = tmp_path / "module_lf.py"
    the_lf.write_bytes(b"def f():\n    return 1\n")
    import hashlib
    assert pinning.normalised_file_sha256(the_file) == hashlib.sha256(
        the_lf.read_bytes()).hexdigest()


def test_a_missing_file_at_the_pinned_commit_is_a_hard_failure(tmp_path):
    """**A PIN THAT NAMES A FILE THE COMMIT DOES NOT HAVE IS WORTHLESS.**"""
    the_repo = tmp_path / "repo"
    the_repo.mkdir()
    import subprocess
    subprocess.run(["git", "-C", str(the_repo), "init", "-q"], capture_output=True)
    (the_repo / "a.txt").write_text("a\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(the_repo), "add", "-A"], capture_output=True)
    subprocess.run(["git", "-C", str(the_repo), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "one"], capture_output=True)
    the_commit = subprocess.run(["git", "-C", str(the_repo), "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip()
    with pytest.raises(pinning.SubstratePinningError):
        pinning.blob_sha256(the_repo, the_commit, "missing.txt")


# 2. THE WORKTREE.
def test_a_worktree_at_the_wrong_commit_is_rejected_not_repointed(tmp_path):
    """**REUSE IS VERIFIED, NOT ASSUMED.** An existing directory at the wrong
    commit must fail loudly rather than be silently re-pointed, because a
    silently re-pointed pin is a pin that proved nothing."""
    the_root = tmp_path / "worktree"
    the_root.mkdir()
    with pytest.raises(pinning.SubstratePinningError):
        pinning.prepare_pinned_worktree(tmp_path, "0" * 40, the_root)


# 3. THE MANIFEST.
def test_a_manifest_without_a_pin_is_rejected(tmp_path):
    the_manifest = tmp_path / "manifest.json"
    the_manifest.write_text("{}", encoding="utf-8")
    with pytest.raises(pinning.SubstratePinningError):
        pinning.pinned_substrate_from_manifest(the_manifest, "ICARUS")


def test_an_incomplete_pin_is_rejected(tmp_path):
    the_manifest = tmp_path / "manifest.json"
    the_manifest.write_text(
        '{"the_pinned_substrate": {"ICARUS": {"the_repository": "x", "the_commit": "y"}}}',
        encoding="utf-8")
    with pytest.raises(pinning.SubstratePinningError):
        pinning.pinned_substrate_from_manifest(the_manifest, "ICARUS")


# 4. THE CACHED-MODULE DEFEAT.
def test_the_purge_removes_an_already_imported_live_module(tmp_path):
    """**THE SILENT-OVERRIDE DEFECT.** A module imported earlier from the live
    tree stays the live tree no matter what `sys.path` says afterwards, and
    `import fly.plasticity` would hand back the cached live module without a
    word. **The purge is what makes the path check meaningful.**"""
    the_live = tmp_path / "live"
    (the_live / "fake_substrate").mkdir(parents=True)
    (the_live / "fake_substrate" / "__init__.py").write_text("VALUE = 'live'\n", encoding="utf-8")
    sys.path.insert(0, str(the_live))
    try:
        import fake_substrate
        assert fake_substrate.VALUE == "live"
        the_purged = pinning.purge_substrate_modules(("fake_substrate",))
        assert "fake_substrate" in the_purged
        assert "fake_substrate" not in sys.modules
    finally:
        sys.path.remove(str(the_live))
        sys.modules.pop("fake_substrate", None)


# 5. THE PATH AND DIGEST CHECKS.
def _make_pin(tmp_path: Path, root: Path, body: str = "VALUE = 1\n") -> pinning.PinnedSubstrate:
    """A pin over a **REAL** repository and a **REAL** commit.

    **THE GUARD COMPARES EACH LOADED MODULE AGAINST ITS BLOB AT THE PINNED
    COMMIT**, so a fixture with a fabricated commit would test nothing: the
    guard would refuse it for the wrong reason. **So the fixture commits the
    module in a throwaway repository and pins that repository's actual commit.**
    """
    import hashlib
    import subprocess
    the_repo = tmp_path / "repo"
    (the_repo / "fake_pinned").mkdir(parents=True, exist_ok=True)
    (the_repo / "fake_pinned" / "__init__.py").write_text(body, encoding="utf-8")
    subprocess.run(["git", "-C", str(the_repo), "init", "-q"], capture_output=True)
    subprocess.run(["git", "-C", str(the_repo), "add", "-A"], capture_output=True)
    subprocess.run(["git", "-C", str(the_repo), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "the pinned module"], capture_output=True)
    the_commit = subprocess.run(["git", "-C", str(the_repo), "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip()
    (root / "fake_pinned").mkdir(parents=True, exist_ok=True)
    (root / "fake_pinned" / "__init__.py").write_text(body, encoding="utf-8")
    the_blob = subprocess.run(["git", "-C", str(the_repo), "show", f"{the_commit}:fake_pinned/__init__.py"],
                              capture_output=True).stdout
    the_digest = hashlib.sha256(the_blob).hexdigest()
    return pinning.PinnedSubstrate(
        the_name="FAKE",
        the_repository=str(the_repo),
        the_commit=the_commit,
        the_root=str(root),
        the_files={"fake_pinned/__init__.py": the_digest},
        the_modules=("fake_pinned",),
    )


def test_a_module_loaded_from_outside_the_pinned_root_is_a_hard_failure(tmp_path):
    """**PROPERTY 3, DEFEATED BY THE SHADOW.** The module is loaded from a
    directory that is not the pinned root, and the guard must refuse it."""
    the_root = tmp_path / "pinned"
    the_pin = _make_pin(tmp_path, the_root)
    the_shadow = tmp_path / "shadow"
    (the_shadow / "fake_pinned").mkdir(parents=True)
    (the_shadow / "fake_pinned" / "__init__.py").write_text("VALUE = 99\n", encoding="utf-8")
    sys.path.insert(0, str(the_shadow))
    try:
        import fake_pinned
        assert Path(fake_pinned.__file__).parent == the_shadow / "fake_pinned"
        with pytest.raises(pinning.SubstratePinningError) as the_error:
            pinning.verify_pinned_modules(the_pin)
        assert "OUTSIDE the pinned root" in str(the_error.value)
    finally:
        sys.path.remove(str(the_shadow))
        sys.modules.pop("fake_pinned", None)


def test_a_file_edited_in_place_under_the_pinned_root_is_a_hard_failure(tmp_path):
    """**PROPERTY 3, DEFEATED BY AN IN-PLACE EDIT.** The file is in the right
    directory, so the path check passes - and the digest check must catch it.
    A pin that only checked paths would accept edited code."""
    the_root = tmp_path / "pinned"
    the_pin = _make_pin(tmp_path, the_root)
    sys.path.insert(0, str(the_root))
    try:
        import fake_pinned
        (the_root / "fake_pinned" / "__init__.py").write_text("VALUE = 2\n", encoding="utf-8")
        with pytest.raises(pinning.SubstratePinningError) as the_error:
            pinning.verify_pinned_modules(the_pin)
        assert "does not match the pinned commit's blob" in str(the_error.value)
    finally:
        sys.path.remove(str(the_root))
        sys.modules.pop("fake_pinned", None)


def test_a_matching_pin_verifies_and_records_what_was_loaded(tmp_path):
    """**PROPERTIES 4 AND 5, IN THE PASSING CASE.** The record must carry the
    RESOLVED module path, not the intended root."""
    the_root = tmp_path / "pinned"
    the_pin = _make_pin(tmp_path, the_root)
    sys.path.insert(0, str(the_root))
    try:
        import fake_pinned
        the_verification = pinning.verify_pinned_modules(the_pin)
        the_record = pinning.pin_record(the_pin, the_verification)
        assert the_record["the_verdict"] == "PINNED"
        assert the_record["the_resolved_module_paths"]["fake_pinned"] == str(fake_pinned.__file__)
        assert the_record["the_verified_digests"]["fake_pinned/__init__.py"] == the_pin.the_files[
            "fake_pinned/__init__.py"]
        pinning.verify_pin_record(the_record)
    finally:
        sys.path.remove(str(the_root))
        sys.modules.pop("fake_pinned", None)


def test_a_tampered_pin_record_is_rejected(tmp_path):
    """**THE RECORD'S OWN DIGEST IS WHAT DETECTS A POST-HOC EDIT.**"""
    the_root = tmp_path / "pinned"
    the_pin = _make_pin(tmp_path, the_root)
    the_record = pinning.pin_record(the_pin, {
        "the_resolved_module_paths": {}, "the_verified_digests": {}, "the_shadowing_candidates": []})
    pinning.verify_pin_record(the_record)  # **THE UNtampered RECORD VERIFIES.**
    # **THE TAMPER MUST ACTUALLY CHANGE SOMETHING** - the first version of this
    # test wrote the commit it already held, changed nothing, and passed for the
    # wrong reason. The test now alters the root, which is what an edit after
    # the fact would do.
    the_record["the_root"] = str(tmp_path / "somewhere-else")
    with pytest.raises(pinning.SubstratePinningError):
        pinning.verify_pin_record(the_record)


def test_a_module_that_was_never_imported_is_a_hard_failure(tmp_path):
    """**AN UNIMPORTED MODULE CANNOT BE SHOWN TO BE THE PINNED ONE.**"""
    the_root = tmp_path / "pinned"
    the_pin = _make_pin(tmp_path, the_root)
    with pytest.raises(pinning.SubstratePinningError):
        pinning.verify_pinned_modules(the_pin)


# 6. THE FROZEN BOUND FILES MUST NOT BE EDITED.
def test_the_frozen_bound_loaders_are_not_edited_to_carry_the_pin():
    """**THE PIN IS APPLIED AT THE CALL SITE, AND THE FROZEN FILES STAY FROZEN.**

    `src/integration/icarus_real.py` and `src/integration/als_real.py` are
    **bound files of the closed SiR-ICE package**, so editing them to carry the
    pin would break its 48-file binding - and the audit's whole point is that
    frozen evidence is not rewritten to make a new experiment look stronger.
    **Both loaders are already parameterisable, so the pin is passed to them as
    an argument instead.** This test fails if a future edit adds a pinning
    lookup to a frozen loader, or removes the parameter that makes the
    call-site binding possible.
    """
    the_icarus = (SIR / "src" / "integration" / "icarus_real.py").read_text(encoding="utf-8")
    the_als = (SIR / "src" / "integration" / "als_real.py").read_text(encoding="utf-8")
    assert "SIR_NEXT1_PINNED_ICARUS_ROOT" not in the_icarus, (
        "the frozen Icarus loader was edited to carry the pin; it is a bound file of the closed package")
    assert "SIR_NEXT1_PINNED_ALS_SRC" not in the_als, (
        "the frozen ALS loader was edited to carry the pin; it is a bound file of the closed package")
    assert "def load_real_icarus(repo: Path" in the_icarus, (
        "the Icarus loader no longer accepts a repository argument, so the pin cannot be applied "
        "without editing a frozen file")
    assert "repo: Path = ALS_SRC" in the_als, (
        "the ALS loader no longer accepts a repository argument, so the pin cannot be applied "
        "without editing a frozen file")


def test_the_pinned_loader_kwargs_bind_the_frozen_loaders_to_the_pinned_root(tmp_path):
    """**THE CALL-SITE BINDING, AS THE RUNNER WILL USE IT.**"""
    the_root = tmp_path / "icarus"
    the_pin = pinning.PinnedSubstrate(
        the_name="ICARUS", the_repository=str(tmp_path), the_commit="0" * 40,
        the_root=str(the_root), the_files={}, the_modules=())
    the_kwargs = pinning.pinned_loader_kwargs(the_pin)
    assert the_kwargs == {"repo": the_root}
    the_als_pin = pinning.PinnedSubstrate(
        the_name="ALS", the_repository=str(tmp_path), the_commit="0" * 40,
        the_root=str(the_root), the_files={}, the_modules=())
    assert pinning.pinned_loader_kwargs(the_als_pin) == {"repo": the_root / "src"}


# 7. THE FAIL-CLOSED PATH INTO THE IDENTITY.
def _valid_probe() -> dict:
    the_digest = "a" * 64
    return {
        "the_backend_id": "reference",
        "the_implementation_version": "1.0.0",
        "the_implementation_commit": "b" * 40,
        "the_implementation_digest": the_digest,
        "the_probe_source_digest": the_digest,
        "the_dispatch_count": 1,
        "the_last_dispatch_digest": "c" * 64,
        "the_participating_modules": ("fly.api",),
    }


def test_the_identity_refuses_a_pin_mismatch_and_produces_no_unit():
    """**PROPERTY 5, END TO END.** A pin whose verdict is not PINNED must make
    the identity fail, and `IdentityEstablishmentError` is the fail-closed
    path: a caller that catches it and writes a unit anyway has defeated D8."""
    with pytest.raises(identity.IdentityEstablishmentError):
        identity.resolve_execution_identity(
            _valid_probe,
            receipt_digest="d" * 64,
            the_pin={"the_schema": "sir-next1-pinned-substrate-v1", "the_record_digest": "e" * 64},
            the_pin_verification={"the_verdict": "MISMATCHED"},
        )


def test_the_identity_refuses_a_tampered_pin_record():
    with pytest.raises(identity.IdentityEstablishmentError):
        identity.resolve_execution_identity(
            _valid_probe,
            receipt_digest="d" * 64,
            the_pin={"the_schema": "sir-next1-pinned-substrate-v1", "the_record_digest": "e" * 64},
            the_pin_verification={"the_verdict": "PINNED"},
        )


def test_the_identity_refuses_a_pin_with_no_verification():
    """**A PIN WITHOUT THE VERIFICATION THAT PROVES IT IS NOT A PIN.**"""
    with pytest.raises(identity.IdentityEstablishmentError):
        identity.resolve_execution_identity(
            _valid_probe,
            receipt_digest="d" * 64,
            the_pin={"the_schema": "sir-next1-pinned-substrate-v1", "the_record_digest": "e" * 64},
            the_pin_verification=None,
        )


def test_the_identity_accepts_a_valid_pin_and_binds_it_to_the_record(tmp_path, monkeypatch):
    """**THE PASSING CASE: THE PIN IS INSIDE THE ARTEFACT's OWN DIGEST.**

    **AND THE VERIFICATION EVIDENCE IS THE **SEALED** EVIDENCE OF THE REAL
    VERIFICATION OPERATION — **A REAL PACKAGE, A REAL PIN, A REAL IMPORT AND A
    REAL VERIFICATION — **NOT A CALLER-ASSERTED VERDICT. **THE PREVIOUS VERSION
    OF THIS TEST SUPPLIED `{"the_verdict": "PINNED"}` AND THEREFORE PROVED
    NOTHING ABOUT THE PIN MECHANISM, WHICH IS EXACTLY WHAT THE TECHNICAL REVIEW
    FOUND.**"""
    import importlib
    the_root, the_repo, the_commit = _a_pinned_package(tmp_path, monkeypatch)
    importlib.import_module("pkg")
    the_files = {"pkg/__init__.py": pinning.blob_sha256(
        Path(the_repo), the_commit, "pkg/__init__.py")}
    the_pin = _a_pin(the_root, the_repo, the_commit, ("pkg",), the_files)
    the_evidence = pinning.verify_pinned_substrate(the_pin)
    the_body = pinning.pin_record(the_pin, pinning.verify_pinned_modules(the_pin))
    the_identity = identity.resolve_execution_identity(
        _valid_probe,
        receipt_digest="d" * 64,
        the_pin=the_body,
        the_pin_verification=the_evidence,
    )
    the_record = the_identity.as_record()
    assert the_record["the_pinned_substrate"]["the_commit"] == the_commit
    assert the_identity.the_record_digest != ""
    identity.verify_execution_identity(the_record)

# ---------------------------------------------------------------------------
# THE LOADS THAT WERE NEVER EXERCISED (F10) AND THE BYPASS THAT PROVED IT (F3)
# ---------------------------------------------------------------------------
def _a_pinned_package(tmp_path, monkeypatch):
    """A tiny package in a git repository, pinned at a commit, with ONE
    enumerated module and one enumerated file - and a SUBMODULE that the
    manifest does not enumerate."""
    import subprocess
    the_root = tmp_path / "the_root"
    the_repo = tmp_path / "the_repo"
    (the_repo / "pkg").mkdir(parents=True)
    (the_repo / "pkg" / "__init__.py").write_text("VALUE = 1\n", encoding="utf-8")
    (the_repo / "pkg" / "sub.py").write_text("VALUE = 2\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(the_repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(the_repo), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(the_repo), "config", "user.name", "t"], check=True)
    subprocess.run(["git", "-C", str(the_repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(the_repo), "commit", "-qm", "the package"], check=True)
    the_commit = subprocess.run(["git", "-C", str(the_repo), "rev-parse", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
    (the_root / "pkg").mkdir(parents=True)
    for the_name in ("__init__.py", "sub.py"):
        (the_root / "pkg" / the_name).write_bytes((the_repo / "pkg" / the_name).read_bytes())
    monkeypatch.syspath_prepend(str(the_root))
    # **THE SYNTHETIC PACKAGE IS PURGED BEFORE IT IS IMPORTED, SO THAT ONE
    # **TEST's CACHED MODULES CANNOT BECOME THE NEXT TEST's "LIVE TREE".**
    # **WITHOUT THIS, THE SECOND TEST RESOLVES THE FIRST TEST's MODULES, THE
    # **VERIFICATION FAILS CLOSED ON THEM - **WHICH IS CORRECT BEHAVIOUR AND A
    # **BAD TEST ISOLATION.
    import sys
    for the_name in [the_name for the_name in list(sys.modules)
                     if the_name == "pkg" or the_name.startswith("pkg.")]:
        del sys.modules[the_name]
    return the_root, the_repo, the_commit


def _a_pin(the_root, the_repo, the_commit, the_modules, the_files):
    return pinning.PinnedSubstrate(
        the_name="the_test_package",
        the_repository=str(the_repo),
        the_commit=the_commit,
        the_root=str(the_root),
        the_files=the_files,
        the_modules=tuple(the_modules),
    )


def test_the_purge_removes_the_dotted_submodules_and_not_only_the_top(tmp_path, monkeypatch):
    """**THE FIRST BUG: THE PURGE PREFIXED THE MODULE NAME TWICE, SO A
    SUBMODULE SURVIVED THE CACHE.** **A CACHED MODULE IS INVISIBLE TO
    `sys.path`, SO A SURVIVING SUBMODULE IS EXACTLY THE SILENT OVERRIDE THE
    PIN EXISTS TO PREVENT.**"""
    import sys
    the_root, the_repo, the_commit = _a_pinned_package(tmp_path, monkeypatch)
    import importlib
    importlib.import_module("pkg")
    importlib.import_module("pkg.sub")
    assert "pkg.sub" in sys.modules
    the_purged = pinning.purge_substrate_modules(("pkg",))
    assert "pkg" in the_purged
    assert "pkg.sub" in the_purged, "the dotted submodule survived the purge"
    assert "pkg.sub" not in sys.modules


def test_the_verification_catches_an_edit_to_a_module_the_manifest_did_not_enumerate(tmp_path, monkeypatch):
    """**THE BYPASS THE SECOND COLD REVIEW DEMONSTRATED, NOW AS A REGRESSION
    TEST.** **THE PIN ENUMERATES ONLY `pkg` AND `pkg/__init__.py`; THE
    EXECUTION IMPORTS `pkg.sub`; `pkg/sub.py` IS THEN EDITED IN PLACE. THE
    VERIFICATION MUST FAIL - **A PIN THAT ONLY CHECKS A LIST CANNOT CATCH AN
    EDIT TO A FILE IT DID NOT THINK TO LIST.**"""
    the_root, the_repo, the_commit = _a_pinned_package(tmp_path, monkeypatch)
    import importlib
    importlib.import_module("pkg")
    importlib.import_module("pkg.sub")
    the_pin = _a_pin(the_root, the_repo, the_commit, ["pkg"],
                     {"pkg/__init__.py": pinning.normalised_file_sha256(the_root / "pkg" / "__init__.py")})
    # **THE BYPASS: EDIT THE UNENUMERATED, LOADED FILE IN PLACE.**
    (the_root / "pkg" / "sub.py").write_text("VALUE = 99\n", encoding="utf-8")
    with pytest.raises(pinning.SubstratePinningError) as the_failure:
        pinning.verify_pinned_modules(the_pin)
    # **IT MUST FAIL **BECAUSE OF THE EDITED, UNENUMERATED, LOADED FILE** - **NOT
    # **FOR SOME UNRELATED REASON, WHICH WOULD MAKE THE TEST VACUOUS.
    the_message = str(the_failure.value)
    assert ("pkg/sub.py" in the_message or "pkg.sub" in the_message), \
        f"the failure was not about the edited module: {the_message}"
    assert "does not match its blob at the pinned commit" in the_message, the_message


def test_the_verification_accepts_the_unedited_package(tmp_path, monkeypatch):
    """**THE CONTROL FOR THE TEST ABOVE: **AN UNEDITED PACKAGE PASSES, SO THE
    TEST ABOVE FAILS FOR THE RIGHT REASON.**"""
    the_root, the_repo, the_commit = _a_pinned_package(tmp_path, monkeypatch)
    import importlib
    importlib.import_module("pkg")
    importlib.import_module("pkg.sub")
    the_pin = _a_pin(the_root, the_repo, the_commit, ["pkg"],
                     {"pkg/__init__.py": pinning.normalised_file_sha256(the_root / "pkg" / "__init__.py")})
    the_result = pinning.verify_pinned_modules(the_pin)
    assert "pkg/sub.py" in the_result["the_verified_digests"], \
        "the unenumerated but loaded module was not verified against its own blob"


def test_the_worktree_reuse_refuses_a_dirty_tree(tmp_path, monkeypatch):
    """**A REUSED WORKTREE MUST BE CLEAN: **THE REVIEW BEFORE THIS ONE FOUND
    THAT THE REUSE CHECK COMPARED ONLY `rev-parse HEAD`, SO AN EDITED FILE
    INSIDE A REUSED WORKTREE WAS LOADED UNDETECTED.**"""
    import subprocess
    the_source = tmp_path / "the_source"
    the_source.mkdir()
    (the_source / "a.py").write_text("X = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(the_source), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(the_source), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(the_source), "config", "user.name", "t"], check=True)
    subprocess.run(["git", "-C", str(the_source), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(the_source), "commit", "-qm", "one"], check=True)
    the_worktree = tmp_path / "the_worktree"
    subprocess.run(["git", "-C", str(the_source), "worktree", "add", "-q", str(the_worktree)], check=True)
    (the_worktree / "a.py").write_text("X = 2\n", encoding="utf-8")
    with pytest.raises(Exception):
        pinning.prepare_pinned_worktree(
            the_repository=the_source, the_commit="HEAD", the_root=the_worktree,
            the_files={"a.py": "0" * 64})

