"""**THE TESTS FOR THE SUBSTRATE DATA IDENTITY.**

**EVERY FAIL-CLOSED PATH IS EXERCISED, **BECAUSE **AN IDENTITY THAT PASSES WHEN
IT SHOULD FAIL IS WORSE THAN NO IDENTITY AT ALL.**
"""

from __future__ import annotations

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
        verify_data_identity(the_identity)


def test_an_added_file_fails_closed(tmp_path: Path) -> None:
    """**AN EXTRA FILE MEANS **THIS IS NOT THE DATASET THAT WAS BOUND**, **AND A
    SNAPSHOT WITH AN EXTRA FILE MUST NOT PASS.**"""
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    (the_root / "sneaky.bin").write_bytes(b"not in the identity")
    with pytest.raises(DataIdentityError, match="not in the bound identity"):
        verify_data_identity(the_identity)


def test_a_removed_file_fails_closed(tmp_path: Path) -> None:
    the_root = tmp_path / "the_data"
    _the_fixture(the_root)
    the_identity = build_data_identity(the_root)
    (the_root / "empty.bin").unlink()
    with pytest.raises(DataIdentityError, match="missing"):
        verify_data_identity(the_identity)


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


def test_a_mutable_location_needs_an_explicit_opt_in(tmp_path: Path) -> None:
    """**THE SUBSTRATE's 654 MB SNAPSHOT IS **CURRENTLY** IN A GIT WORKING TREE,
    **AND THAT MUST BE A DELIBERATE, RECORDED DECISION RATHER THAN A DEFAULT.**"""
    the_root = tmp_path / "the_repo" / "data"
    _the_fixture(the_root)
    (tmp_path / "the_repo" / ".git").mkdir()
    the_identity = build_data_identity(the_root)
    assert the_identity.the_location_kind == "MUTABLE_WORKING_TREE"
    with pytest.raises(DataIdentityError, match="MUTABLE WORKING TREE"):
        verify_data_identity(the_identity)
    the_report = verify_data_identity(the_identity, the_accept_mutable_location=True)
    assert the_report["the_verdict"] == "IDENTIFIED"


def test_an_immutable_store_is_classified_as_such(tmp_path: Path) -> None:
    the_root = tmp_path / "the_store"
    _the_fixture(the_root)
    assert build_data_identity(the_root).the_location_kind == "IMMUTABLE_STORE"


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
    assert verify_data_identity(the_read)["the_verdict"] == "IDENTIFIED"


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
