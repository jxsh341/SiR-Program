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


def _good_record(cell: str = "C0") -> Dict[str, Any]:
    """A record that satisfies every acceptance criterion, for ONE cell.

    THE FIXTURE IS BUILT FROM THE FROZEN 2x2 CONTRACT, so it is coherent for
    every cell and not only for the control:

        cell   ALS learning   Icarus learning
        C0     off            off
        C1     ON             off
        C2     off            ON
        C3     ON             ON

    The previous fixture was a C0 record whose Icarus hashes DIFFERED
    ("abc123" vs "pristine123") - which is wrong for C0, where the Icarus's
    learning is OFF and the weight matrix MUST be unchanged. The instrument
    did not catch that, because the check it carried for exactly this
    question asserted the literal `True` and could not fail. The fixture is
    now coherent per cell AND the check is real.
    """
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
    als_learns = cell in ("C1", "C3")
    icarus_learns = cell in ("C2", "C3")
    # the ALS's optimiser steps, per the contract
    als_steps = 48 if als_learns else 0
    # the Icarus's weight matrix, per the contract
    icarus_now = "icarus-learned" if icarus_learns else "icarus-pristine"
    icarus_pristine = "icarus-pristine"
    # the ALS's three identities. The checkpoint holds the LEARNED state (the
    # fresh-process restore reproduces it exactly); the pristine checkpoint
    # holds the UNLEARNED state, and restoring it must return the ALS to
    # exactly that hash. The two are DIFFERENT in every cell where the ALS
    # learns, which is why the previous verifier's comparison - pristine
    # against the LEARNED restore - failed 6 of 6 and passed 6 of 6 for the
    # wrong reason.
    learned_hash = "als-learned" if als_learns else "als-pristine"
    pristine_hash = "als-pristine"
    return {
        "status": "COMPLETE",
        "cell": cell,
        "seed": 0,
        "restart": 0,
        # THE WORKER'S OWN PATH FIELD. The verifier discriminates the real path
        # from the doubles by this, NOT by the receipts' weight hash - the
        # doubles' ToyIcarus reports the same non-empty hash as the real
        # substrate, so a hash-keyed discriminator cannot tell them apart.
        "substrates": "real",
        "config_digest": config_digest,
        "endpoints": {"adaptation": {}, "learning": {}, "retention": {}},
        "ledger": {"acquisition_trials": 1800, "als_optimiser_steps": als_steps},
        # THE REAL PATH: a non-empty weight hash, so the verifier demands the
        # channel receipt - and a channel receipt that is present and non-empty.
        "receipts": {
            "icarus_weight_hash": icarus_now,
            # THE PRISTINE HASH, non-empty: a required receipt that is
            # present-but-empty is an ABSENT receipt.
            "icarus_pristine_weight_hash": icarus_pristine,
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
        "checkpoint": {"als_parameter_hash": learned_hash},
        "checkpoint_selection": {
            "P2": {"split_used": "validation", "test_evaluated": False},
            "P3": {"split_used": "validation", "test_evaluated": False},
        },
        "pristine_checkpoint": {"als_parameter_hash": pristine_hash},
        # THE FRESH-PROCESS RESTORE of the LEARNED checkpoint: it reproduces
        # the saved state EXACTLY. That is the preregistration's R1 evidence.
        "restored": {"als_parameter_hash": learned_hash},
        # THE IN-PROCESS RESTORE of the learned checkpoint, through the shared
        # path. It must agree with the fresh-process restore.
        "restored_in_process": {"als_parameter_hash": learned_hash},
        # THE PRISTINE-RESTORE CONTROL's identity: the ALS after the PRISTINE
        # checkpoint was restored through the SAME path. It must equal the
        # pristine checkpoint's hash.
        "restored_pristine": {"als_parameter_hash": pristine_hash},
        "state_identity": {"icarus_weight_hash": icarus_now,
                           "als_parameter_hash": learned_hash},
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
     "the ALS took no optimiser steps where its learning is OFF"),
    # -- THE PER-SUBSTRATE LEARNING CONTRACT, PER CELL -----------------------
    # C2 IS THE ICARUS-ONLY CELL: the ALS's learning is OFF there, so zero
    # optimiser steps is the CORRECT outcome. The previous instrument demanded
    # ALS steps in every cell except C0 and failed two otherwise-sound C2
    # units for doing exactly what the frozen design says they must do.
    #
    # NOTE: only the corruptions that are DETECTABLE IN THE CONTROL are
    # listed here. The two that cannot fail in C0 - "C1 took no steps" and
    # "C2's Icarus did not learn" - are exercised in their OWN cells by
    # CONTRACT_MUTATIONS below, because a mutation that cannot fail in the
    # fixture it is applied to would be asserting nothing.
    ("the ALS took steps in a cell where its learning is OFF",
     _mutate_nested(["ledger"], {"acquisition_trials": 1800, "als_optimiser_steps": 48}),
     "the ALS took no optimiser steps where its learning is OFF"),
    ("the Icarus's weight matrix changed in a cell where its learning is OFF",
     _mutate_nested(["receipts", "icarus_weight_hash"], "icarus-learned"),
     "the Icarus's weight matrix is unchanged where its learning is OFF"),
    # -- EVIDENCE INTEGRITY --------------------------------------------------
    ("the checkpoint selection used the TEST split",
     _mutate_nested(["checkpoint_selection", "P2"], {"split_used": "test",
                                                     "test_evaluated": False}),
     "the checkpoint selection used the VALIDATION split only"),
    ("the checkpoint selection evaluated the TEST split",
     _mutate_nested(["checkpoint_selection", "P3"], {"split_used": "validation",
                                                     "test_evaluated": True}),
     "the checkpoint selection did not evaluate the TEST split"),
    # THE PRISTINE-RESTORE CONTROL. The previous mutation corrupted the
    # `restored` field, which is the LEARNED checkpoint's fresh-process
    # restore - so it did not test the pristine-restore control at all. It
    # tested the wrong field, and the check it exercised compared the
    # pristine hash against that same field, so the two cancelled.
    ("the pristine restore did not return the ALS to its pristine hash",
     _mutate_nested(["restored_pristine"], {"als_parameter_hash": "a-different-hash"}),
     "the pristine restore returned the ALS to its pristine hash"),
    ("the pristine restore's identity is ABSENT - the control was not recorded",
     _remove_key("restored_pristine"),
     "the evidence carries the full schema"),
    ("the in-process restore's identity is ABSENT",
     _remove_key("restored_in_process"),
     "the evidence carries the full schema"),
    # THE FRESH-PROCESS RESTORE must reproduce the SAVED state exactly. This
    # is the positive answer to "does restoring a checkpoint restore the
    # relevant state?", and it must be checked, not assumed.
    ("the fresh-process restore did not reproduce the saved state",
     _mutate_nested(["restored"], {"als_parameter_hash": "a-different-hash"}),
     "the fresh-process restore reproduced the saved ALS state exactly"),
    ("the in-process restore disagrees with the fresh-process restore",
     _mutate_nested(["restored_in_process"], {"als_parameter_hash": "a-different-hash"}),
     "the in-process restore agrees with the fresh-process restore"),
    ("the state identity is absent",
     _mutate_nested(["state_identity"], {}), "the state identity is recorded"),
]

