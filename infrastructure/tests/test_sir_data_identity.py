"""**THE TESTS FOR THE SUBSTRATE DATA IDENTITY.**

**EVERY FAIL-CLOSED PATH IS EXERCISED, **BECAUSE **AN IDENTITY THAT PASSES WHEN
IT SHOULD FAIL IS WORSE THAN NO IDENTITY AT ALL.**
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

_SIR = Path(__file__).resolve().parents[2]
if str(_SIR) not in sys.path:
    sys.path.insert(0, str(_SIR))

from infrastructure.sir_data_identity import (  # noqa: E402
    DataIdentityError,
    bind_to_code,
    build_data_identity,
    normalised_sha256,
    read_data_identity,
    verify_binding,
    verify_data_identity,
    write_data_identity,
)
from infrastructure.sir_read_guard import (  # noqa: E402
    ReadGuardError,
    record_read_closure,
    the_read_guard,
)


def _the_fixture(the_root: Path) -> None:
    (the_root / "nested").mkdir(parents=True, exist_ok=True)
    (the_root / "a.bin").write_bytes(b"\x00\x01\x02the-alpha")
    (the_root / "nested" / "b.bin").write_bytes(b"\xffthe-beta\r\n")
    (the_root / "empty.bin").write_bytes(b"")


def test_the_identity_binds_the_inventory_and_the_digests(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    assert the_identity.the_file_count == 3
    assert set(the_identity.the_files) == {"a.bin", "empty.bin", "nested/b.bin"}
    # **THE RAW DIGEST IS THE AUTHORITATIVE ONE, **AND IT IS OVER THE RAW BYTES.
    the_expected = hashlib.sha256((the_root / "a.bin").read_bytes()).hexdigest()
    assert the_identity.the_files["a.bin"]["the_raw_sha256"] == the_expected
    # **THE NORMALISED FORM IS RECORDED BESIDE IT, **AND IT DIFFERS WHERE CRLF
    # **IS PRESENT, **SO THE TWO FORMS CANNOT BE CONFUSED.
    assert the_identity.the_files["nested/b.bin"]["the_raw_sha256"] != \
        the_identity.the_files["nested/b.bin"]["the_normalised_sha256"]


def test_the_identity_is_reproducible(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    assert build_data_identity(the_root).the_aggregate_sha256 == \
        build_data_identity(the_root).the_aggregate_sha256


def test_the_aggregate_digest_changes_when_any_file_changes(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_before = build_data_identity(the_root).the_aggregate_sha256
    (the_root / "nested" / "b.bin").write_bytes(b"\xffthe-beta\r\nCHANGED")
    assert build_data_identity(the_root).the_aggregate_sha256 != the_before


def test_an_edited_file_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    (the_root / "a.bin").write_bytes(b"\x00\x01\x02THE-ALPHA")
    with pytest.raises(DataIdentityError, match="does not match its bound digest"):
        verify_data_identity(the_identity, the_accept_mutable_location=True)


def test_an_added_file_fails_closed(tmp_path: Path) -> None:
    """**AN EXTRA FILE MEANS **THIS IS NOT THE DATASET THAT WAS BOUND**, **AND A
    SNAPSHOT WITH AN EXTRA FILE MUST NOT PASS.**"""
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    (the_root / "sneaky.bin").write_bytes(b"not in the identity")
    with pytest.raises(DataIdentityError, match="not in the bound identity"):
        verify_data_identity(the_identity, the_accept_mutable_location=True)


def test_a_removed_file_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    (the_root / "empty.bin").unlink()
    with pytest.raises(DataIdentityError, match="missing"):
        verify_data_identity(the_identity, the_accept_mutable_location=True)


def test_a_missing_root_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    with pytest.raises(DataIdentityError, match="does not exist"):
        verify_data_identity(the_identity, tmp_path / "elsewhere")


def test_a_different_root_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_other = tmp_path / "the_other"
    _the_fixture(the_other)
    with pytest.raises(DataIdentityError, match="the identity names"):
        verify_data_identity(the_identity, the_other)


def test_a_writable_directory_outside_git_is_MUTABLE(tmp_path: Path) -> None:
    """**THE CORRECTION: "**AN ORDINARY WRITABLE DIRECTORY OUTSIDE GIT IS STILL
    MUTABLE**", **AND "**THE LOCATION CLASSIFICATION NEEDS TO ESTABLISH AN
    ACTUAL STORAGE PROPERTY, NOT INFER IT FROM THE ABSENCE OF A `.git`
    DIRECTORY.**"****

    **THE PREVIOUS IMPLEMENTATION LABELLED THIS `IMMUTABLE_STORE`, **AND THE
    PREVIOUS VERSION OF THIS FILE ASSERTED IT. **IT WAS WRONG.**"""
    the_root = tmp_path / "an_ordinary_directory"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    assert the_identity.the_location_kind == "MUTABLE_ORDINARY_DIRECTORY"
    with pytest.raises(DataIdentityError, match="not a verified immutable store"):
        verify_data_identity(the_identity)


def test_a_git_working_tree_is_MUTABLE(tmp_path: Path) -> None:
    the_root = tmp_path / "the_repo" / "data"
    _the_fixture(the_root)
    (tmp_path / "the_repo" / ".git").mkdir()
    the_identity = build_data_identity(the_root)
    assert the_identity.the_location_kind == "MUTABLE_WORKING_TREE"
    with pytest.raises(DataIdentityError, match="not a verified immutable store"):
        verify_data_identity(the_identity)


def test_a_mutable_location_needs_an_explicit_opt_in(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_report = verify_data_identity(the_identity, the_accept_mutable_location=True)
    assert the_report["the_verdict"] == "IDENTIFIED"


def test_a_read_only_store_is_accepted(tmp_path: Path) -> None:
    """**THE ONLY VERDICT ACCEPTED BY DEFAULT IS **A VERIFIED IMMUTABLE STORE,
    **AND IT IS ESTABLISHED FROM THE FILESYSTEM's OWN ATTRIBUTES.**"""
    the_root = tmp_path / "the_store"
    _the_fixture(the_root)
    try:
        for the_file in [the_root, *the_root.rglob("*")]:
            the_file.chmod(0o555 if the_file.is_dir() else 0o444)
    except OSError:
        pytest.skip("this platform does not support the read-only attribute")
    try:
        the_verdict = build_data_identity(the_root)
        if the_verdict.the_location_kind == "IMMUTABLE_STORE":
            assert verify_data_identity(the_verdict)["the_verdict"] == "IDENTIFIED"
        else:
            # **ON WINDOWS THE DIRECTORY's OWN READ-ONLY BIT IS NOT SET BY chmod,
            # **SO THE VERDICT CORRECTLY STAYS MUTABLE — **AND THAT IS THE POINT:
            # **THE VERDICT IS **NOT** GUESSED FROM THE ABSENCE OF `.git`.**
            assert the_verdict.the_location_kind == "MUTABLE_ORDINARY_DIRECTORY"
    finally:
        for the_file in [the_root, *the_root.rglob("*")]:
            try:
                the_file.chmod(0o755 if the_file.is_dir() else 0o644)
            except OSError:
                pass


