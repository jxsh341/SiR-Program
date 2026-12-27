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
    "prototypes/sir_next1_substrate_pinning.py",
    "prototypes/sir_next1_run_ledger.py",
    "prototypes/sir_next1_runner.py",
    "tests/test_sir_next1_execution_identity.py",
    "tests/test_sir_next1_substrate_compatibility.py",
    "tests/test_sir_next1_substrate_pinning.py",
    "tests/test_sir_next1_pin_verification.py",
    "tests/test_sir_next1_runner_and_ledger.py",
    "scripts/m1_repeatability.py",
    "docs/SIR_NEXT1_INDEPENDENT_REVIEW_REPORT.md",
    "docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md",
    "docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md",
    "docs/SIR_NEXT1_REVIEWER_HANDOVER.md",
    "scripts/sir_next1_reviewer_handover_check.py",
    "scripts/sir_next1_build_preregistration_package.py",
    "scripts/sir_next1_verify_preregistration_package.py",
    "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json",
)


def derive_coexisting_inventory() -> tuple[str, ...]:
    """**MOD-E: THE COEXISTING `src` INVENTORY, ENUMERATED AT MANIFEST-BUILD
    TIME - PRE-GATE.**

    **THE INDEPENDENT REVIEW's SEQUENCE CONTRADICTION:** the compensating
    binding (M3) is derived FROM the execution's coexisting imports, but the
    gate runs BEFORE the probe in the proposal's own sequence, so the manifest
    cannot contain a probe-derived inventory. **THE RESOLUTION: the builder
    performs its own enumeration here, at build time**, by a transitive AST
    scan of the intra-`src` import graph, starting from the two integration
    entry files the harness chain loads. **UNDER-BINDING IS STILL FAIL-CLOSED
    AT RUN TIME** (an uncovered loaded module under a coexisting top is a hard
    failure per MOD-C), so an incomplete scan cannot open a silent hole - it
    can only make the run fail loudly. **A scan that finds NOTHING is a
    misdeclaration and is refused here.**
    """
    import ast

    the_entries = ["src/__init__.py", "src/integration/icarus_real.py", "src/integration/als_real.py"]
    the_seen: set[str] = set()
    the_queue = list(the_entries)
    while the_queue:
        the_relative = the_queue.pop()
        if the_relative in the_seen:
            continue
        the_seen.add(the_relative)
        the_path = SIR / the_relative
        if not the_path.exists():
            raise SystemExit(
                f"the coexisting inventory scan could not read {the_relative}, which the "
                f"coexisting binding requires")
        try:
            the_tree = ast.parse(the_path.read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, ValueError) as the_error:
            raise SystemExit(f"{the_relative} does not parse: {the_error}") from the_error
        the_here = Path(the_relative).parent.as_posix()
        for the_node in ast.walk(the_tree):
            the_mods: list[tuple[str, int]] = []
            if isinstance(the_node, ast.Import):
                the_mods = [(the_alias.name, 0) for the_alias in the_node.names]
            elif isinstance(the_node, ast.ImportFrom):
                the_mods = [(the_node.module or "", the_node.level)]
            for the_module, the_level in the_mods:
                if the_level:
                    # **A RELATIVE IMPORT INSIDE THE `src` TREE.**
                    if not the_here.startswith("src"):
                        continue
                    the_base_parts = the_here.split("/")[: len(the_here.split("/")) - (the_level - 1)]
                    if the_module:
                        the_parts = the_base_parts + the_module.split(".")
                    else:
                        the_parts = the_base_parts
                    if the_parts and the_parts[0] != "src":
                        continue
                    for the_candidate in ("/".join(the_parts) + ".py",
                                          "/".join(the_parts) + "/__init__.py"):
                        if (SIR / the_candidate).exists() and the_candidate.startswith("src/"):
                            the_queue.append(the_candidate)
                    continue
                if not the_module or the_module.split(".")[0] != "src":
                    continue
                the_parts = the_module.split(".")
                # **EVERY ANCESTOR PACKAGE'S __init__ IS IMPORTED TOO** — Python
                # imports src/integration/__init__.py when anything imports
                # src.integration.<anything>, and that __init__ may itself
                # import (src/integration/__init__.py does: `from .state
                # import ...`). A scan that skips the ancestors under-binds.**
                for the_depth in range(1, len(the_parts)):
                    the_ancestor = "/".join(the_parts[:the_depth]) + "/__init__.py"
                    if (SIR / the_ancestor).exists():
                        the_queue.append(the_ancestor)
                # **EITHER form resolves the import; only when NEITHER exists
                # is the coexistence partially bound, and that is the refusal.**
                if (SIR / ("/".join(the_parts) + ".py")).exists():
                    the_queue.append("/".join(the_parts) + ".py")
                elif (SIR / ("/".join(the_parts) + "/__init__.py")).exists():
                    the_queue.append("/".join(the_parts) + "/__init__.py")
                else:
                    raise SystemExit(
                        f"the coexisting import '{the_module}' (in {the_relative}) does not resolve "
                        f"to a file under src/, so the coexisting binding cannot be completed - "
                        f"refusing to build a manifest whose coexistence is partially bound")
    the_inventory = tuple(sorted(the_seen))
    if not the_inventory:
        raise SystemExit(
            "the coexisting inventory scan found NOTHING under src/, so the declared coexistence "
            "would be a misdeclaration - refusing to build the manifest")
    return the_inventory


