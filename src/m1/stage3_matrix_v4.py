"""M1 Stage 3 V4 — Targeted E2E Restore Validation runner.

WHAT THIS IS
------------
V4 executes EXACTLY TEN units: the two V3 families whose units were invalidated
by the Icarus restore defect (``e2e`` and ``e2e-icarus-only``, seeds 200-204),
re-executed against the remediated adapter. The other twenty V3 units are
represented by hash-verified carry-forward citation and are NEVER re-acquired.
The five V3 resume-twin dispositions remain EXCLUDED and visible.

V4 is a SEPARATE EXPERIMENT, not a continuation of V3. This module never reads,
writes, or re-runs anything under ``results/m1_stage3_v3/execution``.

WHY A NEW MODULE
----------------
``src/m1/stage3_matrix_v2.py`` is v3-pinned and byte-identical to its frozen
hash. Modifying it would break the v3 freeze-check (which must continue to show
exactly the three R1-authorized changes) and would invalidate the historical
record of how V3 was run. V4 therefore IMPORTS the frozen machinery and adds
only what differs: the ten-unit scope, the V4 preflight, and the V4
authorization contract. The unit RUNNERS (``run_task_unit_v2`` and everything
it calls) are reused unchanged — V4 varies the SOFTWARE FIX, not the protocol.

SAFETY CONTRACT
---------------
* ``execution_authorized`` is False in the frozen V4 manifest and preregistration.
* Execution requires an external authorization record that binds: the manifest,
  preregistration and seed-manifest SHA-256s, THIS runner's SHA-256, the
  coordinator's SHA-256, and the exact V4 output directory.
* The output directory is pinned to ``results/m1_stage3_v4/execution`` BEFORE any
  substrate is constructed. A refusal never creates it.
* The preflight is READ-ONLY: it verifies hashes and the unit set and never
  loads a substrate.

Usage::

    python src/m1/stage3_matrix_v4.py --preflight-only
    python src/m1/stage3_matrix_v4.py --authorization <abs path>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]
# The package MUST be imported as ``src.m1`` (not ``m1``): the frozen V3
# machinery uses package-relative imports such as ``from ..core import
# GraphData`` in src/m1/real_als.py, which resolve to ``src.core`` only when
# the package root is ``src``. The v3 freeze's own gate2 command is
# ``python -m src.m1.stage3_matrix_v2`` for exactly this reason. Importing as
# ``m1`` raises ``ImportError: attempted relative import beyond top-level
# package`` at substrate construction time.
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from src.m1 import stage3_matrix_v2 as v2  # noqa: E402

V4_OUTDIR = REPO / "results" / "m1_stage3_v4"
V4_PROTOCOL_ID = "M1-STAGE3-V4"
V4_PROTOCOL_VERSION = "4.0.0"
V4_MANIFEST_RECORD = "FROZEN_PROTOCOL_MANIFEST_V4"
V4_PREREG_RECORD = "PREREGISTRATION_V4"
V4_SEEDS_RECORD = "SEED_MANIFEST_V4"

#: The exactly-ten families V4 re-executes.
V4_FAMILIES = ("e2e", "e2e-icarus-only")

#: The fifteen V3 units represented by hash-verified carry-forward citation.
#: They are NOT re-executed.
V4_CARRY_FORWARD_FAMILIES = ("e2e-als-only", "e2e-stateless", "restart-from-scratch")

#: The five V3 resume-twin dispositions, preserved as EXCLUDED. Never re-run.
V4_EXCLUDED_FAMILY = "resume-twin"

V4_ENV_SEEDS = (200, 201, 202, 203, 204)

#: The V3 execution-evidence files whose hashes V4 cites for carry-forward and
#: for the preserved exclusions. V4 verifies these are unchanged at preflight.
V3_EVIDENCE_CITATIONS = {
    "results/m1_stage3_v3/execution/attempts.jsonl":
        "a4812d0760d728ad3697dbb7822b1b6a4b07eda507ccee2d4afa2fa216721d02",
    "results/m1_stage3_v3/execution/PLAN.json":
        "e099ef331642cdfc99e77ffd3ba8afc5e4cfaa9c4f9e9310c084582d5dee3a8e",
    "results/m1_stage3_v3/execution/stage3_results_v2.json":
        "b262d268fa22bc7e4ec26621843218906023d8959b71fda4989b7f224ee3b8cd",
    "results/m1_stage3_v3/execution/units.json":
        "14f53f557f76142ee6457f9bf3c489755c6bca17dc0ebfd382b7969d2d738bda",
}


def _ck_list() -> tuple:
    checks: List[Dict[str, Any]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    return checks, ck


def sha256_file(p: Path) -> str:
    return v2.sha256_file(p)


def load_json(p: Path) -> Any:
    return v2.load_json(p)


# --------------------------------------------------------------------------
# Units: exactly the ten re-executed V4 units
# --------------------------------------------------------------------------
def build_units_v4(prereg: Dict[str, Any], seeds: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The EXACT ten authorized V4 units. Fails closed if the constructed set is
    not exactly the preregistered ``new_units`` set, or if any family outside
    the V4 scope enters the plan.

    The unit RECORDS are the frozen V3 task-unit records (same seeds, same
    allocations, same probe seeds) — only the software fix differs.
    """
    plan = v2.build_plan_v3(prereg, seeds)
    families = list(plan["task"]["families"])
    bad = sorted(set(families) & v2.V3_EXCLUDED_FAMILIES)
    if bad:
        raise ValueError(f"excluded families must not enter the v4 plan: {bad}")
    if set(families) != set(V4_FAMILIES):
        raise ValueError(
            f"v4 unit families must be exactly {sorted(V4_FAMILIES)}, got {sorted(families)}")

    units: List[Dict[str, Any]] = []
    for fam in families:
        for i, env_seed in enumerate(plan["task"]["env_seeds"]):
            ta = plan["task"]["task_acq"][env_seed]
            units.append({
                "kind": "task", "family": fam, "unit_id": f"{fam}-seed{env_seed}",
                "env_seed": env_seed, "t2_env_seed": plan["task"]["t2_env_seeds"][i],
                "als_seed": plan["task"]["als_seeds"][i],
                "acq_seed_base": ta["seed_base"], "acq_trial_seeds": ta["trial_seeds"],
                "probe_seed": plan["task"]["probe_seeds"][i],
                "wrong_seed": plan["task"]["wrong_seeds"][i],
                "blank_seeds": plan["task"]["blanks"][env_seed],
                "seeds": [env_seed, plan["task"]["als_seeds"][i], ta["seed_base"]],
            })
    expected = list(prereg.get("scope", {}).get("new_units", []))
    ids = sorted(u["unit_id"] for u in units)
    if sorted(expected) != ids:
        raise ValueError(
            f"v4 unit set != preregistered new_units "
            f"(missing={sorted(set(expected) - set(ids))}, extra={sorted(set(ids) - set(expected))})")
    if len(units) != 10:
        raise ValueError(f"v4 unit count must be exactly 10, got {len(units)}")
    return units


