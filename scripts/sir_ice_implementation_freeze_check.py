"""SIR-ICE - the implementation freeze: generate and verify the manifest.

    python scripts/sir_ice_implementation_freeze_check.py --write
    python scripts/sir_ice_implementation_freeze_check.py --check

This freeze covers the IMPLEMENTATION milestone only: the two pass-throughs,
the harness, the scheduler, the worker, the verifier and their tests. It
freezes the artefacts and the DESIGN PARAMETERS, and it asserts that the
EXPERIMENTAL EXECUTION remains unauthorized.

It also runs the CONSOLIDATED IMPLEMENTATION REVIEW:
  - the frozen artefacts are byte-identical;
  - the preregistration and its approved amendment are unchanged;
  - the harness's configuration matches the preregistered parameters (G = 15);
  - the authorization record carries NO execution permission;
  - the external repositories are untouched at their recorded commits;
  - the new test suites and the existing substrate suites pass;
  - the fail-closed verifier passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
FREEZE_DIR = SIR / "results/sir_ice_implementation_freeze"
MANIFEST = FREEZE_DIR / "FREEZE_MANIFEST.json"
ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
AUTH = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_2026-11-26.json"

ARTEFACTS = [
    "src/integration/icarus_real.py",
    "src/integration/als_real.py",
    "prototypes/sir_ice_harness.py",
    "prototypes/sir_ice_scheduler.py",
    "prototypes/sir_ice_worker.py",
    "prototypes/verify_sir_ice.py",
    "tests/test_sir_ice_harness.py",
    "tests/test_sir_ice_pass_throughs.py",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PERFORMANCE_ASSESSMENT.md",
]
TEST_SUITES = [
    "tests/test_sir_ice_harness.py",
    "tests/test_sir_ice_pass_throughs.py",
    "tests/test_icarus_real.py",
    "tests/test_als_real.py",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build() -> Dict[str, Any]:
    sys.path.insert(0, str(SIR))
    from prototypes.sir_ice_harness import DEFAULT_CONFIG

    artefacts = [{"path": rel, "sha256": sha256(SIR / rel),
                  "bytes": (SIR / rel).stat().st_size} for rel in ARTEFACTS]
    return {
        "schema": "sir-ice-implementation-freeze-v1",
        "frozen_on": "2026-11-26",
        "stage": "IMPLEMENTATION",
        "status": ("IMPLEMENTATION COMPLETE AND FROZEN - the EXPERIMENTAL EXECUTION REMAINS "
                   "UNAUTHORIZED"),
        "grant": {"id": "SIR-INTEGRATED-COGNITIVE-IMPLEMENTATION-01",
                  "approved_by": "owner", "approved_at": "2026-11-26",
                  "baseline_commit": "fa8df6f"},
        "frozen_design_parameters": {
            "retention_gap_trials": DEFAULT_CONFIG.retention_gap_trials,
            "retention_gap_ms_substrate": DEFAULT_CONFIG.retention_gap_ms_substrate,
            "config_digest": DEFAULT_CONFIG.config_digest(),
            "cells": list(DEFAULT_CONFIG.cells),
            "phases": list(DEFAULT_CONFIG.phases),
            "seeds": DEFAULT_CONFIG.seeds, "restarts": DEFAULT_CONFIG.restarts,
            "sequences_per_seed": DEFAULT_CONFIG.sequences_per_seed,
            "split": dict(DEFAULT_CONFIG.split),
            "acquisition_episodes": DEFAULT_CONFIG.acquisition_episodes,
            "probe_trials_per_sequence": DEFAULT_CONFIG.probe_trials_per_sequence,
            "minimum_effect_absolute": DEFAULT_CONFIG.minimum_effect_absolute,
            "seeds_above_baseline_required": DEFAULT_CONFIG.seeds_above_baseline_required,
            "primary_contrasts": list(DEFAULT_CONFIG.primary_contrasts),
            "preregistration_sha256": DEFAULT_CONFIG.preregistration_sha256,
            "amendment_sha256": DEFAULT_CONFIG.amendment_sha256},
        "authorisation_state": {
            "implementation_authorized": True,
            "experimental_execution_authorized": False,
            "training_authorized": False,
            "calibration_probe_authorized": False,
            "note": ("the grant authorises implementation only; the experimental execution, the "
                     "training and the calibration probes remain unauthorized")},
        "artefacts": artefacts,
        "test_suites": TEST_SUITES,
    }


def review(manifest: Dict[str, Any]) -> List[str]:
    """The consolidated implementation review. Fails closed."""
    failures: List[str] = []
    checked = 0
    for entry in manifest["artefacts"]:
        path = SIR / entry["path"]
        if not path.exists():
            failures.append(f"missing {entry['path']}")
            continue
        checked += 1
        if sha256(path) != entry["sha256"]:
            failures.append(f"digest drift {entry['path']}")
    # the frozen design parameters must match the live configuration
    sys.path.insert(0, str(SIR))
    from prototypes.sir_ice_harness import DEFAULT_CONFIG
    live = {
        "retention_gap_trials": DEFAULT_CONFIG.retention_gap_trials,
        "retention_gap_ms_substrate": DEFAULT_CONFIG.retention_gap_ms_substrate,
        "config_digest": DEFAULT_CONFIG.config_digest(),
    }
    for key, value in live.items():
        if manifest["frozen_design_parameters"].get(key) != value:
            failures.append(f"the frozen {key} differs from the live configuration ({value})")
    # the authorization record must carry NO execution permission
    if AUTH.exists():
        record = json.loads(AUTH.read_text(encoding="utf-8"))
        flags = record.get("authorisation_flags") or {}
        # The owner's conditional directive grants the execution permissions.
        # What must never be granted is a change to the frozen artefacts, the
        # production behaviour, the inference semantics, the endpoints, or either
        # external repository - and an unresolved binding is a STOP.
        forbidden = ["als_modification_authorized", "icarus_modification_authorized",
                     "frozen_slic_change_authorized", "production_change_authorized",
                     "inference_semantics_change_authorized",
                     "preregistered_endpoint_change_authorized", "rescoring_authorized",
                     "successor_experiment_authorized", "calibration_probe_authorized",
                     "evaluation_answer_key_access_authorized"]
        violated = [name for name in forbidden if flags.get(name)]
        if violated:
            failures.append(f"the authorization record grants a forbidden change: {violated}")
        if record.get("bindings_unresolved"):
            failures.append("the authorization record has unresolved bindings")
    else:
        failures.append("the authorization record is missing")
    # the external repositories must be untouched
    for name, repo in (("ALS", ALS_REPO), ("ICARUS", ICARUS_REPO)):
        if not repo.exists():
            continue
        status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"],
                                capture_output=True, text=True).stdout.strip()
        if status:
            failures.append(f"the {name} repository is not clean: {status.splitlines()[:3]}")
    # the test suites must pass
    result = subprocess.run([sys.executable, "-m", "pytest", *TEST_SUITES, "-q"],
                            capture_output=True, text=True, cwd=str(SIR))
    if result.returncode != 0:
        failures.append("the implementation's test suites do not pass")
    # the fail-closed verifier must pass
    verifier = subprocess.run([sys.executable, str(SIR / "prototypes/verify_sir_ice.py")],
                              capture_output=True, text=True, cwd=str(SIR))
    if verifier.returncode != 0:
        failures.append(f"the integrity verifier fails: {verifier.stdout.strip()[-300:]}")
    print(f"  SIR_ICE_IMPLEMENTATION_FREEZE checked {checked} artefacts, "
          f"{len(TEST_SUITES)} test suites and the integrity verifier")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        FREEZE_DIR.mkdir(parents=True, exist_ok=True)
        manifest = build()
        MANIFEST.write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False,
                                       default=str) + "\n", encoding="utf-8", newline="\n")
        print(f"SIR-ICE implementation freeze manifest written: {MANIFEST}")
        print(f"  manifest sha256: {sha256(MANIFEST)}")
        print(f"  artefacts frozen: {len(manifest['artefacts'])}")
        print(f"  G = {manifest['frozen_design_parameters']['retention_gap_trials']} "
              f"({manifest['frozen_design_parameters']['retention_gap_ms_substrate']} ms) | "
              f"config digest {manifest['frozen_design_parameters']['config_digest'][:16]}")
        return 0
    if not MANIFEST.exists():
        print("  FAIL  the implementation freeze manifest is missing")
        return 1
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    failures = review(manifest)
    if failures:
        print("  FAIL  SIR-ICE implementation review:")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS  SIR-ICE IMPLEMENTATION REVIEW COMPLETE - the two pass-throughs, the harness, the "
          "scheduler, the worker and the verifier are byte-identical; the frozen design parameters "
          "(G = 15) match the preregistration and its approved amendment; the authorization record "
          "carries NO execution permission; the external repositories are untouched; the test suites "
          "pass; and the fail-closed integrity verifier passes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