#: **THE COEXISTING INVENTORY, DERIVED - AND ITS FILES ARE BOUND AS INPUTS**
#: **(M3 / MOD-B): the gate re-hashes every input against its blob at the
#: inputs commit, so a coexisting module that is listed but tampered FAILS
#: THE GATE - a presence check would not.**
COEXISTING_INVENTORY = derive_coexisting_inventory()
COEXISTING_BY_MODULE = {}
for _the_relative in COEXISTING_INVENTORY:
    _the_parts = _the_relative[:-3].split("/")  # strip .py
    if _the_parts[-1] == "__init__":
        _the_parts = _the_parts[:-1]
    COEXISTING_BY_MODULE[".".join(_the_parts)] = _the_relative

#: **THE EFFECTIVE INPUTS: the declared inputs PLUS the coexisting inventory.**
INPUTS_EFFECTIVE = tuple(dict.fromkeys(INPUTS + COEXISTING_INVENTORY))

#: The measured per-unit medians from the SiR-ICE live run (the engineer's
#: dossier, section 1.5). **These are measurements.**
MEASURED_PER_UNIT_MIN = {"C0": 113.0, "C1": 121.3, "C2": 264.7, "C3": 258.8}
#: The regenerated cost model's corrected single-worker factors. **These are a
#: model, and the dossier states so.**
COMPILED_FACTORS = {"C0": 3.71, "C1": 1.78, "C2": 3.97, "C3": 2.50}

SEEDS = 24
#: **D1: THE RESTART DIMENSION IS REMOVED FROM THE MAIN MATRIX, AND WHAT IT
#: PROVIDED IS REPLACED BY A DETERMINISM RULE PLUS A STRATIFIED
#: REPRODUCIBILITY AUDIT.** THE EVIDENCE IS MEASURED, NOT ASSUMED: **ALL 120
#: RESTART PAIRS IN THE 240 HISTORICAL UNITS ARE BIT-IDENTICAL ON EVERY
#: ENDPOINT AND ON THE RECEIPTS**, SO THE SECOND RUN ADDED NO INFORMATION TO ANY
#: PREREGISTERED CONTRAST WHILE DOUBLING THE COST.
RESTARTS = 1
#: **THE AUDIT: EXACTLY 24 RE-RUNS, WITH THE ALLOCATION WRITTEN OUT SO THAT
#: IT ADDS UP.** **ONE RE-RUN PER CELL-CONDITION (13), PLUS TWO EXTRA FOR EACH
#: OF THE FOUR ATTRIBUTION-CRITICAL ARMS (8), PLUS TWO EXTRA FOR THE C3 INTACT
#: CELL (2) - THE CELL THAT CARRIES THE PRIMARY INTERACTION - PLUS ONE EXTRA FOR
#: THE C1 DISSOCIATION FLOOR (1): 13 + 8 + 2 + 1 = 24.** **THE EARLIER WORDING
#: ("TWO PER CELL-CONDITION PLUS ONE EACH FOR FOUR ARMS") ADDS UP TO THIRTY OVER
#: THIRTEEN CELL-CONDITIONS, WHICH IS WHY THE COLD REVIEW RETURNED THE PACKAGE.**
AUDIT_UNITS = 24
AUDIT_EXTRA_ARMS = ("full_content_shuffle", "scale_matched_noise",
                     "identity_dissociation", "outcome_blind_drive")
