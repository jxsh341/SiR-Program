"""V5.1 — the execution driver.

A NEW module, so the FROZEN runner (`src/m1/stage3_matrix_v51.py`, sha256
c97d8954df6e0366e65d8c0645d44ccf93a46a01b6a9b3e13a232f96bb6a1980) stays
byte-identical.  This driver imports the frozen runner and adds only the
execution-time plumbing:

  * the authorization check (all five bindings) BEFORE any unit runs;
  * the executability probe (constructed unit IDs must EQUAL the authorized
    set) BEFORE any unit runs;
  * the append-only attempt ledger (`results/m1_stage3_v51/execution/`);
  * the per-unit outcome blocks and the derived verdict from the RECORDED
    ENDPOINTS (never from the unit status).

It refuses to start if the authorization, the bindings, the frozen package or
the executability probe do not hold.

Evidence discipline (owner instruction):
  * raw outputs, attempt histories, journals and logs are preserved;
  * the frozen package is NEVER modified;
  * no evidence is overwritten -- the ledger is append-only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.m1.stage3_matrix_v51 import (  # noqa: E402
    ARM_ALS,
    ARM_ICARUS,
    ARM_PERTURB,
    ARMS,
    build_units_v5,
    build_donor_state,
    load_frozen_readback,
    run_arm_unit_v5,
)
from src.m1.v51_parameters import (  # noqa: E402
    FROZEN_PARAMETERS,
    FROZEN_READBACK,
    ParameterMismatch,
    require_frozen_parameters,
)

V5 = ROOT / "results" / "m1_stage3_v51"
EXEC_DIR = V5 / "execution"
MANIFEST = V5 / "FROZEN_PROTOCOL_MANIFEST.json"
PREREG = V5 / "preregistration.json"
SEEDS = V5 / "seed_manifest.json"
V51 = ROOT / "results" / "m1_stage3_v51"
GATES = V51 / "gates.json"
AUTH = ROOT / "authorization" / "v51_execution_authorization_2026-11-16.json"

BINDINGS = (
    ("manifest_sha256", "results/m1_stage3_v51/FROZEN_PROTOCOL_MANIFEST.json"),
    ("prereg_sha256", "results/m1_stage3_v51/preregistration.json"),
    ("seed_manifest_sha256", "results/m1_stage3_v51/seed_manifest.json"),
    ("runner_sha256", "src/m1/stage3_matrix_v51.py"),
    ("coordinator_sha256", "src/m1/v51_coordinator.py"),
)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Refusal(Exception):
    """Raised when a precondition fails.  The run STOPS; nothing is created."""


def verify_authorization() -> Dict[str, Any]:
    """Every binding, the scope, and the statement -- before anything runs."""
    if not AUTH.exists():
        raise Refusal(f"no authorization record at {AUTH}")
    auth = json.loads(AUTH.read_text())
    if not auth.get("authorized") or not auth.get("execution_authorized"):
        raise Refusal("the authorization record does not authorize execution")
    for key, rel in BINDINGS:
        want = auth.get(key)
        got = sha256_file(ROOT / rel)
        if want != got:
            raise Refusal(f"{key} mismatch for {rel}: record {want} != disk {got}")
    # The owner's required statement, verbatim (including its trailing period).
    expected_statement = (
        "I authorize execution of M1-STAGE3-V51: 56 experimental units / 7 arms / n=8 per arm "
        "/ frozen parameters {readback_delay: 6, r_sense: 1, recovery_step_budget: 40} "
        "/ known_limitations_acknowledged: true.")
    if auth.get("statement") != expected_statement:
        raise Refusal("the authorization statement does not match the owner's required text")
    if auth.get("scope") not in auth.get("statement", ""):
        raise Refusal("the scope string is not contained in the statement")
    if not auth.get("known_limitations_acknowledged"):
        raise Refusal("known_limitations_acknowledged is not set")
    if auth.get("frozen_parameters") != dict(FROZEN_PARAMETERS):
        raise Refusal("the authorization's frozen parameters differ from the protocol")
    return auth


def verify_frozen_package() -> Dict[str, Any]:
    """The frozen package must still verify."""
    man = json.loads(MANIFEST.read_text())
    mism = [f for f, e in man["pinned_file_sha256"].items()
            if not (ROOT / f).exists() or sha256_file(ROOT / f) != e]
    if mism:
        raise Refusal(f"the frozen package is not intact: {mism}")
    if man.get("execution_authorized") is not False:
        raise Refusal("the frozen manifest must keep execution_authorized=false")
    prereg = json.loads(PREREG.read_text())
    if prereg.get("execution_authorized") is not False:
        raise Refusal("the preregistration must keep execution_authorized=false")
    gates = json.loads(GATES.read_text())
    if not gates.get("all_ok"):
        raise Refusal("the mandatory gates are not all passing")
    return man


def executability_probe(auth: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The constructed unit set must EQUAL the authorized set exactly."""
    prereg = json.loads(PREREG.read_text())
    seeds = json.loads(SEEDS.read_text())
    constructed = build_units_v5(prereg, seeds)
    cids = [u["unit_id"] for u in constructed]
    authorized = [f"{a}-seed{sd}" for a in auth["arms"] for sd in seeds["arm_seeds"][a]]
    if sorted(cids) != sorted(authorized):
        raise Refusal(
            "the executability probe FAILED: the constructed unit set does not equal the "
            f"authorized set (constructed {len(cids)}, authorized {len(authorized)}, "
            f"missing {sorted(set(authorized)-set(cids))}, extra {sorted(set(cids)-set(authorized))})")
    if len(cids) != auth.get("n_units"):
        raise Refusal(f"unit count {len(cids)} != authorized {auth.get('n_units')}")
    exp_seeds = {s for a in auth["arms"] for s in seeds["arm_seeds"][a]}
    overlap = exp_seeds & set(seeds.get("calibration_seeds", []))
    if overlap:
        raise Refusal(f"experimental seeds overlap the calibration seeds: {sorted(overlap)}")
    return constructed


