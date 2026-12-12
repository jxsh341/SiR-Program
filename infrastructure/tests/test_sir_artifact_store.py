"""**THE TESTS FOR THE CONTENT-ADDRESSED ARTEFACT STORE.**

**EVERY FAIL-CLOSED PATH IS EXERCISED, **AND **THE STORE's VERDICT IS **NEVER
ALLOWED TO OVERSTATE WHAT THE FILESYSTEM ACTUALLY GUARANTEES.**
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_SIR = Path(__file__).resolve().parents[2]
if str(_SIR) not in sys.path:
    sys.path.insert(0, str(_SIR))

from infrastructure.sir_artifact_store import (  # noqa: E402
    StoreError,
    prepare_store,
    verify_store,
)


def _the_fixture(the_root: Path) -> None:
    (the_root / "run-007").mkdir(parents=True, exist_ok=True)
    (the_root / "run-007" / "matrix.npz").write_bytes(b"\x00\x01the-matrix")
    (the_root / "run-007" / "nodes.npy").write_bytes(b"\x02the-nodes")
    (the_root / "seeds.json").write_text('{"sugar_R": []}', encoding="utf-8")


def _the_prepare(the_store: Path, the_source: Path, **the_kwargs):
    return prepare_store(the_store, the_source,
                         the_closure=["run-007/matrix.npz", "run-007/nodes.npy", "seeds.json"],
                         the_dataset="icarus", the_code_commit="a" * 40,
                         the_pin_record_digest="b" * 64, **the_kwargs)


def test_the_store_is_named_by_its_aggregate_digest(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    the_path = Path(the_prepared["the_store_path"])
    assert the_path.name == the_prepared["the_aggregate_sha256"]
    assert the_prepared["the_file_count"] == 3
    # **THE BYTE COUNT IS **DERIVED FROM THE FIXTURE**, NOT HARDCODED: **THE
    # HARDCODED 33 WENT STALE WHEN THE FIXTURE's CONTENT CHANGED, **AND **A
    # STALE EXPECTATION IS **A TEST THAT LIES ABOUT WHAT IT CHECKS.**
    the_expected_bytes = sum(p.stat().st_size for p in the_source.rglob("*") if p.is_file())
    assert the_prepared["the_total_bytes"] == the_expected_bytes


def test_the_store_keeps_the_source_relative_paths(tmp_path: Path) -> None:
    """**THE STORE DIRECTORY MUST BE PASSABLE AS THE `repo` ARGUMENT OF THE
    INTEGRATION's DATA-READING FUNCTIONS, **SO **THE PATHS MUST BE THE
    SOURCE-RELATIVE ONES.**"""
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    the_path = Path(the_prepared["the_store_path"])
    assert (the_path / "run-007" / "matrix.npz").exists()
    assert (the_path / "seeds.json").exists()
    assert (the_path / "identity.json").exists()


def test_the_source_is_not_moved_or_modified(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_before = {p: p.read_bytes() for p in the_source.rglob("*") if p.is_file()}
    _the_prepare(tmp_path / "the_store", the_source)
    the_after = {p: p.read_bytes() for p in the_source.rglob("*") if p.is_file()}
    assert the_before == the_after


def test_the_verification_passes_for_a_freshly_prepared_store(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    the_report = verify_store(the_prepared["the_store_path"])
    assert the_report["the_verdict"] == "STORED"
    assert the_report["the_file_count"] == 3
    assert the_report["the_location_verdict"]["the_kind"] in (
        "IMMUTABLE_STORE", "READ_ONLY_FILES_DIGEST_VERIFIED")


def test_an_edited_stored_file_fails_closed(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    the_target = Path(the_prepared["the_store_path"]) / "run-007" / "matrix.npz"
    the_target.chmod(0o644)
    the_target.write_bytes(b"\x00\x01THE-MATRIX")
    with pytest.raises(StoreError, match="does not match its bound digest"):
        verify_store(the_prepared["the_store_path"])


def test_an_extra_file_in_the_store_fails_closed(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    (Path(the_prepared["the_store_path"]) / "sneaky.bin").write_bytes(b"not in the identity")
    with pytest.raises(StoreError, match="not in its identity"):
        verify_store(the_prepared["the_store_path"])


def test_a_missing_file_fails_closed(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    the_target = Path(the_prepared["the_store_path"]) / "seeds.json"
    the_target.chmod(0o644)
    the_target.unlink()
    with pytest.raises(StoreError, match="missing"):
        verify_store(the_prepared["the_store_path"])


def test_a_store_directory_named_wrongly_fails_closed(tmp_path: Path) -> None:
    """**THE PATH **IS** THE IDENTITY, **SO **A DIRECTORY WITH A DIFFERENT NAME
    **IS A DIFFERENT DATASET, **AND **IT IS REFUSED.**"""
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    the_original = Path(the_prepared["the_store_path"])
    the_renamed = the_original.parent / ("0" * 64)
    the_original.rename(the_renamed)
    with pytest.raises(StoreError, match="the path must be the identity"):
        verify_store(the_renamed)


def test_a_wrong_code_commit_fails_closed(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    with pytest.raises(StoreError, match="bound to the code commit"):
        verify_store(the_prepared["the_store_path"], the_code_commit="c" * 40)


def test_a_wrong_pin_record_fails_closed(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    the_prepared = _the_prepare(tmp_path / "the_store", the_source)
    with pytest.raises(StoreError, match="different pin record"):
        verify_store(the_prepared["the_store_path"], the_pin_record_digest="d" * 64)


def test_a_missing_closure_file_is_refused_at_preparation(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    with pytest.raises(StoreError, match="absent from the source"):
        prepare_store(tmp_path / "the_store", the_source,
                      the_closure=["run-007/matrix.npz", "not/there.npy"], the_dataset="icarus",
                      the_code_commit="a" * 40, the_pin_record_digest="b" * 64)


def test_an_empty_closure_is_refused(tmp_path: Path) -> None:
    the_source = tmp_path / "the_source"
    _the_fixture(the_source)
    with pytest.raises(StoreError, match="the closure is empty"):
        prepare_store(tmp_path / "the_store", the_source, the_closure=[], the_dataset="icarus",
                      the_code_commit="a" * 40, the_pin_record_digest="b" * 64)