#: **THE CELL-CONDITIONS, EXPLICITLY, FOR THE ALLOCATION AND THE COST.**
CELL_CONDITIONS = (
    ("C0", "intact"), ("C1", "intact"), ("C2", "intact"), ("C3", "intact"),
    ("C3", "full_content_shuffle"), ("C3", "scale_matched_noise"),
    ("C3", "stateless_substrate"), ("C3", "pristine_restore"),
    ("C3", "ideal_drive"), ("C3", "misaligned_drive"),
    ("C3", "identity_dissociation"), ("C3", "outcome_blind_drive"),
    ("C1", "identity_dissociation"),
)
#: **THE CELL-CONDITIONS ARE DERIVED, NOT ASSERTED.** The four learning cells
#: contribute their `intact` condition, the eight C3 arms contribute one
#: cell-condition each, and the C1 dissociation floor contributes one more.
#: **4 + 8 + 1 = 13 CELL-CONDITIONS**, which is what the matrix, the
#: counterbalancing and the audit allocation are keyed to. **THE COLD REVIEW
#: CAUGHT THE PACKAGE SAYING "TEN" IN SEVERAL PLACES WHILE THE MATRIX USED
#: THIRTEEN.**
CORE_CELLS = ("C0", "C1", "C2", "C3")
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
    the_main_units = the_core + the_arms + the_floor
    the_total_units = the_main_units + AUDIT_UNITS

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
    # **THE AUDIT's COST: **EXACTLY** THE ALLOCATION ABOVE, UNIT BY UNIT, SO
    # THE CHARGED TIME AND THE REPORTED UNIT COUNT CANNOT DIVERGE.
    the_audit_ref = 0.0
    the_audit_com = 0.0
    the_audit_allocation: dict[tuple[str, str], int] = {}
    for the_cell, the_arm in CELL_CONDITIONS:
        the_audit_allocation[(the_cell, the_arm)] = the_audit_allocation.get((the_cell, the_arm), 0) + 1
    for the_cell, the_arm in CELL_CONDITIONS:
        the_count = the_audit_allocation[(the_cell, the_arm)]
        the_audit_ref += the_count * MEASURED_PER_UNIT_MIN[the_cell]
        the_audit_com += the_count * MEASURED_PER_UNIT_MIN[the_cell] / COMPILED_FACTORS[the_cell]
    for the_arm in AUDIT_EXTRA_ARMS:
        the_audit_ref += 2 * MEASURED_PER_UNIT_MIN["C3"]
        the_audit_com += 2 * MEASURED_PER_UNIT_MIN["C3"] / COMPILED_FACTORS["C3"]
    the_audit_ref += 2 * MEASURED_PER_UNIT_MIN["C3"]
    the_audit_com += 2 * MEASURED_PER_UNIT_MIN["C3"] / COMPILED_FACTORS["C3"]
    the_audit_ref += MEASURED_PER_UNIT_MIN["C1"]
    the_audit_com += MEASURED_PER_UNIT_MIN["C1"] / COMPILED_FACTORS["C1"]
    the_audit_units_charged = sum(the_audit_allocation.values()) + 8 + 2 + 1
    if the_audit_units_charged != AUDIT_UNITS:
        raise SystemExit(
            f"the audit's allocation charges {the_audit_units_charged} units, but the design says {AUDIT_UNITS}")
    the_reference_min += the_audit_ref
    the_compiled_min += the_audit_com
    the_by_condition.append({
        "the_condition": "the_reproducibility_audit",
        "the_cell": "mixed",
        "the_units": AUDIT_UNITS,
        "the_measured_per_unit_min": None,
        "the_reference_min": round(the_audit_ref, 1),
        "the_compiled_single_worker_min": round(the_audit_com, 1),
        "the_allocation": (
            "one re-run per cell-condition (13), plus two extra for each of the four attribution-critical arms (8), "
            "plus two extra for the C3 intact cell (2), plus one extra for the C1 dissociation floor (1) = 24"),
        "the_cell_conditions": [f"{the_cell}__{the_arm}" for the_cell, the_arm in CELL_CONDITIONS],
        "the_cell_condition_count": len(CELL_CONDITIONS),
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
            "the_cell_condition_count": len(CELL_CONDITIONS),
            "the_cell_conditions": [f"{the_cell}__{the_arm}" for the_cell, the_arm in CELL_CONDITIONS],
            "the_execution_condition_count": len(ARMS) + 1,
            "the_audit_allocation": (
                "one re-run per cell-condition (13), plus two extra for each of the four attribution-critical arms (8), "
                "plus two extra for the C3 intact cell (2), plus one extra for the C1 dissociation floor (1) = 24"),
            "the_core_units": the_core,
            "the_arm_units": the_arms,
            "the_dissociation_floor_units": the_floor,
            "the_main_units": the_main_units,
            "the_reproducibility_audit_units": AUDIT_UNITS,
            "the_total_units": the_total_units,
            "the_restart_dimension": (
                "REMOVED FROM THE MAIN MATRIX ON THE MEASURED EVIDENCE: all 120 restart pairs in the 240 "
                "historical units are bit-identical on every endpoint and on the receipts, so a second run "
                "contributed no information to any preregistered contrast while doubling the cost. The "
                "determinism it implied is now a stated rule, verified by a 24-unit stratified audit"),
            "the_determinism_rule": (
                "a unit's output is a deterministic function of (cell-condition, seed, pinned substrate, pinned "
                "code); all randomness is seeded from the unit seed"),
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
            "**THE OWNER HAS SETTLED D1 AT 336 UNITS ON THIS BASIS, WITH THE AUDIT-GATE CONDITION BINDING; **D2-D7 AND D9 REMAIN OPEN, AND NO EXECUTION IS AUTHORIZED.**",
        ],
    }


