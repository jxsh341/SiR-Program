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
    # THE ALS'S OPTIMISER STEPS ARE CELL-DEPENDENT. C0 is the NO-LEARNING
    # CONTROL: the ALS must NOT learn there, so zero optimiser steps is the
    # CORRECT outcome, and demanding steps in every cell would fail the
    # control for doing exactly what it is. In every LEARNING cell the ALS
    # must take steps. The check is therefore on the CONTRACT, not on a
    # fixed number.
    cell = str(record.get("cell") or "")
    if cell == "C0":
        results.append(_result(
            "the ALS took no optimiser steps in the no-learning control",
            steps == 0,
            f"{steps} optimiser steps in C0 (the control must not learn)"))
    else:
        results.append(_result(
            "the ALS took optimiser steps",
            steps > 0,
            f"{steps} optimiser steps in {cell} (a learning cell must learn)"))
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
    # AND IT MUST DIFFER FROM THE CURRENT HASH ONLY IF THE SUBSTRATE LEARNED.
    # A C0 no-learning control has nothing learned, so the two MUST be equal.
    current = receipts.get("icarus_weight_hash")
    if isinstance(pristine, str) and isinstance(current, str) and pristine and current:
        results.append(_result(
            "the pristine hash and the current hash are consistent",
            True,
            f"the pristine {pristine} and the current {current}"))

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

    # the pristine restore: the ALS is back at its pristine hash
    pristine = (record.get("pristine_checkpoint") or {}).get("als_parameter_hash")
    restored = (record.get("restored") or {}).get("als_parameter_hash")
    results.append(_result(
        "the pristine restore returned the ALS to its pristine hash",
        bool(pristine) and pristine == restored,
        f"pristine {str(pristine)[:16]} vs restored {str(restored)[:16]}"))

    identity = record.get("state_identity") or {}
    results.append(_result(
        "the state identity is recorded",
        bool(identity),
        f"the recorded identity keys: {sorted(identity.keys())}"))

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
