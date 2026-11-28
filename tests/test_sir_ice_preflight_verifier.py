"""MUTATION-TEST THE PRE-FLIGHT'S ACCEPTANCE CRITERIA.

    python -m pytest tests/test_sir_ice_preflight_verifier.py -q

WHY THIS EXISTS
---------------
`scripts/sir_ice_verify_cell_run.py` decides whether the real pre-flight cell-run
may be followed by the remaining 239 units. A verifier that cannot fail is not a
verifier, and a criterion that is only asserted in prose is not a criterion.

So the criteria are tested the way a mutation test tests an analyser: build a
KNOWN-GOOD record, assert the verifier PASSES it, then apply each of a set of
CORRUPTIONS and assert the verifier FAILS. A corruption that the verifier
tolerates is a hole in the acceptance criteria, and this test says so by name.

THE KNOWN-GOOD RECORD IS BUILT HERE, NOT COPIED FROM A RUN. A fixture copied
from a real run would be a fixture that ages: it would carry that run's
particular values, and a later change to the record's shape would leave the
test asserting against a shape the harness no longer produces. The record is
assembled from the same contract the verifier checks, so it stays honest.

THE VERIFIER IS IMPORTED, NOT REIMPLEMENTED. If this test had its own copy of
the checks, it would test the copy rather than the instrument that actually
guards the pre-flight.

NO SUBSTRATE IS NEEDED. The verifier is DEPENDENCY-FREE by design - it does
not import the harness, because importing the harness drags in numpy and torch,
and it died on an ABI conflict when first exercised. A script that crashes on
import reports NOTHING at all, and a crashed verifier looks like a passing one.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
VERIFIER = SIR / "scripts" / "sir_ice_verify_cell_run.py"


def _load_verifier():
    """Import the verifier BY PATH, so the test needs no package layout."""
    spec = importlib.util.spec_from_file_location("sir_ice_verify_cell_run", VERIFIER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


VERIFIER_MODULE = _load_verifier()


def _good_record() -> Dict[str, Any]:
    """A record that satisfies every acceptance criterion."""
    # the config digest the verifier compares against is the frozen one, and
    # the verifier reads it from the harness's own DEFAULT_CONFIG. The harness
    # is NOT imported here (see the module docstring), so the frozen digest is
    # taken from the same source the verifier uses - the package's own record.
    package = json.loads(
        (SIR / "authorization" / "ungranted"
         / "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
        .read_text(encoding="utf-8"))
    config_digest = package["config_digest"]

    probes = {phase: {"phase": phase, "accuracy": 0.5}
              for phase in ("P2", "P3", "P3", "P4")}
    return {
        "status": "COMPLETE",
        "cell": "C0",
        "seed": 0,
        "restart": 0,
        # THE WORKER'S OWN PATH FIELD. The verifier discriminates the real path
        # from the doubles by this, NOT by the receipts' weight hash - the
        # doubles' ToyIcarus reports the same non-empty hash as the real
        # substrate, so a hash-keyed discriminator cannot tell them apart.
        "substrates": "real",
        "config_digest": config_digest,
        "endpoints": {"adaptation": {}, "learning": {}, "retention": {}},
        "ledger": {"acquisition_trials": 1800, "als_optimiser_steps": 0},
        # THE REAL PATH: a non-empty weight hash, so the verifier demands the
        # channel receipt - and a channel receipt that is present and non-empty.
        "receipts": {
            "icarus_weight_hash": "abc123",
            # THE PRISTINE HASH, non-empty: a required receipt that is
            # present-but-empty is an ABSENT receipt.
            "icarus_pristine_weight_hash": "pristine123",
            # THE READOUT POPULATION'S OWN RATE.
            "icarus_readout_hz": 41.5,
            "channel_delivered_rate_hz": [0.0, 12.5, 0.0, 84.0],
            # THE POPULATION COUNTS, MEASURED. They must be POSITIVE: a
            # driven population that produced no spikes means the count was
            # not measured, which is the defect the first authorized real
            # cell-run exposed.
            "icarus_total_spikes": 7892790,
            "icarus_cued_population_spikes": 99,
            "icarus_driven_population_spikes": 1204,
        },
        "checkpoint": {"als_parameter_hash": "als-hash"},
        "checkpoint_selection": {
            "P2": {"split_used": "validation", "test_evaluated": False},
            "P3": {"split_used": "validation", "test_evaluated": False},
        },
        "pristine_checkpoint": {"als_parameter_hash": "pristine-hash"},
        "restored": {"als_parameter_hash": "pristine-hash"},
        "state_identity": {"icarus_weight_hash": "abc123",
                           "als_parameter_hash": "als-hash"},
        "arms": {},
        "probes": probes["P2"],
        "probes_after_interruption": probes["P3"],
        "probes_after_pristine_restore": probes["P3"],
        "probes_changed_contingency": probes["P4"],
    }


def _write(tmp_path: Path, record: Dict[str, Any]) -> Path:
    """Write a record and its COMPLETED marker, and return the record's path."""
    directory = tmp_path / "C0_seed00_restart0"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "cell_run.json"
    path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    (directory / "COMPLETED").write_text(
        json.dumps({"cell": record.get("cell"), "seed": record.get("seed"),
                    "status": record.get("status")}), encoding="utf-8")
    return path


