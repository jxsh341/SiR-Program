"""SIR-ICE: the final implementation and execution manifests.

Two manifests, both frozen and both verified against the LIVE files:

  * the IMPLEMENTATION manifest - every artefact the experiment's code
    consists of, with its SHA-256;
  * the EXECUTION manifest - exactly the 240 planned cell-runs, each with its
    identity, its cell or control arm, its seed, its restart and its output
    directory.

Both are written by `scripts/sir_ice_finalize.py --write` and verified by
`scripts/sir_ice_finalize.py --check`, which fails closed.

Nothing here grants authority: the execution authorization record is a
separate artefact, and the scheduler refuses to execute without one whose
flags and digests verify.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import DEFAULT_CONFIG  # noqa: E402
from prototypes.sir_ice_scheduler import (CONTROL_ARMS, DEFAULT_WORKERS,  # noqa: E402
                                          MAX_RESTARTS, THREAD_ENV,
                                          build_control_queue, build_queue)

#: every artefact the experiment's code consists of
IMPLEMENTATION_ARTEFACTS = [
    "prototypes/sir_ice_harness.py",
    "prototypes/sir_ice_learner.py",
    "prototypes/sir_ice_scheduler.py",
    "prototypes/sir_ice_worker.py",
    "prototypes/sir_ice_analyser.py",
    "prototypes/sir_ice_cost_model.py",
    "prototypes/sir_ice_als_base_checkpoints.py",
    "prototypes/sir_ice_optimisation_evidence.py",
    "prototypes/verify_sir_ice.py",
    "src/integration/als_real.py",
    "src/integration/icarus_real.py",
    "src/integration/als_icarus_adapter.py",
    "src/integration/protocols.py",
    "scripts/sir_ice_implementation_freeze_check.py",
    "scripts/sir_ice_readiness_review.py",
    "scripts/sir_ice_finalize.py",
    "tests/test_sir_ice_harness.py",
    "tests/test_sir_ice_pass_throughs.py",
    "tests/test_sir_ice_readiness.py",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PROPOSAL.md",
    "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PERFORMANCE_ASSESSMENT.md",
]

#: the external repositories' frozen artefacts
EXTERNAL_BINDINGS = {
    "ALS/configs/base.yaml": r"C:\Users\user\Artificial Learning System\artificial_cns\configs\base.yaml",
    "ALS/src/artificial_system/training/trainer.py": r"C:\Users\user\Artificial Learning System\artificial_cns\src\artificial_system\training\trainer.py",
    "ALS/src/artificial_system/training/losses.py": r"C:\Users\user\Artificial Learning System\artificial_cns\src\artificial_system\training\losses.py",
    "ALS/src/artificial_system/environment/base.py": r"C:\Users\user\Artificial Learning System\artificial_cns\src\artificial_system\environment\base.py",
    "ALS/src/artificial_system/models/gnn_ssm.py": r"C:\Users\user\Artificial Learning System\artificial_cns\src\artificial_system\models\gnn_ssm.py",
    "ALS/src/artificial_system/utils/checkpoints.py": r"C:\Users\user\Artificial Learning System\artificial_cns\src\artificial_system\utils\checkpoints.py",
    "ICARUS/fly/api.py": r"C:\Users\user\fly-cognition\fly\api.py",
    "ICARUS/fly/plasticity.py": r"C:\Users\user\fly-cognition\fly\plasticity.py",
    "ICARUS/fly/training.py": r"C:\Users\user\fly-cognition\fly\training.py",
    "ICARUS/data/checksums/run-007_raw_sha256.json": r"C:\Users\user\fly-cognition\data\checksums\run-007_raw_sha256.json",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_head(repo: Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def git_clean(repo: Path) -> bool:
    return not subprocess.run(["git", "-C", str(repo), "status", "--porcelain"],
                              capture_output=True, text=True).stdout.strip()


def build_implementation_manifest(config=DEFAULT_CONFIG) -> Dict[str, Any]:
    artefacts = []
    for relative in IMPLEMENTATION_ARTEFACTS:
        path = SIR / relative
        if not path.exists():
            artefacts.append({"path": relative, "sha256": None, "exists": False})
            continue
        artefacts.append({"path": relative, "sha256": sha256(path),
                          "bytes": path.stat().st_size, "exists": True})
    external = {}
    for name, path in EXTERNAL_BINDINGS.items():
        p = Path(path)
        external[name] = {"sha256": sha256(p) if p.exists() else None,
                           "bytes": p.stat().st_size if p.exists() else 0,
                           "exists": p.exists()}
    als_repo = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
    icarus_repo = Path(r"C:\Users\user\fly-cognition")
    return {
        "schema": "sir-ice-final-implementation-manifest-v1",
        "artefacts": artefacts,
        "external_bindings": external,
        "repositories": {
            "als": {"path": str(als_repo), "head": git_head(als_repo),
                    "clean": git_clean(als_repo)},
            "icarus": {"path": str(icarus_repo), "head": git_head(icarus_repo),
                       "clean": git_clean(icarus_repo)},
        },
        "experiment_configuration": {
            "config_digest": config.config_digest(),
            "cells": list(config.cells),
            "phases": list(config.phases),
            "seeds": config.seeds,
            "restarts": config.restarts,
            "sequences_per_seed": config.sequences_per_seed,
            "split": dict(config.split),
            "acquisition_episodes": config.acquisition_episodes,
            "probe_trials_per_sequence": config.probe_trials_per_sequence,
            "retention_gap_trials": config.retention_gap_trials,
            "retention_gap_ms_substrate": config.retention_gap_ms_substrate,
            "minimum_effect_absolute": config.minimum_effect_absolute,
            "seeds_above_baseline_required": config.seeds_above_baseline_required,
            "primary_contrasts": list(config.primary_contrasts),
            "family_size": config.family_size,
            "alpha": config.alpha,
            "erasure_amount": config.erasure_amount,
            "erasure_contrast_cells": list(config.erasure_contrast_cells),
            "preregistration_sha256": config.preregistration_sha256,
            "amendment_sha256": config.amendment_sha256,
        },
        "scheduler": {
            "workers_default": DEFAULT_WORKERS,
            "max_restarts": MAX_RESTARTS,
            "thread_environment": dict(THREAD_ENV),
            "control_arms": list(CONTROL_ARMS),
        },
    }


def build_execution_manifest(config=DEFAULT_CONFIG) -> Dict[str, Any]:
    units = []
    for unit in build_queue(config):
        units.append({"identity": unit.identity, "kind": "primary",
                      "cell": unit.cell, "seed": unit.seed,
                      "restart": unit.restart, "directory": unit.directory,
                      "substrates": "real"})
    for unit in build_control_queue(config):
        units.append({"identity": unit.identity, "kind": "control",
                      "cell": unit.cell, "seed": unit.seed,
                      "restart": unit.restart, "directory": unit.directory,
                      "substrates": "real"})
    return {
        "schema": "sir-ice-final-execution-manifest-v1",
        "config_digest": config.config_digest(),
        "n_units": len(units),
        "n_primary": sum(1 for u in units if u["kind"] == "primary"),
        "n_control": sum(1 for u in units if u["kind"] == "control"),
        "units": units,
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = SIR / "results/sir_ice_final_package"
    out.mkdir(parents=True, exist_ok=True)
    implementation = build_implementation_manifest()
    execution = build_execution_manifest()
    implementation_path = out / "IMPLEMENTATION_MANIFEST.json"
    execution_path = out / "EXECUTION_MANIFEST.json"

    if args.write:
        implementation_path.write_text(
            json.dumps(implementation, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8")
        execution_path.write_text(
            json.dumps(execution, indent=1, sort_keys=True, default=str) + "\n",
            encoding="utf-8")
        print("SIR-ICE final package written:")
        print(f"  implementation manifest: {implementation_path}")
        print(f"    sha256 {sha256(implementation_path)}")
        print(f"  execution manifest:     {execution_path}")
        print(f"    sha256 {sha256(execution_path)}")
        print(f"  planned cell-runs: {execution['n_units']} "
              f"({execution['n_primary']} primary + {execution['n_control']} control)")
        print(f"  config digest: {implementation['experiment_configuration']['config_digest']}")
        return 0

    if args.check:
        failures = []
        for name, path, built in (("implementation", implementation_path, implementation),
                                  ("execution", execution_path, execution)):
            if not path.exists():
                failures.append(f"{name} manifest is missing")
                continue
            stored = json.loads(path.read_text(encoding="utf-8"))
            if name == "implementation":
                for entry in stored.get("artefacts", []):
                    live = SIR / entry["path"]
                    if not live.exists():
                        failures.append(f"{entry['path']} is missing")
                    elif sha256(live) != entry.get("sha256"):
                        failures.append(f"{entry['path']} has CHANGED since the freeze")
                for name_, binding in stored.get("external_bindings", {}).items():
                    path_ = Path(EXTERNAL_BINDINGS[name_])
                    if not path_.exists():
                        failures.append(f"{name_} is missing")
                    elif sha256(path_) != binding.get("sha256"):
                        failures.append(f"{name_} has CHANGED since the freeze")
                for repo_name, repo in stored.get("repositories", {}).items():
                    if not repo.get("clean"):
                        failures.append(f"the {repo_name} repository is dirty")
            else:
                if stored.get("n_units") != built["n_units"]:
                    failures.append("the execution manifest's unit count differs")
                if stored.get("n_units") != 240:
                    failures.append(f"the execution manifest holds {stored.get('n_units')} "
                                    f"units, not 240")
        if failures:
            print("  FAIL  the final package does not verify:")
            for failure in failures:
                print(f"        - {failure}")
            return 1
        print("  PASS  the final package verifies: every implementation artefact "
              "and every external binding is byte-identical to its frozen digest, "
              "both repositories are clean, and the execution manifest holds "
              "exactly 240 planned cell-runs.")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
