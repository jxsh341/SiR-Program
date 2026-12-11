"""Build the NEXT-1 preregistration package manifest and its cost estimate.

READ-ONLY against the experimental evidence. This script writes TWO NEW files:

* `results/sir_next1_design/NEXT1_COST_ESTIMATE.json` - the machine-computed
  cost model for the NEXT-1 matrix, with its measurement/model split stated;
* `authorization/ungranted/sir_next1_preregistration_manifest.json` - the
  package manifest, which binds every input by digest and names the commit that
  contains them.

**IT EXECUTES NO EXPERIMENT AND CREATES NO EXECUTION AUTHORITY.** The manifest
lives under `authorization/ungranted/`, because that is the directory the
programme uses for a package that authorizes nothing.

The manifest records the commit that contains its input files, resolved by
`git log -1` over those paths only. **A commit that touches only these files
cannot move it**, and a commit that touches any of them moves it, which is the
intended behaviour: the manifest is invalidated by editing an input.

Usage:
    python scripts/sir_next1_build_preregistration_package.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))

from prototypes import sir_next1_execution_identity as identity_mod  # noqa: E402

MANIFEST = SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json"
COST = SIR / "results/sir_next1_design/NEXT1_COST_ESTIMATE.json"

#: Every file the package binds. **The preregistration is the protocol; the
#: others are the instrumentation, the schemas, the tests and the review
#: checklist that the protocol depends on.**
INPUTS = (
    "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md",
    "docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md",
    "docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md",
    "docs/SIR_PROGRAMME_STATUS_2026-12-11.md",
    "docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json",
    "docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json",
    "prototypes/sir_next1_execution_identity.py",
    "tests/test_sir_next1_execution_identity.py",
    "tests/test_sir_next1_substrate_compatibility.py",
    "scripts/sir_next1_build_preregistration_package.py",
    "scripts/sir_next1_verify_preregistration_package.py",
    "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json",
)

#: The measured per-unit medians from the SiR-ICE live run (the engineer's
#: dossier, section 1.5). **These are measurements.**
MEASURED_PER_UNIT_MIN = {"C0": 113.0, "C1": 121.3, "C2": 264.7, "C3": 258.8}
#: The regenerated cost model's corrected single-worker factors. **These are a
#: model, and the dossier states so.**
COMPILED_FACTORS = {"C0": 3.71, "C1": 1.78, "C2": 3.97, "C3": 2.50}

SEEDS = 24
RESTARTS = 2
ARMS = (
    "full_content_shuffle",
    "scale_matched_noise",
    "stateless_substrate",
    "pristine_restore",
    "ideal_drive",
    "misaligned_drive",
    "identity_dissociation",
    "outcome_blind_drive",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *args], capture_output=True, text=True).stdout.strip()


def build_cost_estimate() -> dict:
    """The machine-computed cost model for the NEXT-1 matrix."""
    the_core = 4 * SEEDS * RESTARTS
    the_arms = len(ARMS) * SEEDS * RESTARTS
    the_floor = 1 * SEEDS * RESTARTS
    the_total_units = the_core + the_arms + the_floor

    the_reference_min = 0.0
    the_compiled_min = 0.0
    the_by_condition = []
    for the_cell in ("C0", "C1", "C2", "C3"):
        the_units = SEEDS * RESTARTS
        the_ref = the_units * MEASURED_PER_UNIT_MIN[the_cell]
        the_com = the_units * MEASURED_PER_UNIT_MIN[the_cell] / COMPILED_FACTORS[the_cell]
        the_reference_min += the_ref
        the_compiled_min += the_com
        the_by_condition.append({
            "the_condition": f"{the_cell}__intact",
            "the_cell": the_cell,
            "the_units": the_units,
            "the_measured_per_unit_min": MEASURED_PER_UNIT_MIN[the_cell],
            "the_reference_min": round(the_ref, 1),
            "the_compiled_single_worker_min": round(the_com, 1),
        })
    for the_arm in ARMS:
        the_units = SEEDS * RESTARTS
        the_ref = the_units * MEASURED_PER_UNIT_MIN["C3"]
        the_com = the_units * MEASURED_PER_UNIT_MIN["C3"] / COMPILED_FACTORS["C3"]
        the_reference_min += the_ref
        the_compiled_min += the_com
        the_by_condition.append({
            "the_condition": f"C3__{the_arm}",
            "the_cell": "C3",
            "the_units": the_units,
            "the_measured_per_unit_min": MEASURED_PER_UNIT_MIN["C3"],
            "the_reference_min": round(the_ref, 1),
            "the_compiled_single_worker_min": round(the_com, 1),
        })
    the_floor_units = SEEDS * RESTARTS
    the_floor_ref = the_floor_units * MEASURED_PER_UNIT_MIN["C1"]
    the_floor_com = the_floor_units * MEASURED_PER_UNIT_MIN["C1"] / COMPILED_FACTORS["C1"]
    the_reference_min += the_floor_ref
    the_compiled_min += the_floor_com
    the_by_condition.append({
        "the_condition": "C1__identity_dissociation",
        "the_cell": "C1",
        "the_units": the_floor_units,
        "the_measured_per_unit_min": MEASURED_PER_UNIT_MIN["C1"],
        "the_reference_min": round(the_floor_ref, 1),
        "the_compiled_single_worker_min": round(the_floor_com, 1),
    })

    return {
        "the_schema": "sir-next1-cost-estimate-v1",
        "the_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "the_basis": {
            "the_measured_per_unit_min": MEASURED_PER_UNIT_MIN,
            "the_measured_source": ("the SiR-ICE live run's own median per-unit costs (24 units per cell, under the live run's "
                                    "load) - docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md "
                                    "section 1.5"),
            "the_compiled_factors": COMPILED_FACTORS,
            "the_factor_source": ("the regenerated cost model's corrected single-worker factors - the same model appears as "
                                  "3.72/1.79/3.98/2.50 in the results document at a later unit count, and the cost-model "
                                  "document is the primary source"),
        },
        "the_matrix": {
            "the_seeds": SEEDS,
            "the_restarts": RESTARTS,
            "the_core_units": the_core,
            "the_arm_units": the_arms,
            "the_dissociation_floor_units": the_floor,
            "the_total_units": the_total_units,
        },
        "the_by_condition": the_by_condition,
        "the_totals": {
            "the_reference_single_worker_h": round(the_reference_min / 60.0, 1),
            "the_compiled_single_worker_h": round(the_compiled_min / 60.0, 1),
            "the_reference_single_worker_days": round(the_reference_min / 60.0 / 24.0, 1),
            "the_compiled_single_worker_days": round(the_compiled_min / 60.0 / 24.0, 1),
        },
        "the_boundaries": [
            "**THE PER-UNIT AND PER-CELL FIGURES ARE MEASUREMENTS; THE PROGRAMME TOTALS ARE A MODEL.**",
            "**THE CONCURRENT-WORKER PROGRAMME FIGURE IS NOT MEASURED AT ALL: THE 7.00x IS A PINNED TRIAL-THROUGHPUT MEASUREMENT AND THE 2.28x IS A PLACEMENT MEASUREMENT, NOT A PROGRAMME SPEEDUP.**",
            "**THIS ESTIMATE EXCLUDES THE COMBINED-TREE EQUIVALENCE RE-PROOF, THE INDEPENDENT REVIEW, THE PACKAGE REBUILD, AND ANY CORRECTIVE REPEAT.**",
            "**THE OWNER MUST ACCEPT OR REJECT THE SCOPE ON THIS BASIS: DECISION D1 IS OPEN.**",
        ],
    }


def build_manifest(cost: dict) -> dict:
    the_inputs = {}
    for the_relative in INPUTS:
        the_path = SIR / the_relative
        the_inputs[the_relative] = {
            "the_sha256": sha256(the_path),
            "the_bytes": the_path.stat().st_size,
        }
    the_protocol = SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"
    the_commit = git("log", "-1", "--format=%H", "--", *INPUTS) or ""
    the_uncommitted = [the_relative for the_relative in INPUTS
                       if not git("ls-files", "--error-unmatch", the_relative)]
    the_record = identity_mod.resolve_execution_identity(
        backend_probe=lambda: {
            "the_backend_id": "preregistration-package-builder",
            "the_implementation_version": "1",
            "the_implementation_commit": the_commit or ("0" * 40),
            "the_implementation_digest": hashlib.sha256(
                (SIR / "prototypes/sir_next1_execution_identity.py").read_bytes()).hexdigest(),
            "the_probe_source_digest": hashlib.sha256(
                (SIR / "prototypes/sir_next1_execution_identity.py").read_bytes()).hexdigest(),
            "the_dispatch_count": 1,
            "the_last_dispatch_digest": hashlib.sha256(b"next1-preregistration-package").hexdigest(),
            "the_participating_modules": ["prototypes/sir_next1_execution_identity.py"],
        },
        intended_backend_id="preregistration-package-builder",
        config_digest=hashlib.sha256(b"next1-package").hexdigest(),
        receipt_digest=hashlib.sha256(b"next1-package").hexdigest(),
        equivalence_contract=identity_mod.E1_EXACT_BITWISE,
        recorded_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    return {
        "the_schema": "sir-next1-preregistration-manifest-v1",
        "the_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "the_status": "PREREGISTRATION AND DESIGN ONLY - NO EXECUTION AUTHORITY",
        "the_authorization_kind": (
            "**THIS MANIFEST AUTHORIZES NOTHING.** IT LIVES UNDER `authorization/ungranted/` BECAUSE THE NEXT-1 "
            "EXPERIMENT HAS NOT BEEN GRANTED. **NO NEXT-1 EXPERIMENTAL UNIT MAY BE RUN UNDER THIS MANIFEST.**"),
        "the_protocol_digest": sha256(the_protocol),
        "the_protocol_path": "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md",
        "the_inputs": the_inputs,
        "the_commit_containing_the_inputs": the_commit or None,
        "the_inputs_are_committed": not the_uncommitted,
        "the_uncommitted_inputs": the_uncommitted,
        "the_requirements": {
            "the_ids": ["F1", "F2", "F3", "F4", "F5", "F6", "F7"],
            "the_correction": "F1-F7 are specified in the protocol's section 2 with acceptance criteria and fail-closed behaviour",
            "the_bound_files_touched": ["prototypes/sir_ice_analyser.py", "prototypes/sir_ice_harness.py"],
            "the_note": ("**A CHANGE TO A BOUND FILE MOVES THE PACKAGE DIGEST AND IS A STOP UNTIL THE PACKAGE IS REBUILT, "
                         "INDEPENDENTLY REVIEWED AND GRANTED. NONE OF THESE CHANGES HAS BEEN MADE.**"),
        },
        "the_execution_identity_contract": {
            "the_module": "prototypes/sir_next1_execution_identity.py",
            "the_schema": "docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json",
            "the_envelope_schema": "docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json",
            "the_equivalence_contracts": list(identity_mod.EQUIVALENCE_CONTRACTS),
            "the_fail_closed": True,
            "the_historical_treatment": ("**NO BACKEND IDENTITY IS RETROFITTED FOR THE HISTORICAL 240 UNITS. THE LIMITATION "
                                          "STANDS AND IS PRESERVED.**"),
            "the_package_builder_identity": the_record.as_record(),
        },
        "the_matrix": cost["the_matrix"],
        "the_cost_estimate": {
            "the_path": "results/sir_next1_design/NEXT1_COST_ESTIMATE.json",
            "the_sha256": hashlib.sha256(
                (SIR / "results/sir_next1_design/NEXT1_COST_ESTIMATE.json").read_bytes()).hexdigest()
            if (SIR / "results/sir_next1_design/NEXT1_COST_ESTIMATE.json").exists() else None,
            "the_totals": cost["the_totals"],
            "the_boundaries": cost["the_boundaries"],
        },
        "the_power_analysis": {
            "the_path": "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json",
            "the_sha256": sha256(SIR / "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json"),
            "the_recommended_seed_count": json.loads(
                (SIR / "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json").read_text(encoding="utf-8")
            )["the_recommended_seed_count"],
        },
        "the_open_decisions": {
            "the_ids": ["D1", "D2", "D3", "D4", "D5", "D6", "D7"],
            "the_D1_the_unit_count_and_its_cost": "OWNER",
            "the_D2_the_control_compliance_CI_bound": "REVIEWER",
            "the_D3_the_identity_dissociation_mapping_policy": "IMPLEMENTATION, RECORDED BEFORE EXECUTION",
            "the_D4_the_published_permutation_seed": "TO BE FIXED AT PACKAGE BUILD",
            "the_D5_the_outcome_blind_drive_derivation": "IMPLEMENTATION, CRITERION FIXED",
            "the_D6_the_combined_tree_equivalence_reproof": "OWNER'S SCHEDULING",
            "the_D7_the_register_entry": "OWNER",
        },
        "the_execution_gate": {
            "the_independent_review": "docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md",
            "the_required_scope": "exactly the units in the_matrix, at seeds 0-23 and restarts 0-1",
            "the_result_root": "results/sir_next1_runs/ (a NEW root; no unit may be written into SiR-ICE's root)",
            "the_pre_execution_integrity_checks": "the protocol's section 14.3",
            "the_note": ("**THE PREREGISTRATION'S EXISTENCE, ITS APPROVAL, THE INSTRUMENTATION'S COMPLETION AND THE REVIEW "
                         "ARE FOUR DIFFERENT THINGS, AND NONE OF THEM IS PERMISSION TO EXECUTE.**"),
        },
    }


def main() -> int:
    the_cost = build_cost_estimate()
    COST.parent.mkdir(parents=True, exist_ok=True)
    COST.write_text(json.dumps(the_cost, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {COST}")
    print(f"   the units: {the_cost['the_matrix']['the_total_units']} "
          f"(core {the_cost['the_matrix']['the_core_units']}, arms {the_cost['the_matrix']['the_arm_units']}, "
          f"floor {the_cost['the_matrix']['the_dissociation_floor_units']})")
    print(f"   the reference single-worker: {the_cost['the_totals']['the_reference_single_worker_h']} h "
          f"({the_cost['the_totals']['the_reference_single_worker_days']} days)")
    print(f"   the compiled single-worker MODEL: {the_cost['the_totals']['the_compiled_single_worker_h']} h "
          f"({the_cost['the_totals']['the_compiled_single_worker_days']} days)")
    the_manifest = build_manifest(the_cost)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(the_manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {MANIFEST}")
    print(f"   the protocol digest: {the_manifest['the_protocol_digest']}")
    print(f"   the commit containing the inputs: {the_manifest['the_commit_containing_the_inputs']}")
    print(f"   the inputs are committed: {the_manifest['the_inputs_are_committed']}")
    if the_manifest["the_uncommitted_inputs"]:
        print(f"   the uncommitted inputs: {the_manifest['the_uncommitted_inputs']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