def _failed_checks(results: List[Dict[str, Any]]) -> List[str]:
    return [r["check"] for r in results if not r["pass"]]


def _mutate(record: Dict[str, Any], mutation) -> Dict[str, Any]:
    """Apply one corruption to a COPY of the known-good record."""
    mutated = copy.deepcopy(record)
    mutation(mutated)
    return mutated


# ---------------------------------------------------------------------------
# THE POSITIVE CASE: the known-good record PASSES. Without this, the mutation
# tests below would pass for the wrong reason - a verifier that fails
# everything would satisfy every "it must fail" assertion.
# ---------------------------------------------------------------------------

def test_the_known_good_record_passes_every_check(tmp_path):
    path = _write(tmp_path, _good_record())
    results = VERIFIER_MODULE.verify(path, "C0", 0)
    failed = _failed_checks(results)
    assert not failed, (f"the known-good record must pass every check, but "
                        f"{len(failed)} failed: {failed}")
    assert len(results) >= 15, f"the verifier runs only {len(results)} checks"


# ---------------------------------------------------------------------------
# THE MUTATIONS. Each is a corruption the acceptance criteria must catch.
# Each asserts the SPECIFIC check that must fail, so a mutation that is caught
# by the wrong check still fails the test.
# ---------------------------------------------------------------------------

def _remove_key(key: str):
    def mutation(record):
        record.pop(key, None)
    return mutation


def _set(key: str, value: Any):
    def mutation(record):
        record[key] = value
    return mutation


def _mutate_nested(path: List[str], value: Any):
    def mutation(record):
        node = record
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = value
    return mutation


def _delete_receipt(key: str):
    def mutation(record):
        record["receipts"].pop(key, None)
    return mutation


def _corrupt_channel(value: Any):
    def mutation(record):
        record["receipts"]["channel_delivered_rate_hz"] = value
    return mutation


