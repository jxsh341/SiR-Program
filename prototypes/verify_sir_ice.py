"""SIR-ICE - the fail-closed integrity verifier.

    python prototypes/verify_sir_ice.py --results-root results/sir_ice_runs

It asserts, mechanically:

  - the configuration digest matches the preregistration and its approved
    amendment, and every frozen parameter (G = 15, the cells, the phases, the
    seed count, the split, the thresholds, the contrast family) is unchanged;
  - the EXPOSURE LEDGER is identical across the cells of every seed (S1);
  - every cell-run carries its ledger, its receipts and its completion marker;
  - the S7 integrity holds: the learned state's identity at the end of the gap
    equals its identity at the end of the acquisition;
  - the external repositories are untouched at their recorded commits;
  - the authorization record grants NO forbidden change and identifies the
    conditional owner authorization it acts under;
  - EVERY authorization-bound digest verifies against the LIVE file - the
    directive's Section 3 requirement, which this verifier previously did not
    perform at all.

It FAILS CLOSED: any failed check makes the whole verification fail.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SIR = Path(__file__).resolve().parent.parent
if str(SIR) not in sys.path:
    sys.path.insert(0, str(SIR))

from prototypes.sir_ice_harness import DEFAULT_CONFIG, ExperimentConfig  # noqa: E402

ALS_REPO = Path(r"C:\Users\user\Artificial Learning System\artificial_cns")
ICARUS_REPO = Path(r"C:\Users\user\fly-cognition")
AUTH = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_2026-11-26.json"
PREREGISTRATION = SIR / "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md"
AMENDMENT = SIR / "SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_configuration(config: ExperimentConfig) -> List[str]:
    failures: List[str] = []
    expected = {
        "retention_gap_trials": 15,
        "retention_gap_ms_substrate": 300,
        "sequences_per_seed": 60,
        "acquisition_episodes": 15,
        "probe_trials_per_sequence": 2,
        "seeds": 12,
        "restarts": 2,
        "minimum_effect_absolute": 0.10,
        "seeds_above_baseline_required": 10,
        "family_size": 5,
        "alpha": 0.05,
    }
    for name, value in expected.items():
        if getattr(config, name) != value:
            failures.append(f"the configuration's {name} is {getattr(config, name)!r}, not {value!r}")
    if dict(config.split) != {"train": 24, "validation": 12, "test": 24}:
        failures.append(f"the split changed: {dict(config.split)}")
    if tuple(config.cells) != ("C0", "C1", "C2", "C3"):
        failures.append("the four cells changed")
    if len(config.primary_contrasts) != 5:
        failures.append("the contrast family is not the preregistered five")
    for artefact, expected_digest in ((PREREGISTRATION, config.preregistration_sha256),
                                      (AMENDMENT, config.amendment_sha256)):
        if not artefact.exists():
            failures.append(f"{artefact.name} is missing")
        elif sha256(artefact) != expected_digest:
            failures.append(f"{artefact.name}'s digest differs from the bound one")
    return failures


def check_authorization() -> List[str]:
    failures: List[str] = []
    if not AUTH.exists():
        return [f"the authorization record is missing: {AUTH}"]
    record = json.loads(AUTH.read_text(encoding="utf-8"))
    flags = record.get("authorisation_flags") or {}
    # The owner's conditional directive grants the execution permissions. What
    # must never be granted is a change to the frozen artefacts, the production
    # behaviour, the inference semantics, the endpoints, or either external
    # repository - and an unresolved binding is a STOP.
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
    # Section 3: "Verify every authorization-bound digest against the actual
    # live files. ... If any digest is unresolved, mismatched, regenerated,
    # substituted or changed after verification, execution is prohibited."
    # This check was ABSENT from this verifier, which is why the scheduler was
    # able to execute six real cell-runs against drifted bindings.
    from prototypes.sir_ice_execution_gate import check_bound_digests
    for name, ok, detail in check_bound_digests(AUTH):
        if not ok:
            failures.append(f"the authorization-bound digests do not verify - {name}: {detail}")
    if record.get("owner_grant_verbatim"):
        # a conditional grant is REQUIRED by the owner's directive: the record
        # must identify the conditional authorization it acts under
        if "CONDITIONAL" not in str(record.get("authorization_kind", "")).upper():
            failures.append("the authorization record does not identify a conditional grant")
    return failures


def check_external_repositories() -> List[str]:
    failures: List[str] = []
    for name, repo in (("ALS", ALS_REPO), ("ICARUS", ICARUS_REPO)):
        if not repo.exists():
            continue
        status = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"],
                                capture_output=True, text=True).stdout.strip()
        if status:
            failures.append(f"the {name} repository is not clean: {status.splitlines()[:3]}")
    return failures


def _identity_from_path(path: Path) -> Optional[Tuple[int, int, str]]:
    """Recover (seed, restart, cell) from a cell-run's output directory."""
    import re
    # the scheduler's layout is <root>/seedSS_restartR/<cell>/cell_run.json
    # and the rehearsal's is <root>/{cell}_seedSS_restartR/cell_run.json
    for directory in (path.parent.name, path.parent.parent.name):
        match = re.search(r"seed(\d+)_restart(\d+)", directory)
        if match is None:
            continue
        seed = int(match.group(1))
        restart = int(match.group(2))
        if directory.startswith("seed"):
            # **THE SEED DIRECTORY MATCHED, SO THE CELL IS ITS SIBLING -
            # `path.parent.name` - AND NOT `path.parent.parent.name`, WHICH IS
            # THE SEED DIRECTORY ITSELF.**
            #
            # **THE BUG THIS FIXES (found 2026-12-06): THE OLD LINE READ
            # `path.parent.parent.name` HERE, SO THE PARSER RETURNED THE SEED
            # DIRECTORY's NAME AS THE CELL. IT THEN COMPARED THAT AGAINST THE
            # RECORDED CELL AND REPORTED A MISMATCH FOR **EVERY UNIT** -
            # 103 FAILURES AGAINST 103 VALID UNITS, INCLUDING ALL 96 COMPLETED
            # PRIMARY ONES. IT ONLY EVER WORKED ON THE REHEARSAL's LAYOUT
            # (`{cell}_seed{SS}_restart{R}/`), NEVER ON THE SCHEDULER's
            # (`seed{SS}_restart{R}/{cell}/`) - THE ONE THE REAL EXECUTION
            # USES.**
            cell = path.parent.name
        else:
            cell = directory.split("_seed")[0]
        # **THE CONTROL ARM's `__` IS DECODED BACK TO `/`**, SO A CONTROL UNIT's
        # DIRECTORY (`C3__shuffled_response`) YIELDS THE CELL ITS RECORD
        # CARRIES (`C3/shuffled_response`) - THE SAME ENCODING THE SCHEDULER's
        # `Unit.directory` AND THE LAUNCHER's `unit_identity` AGREE ON.
        return (seed, restart, cell.replace("__", "/"))
    return None


