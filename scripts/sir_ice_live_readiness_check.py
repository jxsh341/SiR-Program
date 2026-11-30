"""THE FINAL LIVE READINESS CHECK, AGAINST THE EXACT FROZEN DIGEST.

    python scripts/sir_ice_live_readiness_check.py
    python scripts/sir_ice_live_readiness_check.py --expect <sha256>

WHAT THIS IS
------------
A repeatable check of the six categories in the owner's readiness table, run
against the LIVE package and the LIVE host. It is the thing that has to be
green before a sixth grant is considered, and it is green only if every
category that must be met IS met.

THE STORAGE ARITHMETIC IS COMPUTED HERE, NOT ASSERTED
------------------------------------------------------
An earlier readiness document stated a requirement of "~8 GiB" against an
available "3.96 GiB" and reported the category as MET. Those figures do not
reconcile, and the owner was right to refuse to certify them. The cause was
that TWO different definitions of the recovery margin appeared in the same
document - a requirement-derived one and a policy-style one - and the larger
number was quoted beside the smaller available figure and then called MET.

So this script computes the requirement from FIRST PRINCIPLES, from the
measured unit footprint, and it prints BOTH margin definitions separately
with their arithmetic, and it reports the category under EACH. A reader can
then see exactly which definition is in force and can impose the stricter one.

THE TWO DEFINITIONS, AND WHY THEY DIFFER

  * THE REQUIREMENT-DERIVED MARGIN. What the run must be able to DO while it
    runs: hold the scope root, hold a worst-case full re-run of it, retain
    the quarantined units, hold the base checkpoints, and leave room for
    partially-written units. This is derived from the work, so it is the
    requirement.

  * THE POLICY MARGIN (a stated multiple of the consumption). A resilience
    standard rather than a derivation. The 500 GB figure is the platform's
    policy target for the programme as Level 2 and later experiments land;
    the 10x figure is the same idea applied to this run alone.

THE CATEGORIES
--------------
  1  Instrumentation and verifier integrity
  2  Package integrity, verified independently
  3  Scientific execution authorization      <- the STOP
  4  Host memory                             <- a live reading
  5  Storage                                 <- reconciled arithmetic
  6  The quarantined units

EXIT CODE 0 only when every category that must be MET is MET. Category 3 is
expected to be NOT MET before the owner's grant, so it is reported as an
EXPECTED STOP and does not by itself fail the check - but it is reported
prominently, because a green check that hid the STOP would be a lie.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SIR))

PACKAGE = (SIR / "authorization" / "ungranted" /
           "sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
TEMPLATE = (SIR / "authorization" / "templates" /
            "sir_integrated_cognitive_experiment_execution_successor_grant_2026-11-30_sixth_TEMPLATE.json")
QUARANTINE = (SIR / "results" /
              "sir_ice_runs_QUARANTINE_SUPERSEDED_PRE_CORRECTION_INSTRUMENT_2026-11-30")
SCOPE_ROOT = SIR / "results" / "sir_ice_runs"
BASE_CHECKPOINTS = SIR / "results" / "sir_ice_als_base_checkpoints"

#: THE MEASURED UNIT FOOTPRINT, from the twelve real executed units that are
#: preserved in quarantine. MEASURED, not estimated.
N_MEASURED_UNITS = 12
N_UNITS = 240
#: THE POLICY MARGIN: a stated multiple of the measured consumption.
POLICY_MULTIPLE = 10
#: THE OVERHEAD ALLOWANCE for partially-written units and filesystem slack.
OVERHEAD_FRACTION = 0.20


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tree_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def measured_unit_footprint() -> Tuple[float, float, int]:
    """(mean MiB, max MiB, n) over the REAL preserved units."""
    sizes = []
    for f in QUARANTINE.rglob("cell_run.json"):
        sizes.append(tree_size(f.parent))
    if not sizes:
        raise SystemExit("the preserved units are missing - the measurement "
                         "cannot be made")
    return (sum(sizes) / len(sizes) / 2**20,
            max(sizes) / 2**20,
            len(sizes))


def storage_arithmetic() -> Dict[str, Any]:
    mean_mib, max_mib, n = measured_unit_footprint()
    # THE SCOPE ROOT, at the MEASURED MAXIMUM (the conservative end).
    scope_mib = max_mib * N_UNITS
    # A WORST-CASE FULL RE-RUN: every unit re-executed, with the original
    # evidence retained for comparison. This is the recovery case.
    rerun_mib = scope_mib
    quarantine_mib = tree_size(QUARANTINE) / 2**20
    checkpoints_mib = tree_size(BASE_CHECKPOINTS) / 2**20
    subtotal_mib = scope_mib + rerun_mib + quarantine_mib + checkpoints_mib
    overhead_mib = subtotal_mib * OVERHEAD_FRACTION
    requirement_mib = subtotal_mib + overhead_mib
    # THE POLICY MARGIN: a stated multiple of the measured consumption.
    policy_mib = scope_mib + scope_mib * POLICY_MULTIPLE
    free_gib = shutil.disk_usage("C:/").free / 2**30
    requirement_gib = requirement_mib / 1024
    policy_gib = policy_mib / 1024
    return {
        "the_measured_unit_mean_mib": mean_mib,
        "the_measured_unit_max_mib": max_mib,
        "the_measured_units": n,
        "the_scope_root_mib": scope_mib,
        "the_worst_case_rerun_mib": rerun_mib,
        "the_retained_quarantine_mib": quarantine_mib,
        "the_base_checkpoints_mib": checkpoints_mib,
        "the_overhead_allowance_mib": overhead_mib,
        "the_requirement_derived_gib": requirement_gib,
        "the_policy_margin_gib": policy_gib,
        "the_free_gib": free_gib,
        "the_requirement_derived_is_met": requirement_gib <= free_gib,
        "the_policy_margin_is_met": policy_gib <= free_gib,
    }


def host_memory() -> Dict[str, Any]:
    import psutil
    vm = psutil.virtual_memory()
    available = vm.available / 2**30
    need = {w: 0.50 + 0.30 * w for w in (1, 2, 3, 4)}
    return {
        "the_available_gib": available,
        "the_requirement_by_workers": need,
        "the_pass_by_workers": {w: available >= g for w, g in need.items()},
        "the_max_workers_passing": max(
            (w for w, ok in ((w, available >= g) for w, g in need.items()) if ok),
            default=0),
    }


def independent_verification() -> Tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, str(SIR / "scripts" /
                             "sir_ice_independently_verify_the_successor_package.py")],
        capture_output=True, text=True, cwd=str(SIR))
    tail = proc.stdout.strip().splitlines()
    summary = tail[-1] if tail else "no output"
    return proc.returncode == 0, summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect", default=None,
                    help="the exact frozen package sha256 the check is against")
    args = ap.parse_args()

    live_digest = sha256(PACKAGE)
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    expected = args.expect or template.get("the_package_sha256")

    print("=" * 78)
    print("THE FINAL LIVE READINESS CHECK")
    print("=" * 78)
    print(f"   the live package's sha256: {live_digest}")
    print(f"   the digest checked against: {expected}")
    digest_ok = (expected == live_digest)
    print(f"   they agree: {digest_ok}")
    if not digest_ok:
        print("   THE CHECK IS AGAINST A DIFFERENT PACKAGE. IT DOES NOT APPLY.")
        return 1
    print()

    # -- 1  instrumentation and verifier integrity
    inst_ok, inst_detail = independent_verification()
    # -- 2  package integrity
    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    bound = package.get("bindings_resolved") or {}
    package_ok = (not package.get("bindings_unresolved")
                  and len(bound) >= 47)
    # -- 3  scientific execution authorization
    flags = package.get("authorisation_flags") or {}
    execution = [f for f in ("execution_authorized", "experimental_execution_authorized",
                             "implementation_authorized") if flags.get(f)]
    authorized = bool(execution)
    # -- 4  host memory
    mem = host_memory()
    # -- 5  storage
    storage = storage_arithmetic()
    # -- 6  the quarantined units
    quarantined = list(QUARANTINE.rglob("cell_run.json"))
    scope = list(SCOPE_ROOT.rglob("cell_run.json")) if SCOPE_ROOT.exists() else []
    quarantine_ok = bool(quarantined) and not scope

    rows: List[Tuple[str, str, str]] = [
        ("1  Instrumentation and verifier integrity",
         "MET" if inst_ok else "NOT MET",
         f"the independent verifier: {inst_detail}"),
        ("2  Package integrity",
         "MET" if package_ok else "NOT MET",
         f"{len(bound)} bound digests, {len(package.get('bindings_unresolved') or {})} unresolved"),
        ("3  Scientific execution authorization",
         "NOT MET - STOP" if not authorized else "GRANTED",
         "the sixth grant is absent - the owner's act, and one of the "
         "independent requirements"),
        ("4  Host memory",
         "MET" if mem["the_max_workers_passing"] >= 3 else "NOT MET",
         f"{mem['the_available_gib']:.2f} GiB available; the guard passes at "
         f"{mem['the_max_workers_passing']} worker(s) "
         f"(it needs 1.39 GiB for three)"),
        ("5  Storage (requirement-derived margin)",
         "MET" if storage["the_requirement_derived_is_met"] else "NOT MET",
         f"the requirement {storage['the_requirement_derived_gib']:.2f} GiB "
         f"against {storage['the_free_gib']:.2f} GiB free"),
        ("5b Storage (policy margin: "
         f"{POLICY_MULTIPLE}x the consumption)",
         "MET" if storage["the_policy_margin_is_met"] else "NOT MET",
         f"the requirement {storage['the_policy_margin_gib']:.2f} GiB "
         f"against {storage['the_free_gib']:.2f} GiB free"),
        ("6  The quarantined units",
         "EXCLUDED AND PRESERVED" if quarantine_ok else "NOT MET",
         f"{len(quarantined)} real units preserved and excluded; "
         f"{len(scope)} under the scope root"),
    ]
    width = max(len(r[0]) for r in rows)
    for name, status, detail in rows:
        print(f"   {name:<{width}}  {status:<24} {detail}")

    print()
    print("   THE STORAGE ARITHMETIC, IN FULL:")
    print(f"      the MEASURED unit footprint: mean {storage['the_measured_unit_mean_mib']:.2f} MiB, "
          f"max {storage['the_measured_unit_max_mib']:.2f} MiB, over "
          f"{storage['the_measured_units']} real units")
    print(f"      the scope root at the measured maximum: {storage['the_scope_root_mib']:.0f} MiB "
          f"({N_UNITS} units)")
    print(f"      a worst-case full re-run:                  {storage['the_worst_case_rerun_mib']:.0f} MiB")
    print(f"      the retained quarantine:                    {storage['the_retained_quarantine_mib']:.1f} MiB")
    print(f"      the ALS base checkpoints:                   {storage['the_base_checkpoints_mib']:.1f} MiB")
    print(f"      the overhead allowance ({int(OVERHEAD_FRACTION * 100)}%):           "
          f"{storage['the_overhead_allowance_mib']:.0f} MiB")
    print(f"      = the REQUIREMENT-DERIVED requirement:      {storage['the_requirement_derived_gib']:.2f} GiB")
    print(f"      the POLICY margin ({POLICY_MULTIPLE}x the consumption):     "
          f"{storage['the_policy_margin_gib']:.2f} GiB")
    print(f"      the free space on C:                        {storage['the_free_gib']:.2f} GiB")
    print()
    print("   THE TWO MARGINS ARE REPORTED SEPARATELY ON PURPOSE. An earlier")
    print("   document quoted the POLICY figure beside the free-space figure and")
    print("   reported the category as MET, which did not reconcile. The owner was")
    print("   right to refuse to certify it. The category above is reported under")
    print("   BOTH definitions so that no reader has to infer which is in force.")
    print()

    must_be_met = [inst_ok, package_ok, not authorized,
                   mem["the_max_workers_passing"] >= 3,
                   storage["the_requirement_derived_is_met"], quarantine_ok]
    print(f"   the categories that must be met before a grant is considered: "
          f"{sum(must_be_met)}/{len(must_be_met)}")
    if not authorized:
        print("   CATEGORY 3 IS AN EXPECTED STOP: the sixth grant is the owner's act.")
    if all(must_be_met):
        print("   THE REMAINING REQUIREMENT IS THE OWNER'S SIXTH GRANT, AND NOTHING ELSE.")
        return 0
    print("   THE READINESS CHECK DOES NOT PASS.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