# --------------------------------------------------------------------------
# Preflight: read-only verification of the frozen V4 package
# --------------------------------------------------------------------------
def preflight_v4(prereg_path: Path, expect_prereg_sha: Optional[str], seeds_path: Path,
                 manifest_path: Path, root: Path = REPO) -> Dict[str, Any]:
    """V4 freeze preflight. READ-ONLY: validates the manifest, every pinned
    file, the prereg/seeds hashes, the ten-unit scope, the carry-forward
    citations, the preserved exclusions, the known limitations, and the
    immutability of V1/V2/V3. Any missing, unreadable, malformed or mismatched
    input fails CLOSED. It never loads a substrate."""
    checks, ck = _ck_list()
    try:
        manifest = load_json(manifest_path)
        prereg = load_json(prereg_path)
        seeds = load_json(seeds_path)
        loaded = True
    except Exception as e:
        manifest, prereg, seeds = {}, {}, {}
        loaded = False
        ck("package_records_parse", False, f"{type(e).__name__}: {e}")
    if loaded:
        ck("package_records_parse", True)

    ck("manifest_is_v4_frozen_record", manifest.get("record") == V4_MANIFEST_RECORD)
    ck("prereg_is_v4_record", prereg.get("record") == V4_PREREG_RECORD)
    ck("seeds_is_v4_record", seeds.get("record") == V4_SEEDS_RECORD)
    ck("protocol_id_is_v4",
       manifest.get("protocol_id") == prereg.get("protocol_id") == V4_PROTOCOL_ID)
    ck("protocol_version_is_4_0_0",
       manifest.get("protocol_version") == prereg.get("protocol_version") == V4_PROTOCOL_VERSION)

    pinned = manifest.get("pinned_file_sha256", {})
    ck("pinned_files_present", len(pinned) > 0, f"n={len(pinned)}")
    for f, expected in pinned.items():
        try:
            actual = sha256_file(root / f)
        except Exception as e:
            ck(f"pinned:{f}", False, f"missing/unreadable: {type(e).__name__}")
            continue
        ck(f"pinned:{f}", actual == expected,
           f"expected={str(expected)[:12]} actual={actual[:12]}")

    prereg_sha = sha256_file(prereg_path)
    seeds_sha = sha256_file(seeds_path)
    manifest_sha = sha256_file(manifest_path)
    if expect_prereg_sha:
        ck("expect_prereg_sha_matches", prereg_sha == expect_prereg_sha)
    ck("prereg_sha_matches_manifest",
       prereg_sha == pinned.get("results/m1_stage3_v4/preregistration.json"))
    ck("seeds_sha_matches_manifest",
       seeds_sha == pinned.get("results/m1_stage3_v4/seed_manifest.json"))

    ck("frozen_authorization_false",
       manifest.get("authorization", {}).get("execution_authorized") is False
       and prereg.get("authorization", {}).get("execution_authorized") is False)

    # ---- the ten-unit scope ------------------------------------------------
    scope = prereg.get("scope", {})
    ck("new_units_count_10", len(scope.get("new_units", [])) == 10,
       f"n={len(scope.get('new_units', []))}")
    ck("carry_forward_count_15", len(scope.get("carry_forward_units", [])) == 15,
       f"n={len(scope.get('carry_forward_units', []))}")
    ck("preserved_exclusions_5", len(scope.get("preserved_exclusions", [])) == 5,
       f"n={len(scope.get('preserved_exclusions', []))}")
    ec = scope.get("evidence_classes", {})
    ck("evidence_classes_present",
       all(k in ec for k in ("newly_acquired_v4", "carried_forward_v3",
                             "previously_excluded", "not_established_by_v4")))
    ck("known_limitations_carried",
       len(ec.get("known_limitations_carried_into_v4", [])) >= 2,
       f"n={len(ec.get('known_limitations_carried_into_v4', []))}")

    try:
        v4_units = build_units_v4(prereg, seeds)
        ck("v4_units_constructible", True)
    except Exception as e:
        v4_units = []
        ck("v4_units_constructible", False, f"{type(e).__name__}: {e}")
    ck("v4_unit_count_10", len(v4_units) == 10, f"n={len(v4_units)}")
    constructed_ids = sorted(u["unit_id"] for u in v4_units)
    ck("constructed_units_equal_preregistered_new_units",
       constructed_ids == sorted(scope.get("new_units", [])),
       f"constructed={constructed_ids}")
    v4_fams = {u["family"] for u in v4_units}
    ck("v4_families_exactly_two", v4_fams == set(V4_FAMILIES), str(sorted(v4_fams)))
    ck("no_excluded_families_in_v4_plan", not (v4_fams & v2.V3_EXCLUDED_FAMILIES))
    ck("no_carry_forward_family_re_executed",
       not (v4_fams & set(V4_CARRY_FORWARD_FAMILIES)),
       "carry-forward families must NOT be re-executed")
    ck("resume_twin_not_re_executed", V4_EXCLUDED_FAMILY not in v4_fams)
    ck("all_units_are_task_kind", all(u.get("kind") == "task" for u in v4_units))

    # ---- the carried-forward / excluded V3 evidence is cited by hash --------
    cited = seeds.get("v3_evidence_citations", {}).get("files", {})
    ck("v3_evidence_citations_present", bool(cited), f"n={len(cited)}")
    for rel, expect in cited.items():
        try:
            actual = sha256_file(root / rel)
        except Exception as e:
            ck(f"v3_citation:{rel}", False, f"missing/unreadable: {type(e).__name__}")
            continue
        ck(f"v3_citation:{rel}", actual == expect,
           f"expected={str(expect)[:12]} actual={actual[:12]}")
    ck("v3_citations_match_known_baseline", cited == V3_EVIDENCE_CITATIONS)

    # ---- frozen criteria / thresholds carried forward unchanged -------------
    ck("all_criteria_present", set(prereg.get("criteria", {})) == {"A", "B", "C", "D", "E"})
    v3_prereg_path = root / "results" / "m1_stage3_v3" / "preregistration.json"
    if v3_prereg_path.exists():
        v3_prereg = load_json(v3_prereg_path)
        ck("criteria_identical_to_frozen_v3", prereg.get("criteria") == v3_prereg.get("criteria"))
        ck("statistics_identical_to_frozen_v3", prereg.get("statistics") == v3_prereg.get("statistics"))
        ck("end_to_end_identical_to_frozen_v3", prereg.get("end_to_end") == v3_prereg.get("end_to_end"))
    lm = prereg.get("location_mapping", {})
    ck("frozen_threshold_41_5", lm.get("retrieval_threshold_hz") == 41.5
       and lm.get("readout_body_id") == 10331)
    acq = lm.get("acquisition", {})
    ck("guard_absolute_150k", acq.get("guard", {}).get("max_spikes_per_trial") == 150000
       and "ABSOLUTE" in str(acq.get("guard", {}).get("precedence", "")))
    ck("v4_package_dir_present", (root / "results" / "m1_stage3_v4").exists())

    # ---- historical layers stay immutable ----------------------------------
    for tag, mf in (("v1", root / "results" / "m1_stage3" / "FROZEN_PROTOCOL_MANIFEST.json"),
                    ("v2", root / "results" / "m1_stage3_v2" / "FROZEN_PROTOCOL_MANIFEST.json")):
        ok = mf.exists()
        if ok:
            m = load_json(mf)
            ok = all(sha256_file(root / f) == e
                     for f, e in m.get("pinned_file_sha256", {}).items())
        ck(f"{tag}_package_immutable", ok)
    v3_exec = root / "results" / "m1_stage3_v3" / "execution"
    ck("v3_execution_evidence_untouched",
       all(sha256_file(root / rel) == expect for rel, expect in V3_EVIDENCE_CITATIONS.items()),
       "the v3 execution evidence is immutable and cited, never re-written")

    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "prereg_sha256": prereg_sha, "seeds_sha256": seeds_sha,
            "manifest_sha256": manifest_sha,
            "prereg": prereg, "manifest": manifest, "seeds": seeds}