MUTATIONS = [
    # -- COMPLETION ----------------------------------------------------------
    ("the run does not report COMPLETE",
     _set("status", "FAILED"), "the cell-run reports COMPLETE"),
    ("a schema section is missing",
     _remove_key("checkpoint_selection"), "the evidence carries the full schema"),
    ("an endpoint group is missing",
     _mutate_nested(["endpoints"], {"adaptation": {}, "learning": {}}),
     "the endpoints carry all three groups"),
    ("a phase's probe is missing",
     _set("probes", {"phase": "P9"}), "the probes cover all four phases"),
    # -- IDENTITY ------------------------------------------------------------
    ("the config digest is not the frozen one",
     _set("config_digest", "0" * 64), "the config digest is the frozen one"),
    ("the cell is not the one that was run",
     _set("cell", "C3"), "the cell is the one that was run"),
    ("the seed is not the one that was run",
     _set("seed", 99), "the seed is the one that was run"),
    ("the ALS's checkpoint identity is absent",
     _mutate_nested(["checkpoint"], {}),
     "the ALS's checkpoint identity is recorded"),
    # -- LEDGER AND RECEIPTS -------------------------------------------------
    ("the substrate was never driven",
     _mutate_nested(["ledger"], {"acquisition_trials": 0, "als_optimiser_steps": 0}),
     "the substrate was driven the expected number of trials"),
    ("the channel receipt is ABSENT on the real substrate",
     _delete_receipt("channel_delivered_rate_hz"),
     "the channel was DELIVERED to the ALS"),
    ("the channel receipt is EMPTY on the real substrate",
     _corrupt_channel([]), "the channel was DELIVERED to the ALS"),
    ("the channel receipt is ZERO-FILLED on the real substrate",
     _corrupt_channel([0.0, 0.0, 0.0, 0.0]),
     "the channel was DELIVERED to the ALS"),
    ("the channel receipt is not a list",
     _corrupt_channel("not a list"), "the channel was DELIVERED to the ALS"),
    ("the channel receipt holds a NaN",
     _corrupt_channel([0.0, float("nan"), 0.0, 84.0]),
     "the channel was DELIVERED to the ALS"),
    ("the cued population's count is ZERO - it was not measured",
     _mutate_nested(["receipts", "icarus_cued_population_spikes"], 0),
     "the cued population's spikes were counted"),
    ("the driven population's count is ZERO - it was not measured",
     _mutate_nested(["receipts", "icarus_driven_population_spikes"], 0),
     "the driven population's spikes were counted"),
    ("the cued population's count is ABSENT - it was not measured",
     _delete_receipt("icarus_cued_population_spikes"),
     "the cued population's spikes were counted"),
    ("the pristine weight hash is EMPTY - the required receipt is absent",
     _mutate_nested(["receipts", "icarus_pristine_weight_hash"], ""),
     "the receipt carries the substrate's pristine weight hash"),
    ("the readout rate is NEGATIVE - it is not a rate",
     _mutate_nested(["receipts", "icarus_readout_hz"], -1.0),
     "the receipt carries the readout population's rate"),
    ("the population counts exceed the total spike count",
     _mutate_nested(["receipts", "icarus_total_spikes"], 10),
     "the population counts are parts of the total spike count"),
    ("the ALS learned in the no-learning control",
     _mutate_nested(["ledger"], {"acquisition_trials": 1800, "als_optimiser_steps": 12}),
     "the ALS took no optimiser steps in the no-learning control"),
    # -- EVIDENCE INTEGRITY --------------------------------------------------
    ("the checkpoint selection used the TEST split",
     _mutate_nested(["checkpoint_selection", "P2"], {"split_used": "test",
                                                     "test_evaluated": False}),
     "the checkpoint selection used the VALIDATION split only"),
    ("the checkpoint selection evaluated the TEST split",
     _mutate_nested(["checkpoint_selection", "P3"], {"split_used": "validation",
                                                     "test_evaluated": True}),
     "the checkpoint selection did not evaluate the TEST split"),
    ("the pristine restore did not restore",
     _mutate_nested(["restored"], {"als_parameter_hash": "a-different-hash"}),
     "the pristine restore returned the ALS to its pristine hash"),
    ("the state identity is absent",
     _mutate_nested(["state_identity"], {}), "the state identity is recorded"),
]


