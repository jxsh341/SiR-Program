"""The declared-coexistence tests: the independent review's Option C with
MOD-A..G, exercised through the REAL verification operation on REAL
temporary repositories, worktrees and imports.

Covers t1-t5 and the review's MOD-G additions:

- t1: an UNDECLARED outside top still fails closed;
- t2: the declaration, the binding and the skip inventory are inside
  `pin_record`'s hashed body (tamper-evident via `verify_pin_record`);
- t3: a change in the sealed skip inventory is STALE and refuses the
  dispatch path;
- t4: an UNCOVERED loaded module under a coexisting top is a hard failure
  (the unit-time lazy-import hole);
- t5: cross-contamination - a covered coexisting module that a live tree
  also supplies resolves and digests against its binding;
- FILE tamper of a covered coexisting module after binding is caught;
- benign growth of COVERED coexisting modules does not falsely refuse;
- the declaration round-trips through `pinned_substrate_from_manifest`
  (MOD-F);
- the builder's empty-inventory refusal (the misdeclaration guard).
"""
from __future__ import annotations

import dataclasses
import importlib
import sys
from pathlib import Path

import pytest

from prototypes import sir_next1_substrate_pinning as pinning


def _write(root: Path, relative: str, body: str) -> Path:
    the_path = root / relative
    the_path.parent.mkdir(parents=True, exist_ok=True)
    the_path.write_text(body, encoding="utf-8", newline="\n")
    return the_path


def _purge_src_modules() -> None:
    for the_name in [n for n in list(sys.modules) if n == "src" or n.startswith("src.")]:
        del sys.modules[the_name]


@pytest.fixture()
def live_and_pin(tmp_path):
    """A REAL temporary pin (subdirectory `src`, exactly the ALS contract) and
    a REAL live `src` tree standing in for SIR's own package."""
    _purge_src_modules()
    # **THE FIXTURE MUST ALSO PURGE A PRIOR TEST'S PINNED MODULE - the
    # fixture's own contract says the caller owns the sys.modules clean-up,
    # and a cached `the_pinned_package` from another test would fail THIS
    # test's path check against a stale worktree.**
    for the_stale in [n for n in list(sys.modules)
                      if n == "the_pinned_package" or n.startswith("the_pinned_package.")]:
        del sys.modules[the_stale]
    the_pin, the_worktree = pinning.make_temporary_pinned_substrate(
        the_package_name="the_pinned_package",
        the_module_name="the_pinned_module",
        the_subdirectory="src")
    the_live = tmp_path / "the_live_tree"
    the_mapping = _write(the_live, "src/m1/location_mapping.py", "THE_CUES = (\"a\", \"b\")\n")
    _write(the_live, "src/__init__.py", "")
    _write(the_live, "src/m1/__init__.py", "")
    sys.path.insert(0, str(the_live))
    try:
        importlib.import_module("src.m1.location_mapping")
    finally:
        sys.path.remove(str(the_live))
    yield the_pin, the_worktree, the_live, the_mapping
    _purge_src_modules()
    for the_stale in [n for n in list(sys.modules)
                      if n == "the_pinned_package" or n.startswith("the_pinned_package.")]:
        del sys.modules[the_stale]
    import subprocess
    subprocess.run(["git", "-C", str(the_pin.the_repository), "worktree",
                    "remove", "--force", str(the_worktree)], capture_output=True)


def _covered_pin(the_pin, the_live: Path, extra: tuple[str, ...] = ()):
    """The pin with the coexistence declared and every loaded `src` module
    covered by the compensating binding (normalised working-tree digests)."""
    the_bindings = {}
    for the_name, the_relative in (
            ("src", "src/__init__.py"),
            ("src.m1", "src/m1/__init__.py"),
            ("src.m1.location_mapping", "src/m1/location_mapping.py"),
            *extra):
        the_bindings[the_name] = pinning.normalised_file_sha256(the_live / the_relative)
    return dataclasses.replace(
        the_pin, the_coexisting_tops=("src",), the_coexisting_bindings=the_bindings)