def the_builder_pin() -> dict:
    """The builder's own pin: the SiR repository's committed state.

    **THE PIN IS MANDATORY IN THE IDENTITY RESOLVER** (the cold review found
    that `the_pin=None` used to produce a valid record), so the builder must
    supply one. **The builder does not run against an external substrate, so its
    pin is the repository's own committed state**, recorded in the same form.
    """
    the_commit = git("log", "-1", "--format=%H", "--", *INPUTS_EFFECTIVE) or ("0" * 40)
    the_body = {
        "the_schema": "sir-next1-pinned-substrate-v1",
        "the_name": "SIR_REPOSITORY",
        "the_repository": str(SIR),
        "the_commit": the_commit,
        "the_root": str(SIR),
        "the_files": {
            # **THE PIN CONTRACT IS **BLOB** DIGESTS, SO THE PIN MUST RECORD
            # **BLOB** DIGESTS. **THE SECOND COLD REVIEW FOUND THIS BLOCK
            # RECORDING WORKING-TREE DIGESTS, WHICH MIXED THE TWO FORMS - AND A
            # PIN THAT RECORDS THE WRONG FORM FAILS ITS OWN VERIFIER, WHICH
            # IS FAIL-CLOSED BUT WRONG.**
            the_relative: (
                hashlib.sha256(subprocess.run(
                    ["git", "-C", str(SIR), "show", f"{the_commit}:{the_relative}"],
                    capture_output=True).stdout.replace(b"\r\n", b"\n")).hexdigest()
                if subprocess.run(["git", "-C", str(SIR), "show", f"{the_commit}:{the_relative}"],
                                  capture_output=True).stdout else sha256(SIR / the_relative))
            for the_relative in INPUTS_EFFECTIVE},
        # **THE BUILDER's PIN NAMES **THE MODULE IT ACTUALLY LOADED**, SO THE
        # **VERIFICATION IS A REAL ONE: **THE MODULE MUST HAVE BEEN IMPORTED
        # FROM INSIDE THE PINNED ROOT, AND ITS FILE MUST MATCH ITS OWN BLOB AT
        # **THE PINNED COMMIT. **AN EMPTY MODULE LIST WOULD MAKE THE PATH CHECK
        # VACUOUS.
        "the_modules": ["prototypes.sir_next1_execution_identity"],
    }
    the_body["the_record_digest"] = hashlib.sha256(
        json.dumps(the_body, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    return the_body


def the_builder_evidence(the_pin_body: dict):
    """**THE BUILDER's SEALED VERIFICATION EVIDENCE — **THE **REAL** VERIFICATION
    OPERATION, NOT A CALLER-ASSERTED VERDICT.

    **THE PREVIOUS VERSION OF THIS BUILDER SUPPLIED
    `{"the_verdict": "PINNED"}`, WHICH IS THE FABRICATED-VERDICT BYPASS THE
    TECHNICAL REVIEW NAMED: **IT PROVED NOTHING ABOUT THE PIN MECHANISM, AND
    THE IDENTITY RESOLVER NOW REFUSES IT.****
    """
    from prototypes import sir_next1_substrate_pinning as pinning
    the_pin = pinning.PinnedSubstrate(
        the_name=str(the_pin_body["the_name"]),
        the_repository=str(the_pin_body["the_repository"]),
        the_commit=str(the_pin_body["the_commit"]),
        the_root=str(the_pin_body["the_root"]),
        the_files={str(k): str(v) for k, v in dict(the_pin_body["the_files"]).items()},
        the_modules=tuple(str(m) for m in the_pin_body["the_modules"]),
    )
    return pinning.verify_pinned_substrate(the_pin)


def build_manifest(cost: dict) -> dict:
    the_protocol = SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"
    the_commit = git("log", "-1", "--format=%H", "--", *INPUTS_EFFECTIVE) or ""
    the_inputs = {}
    for the_relative in INPUTS_EFFECTIVE:
        the_path = SIR / the_relative
        # **THE BLOB DIGEST AT THE INPUTS COMMIT IS RECORDED AS WELL AS THE
        # WORKING-TREE DIGEST.** THE COLD REVIEW FOUND THAT THE "INPUTS ARE
        # COMMITTED" CLAIM WAS FALSE AT BLOB LEVEL FOR A CRLF FILE: THE RECORDED
        # DIGEST WAS THE CHECKOUT'S BYTES WHILE THE BLOB AT THE COMMIT DIFFERS.
        # **A BINDING WITHOUT ITS FORM IS NOT A BINDING** - SO BOTH FORMS ARE
        # RECORDED, AND THE VERIFIER CHECKS BOTH.
        the_blob = subprocess.run(["git", "-C", str(SIR), "show", f"{the_commit}:{the_relative}"],
                                  capture_output=True).stdout
        the_inputs[the_relative] = {
            "the_sha256": sha256(the_path),
            "the_bytes": the_path.stat().st_size,
            "the_blob_sha256": hashlib.sha256(the_blob).hexdigest() if the_blob else None,
            "the_blob_bytes": len(the_blob),
            "the_working_tree_matches_the_blob": (
                hashlib.sha256(the_blob).hexdigest() == sha256(the_path) if the_blob else None),
            "the_digest_form": (
                "the_sha256 is the WORKING-TREE digest as the file stands on disk; the_blob_sha256 is the digest of "
                "the BLOB at the inputs commit. They differ when the checkout applies a line-ending policy, and both "
                "are recorded so that neither form can be mistaken for the other"),
        }
    the_uncommitted = [the_relative for the_relative in INPUTS_EFFECTIVE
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
        the_pin=the_builder_pin(),
        the_pin_verification=the_builder_evidence(the_builder_pin()),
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
        # **THE HISTORICAL INVENTORY IS **BOUND HERE: **THE 240 SiR-ICE ARTEFACTS
        # **CANNOT** BE TRACKED (`.gitignore` EXCLUDES `results/*`), **SO **THE
        # **TRACKED INVENTORY **IS **THE REPRESENTATION OF THAT SCOPE, **AND **ITS
        # **DIGEST **AND **ITS COUNT **ARE **THE PACKAGE's BINDING OF IT.**
        "the_historical_inventory": {
            "the_path": "inventories/sir_ice_historical_inventory.json",
            "the_sha256": sha256(SIR / "inventories/sir_ice_historical_inventory.json"),
            "the_normalised_sha256": hashlib.sha256(
                (SIR / "inventories/sir_ice_historical_inventory.json").read_bytes()
                .replace(b"\r\n", b"\n")).hexdigest(),
            "the_unit_count": json.loads(
                (SIR / "inventories/sir_ice_historical_inventory.json").read_text(encoding="utf-8")
            )["the_unit_count"],
            "the_aggregate_sha256": json.loads(
                (SIR / "inventories/sir_ice_historical_inventory.json").read_text(encoding="utf-8")
            )["the_aggregate_sha256"],
            "the_note": "the artefacts themselves are excluded by .gitignore and are never in a checkout; this "
                        "tracked, digest-bound inventory is their representation, and it is what makes the "
                        "verification result identical in a clean checkout",
        },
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
            "the_ids": ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9"],
            "the_D1_the_unit_count_and_its_cost": (
                "DECIDED BY THE OWNER 2026-12-11: 336 UNITS - 312 IN THE MAIN MATRIX (THE RESTART DIMENSION REMOVED ON "
                "THE MEASURED 120/120 BIT-IDENTICAL EVIDENCE) PLUS A 24-UNIT STRATIFIED REPRODUCIBILITY AUDIT - WITH THE "
                "BINDING CONDITION THAT THE AUDIT IS A GENUINE INTEGRITY GATE: A MISMATCH TRIGGERS AN INCIDENT, "
                "SUSPENDS THE AFFECTED EXECUTION, AND IS NEVER ABSORBED INTO STATISTICAL VARIATION. THE REJECTED "
                "ALTERNATIVES WERE 312 (NO AUDIT) AND 624 (PER-UNIT DETERMINISM EVIDENCE). NO SCIENTIFIC REQUIREMENT, "
                "CONDITION, ARM OR ACCEPTANCE CRITERION IS DROPPED"),
            "the_D8_the_substrate_pinning": (
                "OPEN - PENDING INDEPENDENT APPROVAL. THE OWNER SUPPORTS THE IMPLEMENTED APPROACH AND THE CALL-SITE "
                "IMPLEMENTATION RATHER THAN THE MODIFICATION OF FROZEN LOADERS, BUT A MECHANICALLY IMPLEMENTED D8 IS NOT "
                "AN INDEPENDENTLY APPROVED D8, SO THE DECISION REMAINS OPEN PENDING THE INDEPENDENT REVIEW IN SECTION "
                "14.2. THE IMPLEMENTED FORM: THE MANIFEST PINS BOTH "
                "SUBSTRATES BY BLOB DIGEST AT A COMMIT, THE EXECUTION PATH RESOLVES ITS ROOT FROM THE ENVIRONMENT, "
                "THE PIN GUARD PURGES ANY ALREADY-IMPORTED SUBSTRATE MODULES AND VERIFIES THE LOADED MODULES' PATHS "
                "AND DIGESTS, A MISMATCH FAILS THE UNIT CLOSED, AND THE EIGHT MODULES THE EXTERNAL ADVANCE BROKE ARE "
                "COLLECTED AGAINST THE PINNED WORKTREE AS A MECHANICAL CHECK"),
            "the_D2_the_control_compliance_CI_bound": "REVIEWER",
            "the_D3_the_identity_dissociation_mapping_policy": "IMPLEMENTATION, RECORDED BEFORE EXECUTION",
            "the_D4_the_published_permutation_seed": "TO BE FIXED AT PACKAGE BUILD",
            "the_D5_the_outcome_blind_drive_derivation": "IMPLEMENTATION, CRITERION FIXED",
            "the_D6_the_combined_tree_equivalence_reproof": "OWNER'S SCHEDULING",
            "the_D9_the_E2_behavioural_tolerance":
                "OPEN - THE SOURCE AND THE BASIS ARE ESTABLISHED (docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md); THE "
                "NUMERIC VALUE IS NOT, IT CANNOT BE DERIVED FROM THE PROGRAMME's ARTEFACTS (NO SECOND ALS PATH, NO "
                "MEASURED DIVERGENCE DISTRIBUTION), AND THE AGENT HAS NOT SELECTED ONE. THE OWNER OR THE INDEPENDENT "
                "REVIEWER DECLARES IT BEFORE ANY E2 COMPARISON, AND BEFORE D6 IF D6 IS TO COVER THE ALS's OPTIMISER",
            "the_D7_the_register_entry": "OWNER",
        },
        "the_review_state": {
            "the_independent_review": "REQUIRED, AND NOT YET PERFORMED BY SOMEONE WHO DID NOT BUILD THE PACKAGE",
            "the_cold_review_2026_12_12":
                "A COLD REVIEWER WITH NO PRIOR CONTEXT ON THE BUILD RETURNED THE PACKAGE FOR REVISION, FINDING FOUR MAJOR "
                "DEFECTS (THE CELL-CONDITION COUNT AND THE AUDIT'S ARITHMETIC; EVERY D8-BEARING IDENTITY RECORD VIOLATING "
                "THE BOUND SCHEMA WHILE THE VERIFIER CHECKED ONLY KEY PRESENCE; THE D8 PIN BEING ONLY PARTIALLY ENFORCED, "
                "WITH A DEMONSTRATED PURGE BUG THAT LEFT A CACHED MODULE ABLE TO BYPASS THE PIN; AND THE BOUND CHECKLIST "
                "STILL REVIEWING THE SUPERSEDED DESIGN). EVERY FINDING WAS VERIFIED INDEPENDENTLY AND FIXED. THE REVIEW "
                "ALSO CONFIRMED THE PACKAGE's SPINE AND FOUND NO BLOCKER ON THE SCIENTIFIC QUESTION",
            "the_cold_review_is_not_approval":
                "THE COLD REVIEW'S VERDICT WAS 'RETURNED FOR REVISION'. IT IS **NOT** AN APPROVAL OF THE CORRECTED PACKAGE "
                "AND MUST NOT BE TREATED AS ONE: THE CORRECTED PACKAGE IS A DIFFERENT ARTEFACT WITH A DIFFERENT DIGEST, AND "
                "IT REQUIRES A FRESH REVIEW AGAINST ITS OWN EXACT IDENTITY",
            "the_preserved_identity":
                "THE CORRECTED PACKAGE IS PRESERVED AS AN IMMUTABLE GIT TAG SO THAT THE ARTEFACT REVIEWED CANNOT MOVE UNDER "
                "THE REVIEWER. THE TAG AND THE RECOMPUTED DIGEST ARE IN THE SUBMISSION DOCUMENT",
            "the_submitted_for_review":
                "THE CORRECTED PACKAGE IS SUBMITTED FOR INDEPENDENT HUMAN REVIEW. THE REVIEW REQUEST IS "
                "docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md",
            "the_D9":
                "OPEN - THE SOURCE AND THE MEASUREMENT BASIS ARE ESTABLISHED AND RECORDED IN "
                "docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md; THE NUMERIC VALUE IS NOT, AND THE AGENT HAS NOT SELECTED "
                "ONE. THE OWNER OR THE INDEPENDENT REVIEWER DECLARES IT, ON THE ESTABLISHED BASIS, BEFORE ANY E2 COMPARISON",
            "the_reviewer_packet": "docs/SIR_NEXT1_REVIEWER_HANDOVER.md",
            "the_reviewer_packet_check": "scripts/sir_next1_reviewer_handover_check.py",
            "the_D1": "SETTLED AT 336 UNITS, WITH THE AUDIT-GATE CONDITION BINDING",
            "the_D8": "SUPPORTED BUT NOT APPROVED - A MECHANICALLY IMPLEMENTED D8 IS NOT AN INDEPENDENTLY APPROVED D8",
            "the_D2_to_D7": "OPEN",
            "the_execution": "UNAUTHORIZED - NO GRANT EXISTS AND NOTHING IN THE PACKAGE AUTHORIZES A SINGLE UNIT TO RUN",
            "the_builder_self_review": "docs/SIR_NEXT1_INDEPENDENT_REVIEW_REPORT.md - A CLAIM TO BE CHECKED, NOT EVIDENCE",
        },
        "the_execution_gate": {
            "the_independent_review": "docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md",
            "the_required_scope": (
                "exactly the units in the_matrix: the THIRTEEN cell-conditions at seeds 0-23, one run each, plus the "
                "24-unit reproducibility audit"),
            "the_result_root": "results/sir_next1_runs/ (a NEW root; no unit may be written into SiR-ICE's root)",
            "the_pre_execution_integrity_checks": "the protocol's section 14.3",
            "the_note": ("**THE PREREGISTRATION'S EXISTENCE, ITS APPROVAL, THE INSTRUMENTATION'S COMPLETION AND THE REVIEW "
                         "ARE FOUR DIFFERENT THINGS, AND NONE OF THEM IS PERMISSION TO EXECUTE.**"),
        },
    }


#: **THE PINNED SUBSTRATE, AS D8 REQUIRES IT.** The commits are the ones the
#: frozen SiR-ICE equivalence proof was run against, so the proof applies
#: directly rather than having to be re-derived for an unrelated tree.
PINNED_REPOSITORIES = {
    "ICARUS": {
        "the_repository": r"C:\Users\user\fly-cognition",
        "the_commit": "d403a39d430c2b3eede459d2b0c2596ef72b5e30",
        "the_root": r"C:\Users\user\.sir_next1_pins\icarus-d403a39d",
        "the_files": ("fly/api.py", "fly/plasticity.py", "fly/training.py", "fly/dynamics/lif.py"),
        "the_modules": ("fly", "fly.api", "fly.plasticity", "fly.training", "fly.dynamics.lif"),
    },
    "ALS": {
        "the_repository": r"C:\Users\user\Artificial Learning System\artificial_cns",
        "the_commit": "1f2a403590bdd19ead1f4ac42494b92a18c73c7c",
        "the_root": r"C:\Users\user\.sir_next1_pins\als-1f2a4035",
        "the_files": ("src/artificial_system/models/gnn_ssm.py",
                      "src/artificial_system/environment/base.py",
                      "src/artificial_system/training/trainer.py",
                      "src/artificial_system/training/losses.py",
                      "src/artificial_system/utils/checkpoints.py",
                      "configs/base.yaml"),
        "the_modules": ("artificial_system",),
    },
}


def build_pinned_substrate() -> dict:
    """The pinned substrate block, with **blob** digests.

    **THE DIGESTS ARE OF THE BLOBS AT THE PINNED COMMIT**, NOT OF A CHECKOUT.
    THAT IS THE POINT OF D8: THE CLOSED PACKAGE BOUND ONE REPOSITORY'S
    CHECKOUT BYTES AND THE OTHER'S BLOB BYTES, SO AT LEAST ONE BINDING WAS
    PLATFORM-DEPENDENT. **HERE BOTH ARE BLOBS**, AND THE LOADER COMPARES A
    LOADED FILE AFTER NORMALISING ITS LINE ENDINGS.
    """
    the_block: dict = {}
    for the_name, the_spec in PINNED_REPOSITORIES.items():
        the_repo = Path(the_spec["the_repository"])
        the_commit = the_spec["the_commit"]
        the_files: dict[str, str] = {}
        for the_relative in the_spec["the_files"]:
            the_result = subprocess.run(["git", "-C", str(the_repo), "show", f"{the_commit}:{the_relative}"],
                                        capture_output=True)
            if the_result.returncode != 0:
                raise SystemExit(
                    f"the pinned file {the_relative} does not exist at {the_commit} in {the_repo}")
            the_files[the_relative] = hashlib.sha256(the_result.stdout).hexdigest()
        the_block[the_name] = {
            "the_repository": the_spec["the_repository"],
            "the_commit": the_commit,
            "the_root": the_spec["the_root"],
            "the_files": the_files,
            "the_modules": list(the_spec["the_modules"]),
            # **M3 / MOD-A / MOD-B / MOD-C: THE DECLARED COEXISTENCE AND ITS
            # COMPENSATING BINDING, FOR THE ALS (whose `src` layout collides
            # with SIR's own `src` package). THE BINDING DIGESTS ARE THE
            # NORMALISED WORKING-TREE FORM - the same form
            # `normalised_file_sha256` compares at every verification - AND
            # THE FILES THEMSELVES ARE BOUND AS MANIFEST INPUTS, so the gate
            # re-hashes them against their blobs at the inputs commit.**
            "the_coexisting_tops": ["src"] if the_name == "ALS" and COEXISTING_INVENTORY else [],
            "the_coexisting_bindings": (
                {the_module: hashlib.sha256(
                    (SIR / the_relative).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                 for the_module, the_relative in sorted(COEXISTING_BY_MODULE.items())}
                if the_name == "ALS" and COEXISTING_INVENTORY else {}),
            "the_coexistence_note": (
                "the ALS repository's src/ layout collides with SIR's own src package; the coexistence "
                "is DECLARED, digest-verified at every verification, recorded in every pin record, and "
                "compensated by binding every coexisting module as a manifest input (the independent "
                "review's Option C with MOD-A..G)"
            ) if the_name == "ALS" and COEXISTING_INVENTORY else "",
            "the_digest_form": "the sha256 of the BLOB at the pinned commit - platform-independent",
            "the_resolution_rule": (
                "the execution path resolves the substrate root from the environment "
                "(SIR_NEXT1_PINNED_ICARUS_ROOT / SIR_NEXT1_PINNED_ALS_SRC), the pin guard purges any "
                "already-imported substrate modules, and the loaded modules' paths and digests are "
                "verified against this block before the unit is produced"),
        }
    return the_block


def main() -> int:
    # **THE ARITHMETIC IS ASSERTED, NOT ASSUMED.** THE COLD REVIEW FOUND THAT THE
    # PACKAGE SAID "TEN CELL-CONDITIONS" WHILE THE MATRIX USED THIRTEEN, AND THAT
    # THE AUDIT's ALLOCATION TEXT DID NOT ADD UP TO ITS OWN UNIT COUNT.
    the_main = 4 * SEEDS + len(ARMS) * SEEDS + 1 * SEEDS
    if the_main != len(CELL_CONDITIONS) * SEEDS:
        raise SystemExit(
            f"the main matrix is {the_main} units but the {len(CELL_CONDITIONS)} cell-conditions imply "
            f"{len(CELL_CONDITIONS) * SEEDS}")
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
    the_manifest["the_pinned_substrate"] = build_pinned_substrate()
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
