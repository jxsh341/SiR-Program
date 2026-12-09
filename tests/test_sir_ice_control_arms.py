"""THE CONTROL ARMS ARE WIRED. **THIS TEST EXISTS BECAUSE THEY WERE NOT.**

    pytest tests/test_sir_ice_control_arms.py

**THE DEFECT THIS TEST GUARDS.** The harness's driver implements all six
preregistered control arms, and `run_cell_run` has always accepted a `control`
argument and passed it to `driver.set_control(...)` - **but NOTHING EVER PASSED
ONE.** The worker called `run_cell_run(args.cell, args.seed, args.restart)`
with no control, and the scheduler names a control unit by the COMPOUND cell
string `C3/<arm>`, which `config.arm()` then refused with a KeyError.

**So the 144 CONTROL ARMS WERE NEVER EXECUTABLE.** The KeyError is the SAFE
failure - nothing ran, and nothing could be miscounted - but it means the
control arm was never wired, and that was found only because the execution was
about to start. **A control unit that ran as a plain C3 would have been a
control arm that measured nothing, and it would have been counted as one** -
which is the same class of defect as the acceptance instrument's arithmetic bug,
where the measurement stopped measuring and 39 of 39 readiness checks passed.

THE ASSERTIONS:
  1. a compound cell string is PARSED, and the arm reaches the driver;
  2. an UNKNOWN arm is REFUSED, rather than silently running as a plain C3;
  3. the ARTEFACT records the control arm and the compound identity, so a
     control unit is distinguishable from the plain C3 unit it shadows;
  4. the SIX ARMS THE HARNESS OWNS ARE THE SIX THE QUEUE BUILDS - one
     definition, so the queue and the harness cannot disagree.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import torch

SIR = Path(__file__).resolve().parents[1]
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import (  # noqa: E402
    CONTROL_ARMS, DEFAULT_CONFIG, DoubleSubstrateDriver, Harness)
from prototypes.sir_ice_scheduler import (  # noqa: E402
    CONTROL_ARMS as THE_QUEUE_ARMS, build_control_queue)


def test_the_queue_and_the_harness_agree_on_the_six_arms():
    """ONE DEFINITION. THE QUEUE AND THE HARNESS CANNOT DISAGREE."""
    assert THE_QUEUE_ARMS == CONTROL_ARMS
    assert len(CONTROL_ARMS) == 6


def test_the_control_queue_is_144_units_and_every_one_is_compound():
    """EVERY CONTROL UNIT IS NAMED `C3/<arm>` - THE COMPOUND FORM."""
    the_units = build_control_queue(DEFAULT_CONFIG)
    assert len(the_units) == 144
    for the_unit in the_units:
        the_cell, the_arm = the_unit.cell.split("/", 1)
        assert the_cell == "C3"
        assert the_arm in CONTROL_ARMS


def test_an_unknown_control_arm_is_refused(tmp_path):
    """AN UNKNOWN ARM MUST NOT RUN AS A PLAIN C3.

    **THIS IS THE ASSERTION THAT MATTERS MOST.** A control unit that ran
    without its arm would be a control arm that measured nothing, and it would
    be counted.
    """
    the_harness = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "bad")
    with pytest.raises(ValueError) as the_error:
        the_harness.run_cell_run("C3/not_a_registered_arm", 0, 0)
    assert "not one of the registered six" in str(the_error.value)


def test_the_compound_string_reaches_the_driver_as_the_control(tmp_path):
    """THE PARSE: `C3/<arm>` BECOMES THE CELL `C3` AND THE ARM `<arm>`."""
    the_harness = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "ctl")
    the_seen = {}
    the_original = the_harness.driver.set_control

    def the_recording_set_control(mode):
        the_seen["the_control"] = mode
        return the_original(mode)

    the_harness.driver.set_control = the_recording_set_control
    the_harness.run_cell_run("C3/shuffled_response", 0, 0)
    assert the_seen.get("the_control") == "shuffled_response"


def test_the_artefact_records_the_control_arm_and_the_compound_identity(tmp_path):
    """A CONTROL UNIT MUST BE DISTINGUISHABLE FROM THE PLAIN C3 IT SHADOWS."""
    the_harness = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "ctl")
    the_result = the_harness.run_cell_run("C3/random_channel", 0, 0)
    assert the_result["control"] == "random_channel"
    assert the_result["cell"] == "C3/random_channel"
    # **AND THE PLAIN C3 UNIT STILL RECORDS NO CONTROL**, so the two cannot be
    # confused in the ledger, in the artefact or in the analysis.
    the_plain = Harness(DEFAULT_CONFIG, DoubleSubstrateDriver(), tmp_path / "plain")
    the_plain_result = the_plain.run_cell_run("C3", 0, 0)
    assert the_plain_result["control"] is None
    assert the_plain_result["cell"] == "C3"

def test_the_verifier_identity_parser_agrees_with_every_recorded_unit():
    """**THE IDENTITY PARSER MUST AGREE WITH EVERY UNIT ON THE REAL TREE.**

    **THE DEFECT (found 2026-12-06): THE PARSER RETURNED THE SEED DIRECTORY's
    NAME AS THE CELL, SO `check_results` REPORTED A MISMATCH FOR **EVERY
    UNIT** - 103 FAILURES AGAINST 103 VALID UNITS, INCLUDING ALL 96 COMPLETED
    PRIMARY ONES. IT ONLY EVER WORKED ON THE REHEARSAL's LAYOUT, NEVER ON THE
    SCHEDULER's - THE ONE THE REAL EXECUTION USES.**
    """
    from prototypes.verify_sir_ice import _identity_from_path

    the_root = Path("C:/Users/user/SIR program/results/sir_ice_runs")
    the_checked = 0
    the_mismatched = []
    for the_path in sorted(the_root.rglob("cell_run.json")):
        the_payload = json.loads(the_path.read_text(encoding="utf-8"))
        the_identity = _identity_from_path(the_path)
        the_checked += 1
        if the_identity is None:
            the_mismatched.append(f"{the_path}: the identity is None")
            continue
        the_recorded = (the_payload.get("seed"), the_payload.get("restart"),
                        str(the_payload.get("cell", "")))
        if the_identity != the_recorded:
            the_mismatched.append(
                f"{the_path}: {the_identity} against {the_recorded}")
    assert the_checked > 0, "there are no completed units to check"
    assert not the_mismatched, the_mismatched[:8]


def test_the_verifier_learning_arm_test_uses_the_BASE_cell():
    """**A CONTROL ARM's LEARNING CONFIGURATION IS THE BASE CELL's - C3's.**

    **THE DEFECT (found 2026-12-06): THE MEMBERSHIP TEST PUT THE COMPOUND
    CELL `C3/shuffled_response` IN NEITHER TUPLE, SO BOTH ANSWERS WERE FALSE
    AND THE VERIFIER ASSERTED THAT THE ALS TOOK **ZERO** OPTIMISER STEPS - THE
    EXACT OPPOSITE OF WHAT A C3 CONTROL ARM DOES.**
    """
    import importlib.util

    the_spec = importlib.util.spec_from_file_location(
        "the_verifier",
        str(Path("C:/Users/user/SIR program/scripts/sir_ice_verify_cell_run.py")))
    the_verifier = importlib.util.module_from_spec(the_spec)
    the_spec.loader.exec_module(the_verifier)

    # **THE VERIFIER's SIX AND THE HARNESS's SIX MUST BE THE SAME SIX.**
    assert the_verifier.CONTROL_ARMS == CONTROL_ARMS

    the_source = Path(the_verifier.__file__).read_text(encoding="utf-8")
    assert "the_base, _, the_arm = cell.partition" in the_source, (
        "the verifier does not split the compound cell")
    assert 'als_learns = cell in ("C1", "C3")' not in the_source, (
        "the verifier still tests the COMPOUND cell against the bare tuples")


def test_an_unknown_control_arm_is_refused_by_the_verifier():
    """**AN UNKNOWN ARM MUST NOT BE SCORED AS "THE LEARNING IS OFF".**"""
    import importlib.util

    the_spec = importlib.util.spec_from_file_location(
        "the_verifier2",
        str(Path("C:/Users/user/SIR program/scripts/sir_ice_verify_cell_run.py")))
    the_verifier = importlib.util.module_from_spec(the_spec)
    the_spec.loader.exec_module(the_verifier)
    the_source = Path(the_verifier.__file__).read_text(encoding="utf-8")
    assert "is not one of" in the_source and "CONTROL_ARMS" in the_source, (
        "the verifier does not validate the arm")


def test_the_shuffled_response_arm_changes_the_channel():
    """**THE ARM WAS INERT (found 2026-12-07).** THE PERMUTATION WAS APPLIED TO
    `frame.spikes`, BUT THE CHANNEL RETURNS EARLY FROM THE OBSERVATION's
    `rates_hz` AND NEVER READS `frame.spikes` - SO THE PERMUTATION WAS
    DISCARDED AND EVERY RECEIPT WAS BITWISE IDENTICAL TO THE PLAIN C3's.

    **THE FIX: THE PERMUTATION IS OVER THE CHANNEL's COLUMNS - THE QUANTITIES
    THE ALS READS - BECAUSE THE CHANNEL READS EACH POPULATION's MEAN RATE, AND
    A PERMUTATION *WITHIN* A POPULATION DOES NOT CHANGE ITS MEAN.**

    **THE PROOF IS AT THE CHANNEL: THE CONTROLLED CHANNEL MUST DIFFER FROM THE
    PLAIN C3's. THIS TEST USES THE **REAL** DRIVER, BECAUSE THE DOUBLES HAVE NO
    ANATOMY AND NO PREREGISTERED CHANNEL AT ALL - SO A DOUBLES-BASED TEST
    WOULD PASS VACUOUSLY, WHICH IS EXACTLY THE DEFECT THIS GUARDS.**
    """
    from prototypes.sir_ice_harness import RealSubstrateDriver
    from src.integration.als_real import (
        ALS_BASE_NODE_FEATURE_DIM, als_base_checkpoint_path, load_real_als)
    from src.integration.icarus_real import load_real_icarus

    the_config = DEFAULT_CONFIG
    the_adapter = load_real_icarus(
        run="run-007", seed=0,
        trial_duration_ms=the_config.gap_trial_duration_ms)
    the_als = load_real_als(node_feature_dim=ALS_BASE_NODE_FEATURE_DIM, seed=0,
                            base_checkpoint=als_base_checkpoint_path(0),
                            use_base_architecture=True)
    the_driver = RealSubstrateDriver(the_adapter, the_als, num_nodes=8,
                                     feature_dim=ALS_BASE_NODE_FEATURE_DIM)
    the_driver.reset()
    the_driver.set_learning(True, True)

    def the_channel(the_arm):
        the_driver.set_control(the_arm)
        the_seen = []
        the_original = the_driver._encoded
        def the_capture(the_frame):
            the_out = the_original(the_frame)
            the_seen.append(the_out.detach().clone())
            return the_out
        the_driver._encoded = the_capture
        the_driver.probe("A", 7)
        the_driver._encoded = the_original
        return the_seen[-1]

    the_plain = the_channel(None)
    the_shuffled = the_channel("shuffled_response")
    assert not torch.equal(the_plain, the_shuffled), (
        "THE `shuffled_response` ARM DID NOT CHANGE THE CHANNEL - IT IS INERT")
    assert the_driver.control_effect()["the_permutations_applied"] > 0


def test_the_pristine_restore_arm_has_an_implementation():
    """**THE ARM HAD **NO IMPLEMENTATION AT ALL** (found 2026-12-07). THERE WAS
    NO `if self.control == "pristine_restore"` ANYWHERE IN THE DRIVER, SO IT
    WAS THE PLAIN C3 WITH A DIFFERENT LABEL - AND ALL 8 OF ITS UNITS WERE
    BITWISE IDENTICAL TO THE PLAIN C3's AT THE RECEIPT LEVEL.

    **THE FIX: THE ARM RESTORES THE PRISTINE CHECKPOINT, AND THE HARNESS's S3
    IS EVALUATED AGAINST THE PRISTINE STATE FOR THIS ARM.**
    """
    # **THE CONTRACT IS ON THE BASE CLASS, FOR BOTH DRIVERS.**
    from prototypes.sir_ice_harness import SubstrateDriver
    assert hasattr(SubstrateDriver, "record_control_restore")
    assert hasattr(SubstrateDriver, "control_effect")
    # **THE RESTORE's EFFECT IS RECORDED, SO THE VERIFIER CAN REFUSE AN INERT
    # ARM.**
    the_driver = DoubleSubstrateDriver()
    the_driver.record_control_restore(
        {"icarus_weight_hash": "pristine-hash"}, "pristine-hash")
    the_effect = the_driver.control_effect()
    assert the_effect["the_restored_icarus_weight_hash"] == "pristine-hash"
    assert the_effect["the_pristine_icarus_weight_hash"] == "pristine-hash"


def test_the_verifier_refuses_a_control_arm_with_no_effect():
    """**A CONTROL THAT CANNOT BE SHOWN TO HAVE HAD AN EFFECT IS NOT A
    CONTROL** (found 2026-12-07). **THE VERIFIER MUST REFUSE IT.**

    **THE PROOF IS THE OLD ARTEFACT: A `shuffled_response` UNIT PRODUCED BEFORE
    THE FIX HAS NO `the_control_effect`, AND THE VERIFIER MUST FAIL IT.**
    """
    from scripts.sir_ice_verify_cell_run import verify

    # **THE RECORD IS WRITTEN TO A TEMPORARY DIRECTORY, OUTSIDE THE REPOSITORY.**
    import tempfile
    with tempfile.TemporaryDirectory() as the_tmp:
        the_seed = Path(the_tmp) / "seed00_restart0"
        the_dir = the_seed / "C3__shuffled_response"
        the_dir.mkdir(parents=True)
        the_receipts = {"icarus_weight_hash": "h", "als_parameter_hash": "a",
                        "channel_delivered_rate_hz": [1.0, 2.0]}
        the_record = {
            "cell": "C3/shuffled_response", "seed": 0, "restart": 0,
            "status": "COMPLETE", "control": "shuffled_response",
            "config_digest": "x", "substrates": "real",
            "endpoints": {}, "ledger": {}, "receipts": the_receipts,
            "checkpoint": {}, "pristine_checkpoint": {},
            "probes": {}, "probes_after_interruption": {},
            "probes_after_pristine_restore": {}, "probes_changed_contingency": {},
            "checkpoint_selection": {}, "state_identity": {},
            "arms": {"als_learning": True, "icarus_learning": True},
        }
        (the_dir / "cell_run.json").write_text(
            json.dumps(the_record, indent=1), encoding="utf-8")
        # **THE SIBLING PLAIN C3 - THE CONTROL's OWN BASELINE.** WITH THE SAME
        # RECEIPTS, **THE CONTROL IS THE PLAIN C3 AND MUST BE REFUSED.**
        the_plain_dir = the_seed / "C3"
        the_plain_dir.mkdir(parents=True)
        the_plain_record = dict(the_record)
        the_plain_record["cell"] = "C3"
        the_plain_record["control"] = None
        (the_plain_dir / "cell_run.json").write_text(
            json.dumps(the_plain_record, indent=1), encoding="utf-8")
        the_results = verify(the_dir / "cell_run.json")
        the_names = [the_r["check"] for the_r in the_results if not the_r["pass"]]
        assert any("differ from the plain C3" in the_n for the_n in the_names), (
            f"THE VERIFIER DID NOT REFUSE THE INERT CONTROL: {the_names}")
        # **AND WITH A DIFFERENT RECEIPT, THE SAME CONTROL PASSES** - SO THE
        # CHECK IS NOT VACUOUS.
        the_changed = dict(the_receipts)
        the_changed["icarus_weight_hash"] = "DIFFERENT"
        the_plain_record["receipts"] = the_receipts
        (the_plain_dir / "cell_run.json").write_text(
            json.dumps(the_plain_record, indent=1), encoding="utf-8")
        the_control_record = dict(the_record)
        the_control_record["receipts"] = the_changed
        (the_dir / "cell_run.json").write_text(
            json.dumps(the_control_record, indent=1), encoding="utf-8")
        the_results2 = verify(the_dir / "cell_run.json")
        the_names2 = [the_r["check"] for the_r in the_results2 if not the_r["pass"]]
        assert not any("differ from the plain C3" in the_n for the_n in the_names2), (
            f"THE VERIFIER REFUSED A CONTROL THAT DID DIFFER: {the_names2}")


def test_the_pristine_restore_arm_measures_the_state_its_own_restore_produced(tmp_path):
    """**THE ARM's OWN MEASUREMENT MUST READ THE STATE THE ARM's RESTORE
    PRODUCED** (found 2026-12-08).

    **THE ELEVENTH GRANT's FIX MADE THE ARM's INTERRUPTION RESTORE RETURN THE
    **UNLEARNED** CHECKPOINT - AND IT DID: 24 OF 24 UNITS RESTORED THE PRISTINE
    HASH. **BUT THE IN-PROCESS RESTORE THAT SET UP THE P3 PROBE WAS HARD-CODED
    TO THE **LEARNED** CHECKPOINT, **WHICH OVERWROTE THE ARM's RESTORE BEFORE
    ANY MEASUREMENT READ IT.** **SO THE ARM's P3 PROBE READ THE LEARNED STATE,
    ITS RECEIPTS WERE IDENTICAL TO THE PLAIN C3's IN 24 OF 24 UNITS, AND ITS
    CONTRAST WAS EXACTLY +0.0000 - A CONTROL THAT MEASURES NOTHING.**

    **THE FIX MAKES BOTH IN-PROCESS RESTORES - THE ONE BEFORE THE P3 PROBE AND
    THE ONE BEFORE P4 (THE RECEIPTS ARE CAPTURED AT THE **END** OF THE RUN) -
    USE THE ARM's OWN TARGET. **THIS TEST PROVES THE ARM NOW DIFFERS.**
    """
    from prototypes.sir_ice_harness import Harness
    from test_sir_ice_harness import small_config

    the_results = {}
    for the_cell in ("C3", "C3/pristine_restore"):
        the_driver = DoubleSubstrateDriver()
        the_harness = Harness(small_config(), the_driver,
                              tmp_path / the_cell.replace("/", "__"))
        the_record = the_harness.run_cell_run(the_cell, 0, 0)
        assert the_record["status"] == "COMPLETE"
        the_results[the_cell] = the_record

    the_plain = the_results["C3"]
    the_arm = the_results["C3/pristine_restore"]
    the_pristine = the_plain["pristine_checkpoint"]["icarus_weight_hash"]
    the_learned = the_plain["checkpoint"]["icarus_weight_hash"]

    # **THE ARM's IN-PROCESS RESTORE MUST BE THE **UNLEARNED** ONE - THAT IS
    # THE STATE ITS P3 PROBE READS.**
    assert (the_arm["restored_in_process"]["icarus_weight_hash"]
            == the_pristine), (
        "the pristine_restore arm's in-process restore did not install the "
        "pristine state, so the arm's P3 probe read the LEARNED state and the "
        "arm measured nothing")
    # **AND IT MUST NOT BE THE LEARNED ONE - OTHERWISE THE ARM IS THE PLAIN C3.**
    assert (the_arm["restored_in_process"]["icarus_weight_hash"]
            != the_learned), (
        "the pristine_restore arm's in-process restore installed the LEARNED "
        "state, so the arm is the plain C3 with a different label")

    # **THE RECEIPTS MUST NOW DIFFER FROM THE PLAIN C3's - THE ACCEPTANCE
    # INSTRUMENT'S OWN CHECK, AND THE PROOF THAT THE ARM IS NOT INERT.**
    the_differing = [the_k for the_k in sorted(the_plain["receipts"])
                     if the_plain["receipts"].get(the_k)
                     != the_arm["receipts"].get(the_k)]
    assert the_differing, (
        "the pristine_restore arm's receipts are identical to the plain C3's, "
        "so the arm measured nothing")

    # **AND THE P3 PROBE BLOCK - THE ONE THE ARM's INTERVENTION REACHES -
    # MUST DIFFER FROM THE PLAIN C3's.**
    assert ((the_plain["probes_after_interruption"].get("rows") or [])
            != (the_arm["probes_after_interruption"].get("rows") or [])), (
        "the pristine_restore arm's after-interruption probe rows are identical "
        "to the plain C3's, so the arm's intervention did not reach the "
        "measurement")
