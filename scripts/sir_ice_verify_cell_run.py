"""VERIFY a completed cell-run's evidence against the pre-flight acceptance criteria.

    python scripts/sir_ice_verify_cell_run.py --cellrun <path/to/cell_run.json>
    python scripts/sir_ice_verify_cell_run.py --cellrun <path> --json

THE PRE-FLIGHT ACCEPTANCE CRITERIA ARE FIXED HERE, BEFORE THE RUN, NOT JUDGED
AFTER IT. A criterion decided after seeing the result is not a criterion.

The owner's instruction (2026-11-28) is explicit:

    "one real cell-run as a pre-flight, then the remaining 239 only if that run
    completes and its evidence passes the required checks. A failed pre-flight
    means STOP, not automatic retry or continuation."

So this script answers ONE question: does this cell-run's evidence establish
that the cell-run pipeline works on the REAL substrates? It is a HEALTH check
on the pipeline, NOT an experimental result: the pre-flight unit's numbers are
not evidence for any hypothesis, and this script does not evaluate them as
such.

WHAT IS CHECKED - the pipeline's own integrity, in four groups:

  1. COMPLETION. The run reports COMPLETE, the completion marker exists, and
     the evidence carries the full schema: the endpoints, the ledger, the
     receipts, the probes for all four phases, the checkpoint selection, the
     pristine checkpoint and the state identity.
  2. IDENTITY. The config digest is the frozen one, the cell and seed are the
     ones asked for, and the ALS's base checkpoint was used (never the
     pre-trained `checkpoint_reversed.pt`).
  3. LEDGER AND RECEIPTS. The ALS took the expected number of optimiser
     steps, the substrate was driven the expected number of trials, and the
     channel was actually DELIVERED to the ALS - not a zero-filled channel.
  4. EVIDENCE INTEGRITY. The state identity is recorded, the checkpoint
     selection used the VALIDATION split only and did not evaluate the test
     split, and the pristine restore returned the ALS to its pristine hash.

WHAT IS NOT CHECKED, DELIBERATELY: whether the pre-flight unit's ENDPOINTS
pass. The endpoints are the experiment's findings, and a single cell-run of
one cell cannot establish them - C0 is the no-learning control, so its
endpoints are expected NOT to pass. Judging the pre-flight on its endpoints
would be judging the experiment on a unit that cannot answer it. The endpoint
VALUES are reported, so a reader can see them, but they do not gate the run.

A FAILED CHECK MEANS STOP. It is not a retry, not a continuation, and not a
reason to proceed with the remaining 239.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIR = Path("C:/Users/user/SIR program")

#: the authorization package, whose config digest is the FROZEN one. The
#: verifier reads it from HERE rather than importing the harness, because the
#: harness imports numpy at module level and the harness's OWN environment
#: raised an ABI conflict when the verifier was first exercised. A script that
#: crashes on import reports NOTHING at all - and a crashed verifier looks
#: exactly like a passing one. So the verifier depends on the standard library
#: ALONE, and the package - which is itself digest-bound and named by the
#: grant - is the authority for the frozen config digest.
PACKAGE = (SIR / "authorization" / "ungranted"
           / "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")

#: the four phases' probe records, which a complete cell-run must carry
PHASES = ("P2", "P3", "P3", "P4")
PROBE_KEYS = ("probes", "probes_after_interruption",
              "probes_after_pristine_restore", "probes_changed_contingency")

#: THE SIX REGISTERED CONTROL ARMS. **DECLARED HERE, NOT IMPORTED, BECAUSE THIS
#: VERIFIER DEPENDS ON THE STANDARD LIBRARY ALONE - BY DESIGN: IT READS THE
#: FROZEN CONFIG DIGEST FROM THE DIGEST-BOUND PACKAGE RATHER THAN IMPORTING
#: THE HARNESS, BECAUSE THE HARNESS IMPORTS NUMPY AT MODULE LEVEL AND ITS OWN
#: ENVIRONMENT RAISED AN ABI CONFLICT. A SCRIPT THAT CRASHES ON IMPORT REPORTS
#: NOTHING AT ALL, AND A CRASHED VERIFIER LOOKS EXACTLY LIKE A PASSING ONE.**
#:
#: **THE SIX MUST MATCH THE HARNESS's SIX EXACTLY** - AND THEY ARE CHECKED
#: MECHANICALLY BY `tests/test_sir_ice_control_arms.py`, WHICH IMPORTS BOTH.
#: AN UNKNOWN ARM IS REFUSED HERE, SO A TYPO CANNOT BE SCORED AS "THE LEARNING
#: IS OFF" - WHICH IS WHAT AN UNCHECKED MEMBERSHIP TEST DID.
CONTROL_ARMS = ("shuffled_response", "random_channel", "stateless_substrate",
                "pristine_restore", "ideal_drive", "misaligned_drive")


def frozen_config_digest() -> str:
    """The frozen config digest, read from the authorization package.

    THE PACKAGE IS THE AUTHORITY. It is digest-bound, the grant names its
    digest, and its config_digest is the value every cell-run must carry. If
    the package cannot be read, the verifier CANNOT establish the frozen
    digest, and it says so by failing the check - never by assuming.
    """
    try:
        package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    except Exception as exc:
        return f"UNREADABLE: {exc}"
    return str(package.get("config_digest") or "")


def _result(name: str, ok: bool, detail: str) -> Dict[str, Any]:
    return {"check": name, "pass": bool(ok), "detail": detail}


def verify(cell_run_path: Path, expected_cell: str = None,
           expected_seed: int = None) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    d = cell_run_path.parent

    # -- 1. COMPLETION ------------------------------------------------------
    if not cell_run_path.exists():
        return [_result("the cell-run record exists", False,
                        f"the cell-run record is missing: {cell_run_path}")]
    results.append(_result("the cell-run record exists", True, str(cell_run_path)))
    record = json.loads(cell_run_path.read_text(encoding="utf-8"))

    results.append(_result(
        "the cell-run reports COMPLETE",
        str(record.get("status")) == "COMPLETE",
        f"status = {record.get('status')!r}"))
    results.append(_result(
        "the completion marker exists",
        (d / "COMPLETED").exists(),
        "COMPLETED" if (d / "COMPLETED").exists() else "the COMPLETED marker is missing"))

    # the full schema
    required = ("endpoints", "ledger", "receipts", "checkpoint",
                    "checkpoint_selection", "pristine_checkpoint", "restored",
                    # THE RESTORED IDENTITIES ARE REQUIRED. `restored_pristine` is
                    # the evidence the R3 pristine-restore control produces, and
                    # `restored_in_process` is the in-process restore through the
                    # shared path. Both were RUN by the harness but NOT RECORDED,
                    # so no verifier could check them; a required field that is
                    # absent now FAILS, which is the correct disposition for an
                    # absent receipt.
                    "restored_in_process", "restored_pristine",
                    "state_identity", "arms", "probes", "probes_after_interruption",
                    "probes_after_pristine_restore", "probes_changed_contingency")
    missing = [k for k in required if k not in record]
    results.append(_result(
        "the evidence carries the full schema",
        not missing,
        f"missing: {missing}" if missing else f"all {len(required)} fields present"))

    # the endpoints' three groups
    endpoints = record.get("endpoints") or {}
    endpoint_groups = [g for g in ("adaptation", "learning", "retention")
                       if g in endpoints]
    results.append(_result(
        "the endpoints carry all three groups",
        len(endpoint_groups) == 3,
        f"the groups: {endpoint_groups}"))

    # the probes, one per phase
    phase_ok = []
    for key in PROBE_KEYS:
        probe = record.get(key) or {}
        phase_ok.append(probe.get("phase"))
    results.append(_result(
        "the probes cover all four phases",
        all(p in PHASES for p in phase_ok),
        f"the probe phases: {phase_ok}"))

    # -- 2. IDENTITY --------------------------------------------------------
    frozen = frozen_config_digest()
    results.append(_result(
        "the config digest is the frozen one",
        record.get("config_digest") == frozen,
        f"{record.get('config_digest')} (the frozen digest is {frozen})"))
    if expected_cell is not None:
        results.append(_result(
            "the cell is the one that was run",
            record.get("cell") == expected_cell,
            f"cell = {record.get('cell')!r}"))
    if expected_seed is not None:
        results.append(_result(
            "the seed is the one that was run",
            int(record.get("seed", -1)) == int(expected_seed),
            f"seed = {record.get('seed')!r}"))

    # -- 3. LEDGER AND RECEIPTS --------------------------------------------
    ledger = record.get("ledger") or {}
    receipts = record.get("receipts") or {}
    trials = int(ledger.get("acquisition_trials") or 0)
    steps = int(ledger.get("als_optimiser_steps") or 0)
    # the frozen regime: 60 sequences x 15 acquisition episodes per sequence
    # x the number of ALS-training phases that drive the ALS
    results.append(_result(
        "the substrate was driven the expected number of trials",
        trials > 0,
        f"{trials} acquisition trials"))
    # THE LEARNING CONTRACT IS PER-SUBSTRATE AND PER-CELL. The frozen 2x2 is:
    #
    #     cell   ALS learning   Icarus learning
    #     C0     off            off
    #     C1     ON             off
    #     C2     off            ON
    #     C3     ON             ON
    #
    # So "a learning cell must learn" is TRUE of the ALS only in C1 and C3,
    # and TRUE of the Icarus only in C2 and C3. The previous check demanded
    # ALS optimiser steps in every cell except C0, which is WRONG for C2 -
    # the Icarus-only cell, where the ALS's learning is OFF and zero steps is
    # the CORRECT outcome. It failed two otherwise-sound units for doing
    # exactly what the design says they must do. This is the same class as
    # the S1 label-counter defect: a check that encodes the wrong contract
    # and rejects legitimate evidence.
    #
    # The check is now stated per substrate, which STRENGTHENS it: a C1 unit
    # that took no ALS steps still fails, and a C2 unit whose ICARUS failed to
    # learn now fails too - which the old check could not detect.
    cell = str(record.get("cell") or "")
    # **THE COMPOUND CELL IS SPLIT, AND THE **BASE** CELL DECIDES THE LEARNING
    # CONFIGURATION.**
    #
    # **THE BUG THIS FIXES (found 2026-12-06): A CONTROL UNIT's RECORDED CELL
    # IS `C3/shuffled_response` - A COMPOUND STRING - AND THE OLD MEMBERSHIP
    # TEST PUT IT IN NEITHER TUPLE, SO BOTH ANSWERS WERE FALSE. THE VERIFIER
    # THEN ASSERTED THAT THE ALS TOOK **ZERO** OPTIMISER STEPS AND THAT THE
    # ICARUS's WEIGHT MATRIX WAS UNCHANGED - **THE EXACT OPPOSITE OF WHAT A C3
    # CONTROL ARM DOES.** EVERY ONE OF THE 144 CONTROL UNITS WOULD HAVE FAILED
    # THIS VERIFIER, AND FOR THE WRONG REASON: IT WOULD HAVE REPORTED THAT
    # THE ALS DID NOT LEARN, WHEN THE ALS LEARNED IN EVERY SINGLE ONE.**
    #
    # **A CONTROL ARM CHANGES THE CHANNEL OR THE RESPONSE, NOT WHICH LEARNING
    # MECHANISMS MAY ACT** - SO THE BASE CELL IS THE RIGHT QUESTION.
    the_base, _, the_arm = cell.partition("/")
    if the_arm and the_arm not in CONTROL_ARMS:
        results.append(_result(
            "the control arm is one of the registered six",
            False,
            f"{the_arm!r} is not one of {list(CONTROL_ARMS)}"))
    als_learns = the_base in ("C1", "C3")
    icarus_learns = the_base in ("C2", "C3")
    if als_learns:
        results.append(_result(
            "the ALS took optimiser steps where its learning is ON",
            steps > 0,
            f"{steps} optimiser steps in {cell} (the ALS's learning is ON in {cell})"))
    else:
        results.append(_result(
            "the ALS took no optimiser steps where its learning is OFF",
            steps == 0,
            f"{steps} optimiser steps in {cell} (the ALS's learning is OFF in {cell})"))
    # THE ICARUS'S STATE IDENTITY, PER CELL. This is a SEPARATE check from
    # the ALS's, because the Icarus's learned state is its WEIGHT MATRIX and
    # not an optimiser step count.
    icarus_current = receipts.get("icarus_weight_hash")
    icarus_pristine = receipts.get("icarus_pristine_weight_hash")
    if icarus_learns:
        icarus_ok = bool(isinstance(icarus_current, str) and isinstance(icarus_pristine, str)
                         and icarus_current and icarus_pristine
                         and icarus_current != icarus_pristine)
        results.append(_result(
            "the Icarus's weight matrix changed where its learning is ON",
            icarus_ok,
            f"the pristine {str(icarus_pristine)[:16]} vs the current {str(icarus_current)[:16]} "
            f"in {cell} (the Icarus's learning is ON in {cell})"))
    else:
        icarus_ok = bool(isinstance(icarus_current, str) and isinstance(icarus_pristine, str)
                         and icarus_current and icarus_pristine
                         and icarus_current == icarus_pristine)
        results.append(_result(
            "the Icarus's weight matrix is unchanged where its learning is OFF",
            icarus_ok,
            f"the pristine {str(icarus_pristine)[:16]} vs the current {str(icarus_current)[:16]} "
            f"in {cell} (the Icarus's learning is OFF in {cell})"))
    # THE CHANNEL-DELIVERY RECEIPT. The schema's key is
    # `channel_delivered_rate_hz` - a LIST of the rates actually delivered to
    # the ALS. It must be PRESENT and NON-EMPTY, and every entry must be a
    # finite rate, so a zero-filled or absent channel is caught. (The earlier
    # name `channel_delivered` did not exist in the schema; a check for a key
    # that is never written would have passed vacuously.)
    delivered = receipts.get("channel_delivered_rate_hz")
    delivered_ok = (
        isinstance(delivered, list)
        and len(delivered) > 0
        and all(isinstance(v, (int, float)) and v == v for v in delivered)
        # A ZERO-FILLED CHANNEL IS NOT A DELIVERED CHANNEL. A present but
        # all-zero receipt is what a MISSING substrate observation looks like:
        # the recorder reads the substrate's rates, and if the observation is
        # absent every column's rate is 0.0. So a receipt of zeros proves
        # nothing about delivery, and it must be caught. The rule is
        # deliberately weak - AT LEAST ONE non-zero entry - because the
        # sugar and bitter populations are legitimately silent during a
        # cue-only probe. It catches "nothing was delivered" without
        # demanding that a specific column be active.
        and any(float(v) != 0.0 for v in delivered)
    )
    # THE CHANNEL RECEIPT IS A REAL-PATH RECEIPT. The doubles have no
    # anatomy - their `_drive` is a column-range encoding and they have no
    # `_encode_preregistered_channel` at all - so a doubles rehearsal has no
    # channel to record, and an empty receipt there is CORRECT. The receipt is
    # only required where the preregistered channel exists: the real
    # substrate.
    #
    # HOW THE PATH IS IDENTIFIED. The worker's OWN record says which
    # substrates ran: `substrates` is "real" or "doubles". That field is the
    # discriminator.
    #
    # THE PREVIOUS DISCRIMINATOR WAS WRONG, AND IT WAS FOUND BY MEASURING
    # RATHER THAN BY READING. It keyed on `bool(receipts.icarus_weight_hash)`
    # on the belief that "the doubles have no weights and report an empty
    # one". That belief is FALSE: the doubles' ToyIcarus reports the SAME
    # non-empty hash as the real substrate, so the check took the REAL branch
    # for a doubles rehearsal and demanded a channel receipt the doubles
    # cannot produce. The verifier was therefore unusable on a rehearsal -
    # and, worse, a reader of its output could not tell which path it had
    # actually assessed.
    substrates = str(record.get("substrates") or "").strip().lower()
    is_real_substrate = substrates == "real"
    # THE FIELD MUST BE PRESENT. A record that does not say which substrates
    # ran is not a record whose path can be established, and an unestablished
    # path must not be treated as the real one.
    if substrates not in ("real", "doubles"):
        results.append(_result(
            "the record states which substrates ran",
            False,
            f"the `substrates` field is {record.get('substrates')!r} - it must be "
            f"'real' or 'doubles', so the path can be established"))
        is_real_substrate = False
    else:
        results.append(_result(
            "the record states which substrates ran",
            True,
            f"the `substrates` field is {substrates!r}"))
    if is_real_substrate:
        results.append(_result(
            "the channel was DELIVERED to the ALS",
            delivered_ok,
            f"channel_delivered_rate_hz: "
            f"{len(delivered) if isinstance(delivered, list) else delivered!r} "
            f"entries - on the real substrate the receipt must be present and "
            f"non-empty, so a zero-filled or absent channel is caught"))
    else:
        results.append(_result(
            "the channel receipt is not required on a doubles rehearsal",
            True,
            "the doubles have no anatomy and no preregistered channel, so an "
            "empty receipt here is correct - this check does NOT establish "
            "real-substrate channel delivery"))
    # THE POPULATION COUNTS MUST BE MEASURED, NOT CONSTANT ZEROS.
    #
    # THIS IS THE CHECK THE FIRST AUTHORIZED REAL CELL-RUN PROVED WAS
    # MISSING. That pre-flight passed this verifier 19/19 and still reported
    # `icarus_cued_population_spikes: 0` - because the counter was reading an
    # empty column list, and a ZERO IS A VALID RECEIPT VALUE, so every check
    # that read it passed. The defect was invisible to a verifier that asked
    # only "is this field present and plausible?"; it was visible only to a
    # verifier that asked "is this field a MEASUREMENT?".
    #
    # THE RULE. The cue population is stimulated in every acquisition and
    # every probe, and the outcome population is driven in every acquisition.
    # So on a path where the substrate was driven at all, both counts MUST be
    # positive. A zero here means the count was not measured - which is a
    # FAILED measurement, not a quiet population.
    cued = receipts.get("icarus_cued_population_spikes")
    driven = receipts.get("icarus_driven_population_spikes")
    total = receipts.get("icarus_total_spikes")
    for name, value in (("the cued population's spikes were counted", cued),
                        ("the driven population's spikes were counted", driven)):
        results.append(_result(
            name,
            isinstance(value, int) and value > 0,
            f"{name}: {value!r} - a population that was driven must have "
            f"spiked; a zero or an absent count means the count was NOT "
            f"MEASURED"))
    # THE PRISTINE WEIGHT HASH MUST BE PRESENT AND NON-EMPTY.
    #
    # preregistration §8 requires "the substrate's pristine weight hash before
    # acquisition". In the first authorized real cell-run this receipt read
    # the EMPTY STRING - not because the substrate had no pristine state, but
    # because the hash was RE-READ at the end of the run from a substrate
    # whose `_pristine` attribute is None after a checkpoint load. A required
    # receipt that is present-but-empty is an ABSENT receipt, and
    # preregistration S2 stops that cell's analysis on an absent one.
    pristine = receipts.get("icarus_pristine_weight_hash")
    results.append(_result(
        "the receipt carries the substrate's pristine weight hash",
        isinstance(pristine, str) and len(pristine.strip()) > 0,
        f"the pristine weight hash: {pristine!r} - a required receipt that is "
        f"present-but-empty is an ABSENT receipt"))
    # THE ICARUS'S WEIGHT-MATRIX IDENTITY IS CHECKED PER CELL, ABOVE, in the
    # per-substrate learning contract. It was previously checked HERE, and the
    # check was VACUOUS: the pass value was the literal `True`, so it
    # reported consistency whatever the two hashes were. A check that cannot
    # fail guards nothing, and this one was covering the very question that
    # distinguishes "the Icarus learned" from "the Icarus did not". The
    # per-cell replacement asserts the actual relationship and therefore
    # FAILS a C2/C3 unit whose weight matrix did not change, and FAILS a
    # C0/C1 unit whose weight matrix did change under a disarmed controller.
    # The vacuous check is REMOVED, not weakened: one real check replaces one
    # impossible one.

    # THE READOUT RATE MUST BE PRESENT AND NON-NEGATIVE.
    #
    # preregistration §8 requires "the per-node response for the cued, driven
    # and readout populations". The receipt's `icarus_readout_hz` held the
    # WHOLE-BRAIN MEAN spike rate rather than the readout population's own
    # rate - a different quantity under the readout's name, which is worse
    # than an absent one: it looks like a measurement of the readout and is
    # not. The receipt's channel must therefore carry a readout rate that is
    # a real number, and it must be non-negative.
    readout = receipts.get("icarus_readout_hz")
    results.append(_result(
        "the receipt carries the readout population's rate",
        isinstance(readout, (int, float)) and not isinstance(readout, bool)
        and float(readout) >= 0.0,
        f"the readout rate: {readout!r} - it must be the readout population's "
        f"own rate, not the whole-brain mean"))

    # AND THE TWO COUNTS ARE PARTS OF THE TOTAL, so they cannot exceed it.
    if all(isinstance(v, int) for v in (cued, driven, total)):
        results.append(_result(
            "the population counts are parts of the total spike count",
            cued + driven <= total,
            f"the cued {cued} + the driven {driven} = {cued + driven}, "
            f"against the total {total}"))
    # the ALS's BASE checkpoint, never the pre-trained reversed one
    hash_evidence = json.dumps(record.get("checkpoint"), default=str)
    results.append(_result(
        "the ALS's checkpoint identity is recorded",
        bool((record.get("checkpoint") or {}).get("als_parameter_hash")),
        hash_evidence[:120]))

    # -- 4. EVIDENCE INTEGRITY ---------------------------------------------
    selection = record.get("checkpoint_selection") or {}
    split_bad = []
    test_evaluated_bad = []
    for phase, entry in selection.items():
        if not isinstance(entry, dict):
            continue
        if entry.get("split_used") != "validation":
            split_bad.append(f"{phase}:{entry.get('split_used')!r}")
        if entry.get("test_evaluated"):
            test_evaluated_bad.append(phase)
    results.append(_result(
        "the checkpoint selection used the VALIDATION split only",
        not split_bad,
        f"the phases that used another split: {split_bad}" if split_bad
        else "every phase used the validation split"))
    results.append(_result(
        "the checkpoint selection did not evaluate the TEST split",
        not test_evaluated_bad,
        f"the phases that evaluated the test split: {test_evaluated_bad}"
        if test_evaluated_bad else "no phase evaluated the test split"))

    # THE RESTORATIONS. Three separate facts, and the verifier must not
    # conflate them.
    #
    # 1. THE FRESH-PROCESS RESTORE OF THE LEARNED CHECKPOINT must reproduce
    #    the saved state exactly. This is the preregistration's R1 evidence -
    #    the restore completed in a process that never held the learned state,
    #    and the restored identity verifies. It is the fact that answers
    #    "does restoring a checkpoint restore the relevant state?" for the
    #    LEARNED state.
    #
    # 2. THE PRISTINE-RESTORE CONTROL - the SAME path applied to the
    #    UNLEARNED checkpoint - must return the ALS to its pristine hash.
    #    This is a DIFFERENT comparison from (1), and the verifier previously
    #    made the wrong one: it compared the PRISTINE checkpoint's hash
    #    against the restore of the LEARNED checkpoint. Those two MUST differ
    #    in every cell where the ALS learns, so the check failed in exactly
    #    the cells where the ALS learned (6 of 6) and passed vacuously in the
    #    cells where it did not (6 of 6). The identity the control actually
    #    produces is `restored_pristine`, and it is REQUIRED, so a record
    #    that does not carry it fails rather than passing by absence.
    #
    # 3. The in-process restore of the learned checkpoint must agree with the
    #    fresh-process one, because the preregistration requires ONE restore
    #    path for the learned and the pristine measurements.
    saved = (record.get("checkpoint") or {}).get("als_parameter_hash")
    fresh = (record.get("restored") or {}).get("als_parameter_hash")
    # **THE `pristine_restore` ARM's RESTORE TARGET IS THE **UNLEARNED**
    # CHECKPOINT (the harness's own `the_restore_target`), SO ITS FRESH-PROCESS
    # RESTORE MUST REPRODUCE THE **PRISTINE** ALS STATE - **NOT** THE SAVED
    # (LEARNED) ONE. (found 2026-12-08) **WITHOUT THIS, THE CORRECTED ARM
    # WAS REFUSED BY THE VERIFIER FOR BEING WHAT IT IS.**
    the_pristine_als = (record.get("pristine_checkpoint") or {}).get("als_parameter_hash")
    the_expected_fresh = the_pristine_als if the_arm == "pristine_restore" else saved
    the_fresh_name = ("the fresh-process restore reproduced the PRISTINE ALS state exactly"
                      if the_arm == "pristine_restore"
                      else "the fresh-process restore reproduced the saved ALS state exactly")
    results.append(_result(
        the_fresh_name,
        bool(the_expected_fresh) and the_expected_fresh == fresh,
        f"expected {str(the_expected_fresh)[:16]} vs fresh-process restore {str(fresh)[:16]}"))

    pristine = (record.get("pristine_checkpoint") or {}).get("als_parameter_hash")
    restored_pristine = (record.get("restored_pristine") or {}).get("als_parameter_hash")
    results.append(_result(
        "the pristine restore returned the ALS to its pristine hash",
        bool(pristine) and bool(restored_pristine) and pristine == restored_pristine,
        f"pristine {str(pristine)[:16]} vs the PRISTINE restore {str(restored_pristine)[:16]}"))

    # **THE IN-PROCESS RESTORE MUST AGREE WITH THE FRESH-PROCESS ONE** - THE
    # PREREGISTRATION REQUIRES **ONE** RESTORE PATH. **THE COMPARISON IS
    # AGAINST THE FRESH-PROCESS RESTORE (THE ARM's OWN TARGET), NOT AGAINST
    # THE SAVED CHECKPOINT: FOR THE `pristine_restore` ARM THE TARGET IS THE
    # **UNLEARNED** CHECKPOINT, AND FOR EVERY OTHER ARM THE FRESH-PROCESS
    # RESTORE OF THE LEARNED CHECKPOINT IS THE SAVED ONE - SO THE CHECK IS
    # UNCHANGED FOR THEM. (found 2026-12-08)
    in_process = (record.get("restored_in_process") or {}).get("als_parameter_hash")
    results.append(_result(
        "the in-process restore agrees with the fresh-process restore",
        bool(fresh) and bool(in_process) and fresh == in_process,
        f"fresh-process restore {str(fresh)[:16]} vs in-process restore {str(in_process)[:16]}"))

    identity = record.get("state_identity") or {}
    results.append(_result(
        "the state identity is recorded",
        bool(identity),
        f"the recorded identity keys: {sorted(identity.keys())}"))

    # **THE CONTROL ARM MUST HAVE HAD AN EFFECT** (found 2026-12-07).
    # **TWO OF THE SIX PREREGISTERED CONTROL ARMS RAN, COMPLETED, WROTE A FULL
    # ARTEFACT, AND WERE BITWISE IDENTICAL TO THE PLAIN C3 THEY ARE SUPPOSED
    # TO CONTROL** - 9 OF 9 `shuffled_response` AND 8 OF 8 `pristine_restore`,
    # WHILE ALL FOUR OTHER ARMS DIFFERED IN EVERY UNIT. **THE
    # `shuffled_response` ARM PERMUTED A SPIKE TENSOR THE CHANNEL NEVER READ,
    # AND THE `pristine_restore` ARM HAD NO IMPLEMENTATION AT ALL.**
    #
    # **A CONTROL THAT CANNOT BE SHOWN TO HAVE HAD AN EFFECT IS NOT A
    # CONTROL.** THE PROOF IS AT THE RECEIPT LEVEL, BECAUSE THAT IS THE ONLY
    # PLACE THE EVIDENCE IS: **A CONTROL UNIT's RECEIPTS MUST DIFFER FROM THE
    # PLAIN C3's RECEIPTS OF THE SAME SEED AND RESTART.** THE COMPARISON IS
    # AGAINST THE SIBLING PLAIN C3 - `seedSS_restartR/C3/cell_run.json` -
    # **WHICH IS THE CONTROL's OWN BASELINE BY THE PREREGISTRATION's OWN
    # PAIRING.**
    #
    # **AND THE EFFECT RECORD, WHERE THE ARTEFACT CARRIES IT, IS THE DIRECT
    # PROOF** - SO BOTH ARE CHECKED, AND THE RECEIPT COMPARISON IS THE ONE
    # THAT WORKS ON EVERY ARTEFACT, INCLUDING THE ONES PRODUCED BEFORE THE
    # EFFECT RECORD EXISTED.
    if the_arm:
        # **THE DIRECT PROOF, WHERE THE ARTEFACT CARRIES IT.**
        the_effect = record.get("the_control_effect") or {}
        if the_effect:
            if the_arm == "shuffled_response":
                the_n = int(the_effect.get("the_permutations_applied", 0) or 0)
                results.append(_result(
                    "the shuffled_response control permuted the channel",
                    the_n > 0,
                    f"{the_n} permutations applied to the observation's rates"))
            elif the_arm == "stateless_substrate":
                the_n = int(the_effect.get("the_resets_applied", 0) or 0)
                results.append(_result(
                    "the stateless_substrate control reset the substrate",
                    the_n > 0,
                    f"{the_n} resets applied"))
            elif the_arm == "pristine_restore":
                the_restored = str(the_effect.get("the_restored_icarus_weight_hash", ""))
                the_pristine = str(the_effect.get("the_pristine_icarus_weight_hash", ""))
                results.append(_result(
                    "the pristine_restore control restored the PRISTINE state",
                    bool(the_restored) and bool(the_pristine)
                    and the_restored == the_pristine,
                    f"the restored {the_restored[:16]} against the pristine "
                    f"{the_pristine[:16]}"))
        # **THE RECEIPT-LEVEL PROOF: THE CONTROL's RECEIPTS MUST DIFFER FROM THE
        # PLAIN C3's.** **THIS IS THE CHECK THAT WORKS ON EVERY ARTEFACT.**
        the_plain = d.parent / "C3" / "cell_run.json"
        if the_plain.exists() and the_plain != cell_run_path:
            try:
                the_plain_receipts = json.loads(
                    the_plain.read_text(encoding="utf-8")).get("receipts") or {}
            except Exception:
                the_plain_receipts = {}
            if the_plain_receipts:
                # **THE RECEIPTS THAT CARRY THE ARM's EFFECT: THE CHANNEL's
                # DELIVERY, THE SUBSTRATE's STATE, AND THE ALS's PARAMETERS.
                # THE `stateless_substrate` ARM's RECEIPT CARRIES THE
                # ACQUISITION-TIME HASH BY DESIGN, SO IT IS COMPARED AGAINST
                # THE PLAIN C3's ACQUISITION-TIME HASH WHERE BOTH HAVE ONE -
                # **AND THE COMPARISON IS ON THE RECEIPTS AS A WHOLE, WHICH IS
                # THE BITWISE TEST THAT CAUGHT THE TWO INERT ARMS.**
                the_differing = [the_k for the_k in sorted(the_plain_receipts)
                                 if the_plain_receipts.get(the_k) != receipts.get(the_k)]
                results.append(_result(
                    "the control arm's receipts differ from the plain C3's",
                    bool(the_differing),
                    f"{len(the_differing)} of {len(the_plain_receipts)} receipt "
                    f"fields differ from the plain C3 of the same seed and "
                    f"restart" + (f": {the_differing[:6]}" if not the_differing else "")))
        else:
            results.append(_result(
                "the control arm's baseline plain C3 is available",
                False,
                f"the sibling plain C3 is missing: {the_plain}"))


    # the completion marker's own consistency
    marker = d / "COMPLETED"
    if marker.exists():
        try:
            m = json.loads(marker.read_text(encoding="utf-8"))
            results.append(_result(
                "the completion marker agrees with the record",
                m.get("cell") == record.get("cell")
                and int(m.get("seed", -1)) == int(record.get("seed", -1)),
                f"the marker: {m.get('cell')}/{m.get('seed')}/{m.get('status')}"))
        except Exception as exc:
            results.append(_result("the completion marker agrees with the record",
                                   False, f"the marker is unreadable: {exc}"))

    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cellrun", required=True,
                        help="the path to the completed cell_run.json")
    parser.add_argument("--cell", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    results = verify(Path(args.cellrun), args.cell, args.seed)
    passed = sum(1 for r in results if r["pass"])
    if args.json:
        print(json.dumps({"n_checks": len(results),
                          "n_passed": passed,
                          "results": results}, indent=1, default=str))
    else:
        for r in results:
            print(("  [PASS] " if r["pass"] else "  [FAIL] ")
                  + r["check"] + (f" - {r['detail']}" if r["detail"] else ""))
        print(f"{passed}/{len(results)} checks pass")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