#: The mutations that are about the LEARNING CONTRACT must be exercised in
#: the cell they belong to. Each entry is (name, mutation, expected_check,
#: cell).
CONTRACT_MUTATIONS = [
    ("the ALS took steps in C2, where its learning is OFF",
     _mutate_nested(["ledger"], {"acquisition_trials": 1800, "als_optimiser_steps": 48}),
     "the ALS took no optimiser steps where its learning is OFF", "C2"),
    ("the ALS took no steps in C1, where its learning is ON",
     _mutate_nested(["ledger"], {"acquisition_trials": 1800, "als_optimiser_steps": 0}),
     "the ALS took optimiser steps where its learning is ON", "C1"),
    ("the Icarus did not learn in C2, where its learning is ON",
     _mutate_nested(["receipts", "icarus_weight_hash"], "icarus-pristine"),
     "the Icarus's weight matrix changed where its learning is ON", "C2"),
    ("the Icarus's weight matrix changed in C1, where its learning is OFF",
     _mutate_nested(["receipts", "icarus_weight_hash"], "icarus-learned"),
     "the Icarus's weight matrix is unchanged where its learning is OFF", "C1"),
    ("the pristine restore did not return the ALS to its pristine hash",
     _mutate_nested(["restored_pristine"], {"als_parameter_hash": "a-different-hash"}),
     "the pristine restore returned the ALS to its pristine hash", "C1"),
    ("the fresh-process restore did not reproduce the saved state",
     _mutate_nested(["restored"], {"als_parameter_hash": "a-different-hash"}),
     "the fresh-process restore reproduced the saved ALS state exactly", "C1"),
]


def test_every_learning_cell_passes_its_own_contract(tmp_path):
    """EVERY CELL MUST PASS THE INSTRUMENT, on the frozen 2x2 contract.

    This is the positive case for the per-substrate learning contract. Before
    the correction, C2 FAILED the instrument for taking zero ALS optimiser
    steps - which is what the frozen design REQUIRES of C2, the Icarus-only
    cell. A control that cannot pass is an instrument that cannot be used.

    And the asymmetry that made the defect invisible is asserted here: in C1
    and C3 the learned and pristine ALS hashes DIFFER, so an instrument that
    compared the pristine hash against the LEARNED restore would fail those
    cells and pass C0/C2 - a 6/6 split that looks like a substrate defect and
    is actually a comparison error.
    """
    for cell in ("C0", "C1", "C2", "C3"):
        record = _good_record(cell)
        path = _write(tmp_path / cell, record)
        results = VERIFIER_MODULE.verify(path, cell, 0)
        failed = _failed_checks(results)
        assert not failed, (f"the known-good {cell} record must pass every "
                            f"check, but {len(failed)} failed: {failed}")
        # the asymmetry that hid the defect
        if cell in ("C1", "C3"):
            assert record["checkpoint"]["als_parameter_hash"] != \
                record["pristine_checkpoint"]["als_parameter_hash"], (
                "the fixture must distinguish the learned and pristine states "
                "in the ALS-learning cells, or it cannot witness the defect")


def test_every_contract_mutation_is_caught_in_its_own_cell(tmp_path):
    """Each contract corruption must be caught, by its named check, in its cell."""
    for name, mutation, expected_check, cell in CONTRACT_MUTATIONS:
        record = _mutate(_good_record(cell), mutation)
        path = _write(tmp_path / (cell + "_" + name.replace(" ", "_")), record)
        results = VERIFIER_MODULE.verify(path, cell, 0)
        failed = _failed_checks(results)
        assert failed, (f"the verifier TOLERATED the corruption in {cell}: {name}. "
                        f"A check that cannot fail is not a check.")
        assert expected_check in failed, (
            f"the corruption '{name}' in {cell} was caught, but not by the "
            f"expected check '{expected_check}'. It was caught by: {failed}")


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
