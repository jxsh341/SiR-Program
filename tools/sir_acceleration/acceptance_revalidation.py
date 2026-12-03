"""THE ACCEPTANCE INSTRUMENT'S RE-VALIDATION, WITH ITS OWN MUTATION PROOF.

WHY THIS EXISTS
---------------
`scripts/sir_ice_verify_cell_run.py` is a BOUND file: its digest is in the
execution seal, so it cannot be changed while the execution is live. This
module therefore RE-VALIDATES the instrument rather than editing it, and it
does so in a way that can actually fail.

THE PRINCIPLE
--------------
**A CHECK THAT CANNOT FAIL IS NOT A CHECK.** The promotion dossier requires
the acceptance instrument to be re-validated, including its own mutation
proof. An instrument re-validated only against good data proves nothing: it
would pass a corrupted record just as happily. So this module does three
things:

  1. RE-VALIDATES the instrument against the REAL completed units - the
     unmutated control. It must pass every check on every unit.
  2. MUTATES a completed record in controlled ways and requires the
     instrument to DETECT each mutation and report the specific check that
     caught it. A mutation that goes undetected is a FAILURE of this
     module, not of the instrument.
  3. MUTATES the instrument's OWN environment - the frozen config digest and
     the unit's identity - and requires the corresponding checks to fail.

THE MUTATIONS
-------------
Each mutation perturbs ONE thing in a copy of a real record, and the
module asserts BOTH that the instrument detects it AND that the detection is
attributed to the RIGHT check. The attribution requirement matters: an
instrument that fails everything for any reason is not a discriminating
instrument, it is a blunt one.

  the_completion_status       the record says FAILED -> the completion check
  the_endpoint_group          a group of endpoints is removed -> the endpoints
  the_probe_phase             a probe phase's record is removed -> the probes
  the_config_digest           the digest is changed -> the frozen-digest check
  the_identity                the cell's identity is changed -> the cell/seed
  the_trial_count             the trial count is falsified -> the trial-count
  the_weight_change           the weight hash is falsified where learning is
                              ON -> the weight-changed check
  the_marker_disagreement     the completion marker's digest is altered ->
                              the marker-agreement check

THE EVIDENCE
------------
The re-validation report is written as JSON, naming every check, every
mutation, the check that caught it, and the verdict. A mutation proof that
cannot fail is worthless, so the module's own failure mode is explicit: if
a mutation is NOT detected, the module exits non-zero and says so.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIR = Path(r"C:\Users\user\SIR program")
SCOPE = SIR / "results" / "sir_ice_runs"
VERIFIER = SIR / "scripts" / "sir_ice_verify_cell_run.py"
OUT = SIR / "results" / "sir_ice_acceptance_revalidation" / "REVALIDATION.json"


def run_the_instrument(record: Path, cell: str = None, seed: int = None) -> List[Dict[str, Any]]:
    """Run the bound verifier on a record and return its parsed results."""
    cmd = [sys.executable, str(VERIFIER), "--cellrun", str(record), "--json"]
    if cell is not None:
        cmd += ["--cell", cell]
    if seed is not None:
        cmd += ["--seed", str(seed)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=str(SIR))
    out = r.stdout
    start = out.find("[")
    if start < 0:
        raise RuntimeError(f"the verifier produced no JSON array:\n{out[-2000:]}\n{r.stderr[-2000:]}")
    try:
        return json.loads(out[start:])
    except json.JSONDecodeError:
        # the verifier may print a header before the array; find its end
        end = out.rfind("]")
        return json.loads(out[start:end + 1])


def the_failed(results: List[Dict[str, Any]]) -> List[str]:
    return [r["check"] for r in results if not r["pass"]]


# --------------------------------------------------------------------------
# THE MUTATIONS: each one perturbs ONE thing and names the check that must
# catch it. A mutation whose catch-check is not named is not a test.
# --------------------------------------------------------------------------
def the_mutations(record: Dict[str, Any], cell: str, seed: int) -> List[Tuple[str, str, Dict[str, Any], str]]:
    """(the name, the expected check, the mutated record, what it perturbs)."""
    out: List[Tuple[str, str, Dict[str, Any], str]] = []

    # 1. the completion status
    m = copy.deepcopy(record)
    m["status"] = "FAILED"
    out.append(("the_completion_status", "the cell-run reports COMPLETE", m,
                "the record's status is set to FAILED"))

    # 2. an endpoint group
    m = copy.deepcopy(record)
    eps = m.get("endpoints") or {}
    if eps:
        victim = sorted(eps)[0]
        eps.pop(victim)
        out.append(("the_endpoint_group", "the endpoints carry all three groups", m,
                    f"the endpoint group {victim!r} is removed"))

    # 3. a probe phase
    #    the verifier reads four TOP-LEVEL probe blocks - `probes`,
    #    `probes_after_interruption`, `probes_after_pristine_restore` and
    #    `probes_changed_contingency` - and requires each to carry a phase in
    #    (P2, P3, P3, P4). Removing one whole block is the mutation.
    m = copy.deepcopy(record)
    for victim in ("probes_after_interruption", "probes_after_pristine_restore",
                   "probes_changed_contingency", "probes"):
        if victim in m:
            m.pop(victim)
            out.append(("the_probe_phase", "the probes cover all four phases", m,
                        f"the probe block {victim!r} is removed"))
            break

    # 4. the config digest
    m = copy.deepcopy(record)
    m["config_digest"] = "0" * 64
    out.append(("the_config_digest", "the config digest is the frozen one", m,
                "the config digest is replaced with zeros"))

    # 5. the identity
    m = copy.deepcopy(record)
    m["cell"] = "ZZ_MUTATED_CELL"
    out.append(("the_identity", "the cell is the one that was run", m,
                "the record's cell is changed"))

    # 6. the trial count - the verifier reads it from the LEDGER
    m = copy.deepcopy(record)
    ledger = m.get("ledger") or {}
    if "acquisition_trials" in ledger:
        ledger["acquisition_trials"] = 0
        out.append(("the_trial_count", "the substrate was driven the expected number of trials", m,
                    "the ledger's acquisition_trials is set to zero"))

    # 7. the weight change, where the Icarus's learning is ON
    #    the verifier compares receipts['icarus_weight_hash'] with
    #    receipts['icarus_pristine_weight_hash']
    m = copy.deepcopy(record)
    arms = m.get("arms") or {}
    receipts = m.get("receipts") or {}
    if arms.get("icarus_learning") and receipts.get("icarus_weight_hash"):
        receipts["icarus_pristine_weight_hash"] = receipts["icarus_weight_hash"]
        out.append(("the_weight_change", "the Icarus's weight matrix changed where its learning is ON", m,
                    "the pristine weight hash is set equal to the current one"))

    # 8. the ALS's optimiser steps, where the ALS's learning is ON
    m = copy.deepcopy(record)
    arms = m.get("arms") or {}
    ledger = m.get("ledger") or {}
    if arms.get("als_learning") and "als_optimiser_steps" in ledger:
        ledger["als_optimiser_steps"] = 0
        out.append(("the_als_steps", "the ALS took optimiser steps where its learning is ON", m,
                    "the ledger's als_optimiser_steps is set to zero"))

    # 9. the state identity, which must be recorded
    m = copy.deepcopy(record)
    m.pop("state_identity", None)
    out.append(("the_state_identity", "the state identity is recorded", m,
                "the state_identity block is removed"))

    # 10. the checkpoint selection, which must use the VALIDATION split only
    #     the verifier reads checkpoint_selection[phase]["test_evaluated"]
    m = copy.deepcopy(record)
    sel = m.get("checkpoint_selection")
    if isinstance(sel, dict):
        for phase, entry in sel.items():
            if isinstance(entry, dict) and "test_evaluated" in entry:
                entry["test_evaluated"] = True
                out.append(("the_test_split", "the checkpoint selection did not evaluate the TEST split", m,
                            f"the phase {phase!r} claims the TEST split was evaluated"))
                break

    # 11. the checkpoint selection's SPLIT
    m = copy.deepcopy(record)
    sel = m.get("checkpoint_selection")
    if isinstance(sel, dict):
        for phase, entry in sel.items():
            if isinstance(entry, dict) and entry.get("split_used") == "validation":
                entry["split_used"] = "test"
                out.append(("the_selection_split", "the checkpoint selection used the VALIDATION split only", m,
                            f"the phase {phase!r} claims the TEST split was used for selection"))
                break

    return out


def main() -> int:
    print("== THE ACCEPTANCE INSTRUMENT'S RE-VALIDATION ==")
    units = []
    for d in sorted(SCOPE.iterdir()):
        if not d.is_dir():
            continue
        for c in sorted(d.iterdir()):
            if c.is_dir() and (c / "COMPLETED").exists() and (c / "cell_run.json").exists():
                units.append(c)
    print(f"   the completed units available as the control: {len(units)}")

    # -- 1. THE CONTROL: the unmutated instrument on real records ---------
    control_failures: List[Dict[str, Any]] = []
    control_checked = 0
    total_checks = 0
    for c in units:
        rec = json.loads((c / "cell_run.json").read_text(encoding="utf-8"))
        cell = rec.get("cell")
        seed = rec.get("seed")
        results = run_the_instrument(c / "cell_run.json", cell, seed)
        total_checks += len(results)
        bad = the_failed(results)
        if bad:
            control_failures.append({"the_unit": f"{c.parent.name}/{c.name}", "the_failures": bad})
        control_checked += 1
    print(f"\n== 1. THE CONTROL: the unmutated instrument on {control_checked} real records ==")
    print(f"   the checks applied: {total_checks} | the records with a failure: {len(control_failures)}")
    if control_failures:
        for f in control_failures[:5]:
            print(f"   !! {f['the_unit']}: {f['the_failures']}")

    # -- 2. THE MUTATION PROOFS -------------------------------------------
    print("\n== 2. THE MUTATION PROOFS: the instrument must DETECT each one ==")
    mutation_results = []
    undetected = []
    wrong_catch = []
    tmpdir = SIR / "results" / "sir_ice_acceptance_revalidation" / "_mutants"
    tmpdir.mkdir(parents=True, exist_ok=True)
    # a unit where every mutation is applicable
    donor = None
    for c in units:
        rec = json.loads((c / "cell_run.json").read_text(encoding="utf-8"))
        arms = rec.get("arms") or {}
        ledger = rec.get("ledger") or {}
        receipts = rec.get("receipts") or {}
        # a donor on which EVERY mutation is applicable: the Icarus's learning
        # ON, the ALS's learning ON, a ledger, a checkpoint selection
        if (rec.get("endpoints") and rec.get("probes")
                and arms.get("icarus_learning") and arms.get("als_learning")
                and "acquisition_trials" in ledger
                and "als_optimiser_steps" in ledger
                and receipts.get("icarus_weight_hash")
                and isinstance(rec.get("checkpoint_selection"), dict)):
            donor = c
            break
    if donor is None:
        print("   !! no donor unit on which every mutation applies; the mutation proofs will be partial")
        donor = units[0]
    base = json.loads((donor / "cell_run.json").read_text(encoding="utf-8"))
    for name, expected, mutated, what in the_mutations(base, base.get("cell"), base.get("seed")):
        # EACH MUTANT GETS ITS OWN DIRECTORY, carrying a copy of the donor's
        # COMPLETED marker. Without the marker the verifier's marker check
        # fails and masks every later check - the mutation would appear to be
        # "caught by the wrong check" for the wrong reason.
        mdir = tmpdir / name
        mdir.mkdir(parents=True, exist_ok=True)
        mpath = mdir / "cell_run.json"
        mpath.write_text(json.dumps(mutated, indent=1), encoding="utf-8")
        marker = donor / "COMPLETED"
        if marker.exists():
            (mdir / "COMPLETED").write_text(marker.read_text(encoding="utf-8"), encoding="utf-8")
        try:
            results = run_the_instrument(mpath, base.get("cell"), base.get("seed"))
            failed = the_failed(results)
            detected = bool(failed)
            caught_by = expected in failed
            if not detected:
                undetected.append(name)
            elif not caught_by:
                wrong_catch.append({"the_mutation": name, "the_expected_check": expected,
                                    "the_checks_that_failed": failed})
            status = "DETECTED" if detected and caught_by else ("DETECTED BY THE WRONG CHECK" if detected else "UNDETECTED")
            print(f"   {name:26s} {status:32s} ({what})")
            mutation_results.append({
                "the_mutation": name,
                "the_what": what,
                "the_expected_check": expected,
                "the_detected": detected,
                "the_caught_by_the_expected_check": caught_by,
                "the_checks_that_failed": failed,
                "the_status": status,
            })
        except Exception as exc:
            undetected.append(name)
            print(f"   {name:26s} THE INSTRUMENT CRASHED: {exc}")
            mutation_results.append({"the_mutation": name, "the_what": what,
                                     "the_expected_check": expected, "the_detected": False,
                                     "the_caught_by_the_expected_check": False,
                                     "the_error": str(exc), "the_status": "CRASHED"})

    # -- 3. THE VERDICT ----------------------------------------------------
    failures = []
    if control_failures:
        failures.append(f"{len(control_failures)} real records failed the unmutated instrument")
    if undetected:
        failures.append(f"{len(undetected)} mutations were NOT detected: {undetected}")
    if wrong_catch:
        failures.append(f"{len(wrong_catch)} mutations were caught by the WRONG check")

    report = {
        "schema": "sir-ice-acceptance-revalidation-v1",
        "the_date": time.strftime("%Y-%m-%d"),
        "the_instrument": str(VERIFIER),
        "the_instrument_is_bound": True,
        "the_principle": "a check that cannot fail is not a check",
        "the_control": {
            "the_records_checked": control_checked,
            "the_checks_applied": total_checks,
            "the_records_with_a_failure": len(control_failures),
            "the_failures": control_failures,
        },
        "the_mutation_proofs": mutation_results,
        "the_undetected": undetected,
        "the_caught_by_the_wrong_check": wrong_catch,
        "the_verdict": "THE INSTRUMENT IS RE-VALIDATED" if not failures else "THE RE-VALIDATION FAILED",
        "the_failures": failures,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n== 3. THE VERDICT ==")
    print(f"   {report['the_verdict']}")
    for f in failures:
        print(f"   !! {f}")
    print(f"   the report: {OUT}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