def test_t1_undeclared_outside_top_still_fails_closed(live_and_pin):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    # A module under the PINNED top loaded from OUTSIDE the pin, with NO
    # coexistence declared: the original shadow-won failure, unchanged.
    _write(the_live, "src/the_pinned_package/eviltwin.py", "THE_VALUE = 99\n")
    sys.path.insert(0, str(the_live))
    try:
        importlib.import_module("src.the_pinned_package.eviltwin")
    finally:
        sys.path.remove(str(the_live))
    with pytest.raises(pinning.SubstratePinningError, match="OUTSIDE the pinned root"):
        pinning.verify_pinned_modules(the_pin)


def test_t2_record_carries_and_digest_covers_the_coexistence(live_and_pin):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    the_covered = _covered_pin(the_pin, the_live)
    the_verification = pinning.verify_pinned_modules(the_covered)
    assert set(the_verification["the_skipped_outside_modules"]) >= {
        "src", "src.m1", "src.m1.location_mapping"}
    the_record = pinning.pin_record(the_covered, the_verification)
    assert the_record["the_coexisting_tops"] == ["src"]
    assert "src.m1.location_mapping" in the_record["the_coexisting_bindings"]
    assert "src.m1.location_mapping" in the_record["the_skipped_outside_modules"]
    pinning.verify_pin_record(the_record)  # recomputes over the whole body
    the_edited = dict(the_record, the_coexisting_tops=[])
    with pytest.raises(pinning.SubstratePinningError):
        pinning.verify_pin_record(the_edited)
    the_edited_skips = dict(the_record)
    the_edited_skips["the_skipped_outside_modules"] = {}
    with pytest.raises(pinning.SubstratePinningError):
        pinning.verify_pin_record(the_edited_skips)


def test_t5_and_file_tamper_caught_at_verification(live_and_pin):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    the_covered = _covered_pin(the_pin, the_live)
    pinning.verify_pinned_modules(the_covered)  # covered -> passes, digests match
    # **FILE TAMPER AFTER BINDING: the digest check catches what a path-only
    # inventory would miss (the post-gate / pre-dispatch / during-execution
    # windows).**
    the_mapping.write_text("THE_CUES = (\"TAMPERED\",)\n", encoding="utf-8", newline="\n")
    with pytest.raises(pinning.SubstratePinningError, match="does not match its compensating binding"):
        pinning.verify_pinned_modules(the_covered)
    the_mapping.write_text("THE_CUES = (\"a\", \"b\")\n", encoding="utf-8", newline="\n")
    pinning.verify_pinned_modules(the_covered)


def test_t4_uncovered_coexisting_module_fails_closed(live_and_pin):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    the_covered = _covered_pin(the_pin, the_live)
    # **A MODULE LOADED ONLY LATER (the lazy-import attack): outside the
    # binding, under the declared top - a hard failure, not a silent skip.**
    _write(the_live, "src/m1/late_import.py", "THE_LATE = 1\n")
    sys.path.insert(0, str(the_live))
    try:
        importlib.import_module("src.m1.late_import")
    finally:
        sys.path.remove(str(the_live))
    with pytest.raises(pinning.SubstratePinningError, match="not covered by the compensating binding"):
        pinning.verify_pinned_modules(the_covered)


def test_t3_staleness_and_benign_growth(live_and_pin):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    _write(the_live, "src/m1/grown_later.py", "THE_GROWN = 1\n")
    the_extra = (("src.m1.grown_later", "src/m1/grown_later.py"),)
    the_covered = _covered_pin(the_pin, the_live, extra=the_extra)
    the_evidence = pinning.verify_pinned_substrate(the_covered)
    # **BENIGN GROWTH: a module the binding ALREADY covers but that was not
    # loaded when the evidence was sealed is tolerated (MOD-D).**
    sys.path.insert(0, str(the_live))
    try:
        importlib.import_module("src.m1.grown_later")
    finally:
        sys.path.remove(str(the_live))
    pinning.assert_verification_is_current(the_covered, the_evidence)
    # **A SEALED MODULE THAT DISAPPEARS IS STALE - its state cannot be
    # re-established.**
    del sys.modules["src.m1.location_mapping"]
    with pytest.raises(pinning.SubstratePinningError, match="STALE"):
        pinning.assert_verification_is_current(the_covered, the_evidence)
    importlib.import_module("src.m1.location_mapping")
    pinning.assert_verification_is_current(the_covered, the_evidence)