def test_every_mutation_is_caught(tmp_path):
    """Each corruption must be caught, by the named check."""
    for name, mutation, expected_check in MUTATIONS:
        record = _mutate(_good_record(), mutation)
        path = _write(tmp_path / name.replace(" ", "_").replace("/", "_"), record)
        results = VERIFIER_MODULE.verify(path, "C0", 0)
        failed = _failed_checks(results)
        assert failed, (f"the verifier TOLERATED the corruption: {name}. "
                        f"A check that cannot fail is not a check.")
        assert expected_check in failed, (
            f"the corruption '{name}' was caught, but not by the expected "
            f"check '{expected_check}'. It was caught by: {failed}")


def test_the_completion_marker_must_agree_with_the_record(tmp_path):
    """A marker that disagrees with the record is a broken provenance chain."""
    record = _good_record()
    path = _write(tmp_path, record)
    (path.parent / "COMPLETED").write_text(
        json.dumps({"cell": "C3", "seed": 99, "status": "COMPLETE"}),
        encoding="utf-8")
    results = VERIFIER_MODULE.verify(path, "C0", 0)
    failed = _failed_checks(results)
    assert "the completion marker agrees with the record" in failed, (
        f"the marker disagreement was not caught. The failures were: {failed}")


def test_a_missing_record_fails_rather_than_raising(tmp_path):
    """A missing record must be a FAIL, not an exception."""
    results = VERIFIER_MODULE.verify(tmp_path / "nope" / "cell_run.json")
    failed = _failed_checks(results)
    assert failed, "a missing record must fail"
    assert "the cell-run record exists" in failed


def test_the_doubles_path_is_not_demanded_a_channel_receipt(tmp_path):
    """THE DOUBLES HAVE NO CHANNEL - AND THE VERIFIER MUST KNOW THAT.

    The doubles have no anatomy, so they have no preregistered channel to
    deliver. A verifier that demanded one would fail every rehearsal - and,
    worse, one that keyed the demand on the receipts' weight hash would be
    keying it on a field the doubles populate IDENTICALLY to the real
    substrate. The path is established from the worker's own `substrates`
    field, and the channel is demanded only on the real path.
    """
    record = _good_record()
    record["substrates"] = "doubles"
    record["receipts"]["channel_delivered_rate_hz"] = []
    path = _write(tmp_path, record)
    results = VERIFIER_MODULE.verify(path, "C0", 0)
    failed = _failed_checks(results)
    assert not failed, (f"a doubles rehearsal must not be failed for lacking a "
                        f"channel receipt, but {failed} failed")
    assert "the channel receipt is not required on a doubles rehearsal" in [
        r["check"] for r in results if r["pass"]], (
        "the doubles path must say so explicitly, so a reader knows the check "
        "was SKIPPED for a reason and not merely absent")


def test_a_record_that_does_not_state_its_path_is_failed(tmp_path):
    """AN UNESTABLISHED PATH MUST NOT BE TREATED AS THE REAL ONE."""
    record = _good_record()
    record.pop("substrates")
    path = _write(tmp_path, record)
    results = VERIFIER_MODULE.verify(path, "C0", 0)
    failed = _failed_checks(results)
    assert "the record states which substrates ran" in failed, (
        f"a record with no `substrates` field must fail. The failures were: {failed}")


def test_the_verifier_is_dependency_free(tmp_path):
    """THE VERIFIER MUST NOT IMPORT THE HARNESS.

    Importing the harness drags in numpy and torch, and the verifier died on
    an ABI conflict when first exercised. A script that crashes on import
    reports NOTHING at all - and a crashed verifier looks like a passing one.
    This assertion is the mechanical guard against that regression.
    """
    source = VERIFIER.read_text(encoding="utf-8")
    assert "from prototypes.sir_ice_harness import" not in source, (
        "the verifier imports the harness - it must stay dependency-free")
    assert "import torch" not in source, (
        "the verifier imports torch - it must stay dependency-free")
    assert "import numpy" not in source, (
        "the verifier imports numpy - it must stay dependency-free")