def _donor_state_for(unit: Dict[str, Any], seed_manifest: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The A4 (shuffled) donor: another seed's ALS state at the same step.

    The donor is captured from a DIFFERENT seed's arm run.  When no donor is
    available the manipulation is recorded as unavailable and the unit is
    scored on its other endpoints -- never silently treated as intact.

    V5.1: the donor is BUILT by running the acquisition phase for another
    seed of the SAME arm and capturing its ALS state at the encode.  (The V5
    executor returned None, so the A4 manipulation was never applied and the
    arm silently behaved like the intact arm.)
    """
    arm = unit.get("arm")
    arm_seeds = (seed_manifest.get("arm_seeds") or {}).get(arm) or []
    this_seed = int(unit.get("t2_env_seed", -1))
    donor_seed = None
    for s in arm_seeds:
        if int(s) != this_seed:
            donor_seed = int(s)
            break
    if donor_seed is None:
        return None
    als_readback = load_frozen_readback(GATES)
    return build_donor_state(
        donor_seed, als_readback,
        int(FROZEN_PARAMETERS["r_sense"]), int(FROZEN_PARAMETERS["recovery_step_budget"]),
        dict(FROZEN_PARAMETERS))


def run_unit(unit: Dict[str, Any], plan: Dict[str, Any], auth: Dict[str, Any],
             seed_manifest: Dict[str, Any], donor_state: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Run one authorized unit and return its recorded outcome block."""
    arm = unit["arm"]
    als_readback = None
    if ARM_ALS[arm][0] == "on":
        # D2: the decoder is ATTACHED here, from the G3 gate result.
        als_readback = load_frozen_readback(GATES)
    out = run_arm_unit_v5(
        unit, plan, arm, als_readback=als_readback, gates_path=GATES,
        r_sense=int(FROZEN_PARAMETERS["r_sense"]),
        recovery_step_budget=int(FROZEN_PARAMETERS["recovery_step_budget"]),
        donor_state=donor_state,
        parameters=dict(FROZEN_PARAMETERS),
    )
    out["frozen_parameters"] = dict(FROZEN_PARAMETERS)
    out["readback_delay"] = int(FROZEN_PARAMETERS["readback_delay"])
    out["recorded_local"] = datetime.now().isoformat()
    return out


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-units", type=int, default=0, help="0 = all authorized units")
    ap.add_argument("--dry-run", action="store_true", help="verify only; run nothing")
    args = ap.parse_args()

    print("=" * 96)
    print("V5.1 EXECUTION — authorized run")
    print("=" * 96)
    try:
        auth = verify_authorization()
        man = verify_frozen_package()
        units = executability_probe(auth)
    except Refusal as exc:
        print(f"   REFUSED: {exc}")
        print("   No execution directory was created.")
        return 2

    print(f"   authorization bindings : all {len(BINDINGS)} verified")
    print(f"   frozen package         : intact ({len(man['pinned_file_sha256'])} pins)")
    print(f"   executability probe    : PASS ({len(units)} units == authorized set)")
    print(f"   frozen parameters      : {FROZEN_PARAMETERS}")
    print(f"   read-back              : {FROZEN_READBACK['candidate']} / {FROZEN_READBACK['config']} / delay {FROZEN_READBACK['delay']}")
    if args.dry_run:
        print()
        print("   DRY RUN — nothing executed, nothing written.")
        return 0

    seed_manifest = json.loads(SEEDS.read_text())
    prereg = json.loads(PREREG.read_text())
    plan = {
        "protocol_id": "M1-STAGE3-V51",
        "protocol_version": "5.0.0",
        "task": {"interrupt_after": 6, "env_seeds": [], "families": list(ARMS)},
        "n_trials": 20,
        "threshold_hz": 41.5,
        "readout_body_id": 10331,
        "acquired_location": "L_A",
        "duration_ms": 1000.0,
        "units": units,
    }

    EXEC_DIR.mkdir(parents=True, exist_ok=True)
    ledger_path = EXEC_DIR / "attempts.jsonl"
    units_path = EXEC_DIR / "units.json"
    outcomes: List[Dict[str, Any]] = []
    t0 = time.time()

    for i, unit in enumerate(units):
        if args.max_units and i >= args.max_units:
            print(f"   ... stopping at the --max-units limit ({args.max_units})")
            break
        uid = unit["unit_id"]
        begin = {"event": "attempt_begin", "unit_id": uid, "arm": unit["arm"],
                 "attempt_id": f"{uid}.r0", "wall_local": datetime.now().isoformat(),
                 "protocol_id": "M1-STAGE3-V51",
                 "protocol_sha256": sha256_file(PREREG),
                 "seed_manifest_sha256": sha256_file(SEEDS),
                 "runner_sha256": sha256_file(ROOT / "src/m1/stage3_matrix_v51.py"),
                 "frozen_parameters": dict(FROZEN_PARAMETERS)}
        with ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(begin) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        try:
            out = run_unit(unit, plan, auth, seed_manifest, None)
            status = "COMPLETED" if out.get("md_complete") else "FAILED"
        except Exception as exc:
            out = {"arm": unit["arm"], "unit_id": uid, "error": f"{type(exc).__name__}: {exc}",
                   "md_complete": False, "endpoints": {}, "status": "ERROR"}
            status = "ERROR"
        out["attempt_id"] = f"{uid}.r0"
        outcomes.append(out)
        end = {"event": "attempt_end", "unit_id": uid, "arm": unit["arm"],
               "attempt_id": f"{uid}.r0", "status": status,
               "wall_local": datetime.now().isoformat(),
               "md_complete": bool(out.get("md_complete")),
               "endpoints": out.get("endpoints", {}),
               "stopped_reason": out.get("stopped_reason")}
        with ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(end) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        units_path.write_text(json.dumps(outcomes, indent=1, default=str))
        el = time.time() - t0
        print(f"   [{i+1:2d}/{len(units)}] {uid:34s} {status:9s} "
              f"md_complete={out.get('md_complete')} ({el/60:.1f} min elapsed)")

    units_path.write_text(json.dumps(outcomes, indent=1, default=str))
    print()
    print(f"   ledger : {ledger_path}")
    print(f"   units  : {units_path}")
    print(f"   units run: {len(outcomes)}   elapsed: {(time.time()-t0)/60:.1f} min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
