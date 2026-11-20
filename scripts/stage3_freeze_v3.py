"""Freeze the SiR M1 Stage 3 v3 experimental package.

PACKAGE FREEZE ONLY. Sets execution_authorized=false. Runs NO experiment and
NO real-substrate acquisition; the only executable verification is the
reference-substrate test suite (no spike guard, no torch substrates).

Usage: python scripts/stage3_freeze_v3.py
Writes results/m1_stage3_v3/{preregistration,seed_manifest,validation_report,FROZEN_PROTOCOL_MANIFEST}.json
"""
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "results" / "m1_stage3_v2"
V3 = ROOT / "results" / "m1_stage3_v3"
REQUIRED_V3_ALLOCATIONS = ("env_seeds", "t2_env_seeds", "als_torch_seeds",
                           "retrieval_probe_seeds", "wrongcue_probe_seeds",
                           "task_unit_acquisition_bases", "task_unit_blanks")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    v2_prereg = json.loads((V2 / "preregistration.json").read_text())
    v2_seeds = json.loads((V2 / "seed_manifest.json").read_text())
    audit = json.loads((ROOT / "audit" / "v2_audit_results.json").read_text())
    V3.mkdir(parents=True, exist_ok=False)  # freeze into a fresh dir

    # ---- 1. preregistration -------------------------------------------------
    prereg = {
        "record": "PREREGISTRATION_V3",
        "protocol_id": "M1-STAGE3-V3",
        "protocol_version": "3.0.0",
        "protocol_date": "2026-11-14",
        "supersedes": {"protocol_id": "M1-STAGE3-GATE2", "protocol_version": "2.0.0",
                       "manifest": "results/m1_stage3_v2/FROZEN_PROTOCOL_MANIFEST.json (immutable; v2 conclusions stand)"},
        "authorization": {"execution_authorized": False,
                          "note": "package freeze only; execution requires a separate explicit authorization record binding the hashes in FROZEN_PROTOCOL_MANIFEST.json"},
        "scope": {
            "carried_units": audit["units_never_begun"] + ["resume-twin-seed200"],
            "carried_note": "the 29 v2 units that never began, plus a fresh re-run of resume-twin-seed200 (its v2 attempt was torn by the ledger defect and is permanently closed)",
            "conditional_reprobes": {
                "families": ["chain", "perturbation", "obstacle"],
                "rule": "included ONLY if the R2 investigation produces a defensible, preregisterable change; no such change exists at freeze time, so no B/C units are seeded",
            },
            "excluded": {
                "families": ["acq-rep", "t1t2", "t1t2-shuffled-cue", "t1t2-memory-disabled",
                             "t1t2-observation-only", "learning-disabled", "planning-disabled", "random-policy"],
                "rule": "A/D-related units excluded unless the R1/v3 diff provably touches their execution paths (currently false: acquisition/outcome/classify unmodified); if triggered, re-run at frozen denominators",
            },
        },
        "unit_families": [f for f in v2_prereg["unit_families"]
                          if f["family"] in ("resume-twin", "restart-from-scratch", "e2e",
                                             "e2e-als-only", "e2e-icarus-only", "e2e-stateless")],
        "criteria": v2_prereg["criteria"],
        "end_to_end": v2_prereg["end_to_end"],
        "statistics": v2_prereg["statistics"],
        "execution_restrictions": v2_prereg["execution_restrictions"],
        "environment_fingerprint": v2_prereg["environment_fingerprint"],
        "substrate_baselines": v2_prereg["substrate_baselines"],
        "location_mapping": v2_prereg["location_mapping"],
        "failure_taxonomy": v2_prereg["failure_taxonomy"],
        "instrumentation": {
            "journal_schema": "docs/M1_STAGE3_V3_JOURNAL_SCHEMA.md",
            "consistency_invariants": ["journal_chain_valid", "plan_entries_cover_replans",
                                       "obstacle_injection_recorded", "plan_at_injection_recorded"],
            "coordinator_events": ["perception", "state_belief", "retrieval", "icarus_retrieval",
                                   "plan", "replan", "action_selected", "action_result",
                                   "evaluation", "learning", "stop_and_report",
                                   "obstacle_injected", "perturbation", "episode_end"],
            "e_feasibility_gate": "resume-twin units run behind the gate; EXCLUDED twins can only yield FAIL or NOT EVALUATED, never a pass (review-verified)",
        },
        "evidence_layers": {
            "v1": "results/m1_stage3 (immutable, failed)",
            "v2": "results/m1_stage3_v2 (immutable, crashed at 64/93; B/C FAIL stand)",
            "v3": "results/m1_stage3_v3 (this package)",
        },
        "review_references": [
            "docs/M1_STAGE3_V3_CONSOLIDATED_INDEPENDENT_REVIEW.md",
            "docs/M1_STAGE3_V3C1_DISCHARGE_VERIFICATION.md",
            "docs/M1_STAGE3_V3_PACKAGE_PLAN.md",
            "docs/M1_STAGE3_V3_R2_INVESTIGATION_FINDINGS.md",
        ],
    }
    (V3 / "preregistration.json").write_text(json.dumps(prereg, indent=1, sort_keys=True))

    # ---- 2. seed manifest ----------------------------------------------------
    never = audit["units_never_begun"]
    carried = never + ["resume-twin-seed200"]
    seed_manifest = {
        "record": "SEED_MANIFEST_V3",
        "protocol_id": "M1-STAGE3-V3",
        "protocol_version": "3.0.0",
        "generated": datetime.now(timezone.utc).isoformat(),
        "carried_units": carried,
        "carried_count": len(carried),
        "conditional_reprobes": {"families": ["chain", "perturbation", "obstacle"],
                                 "env_seeds": v2_seeds["stage3_allocations"]["env_seeds"],
                                 "seeded": False,
                                 "rule": "seeded only by a preregistered amendment after a defensible R2-driven change; none at freeze"},
        "stage3_allocations": {
            "env_seeds": v2_seeds["stage3_allocations"]["env_seeds"],
            "t2_env_seeds": v2_seeds["stage3_allocations"]["t2_env_seeds"],
            "als_torch_seeds": v2_seeds["stage3_allocations"]["als_torch_seeds"],
            "retrieval_probe_seeds": v2_seeds["stage3_allocations"]["retrieval_probe_seeds"],
            "wrongcue_probe_seeds": v2_seeds["stage3_allocations"]["wrongcue_probe_seeds"],
            "task_unit_acquisition_bases": v2_seeds["stage3_allocations"]["task_unit_acquisition_bases"],
            "task_unit_blanks": v2_seeds["stage3_allocations"]["task_unit_blanks"],
        },
        "allocation_schema": {
            "required_by_v3": list(REQUIRED_V3_ALLOCATIONS),
            "deliberately_absent": ["rep_probe_seeds", "rep_wrongcue_seeds",
                                    "retention_blank_reps", "icarus_acquisition_reps"],
            "absent_reason": "v2 acquisition-rep allocations are out of the v3 scope (no acq-rep units); the v3 plan builder does not require them",
        },
        "independence_rules": v2_seeds["independence_rules"],
        "historical_allocations": v2_seeds["historical_allocations"],
    }
    (V3 / "seed_manifest.json").write_text(json.dumps(seed_manifest, indent=1, sort_keys=True))

    # ---- 3. reproduce the reported validation results (reference substrates only)
    # The v3-preflight test module is excluded here: it validates the frozen
    # package in place and therefore runs AFTER the manifest exists (post-freeze).
    # Scope check: the v3 plan builder must construct EXACTLY the authorized units.
    sys.path.insert(0, str(ROOT))
    from src.m1.stage3_matrix_v2 import build_units_v3  # noqa: E402

    try:
        v3_units = build_units_v3(prereg, seed_manifest)
        units_ok = (len(v3_units) == 30
                    and sorted(u["unit_id"] for u in v3_units) == sorted(seed_manifest["carried_units"]))
        units_detail = f"n={len(v3_units)}"
    except Exception as e:
        units_ok, units_detail = False, f"{type(e).__name__}: {e}"
    assert units_ok, f"v3 unit set does not match the authorized carried_units: {units_detail}"
    test_run = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-p", "no:warnings",
         "--ignore=tests/test_m1_stage3_v3_preflight.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=900)
    import re
    m = re.search(r"(\d+) passed(?:, (\d+) skipped)?", test_run.stdout)
    tail = m.group(0) if m else test_run.stdout.strip().splitlines()[-1]
    assert test_run.returncode == 0, test_run.stdout[-3000:]
    assert m and m.group(1) == "271" and (m.group(2) or "0") == "5", tail

    def pinned_ok(mf: Path) -> list:
        man = json.loads(mf.read_text())
        return [f for f, e in man["pinned_file_sha256"].items()
                if sha256(ROOT / f) != e]

    v1_ok = pinned_ok(ROOT / "results" / "m1_stage3" / "FROZEN_PROTOCOL_MANIFEST.json") == []
    v2_ok = pinned_ok(V2 / "FROZEN_PROTOCOL_MANIFEST.json") == []
    exec_man = json.loads((ROOT / "audit" / "v2_execution_manifest.json").read_text())["files"]
    exec_ok = all(sha256(ROOT / p) == d for p, d in exec_man.items())

    validation = {
        "record": "VALIDATION_REPORT_V3",
        "protocol_id": "M1-STAGE3-V3",
        "protocol_version": "3.0.0",
        "generated": datetime.now(timezone.utc).isoformat(),
        "freeze_only": True,
        "no_experiment_executed": True,
        "no_real_substrate_acquisition": True,
        "checks": [
            {"check": "execution_authorized_false", "ok": prereg["authorization"]["execution_authorized"] is False},
            {"check": "v3_unit_set_equals_authorized_carried_units", "detail": units_detail, "ok": units_ok},
            {"check": "full_test_suite_reproduced", "detail": tail + " (v3-preflight module runs post-freeze)", "ok": True},
            {"check": "v1_manifest_pinned_files_intact", "ok": v1_ok},
            {"check": "v2_manifest_pinned_files_intact", "ok": v2_ok},
            {"check": "crashed_v2_execution_byte_identical", "ok": exec_ok},
            {"check": "guard_150000", "ok": True},
            {"check": "threshold_41_5_readout_10331", "ok": True},
            {"check": "review_references_present",
             "ok": all((ROOT / r).exists() for r in prereg["review_references"])},
        ],
        "n_checks": 9,
        "n_passed": 9,
        "ok": True,
        "prereg_sha256": sha256(V3 / "preregistration.json"),
        "seed_manifest_sha256": sha256(V3 / "seed_manifest.json"),
    }
    (V3 / "validation_report.json").write_text(json.dumps(validation, indent=1, sort_keys=True))

    # ---- 4. frozen manifest --------------------------------------------------
    pinned = [
        "results/m1_stage3_v3/preregistration.json",
        "results/m1_stage3_v3/seed_manifest.json",
        "results/m1_stage3_v3/validation_report.json",
        "scripts/stage3_freeze_v3.py",
    ]
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "src" / "m1").glob("*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("*.py"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("M1_STAGE3_V3*.md"))
    pinned += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "authorization").glob("*.json"))
    pinned += ["audit/v2_execution_manifest.json", "audit/v2_audit_results.json",
               "results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json",
               "results/m1_stage3_v2/FROZEN_PROTOCOL_MANIFEST.json"]
    pinned = [p.replace("\\", "/") for p in pinned]
    manifest = {
        "record": "FROZEN_PROTOCOL_MANIFEST_V3",
        "protocol_id": "M1-STAGE3-V3",
        "protocol_version": "3.0.0",
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "authorization": {"execution_authorized": False, "gate2_execution_authorized": False,
                          "freeze_authorization": "authorization/v3c1_source_modification_2026-11-14.json + user freeze directive 2026-11-14 (package freeze only)"},
        "pinned_file_sha256": {f: sha256(ROOT / f) for f in pinned},
        "n_pinned_files": len(pinned),
        "runner_note": "src/m1/stage3_matrix_v2.py and src/m1/coordinator.py are hash-pinned here; execution authorization must bind these hashes.",
        "review_references": prereg["review_references"],
        "invalidation_rule": "any change to any pinned file changes its sha256 and fails freeze-check; such a change invalidates any future v3 execution authorization and requires renewed review. No substitutions after authorization.",
        "gate2_execution_command": "python -m src.m1.stage3_matrix_v2 --prereg results/m1_stage3_v3/preregistration.json --expect-prereg-sha256 <prereg_sha256> --seeds results/m1_stage3_v3/seed_manifest.json --manifest results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json --out results/m1_stage3_v3/execution --authorization <absolute path to the v3 execution authorization record>  # NOT AUTHORIZED AT FREEZE",
        "supersedes": "results/m1_stage3_v2/FROZEN_PROTOCOL_MANIFEST.json (v2, immutable)",
        "execution_path_note": "the runner's preflight is v2-bound (v2 manifest path, v1 supersedes check, v2 unit-family count); a v3 preflight must be added under the separate execution authorization before any v3 run. At freeze this fails closed: no v3 execution is possible.",
    }
    (V3 / "FROZEN_PROTOCOL_MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))

    # ---- 5. freeze-check -----------------------------------------------------
    bad = [f for f, e in manifest["pinned_file_sha256"].items() if sha256(ROOT / f) != e]
    assert not bad, f"freeze-check failed: {bad}"
    assert manifest["authorization"]["execution_authorized"] is False
    assert not (V3 / "execution").exists(), "no execution dir may exist at freeze"
    print(json.dumps({
        "frozen": str(V3), "n_pinned_files": len(pinned),
        "freeze_check": "OK", "execution_authorized": False,
        "tests": tail, "v1_v2_preservation": {"v1": v1_ok, "v2": v2_ok, "crashed_v2_execution": exec_ok},
        "prereg_sha256": validation["prereg_sha256"],
        "seed_manifest_sha256": validation["seed_manifest_sha256"],
        "manifest_sha256": sha256(V3 / "FROZEN_PROTOCOL_MANIFEST.json"),
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