# --------------------------------------------------------------------------
# Authorization: hash-bound, scope-pinned, fail-closed
# --------------------------------------------------------------------------
def verify_authorization_v4(auth_path: Path, runner_sha: str, pf: Dict[str, Any],
                            outdir: Path, root: Path = REPO) -> Dict[str, Any]:
    """V4 execution authorization. Fails closed on a missing/malformed/mismatched
    record. The scope (outdir) and every hash binding are verified BEFORE any
    substrate is constructed."""
    checks, ck = _ck_list()
    raw = Path(auth_path)
    if not raw.is_absolute():
        ck("path_is_absolute", False)
        return {"ok": False, "checks": checks}
    ck("path_is_absolute", True)
    p = raw.resolve()
    pinned = {str((root / f).resolve()) for f in pf["manifest"].get("pinned_file_sha256", {})}
    try:
        rec = load_json(p)
        record_exists = True
    except Exception:
        rec = {}
        record_exists = False
    ck("record_exists", record_exists)
    ck("record_not_a_pinned_file", str(p) not in pinned)
    ck("record_outside_frozen_package",
       (root / "results" / "m1_stage3_v4").resolve() not in p.parents)
    ck("protocol_id_is_v4", rec.get("protocol_id") == V4_PROTOCOL_ID)
    ck("rejects_v3_records",
       rec.get("protocol_id") != "M1-STAGE3-V3"
       and not rec.get("gate2_execution_authorized")
       and "m1_stage3_v3" not in json.dumps(rec.get("scope", {})))
    ck("authorized_true", rec.get("authorized") is True
       and rec.get("execution_authorized") is True)
    ck("manifest_sha256_bound", rec.get("manifest_sha256") == pf["manifest_sha256"])
    ck("prereg_sha256_bound", rec.get("prereg_sha256") == pf["prereg_sha256"])
    ck("seed_manifest_sha256_bound", rec.get("seed_manifest_sha256") == pf["seeds_sha256"])
    ck("runner_sha256_bound", rec.get("runner_sha256") == runner_sha)
    coord_sha = sha256_file(root / "src" / "m1" / "coordinator.py")
    ck("coordinator_sha256_bound",
       rec.get("coordinator_sha256") == coord_sha
       == pf["manifest"]["pinned_file_sha256"].get("src/m1/coordinator.py"))
    scope = rec.get("scope", {})
    ck("scope_outdir_is_v4_execution",
       isinstance(scope, dict)
       and Path(scope.get("outdir", "")).resolve()
       == (root / "results" / "m1_stage3_v4" / "execution").resolve())
    ck("scope_outdir_matches_arg",
       Path(outdir).resolve() == (root / "results" / "m1_stage3_v4").resolve())
    ck("scope_ten_units_only",
       isinstance(scope, dict) and scope.get("n_units") == 10
       and sorted(scope.get("families", [])) == sorted(V4_FAMILIES))
    ck("scope_no_v3_evidence_rewrite", isinstance(scope, dict)
       and scope.get("no_v3_execution_rewrite") is True)
    ck("scope_known_limitations_acknowledged",
       isinstance(scope, dict) and scope.get("known_limitations_acknowledged") is True)
    ck("has_author", bool(rec.get("author")))
    ck("has_created", bool(rec.get("created")))
    ck("has_statement", bool(rec.get("statement")) and "M1-STAGE3-V4" in str(rec.get("statement")))
    return {"ok": all(c["ok"] for c in checks), "checks": checks}


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def run_matrix_v4(prereg_path: Any = None, seeds_path: Any = None,
                  manifest_path: Any = None, expect_prereg_sha: Optional[str] = None,
                  outdir: Any = None, authorization_path: Any = None,
                  resume: bool = False, preflight_only: bool = False,
                  factories: Optional[Dict[str, Any]] = None,
                  lock_dir: Optional[Path] = None,
                  root: Path = REPO) -> Dict[str, Any]:
    """V4 guarded entry point: preflight -> authorization -> execute.

    The output directory is pinned to results/m1_stage3_v4 BEFORE any substrate
    is constructed, and a refusal never creates it."""
    outdir = Path(outdir) if outdir is not None else V4_OUTDIR
    manifest_path = Path(manifest_path) if manifest_path is not None else (V4_OUTDIR / "FROZEN_PROTOCOL_MANIFEST.json")
    prereg_path = Path(prereg_path) if prereg_path is not None else (V4_OUTDIR / "preregistration.json")
    seeds_path = Path(seeds_path) if seeds_path is not None else (V4_OUTDIR / "seed_manifest.json")

    # scope pinned BEFORE anything else
    outdir = V4_OUTDIR
    execution_dir = outdir / "execution"

    pf = preflight_v4(prereg_path, expect_prereg_sha, seeds_path, manifest_path, root=root)
    if not pf["ok"]:
        return {"ok": False, "stage": "preflight", "rc": 2, "preflight": pf}
    runner_sha = sha256_file(Path(__file__))
    if preflight_only:
        return {"ok": True, "stage": "preflight_only", "rc": 0, "preflight": pf,
                "prereg_sha256": pf["prereg_sha256"], "runner_sha256": runner_sha}
    if not authorization_path:
        return {"ok": False, "stage": "not_authorized", "rc": 3,
                "runner_sha256": runner_sha, "prereg_sha256": pf["prereg_sha256"]}
    auth = verify_authorization_v4(Path(authorization_path), runner_sha, pf, outdir, root=root)
    if not auth["ok"]:
        return {"ok": False, "stage": "authorization_failed", "rc": 3,
                "authorization": auth, "runner_sha256": runner_sha}
    provenance = {"protocol_id": pf["prereg"]["protocol_id"],
                  "protocol_sha256": pf["prereg_sha256"],
                  "seed_manifest_sha256": pf["seeds_sha256"],
                  "runner_sha256": runner_sha}
    plan = v2.build_plan_v3(pf["prereg"], pf["seeds"])
    plan["units"] = build_units_v4(pf["prereg"], pf["seeds"])
    rc = v2.execute_v2(plan, pf["prereg"], execution_dir, provenance, resume=resume,
                       factories=factories, lock_dir=lock_dir)
    return {"ok": rc == 0, "stage": "executed", "rc": rc, "authorization": auth,
            "provenance": provenance, "runner_sha256": runner_sha,
            "n_units": len(plan["units"])}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="M1 Stage 3 V4 runner (Targeted E2E Restore Validation). "
                    "Execution requires an explicit hash-bound authorization record.")
    parser.add_argument("--prereg", type=Path, default=None)
    parser.add_argument("--seeds", type=Path, default=None)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--expect-prereg-sha256", type=str, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--authorization", type=Path, default=None,
                        help="V4 execution authorization record (external to the frozen package, "
                             "hash-bound, with approval metadata)")
    parser.add_argument("--resume", action="store_true",
                        help="explicitly re-attempt units logged INTERRUPTED")
    parser.add_argument("--preflight-only", action="store_true",
                        help="verify hashes and report; never loads substrates, never executes")
    args = parser.parse_args(argv)
    report = run_matrix_v4(prereg_path=args.prereg, seeds_path=args.seeds,
                           manifest_path=args.manifest,
                           expect_prereg_sha=args.expect_prereg_sha256,
                           outdir=args.out, authorization_path=args.authorization,
                           resume=args.resume, preflight_only=args.preflight_only)
    # the FULL report: a truncated JSON object is not parseable, and the
    # preflight check list is the evidence this command exists to produce
    print(json.dumps(report, indent=1, default=str))
    return int(report.get("rc", 1))


if __name__ == "__main__":
    raise SystemExit(main())