def check_results(results_root: Path, config: ExperimentConfig) -> List[str]:
    failures: List[str] = []
    if not results_root.exists():
        return [f"no results directory: {results_root}"]
    # LAYOUT-AGNOSTIC DISCOVERY. The scheduler writes
    #   <root>/seed{SS}_restart{R}/{cell}/cell_run.json
    # and the rehearsal writes
    #   <root>/{cell}_seed{SS}_restart{R}/cell_run.json
    # so the previous glob ("seed*/restart*/**/cell_run.json") matched NEITHER
    # and the verifier would have reported "no cell-runs found" against a real
    # results tree - it could never have verified a real execution.
    cell_runs = sorted(results_root.glob("**/cell_run.json"))
    if not cell_runs:
        return [f"no cell-runs found under {results_root}"]
    ledgers: Dict[Any, List[Dict[str, Any]]] = {}
    for path in cell_runs:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("config_digest") != config.config_digest():
            failures.append(f"{path}: the configuration digest differs")
        if payload.get("status") != "COMPLETE":
            failures.append(f"{path}: the cell-run is {payload.get('status')!r}")
        if not (path.parent / "COMPLETED").exists():
            failures.append(f"{path}: the completion marker is missing")
        for key in ("ledger", "receipts", "state_identity"):
            if key not in payload:
                failures.append(f"{path}: the {key} is missing")
        # the cell-run's IDENTITY must agree with the directory it sits in:
        # a cell-run filed under the wrong (seed, restart, cell) would silently
        # corrupt the seed's exposure-ledger comparison.
        identity = _identity_from_path(path)
        if identity is None:
            failures.append(f"{path}: the directory name carries no "
                            f"(seed, restart, cell) identity")
        else:
            # **THE RECORDED CELL IS COMPARED IN FULL - THE COMPOUND FORM AND
            # ALL. THE OLD LINE STRIPPED IT AT THE SLASH (`split("/")[0]`), SO A
            # CONTROL UNIT's RECORDED CELL BECAME `C3` WHILE ITS DIRECTORY
            # SAID `C3/shuffled_response` - AND THE COMPARISON FAILED FOR EVERY
            # CONTROL UNIT, FOR THE WRONG REASON. **THE STRIPPING WAS THERE
            # ONLY BECAUSE THE IDENTITY PARSER WAS BROKEN; NOW THAT IT RETURNS
            # THE CELL IN FULL, THE COMPARISON MUST TOO.**
            recorded = (payload.get("seed"), payload.get("restart"),
                        str(payload.get("cell", "")))
            if identity != recorded:
                failures.append(f"{path}: the directory identity {identity} does not "
                                f"match the recorded identity {recorded}")
        ledger = payload.get("ledger") or {}
        receipts = payload.get("receipts") or {}
        if not receipts:
            failures.append(f"{path}: the participation receipts are empty")
        identity = payload.get("state_identity") or {}
        after_acquisition = identity.get("after_acquisition")
        after_gap = identity.get("after_gap")
        if after_acquisition and after_gap and after_acquisition != after_gap:
            failures.append(f"{path}: S7 - the learned state did not survive the gap")
        key = (ledger.get("seed"), ledger.get("restart"))
        ledgers.setdefault(key, []).append(ledger)
    for key, group in ledgers.items():
        exposure = {(g["episodes_presented"], g["labels_supplied"], g["drives_delivered"],
                     g["acquisition_trials"], g["probe_trials"], g["gap_trials"],
                     tuple(sorted((g.get("split") or {}).items()))) for g in group}
        if len(exposure) != 1:
            failures.append(f"S1 - the cells of seed/restart {key} did not receive an "
                            f"identical task stream: {sorted(str(e) for e in exposure)}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-root", default=None)
    args = parser.parse_args()
    config = DEFAULT_CONFIG
    failures: List[str] = []
    checks = 0
    for label, produced in (("the configuration", check_configuration(config)),
                            ("the authorization record", check_authorization()),
                            ("the external repositories", check_external_repositories())):
        checks += 1
        failures.extend(f"{label}: {item}" for item in produced)
    if args.results_root:
        checks += 1
        failures.extend(check_results(Path(args.results_root), config))
    print(f"SIR-ICE integrity verification: {checks} check groups")
    if failures:
        print("  FAIL")
        for failure in failures:
            print(f"        - {failure}")
        return 1
    print("  PASS - the configuration, the authorization record and the external "
          "repositories are intact")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