def test_the_binding_is_required(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    with pytest.raises(DataIdentityError, match="carries no binding"):
        verify_binding(the_identity, the_code_commit="a" * 40, the_pin_record_digest="b" * 64)


def test_a_different_code_commit_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = bind_to_code(build_data_identity(the_root),
                                 the_code_commit="a" * 40, the_pin_record_digest="b" * 64)
    with pytest.raises(DataIdentityError, match="do not match"):
        verify_binding(the_identity, the_code_commit="c" * 40, the_pin_record_digest="b" * 64)


def test_a_different_pin_record_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = bind_to_code(build_data_identity(the_root),
                                 the_code_commit="a" * 40, the_pin_record_digest="b" * 64)
    with pytest.raises(DataIdentityError, match="different pin record"):
        verify_binding(the_identity, the_code_commit="a" * 40, the_pin_record_digest="d" * 64)


def test_the_identity_round_trips_through_a_file(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_target = write_data_identity(the_identity, tmp_path / "the_identity.json")
    the_read = read_data_identity(the_target)
    assert the_read.the_aggregate_sha256 == the_identity.the_aggregate_sha256
    assert the_read.the_files == the_identity.the_files
    assert the_read.the_required_closure == the_identity.the_required_closure
    assert verify_data_identity(the_read, the_accept_mutable_location=True)["the_verdict"] == "IDENTIFIED"


def test_an_empty_root_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_empty"
    the_root.mkdir()
    with pytest.raises(DataIdentityError, match="contains no files"):
        build_data_identity(the_root)


def test_the_normalised_digest_parity_with_the_code_pin(tmp_path: Path) -> None:
    """**THE DATA's NORMALISED FORM MUST MATCH **THE CODE PIN's**, **OR THE TWO
    KINDS OF BINDING WOULD BE COMPARED BY DIFFERENT RULES.**"""
    the_pin_path = _SIR / "prototypes" / "sir_next1_substrate_pinning.py"
    if not the_pin_path.exists():
        pytest.skip("the code pin is not present")
    the_spec = importlib.util.spec_from_file_location("the_pin_for_parity", the_pin_path)
    the_module = importlib.util.module_from_spec(the_spec)
    sys.modules["the_pin_for_parity"] = the_module
    the_spec.loader.exec_module(the_module)
    the_file = tmp_path / "a_text_file.py"
    the_file.write_bytes(b"line one\r\nline two\r\n")
    assert normalised_sha256(the_file) == the_module.normalised_file_sha256(the_file)


# --------------------------------------------------------------------------------------
# THE INTERNAL METADATA — **THE REVIEWER's THIRD POINT**
# --------------------------------------------------------------------------------------


def test_a_tampered_file_count_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_tampered = dataclasses.replace(the_identity, the_file_count=99)
    with pytest.raises(DataIdentityError, match="internally inconsistent"):
        verify_data_identity(the_tampered, the_accept_mutable_location=True)


def test_a_tampered_total_bytes_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_tampered = dataclasses.replace(the_identity, the_total_bytes=1)
    with pytest.raises(DataIdentityError, match="internally inconsistent"):
        verify_data_identity(the_tampered, the_accept_mutable_location=True)


def test_a_tampered_aggregate_digest_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_tampered = dataclasses.replace(the_identity, the_aggregate_sha256="0" * 64)
    with pytest.raises(DataIdentityError, match="does not match a recomputation"):
        verify_data_identity(the_tampered, the_accept_mutable_location=True)


def test_a_wrong_schema_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_tampered = dataclasses.replace(the_identity, the_schema="something-else")
    with pytest.raises(DataIdentityError, match="schema"):
        verify_data_identity(the_tampered, the_accept_mutable_location=True)


def test_a_closure_file_outside_the_inventory_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_tampered = dataclasses.replace(
        the_identity, the_required_closure=("not/in/the/inventory.bin",))
    with pytest.raises(DataIdentityError, match="not covered by the data identity"):
        verify_data_identity(the_tampered, the_accept_mutable_location=True)


def test_the_scope_decides_what_an_extra_file_means(tmp_path: Path) -> None:
    """**AN IDENTITY THAT BINDS **THE WHOLE ROOT** MUST REFUSE ANY ADDITION;
    **AN IDENTITY THAT BINDS **A CLOSURE** EXPECTS THE DIRECTORY TO HOLD MORE
    FILES THAN THE EXECUTION READS — **THE SNAPSHOT's 1,078 FILES AGAINST THE
    LOADER's TWO.**"""
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_whole = build_data_identity(the_root)
    assert the_whole.the_scope == "WHOLE_ROOT"
    (the_root / "sneaky.bin").write_bytes(b"not in the identity")
    with pytest.raises(DataIdentityError, match="not in the bound identity"):
        verify_data_identity(the_whole, the_accept_mutable_location=True)
    the_closure = build_data_identity(the_root, the_files=["a.bin"], the_required_closure=["a.bin"])
    assert the_closure.the_scope == "EXPLICIT_CLOSURE"
    # **THE SAME DIRECTORY, **THE SAME EXTRA FILE, **AND NOW IT IS CORRECT.**
    assert verify_data_identity(the_closure, the_accept_mutable_location=True)["the_verdict"] == "IDENTIFIED"


def test_an_unknown_scope_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    the_tampered = dataclasses.replace(the_identity, the_scope="SOMETHING_ELSE")
    with pytest.raises(DataIdentityError, match="scope"):
        verify_data_identity(the_tampered, the_accept_mutable_location=True)


def test_the_identity_can_be_built_from_an_explicit_closure(tmp_path: Path) -> None:
    """**THE CLOSURE IS **THE EXECUTION's REQUIREMENT**, **AND THE IDENTITY MAY
    BE BUILT OVER IT EXACTLY — **WHICH IS HOW THE SCOPE IS ESTABLISHED BY
    OBSERVATION RATHER THAN BY LISTING A DIRECTORY.**"""
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root, the_files=["a.bin"], the_required_closure=["a.bin"])
    assert set(the_identity.the_files) == {"a.bin"}
    assert the_identity.the_required_closure == ("a.bin",)
    # **UNDER THE CLOSURE SCOPE **THE DIRECTORY'S OTHER FILES ARE EXPECTED — **AND
    # **THE MISSING-BOUND-FILE CASE IS WHAT STILL FAILS.**
    assert verify_data_identity(the_identity, the_accept_mutable_location=True)["the_verdict"] == "IDENTIFIED"
    (the_root / "a.bin").unlink()
    with pytest.raises(DataIdentityError, match="missing"):
        verify_data_identity(the_identity, the_accept_mutable_location=True)


# --------------------------------------------------------------------------------------
# THE READ GUARD
# --------------------------------------------------------------------------------------


def test_the_closure_is_observed_by_tracing(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_observation = record_read_closure(
        lambda: (the_root / "a.bin").read_bytes(),
        the_guarded_prefixes=[the_root])
    assert [Path(p).name for p in the_observation.the_paths()] == ["a.bin"]
    assert the_observation.the_bytes_read() == len(b"\x00\x01\x02the-alpha")


def test_the_guard_allows_a_bound_read(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root, the_files=["a.bin"], the_required_closure=["a.bin"])
    with the_read_guard(the_identity, the_guarded_prefixes=[the_root]):
        the_content = (the_root / "a.bin").read_bytes()
    assert the_content == b"\x00\x01\x02the-alpha"


def test_the_guard_refuses_an_unbound_read(tmp_path: Path) -> None:
    """**A COMPLETENESS FAILURE MUST BE AN INCIDENT **DURING** THE EXECUTION,
    **NOT A DISCOVERY AFTERWARDS.**"""
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root, the_files=["a.bin"], the_required_closure=["a.bin"])
    with pytest.raises(ReadGuardError, match="not covered by the bound substrate data identity"):
        with the_read_guard(the_identity, the_guarded_prefixes=[the_root]):
            (the_root / "nested" / "b.bin").read_bytes()


def test_the_guard_restores_open_after_the_block(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root, the_files=["a.bin"], the_required_closure=["a.bin"])
    with pytest.raises(ReadGuardError):
        with the_read_guard(the_identity, the_guarded_prefixes=[the_root]):
            (the_root / "nested" / "b.bin").read_bytes()
    # **THE PATCH MUST BE UNDONE EVEN WHEN THE BLOCK RAISED.**
    assert (the_root / "nested" / "b.bin").read_bytes() == b"\xffthe-beta\r\n"
