"""THE SiR-ICE CONTROL-ONLY DRIVER: run the 144 REMAINING control cell-runs, and
only those.

    python scripts/sir_ice_control_driver.py --grant <grant> --workers 3

WHY THIS EXISTS. **THE SCHEDULER's `--controls` FLAG ADDS THE 144 CONTROLS TO THE
96 EXPERIMENTAL UNITS, AND `run_unit` QUARANTINES ANY EXISTING DIRECTORY AND
RE-RUNS IT.** So `--controls` would RE-RUN the 96 completed experimental units
and move their evidence aside into `*.failed`. That is forbidden twice over:
the grant says *"Nothing is excluded and nothing is repeated"*, and it would
cost ~35 hours of compute for nothing. **THE SCHEDULER IS A BOUND FILE, SO IT
CANNOT BE CHANGED WITHOUT A NEW GRANT** — and a new grant must never be needed
because of an orchestrator's convenience.

**SO THIS DRIVER RUNS THE 144 CONTROLS AND ONLY THE 144, USING THE PROGRAMME's
OWN PIECES AND REIMPLEMENTING NOTHING:**

  * the Section 4 gate — `prototypes/sir_ice_execution_gate.check_execution_gate`,
    the same call the scheduler makes, against the same grant and gate record;
  * the scope check — `scripts/sir_ice_guarded_launcher.check_scope`, with the
    144 REQUESTED, so the accounting must close: 96 consumed + 144 requested
    must equal the grant's allowed total, and no requested unit may already
    have evidence;
  * the seal — the launcher's `seal_before`, which seals the bound files' live
    digests and refuses if any already differs from what the grant authorises;
  * the execution — the scheduler's own `execute()`, so each unit runs in a
    FRESH PROCESS, is pinned to ONE COMPUTE THREAD, and is restarted from
    scratch under the preregistered rule (`MAX_RESTARTS = 2`) and never dropped;
  * the post-execution verification — the launcher's `verify_after`, which
    refuses if the bound files MOVED during the execution.

**AND THE GATE IS ENFORCED IN THE PROCESS THAT ACTUALLY RUNS EACH CELL-RUN**,
because `execute()` passes the grant and the gate record to the WORKER, which
runs the gate itself before touching the substrates. A driver that checked the
gate only in the parent would be weaker than the scheduler's.

**THE UNIT DIRECTORIES DO NOT COLLIDE.** The 96 experimental units' evidence is
at `results/sir_ice_runs/seedSS_restartR/C0` … `C3`, and the controls are at
`results/sir_ice_runs/seedSS_restartR/C3__<arm>` — so the 144 are additive to
the scope root and the 96 are untouched. The scope check proves that too: it
refuses if any REQUESTED unit already has evidence.

IT EXECUTES NOTHING ELSE, IT GRANTS NOTHING, AND IT IS NOT BOUND.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_execution_gate import (  # noqa: E402
    check_execution_gate, format_results, gate_failures)
from prototypes.sir_ice_harness import DEFAULT_CONFIG  # noqa: E402
from prototypes.sir_ice_scheduler import (  # noqa: E402
    build_control_queue, execute, worker_environment)
from scripts.sir_ice_guarded_launcher import (  # noqa: E402
    SCOPE_ROOT, SEAL, check_scope, completed_units, seal_before, verify_after)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--grant", required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--gate", default=str(SIR / "authorization"
                                             / "sir_ice_section_4_gate_status_2026-11-27.json"))
    parser.add_argument("--results-root", default=None)
    args = parser.parse_args()

    the_config = DEFAULT_CONFIG
    the_grant_path = Path(args.grant)
    if not the_grant_path.exists():
        print(f"REFUSED: the execution authorization record {the_grant_path} does not exist")
        return 2
    the_grant = json.loads(the_grant_path.read_text(encoding="utf-8"))
    the_root = Path(args.results_root or SCOPE_ROOT)
    the_root.mkdir(parents=True, exist_ok=True)

    # **THE CONTROLS, AND ONLY THE CONTROLS - AND ONLY THE ONES THAT STILL
    # NEED RUNNING.**
    #
    # **THE RESUME (found 2026-12-06).** The driver builds ALL 144 control
    # units unconditionally, so on a RESUME it would request units that already
    # have evidence - and the scope check REFUSES a request that repeats a unit
    # with evidence, and refuses a request that would exceed the scope. **Both
    # refusals are correct behaviour** - a unit with evidence must never be
    # re-run, because the arm's whole claim is that each unit ran ONCE under
    # ONE instrument.
    #
    # **SO THE ALREADY-COMPLETED UNITS ARE FILTERED OUT HERE, FROM THE FILES
    # ON DISK** - the same `completed_units` the scope check uses, so the
    # driver's queue and the scope's accounting cannot disagree about what is
    # done. **THE SCOPE CHECK STILL RUNS, AND STILL REFUSES ANYTHING THAT
    # REPEATS A COMPLETED UNIT** - so this filter cannot launder a duplicate.
    the_all_controls = build_control_queue(the_config)
    the_already = set(completed_units(the_root))
    the_units = [u for u in the_all_controls if u.identity not in the_already]
    print("== THE CONTROL-ONLY DRIVER ==")
    print(f"   the units: {len(the_units)} control cell-runs "
          f"({len(the_all_controls)} planned, {len(the_already)} already with evidence)")
    print(f"   the arms: {sorted({u.cell for u in the_units})}")
    print(f"   the workers: {args.workers}")
    print(f"   the results root: {the_root}")

    # -- THE CONFIG DIGEST -----------------------------------------------------
    if the_grant.get("config_digest") not in (None, the_config.config_digest()):
        print("REFUSED: the authorization record's config digest does not match")
        return 2
    print(f"   the config digest: {the_config.config_digest()}")

    # -- THE SCOPE: THE ACCOUNTING MUST CLOSE ----------------------------------
    print("\n== THE SCOPE ==")
    the_requested = [u.identity for u in the_units]
    the_scope = check_scope(the_grant, root=the_root, requested=the_requested)
    print(f"   the allowed: {the_scope['the_scope_allowed']} | the consumed: "
          f"{the_scope['the_scope_consumed']} | the requested: "
          f"{the_scope['the_units_requested']} | the remaining: "
          f"{the_scope['the_scope_remaining']}")
    if the_scope["the_violations"]:
        for v in the_scope["the_violations"]:
            print(f"      the violation: {v}")
        print("   REFUSED: the scope is not satisfied.")
        return 2
    print("   the scope is satisfied: the accounting closes.")

    # -- THE SECTION 4 GATE ----------------------------------------------------
    print("\n== THE SECTION 4 EXECUTION GATE ==")
    the_gate_results = check_execution_gate(
        the_config, auth=the_grant_path, gate=Path(args.gate), workers=args.workers)
    print(format_results(the_gate_results))
    the_failures = gate_failures(the_gate_results)
    if the_failures:
        print(f"   REFUSED: {len(the_failures)} execution-gate requirement(s) failed; "
              "the experiment is not executed")
        for f in the_failures:
            print(f"      - {f}")
        return 2
    print("   the Section 4 execution gate PASSES")

    # -- THE SEAL --------------------------------------------------------------
    print("\n== THE SEAL ==")
    try:
        the_record = seal_before(the_grant_path, seal_path=SEAL)
    except SystemExit as the_e:
        print(f"   REFUSED: {the_e}")
        return 2
    print(f"   SEALED: {the_record['n_bound_files']} bound files, at "
          f"{the_record['sealed_at']}")

    # -- THE EXECUTION ---------------------------------------------------------
    print(f"\n== THE EXECUTION: {len(the_units)} control cell-runs, "
          f"{args.workers} workers ==")
    the_started = time.time()
    the_counts = {"COMPLETE": 0, "STOPPED": 0, "FAILED": 0}

    def the_progress(the_unit, the_payload, the_done, the_total):
        the_status = the_payload.get("status", "?")
        the_counts[the_status] = the_counts.get(the_status, 0) + 1
        the_elapsed = (time.time() - the_started) / 60.0
        print(f"    [{the_done:3d}/{the_total}] {the_unit.identity}: {the_status} "
              f"({the_elapsed:.1f} min elapsed)", flush=True)

    the_results = execute(the_units, the_config, the_root, args.workers,
                          real=True, progress=the_progress,
                          grant=the_grant_path, gate=Path(args.gate))
    the_summary = {
        "planned": len(the_units),
        "completed": the_counts.get("COMPLETE", 0),
        "stopped": the_counts.get("STOPPED", 0),
        "failed": the_counts.get("FAILED", 0),
        "the_units_are_the_controls_only": True,
        "the_workers": args.workers,
        "the_elapsed_seconds": time.time() - the_started,
        "the_results_root": str(the_root),
        "the_config_digest": the_config.config_digest(),
        "the_authorization": the_grant.get("authorization_id"),
        "the_grant": str(the_grant_path),
        "the_authorization_kind": the_grant.get("authorization_kind"),
    }
    (the_root / "CONTROL_EXECUTION_SUMMARY.json").write_text(
        json.dumps(the_summary, indent=1, sort_keys=True, default=str) + "\n",
        encoding="utf-8")
    print("\n== THE SUMMARY ==")
    print(json.dumps(the_summary, indent=1, sort_keys=True, default=str))

    # -- THE POST-EXECUTION VERIFICATION ---------------------------------------
    print("\n== THE POST-EXECUTION VERIFICATION ==")
    the_after = verify_after(seal_path=SEAL)
    print(f"   the bound files: {the_after['n_intact']}/{the_after['n_bound_files']} "
          "intact against the seal")
    if the_after["the_violations"]:
        print("   AUTHORIZATION VIOLATION: the bound files MOVED during the "
              "execution, whatever its results say:")
        for v in the_after["the_violations"]:
            print(f"      {v['kind']}: {v['file']}")
        print("   THE LEDGER IS NOT RECONCILED. The execution's authorization is "
              "in question.")
        return 1
    print("   the bound files are EXACTLY what was sealed")
    print("\nTHE CONTROL ARM IS COMPLETE AND ITS AUTHORIZATION IS INTACT. THE "
          "REGISTER IS UNTOUCHED - reconcile the ledger into it AFTER the owner "
          "has seen the results.")
    return 0 if the_summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