def test_mod_f_declaration_round_trips_through_the_manifest_reader(live_and_pin):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    the_covered = _covered_pin(the_pin, the_live)
    the_block = {
        "the_repository": the_covered.the_repository,
        "the_commit": the_covered.the_commit,
        "the_root": the_covered.the_root,
        "the_files": dict(the_covered.the_files),
        "the_modules": list(the_covered.the_modules),
        "the_coexisting_tops": ["src"],
        "the_coexisting_bindings": dict(the_covered.the_coexisting_bindings),
    }
    the_manifest = tmp_manifest_path(live_and_pin, the_block)
    the_read = pinning.pinned_substrate_from_manifest(the_manifest, "ALS")
    assert the_read.the_coexisting_tops == ("src",)
    assert the_read.the_coexisting_bindings == dict(the_covered.the_coexisting_bindings)
    # **AND A BLOCK WITHOUT THE DECLARATION READS AS EMPTY - the defaults.**
    the_manifest2 = tmp_manifest_path(live_and_pin,
                                      {k: v for k, v in the_block.items()
                                       if k not in ("the_coexisting_tops", "the_coexisting_bindings")})
    the_plain = pinning.pinned_substrate_from_manifest(the_manifest2, "ALS")
    assert the_plain.the_coexisting_tops == ()
    assert the_plain.the_coexisting_bindings == {}


def tmp_manifest_path(live_and_pin, the_block):
    the_pin, the_worktree, the_live, the_mapping = live_and_pin
    the_manifest = the_live / "the_manifest.json"
    the_manifest.write_text(
        __import__("json").dumps({"the_pinned_substrate": {"ALS": the_block}}), encoding="utf-8")
    return the_manifest


def test_builder_refuses_a_partially_bound_coexistence(tmp_path, monkeypatch):
    """The misdeclaration guard: an import under `src` that does not resolve
    to a file is a REFUSAL, not a partially bound coexistence. (The
    empty-inventory case is structurally unreachable - the entry files are
    unconditional - so the guard that matters is this one.)"""
    import importlib.util
    the_spec = importlib.util.spec_from_file_location(
        "the_next1_builder_for_the_refusal_test",
        Path(__file__).resolve().parents[1] / "scripts" / "sir_next1_build_preregistration_package.py")
    the_builder = importlib.util.module_from_spec(the_spec)
    sys.modules[the_spec.name] = the_builder
    the_spec.loader.exec_module(the_builder)  # runs against the REAL SIR tree
    the_fake = tmp_path / "the_fake_tree"
    _write(the_fake, "src/__init__.py", "")
    _write(the_fake, "src/integration/__init__.py", "")
    _write(the_fake, "src/integration/icarus_real.py", "from src.missing_module import THING\n")
    _write(the_fake, "src/integration/als_real.py", "")
    monkeypatch.setattr(the_builder, "SIR", the_fake)
    with pytest.raises(SystemExit, match="partially bound"):
        the_builder.derive_coexisting_inventory()


def test_builder_derives_the_real_src_inventory():
    """Against the real SIR tree, the scan binds the integration entry chain -
    the files that are actually imported under `src`."""
    import importlib.util
    the_spec = importlib.util.spec_from_file_location(
        "the_next1_builder_for_the_scan_test",
        Path(__file__).resolve().parents[1] / "scripts" / "sir_next1_build_preregistration_package.py")
    the_builder = importlib.util.module_from_spec(the_spec)
    sys.modules[the_spec.name] = the_builder
    the_spec.loader.exec_module(the_builder)
    assert "src/__init__.py" in the_builder.COEXISTING_INVENTORY
    assert "src/integration/icarus_real.py" in the_builder.COEXISTING_INVENTORY
    assert "src/integration/als_real.py" in the_builder.COEXISTING_INVENTORY
    # **AND EVERY INVENTORY FILE IS A MANIFEST INPUT (M3 / MOD-B).**
    assert set(the_builder.COEXISTING_INVENTORY) <= set(the_builder.INPUTS_EFFECTIVE)
