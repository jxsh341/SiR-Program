"""Verify the NEXT-1 preregistration package.

READ-ONLY. This script executes no experiment, writes nothing, and asserts the
state that matters most for an unauthorised experiment: **that NEXT-1 has NOT
run.**

What it checks:
  1. the manifest exists, is under `authorization/ungranted/`, and binds every
     input by a digest that still matches the file on disk;
  2. the protocol digest matches the preregistration on disk;
  3. the inputs are committed, and the commit the manifest names is the commit
     that actually contains them;
  4. the preregistration carries every required section, requirement F1-F7, the
     acceptance criteria, the decision table, the gate and the open decisions;
  5. the schemas parse and their required properties match the identity module's
     record;
  6. the identity instrumentation works **against a GENUINE pin** - a real
     temporary git repository, a real pinned worktree, a real imported module
     and the real verification operation: a well-attested probe is accepted, a
     tampered record is rejected, a probe that cannot establish identity fails
     closed, **a fabricated pin-verification verdict is refused**, and the
     bound schema rejects a missing or null pin;
  6b. the execution-path pin wiring (I1), the ledger anchor at creation (I2)
     and the operational D3/D5 acceptance criteria are present in the code and
     the protocol they claim to be in;
  7. **NO NEXT-1 UNIT HAS BEEN EXECUTED** - the NEXT-1 result root does not
     exist or is empty, and no NEXT-1 grant exists;
  8. **the historical evidence boundary is preserved** - the 240 SiR-ICE
     artefacts still record no backend, so the limitation has not been quietly
     erased or retrofitted;
  9. the frozen SiR-ICE evidence and the authorization package are untouched:
     the ledger's chain is intact, the scope root still holds 240 units, and
     all 48 bound files still verify against the package digest.

Usage: python scripts/sir_next1_verify_preregistration_package.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))

from prototypes import sir_next1_execution_identity as identity_mod  # noqa: E402

MANIFEST = SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json"
PROTOCOL = SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"
PACKAGE = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-12-26.json"
EXPECTED_PACKAGE = "4e3f8ceaf7d814f443101f9fa316c905aa88a7470c256ead21013641f7dc62cb"
#: **THE NOVEMBER PACKAGE IS THE HISTORICAL SiR-ICE RECORD AND MUST STAY
#: BYTE-UNTOUCHED.** The 2026-12-26 binding refresh (the owner-authorized)
#: created the fresh package above as the gate's binding reference; this pin
#: guarantees the predecessor was not modified, retrofitted, or quietly
#: replaced by the refresh.
NOVEMBER_PACKAGE = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json"
EXPECTED_NOVEMBER_PACKAGE = "c3aef3b87c6566fc76a397caf7ffe64d8ff2827ad4b50d58abcf40252c664e20"
NEXT1_RESULT_ROOT = SIR / "results/sir_next1_runs"


def normalised_bytes(the_bytes: bytes) -> bytes:
    """**THE NORMALISED FORM: **CRLF FOLDED TO LF.****

    **THIS IS **THE REVIEWER's PROCEDURE's OWN RULE** (`sir_next1_reviewer_verification.py`'s
    `the_normalised`), **AND IT IS **THE RULE THE PACKAGE's BLOB COMPARISON HAS
    ALWAYS USED** — **THE LINE-ENDING FAILURES CAME FROM COMPARING **THE RAW
    **WORKING-TREE BYTES** AGAINST **THE RAW BLOB BYTES**, **NOT** FROM THE
    NORMALISATION ITSELF.**
    """
    return the_bytes.replace(b"\r\n", b"\n")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *args], capture_output=True, text=True).stdout.strip()


#: **THE EXECUTION PATH**, DEFINED BY THE CODE PATHS THAT ACTUALLY RUN A
#: NEXT-1 UNIT: the SiR-ICE harness scripts, the NEXT-1 scripts, the
#: integration layer, and the execution gate. **The compatibility screen's HARD
#: tier is exactly this set**, because these are the modules whose substrate
#: symbols the experiment cannot run without.
EXECUTION_PATH_GLOBS = (
    "scripts/sir_ice_*.py",
    "scripts/sir_next1_*.py",
    "src/integration/*.py",
    "prototypes/sir_next1_*.py",
    "prototypes/sir_ice_execution_gate.py",
)

EXTERNAL_REPOS = {
    "ALS": Path(r"C:\Users\user\Artificial Learning System\artificial_cns"),
    "ICARUS": Path(r"C:\Users\user\fly-cognition"),
}

#: **THE PINNED COMMITS**, as the manifest pins them. **They are the commits the
#: frozen SiR-ICE equivalence proof was run against**, so NEXT-1's substrate is
#: the one the existing proof covers.
PINNED_COMMITS = {
    "ALS": "1f2a403590bdd19ead1f4ac42494b92a18c73c7c",
    "ICARUS": "d403a39d430c2b3eede459d2b0c2596ef72b5e30",
}


def collect_fly_requirements(sir_root: Path, only_paths: list[Path] | None = None) -> dict[str, set[str]]:
    """The symbols the SiR repository's own code imports from the Icarus substrate.

    **This is derived from the code, not written down by hand**, so it cannot
    drift away from what the repository actually asks of the substrate. The
    collector is deliberately bounded: it reads the repository's own Python
    sources and reports every `from fly.<module> import <symbol>`.
    """
    import ast
    the_requirements: dict[str, set[str]] = {}
    the_candidates = only_paths if only_paths is not None else sorted(sir_root.rglob("*.py"))
    for the_path in the_candidates:
        if any(part in {".git", "__pycache__", ".pytest_cache", "results", "SiR_HYBRID_DOSSIER_2026-11-29"}
               for part in the_path.parts):
            continue
        try:
            the_tree = ast.parse(the_path.read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, ValueError):
            continue
        for the_node in ast.walk(the_tree):
            if isinstance(the_node, ast.ImportFrom) and the_node.module and the_node.module.split(".")[0] == "fly":
                the_requirements.setdefault(the_node.module, set()).update(
                    the_alias.name for the_alias in the_node.names)
    return the_requirements


def declared_names(source: str) -> set[str]:
    """The top-level names a Python module declares: assignments, defs, classes,
    imports and `__all__` entries. **A name that is merely mentioned in a
    comment or used inside a function body does not count as declared** - so
    the screen cannot be fooled by a stale reference."""
    import ast
    try:
        the_tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    the_names: set[str] = set()
    for the_node in the_tree.body:
        if isinstance(the_node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            the_names.add(the_node.name)
        elif isinstance(the_node, ast.Assign):
            for the_target in the_node.targets:
                if isinstance(the_target, ast.Name):
                    the_names.add(the_target.id)
        elif isinstance(the_node, ast.AnnAssign) and isinstance(the_node.target, ast.Name):
            the_names.add(the_node.target.id)
        elif isinstance(the_node, (ast.Import, ast.ImportFrom)):
            for the_alias in the_node.names:
                the_names.add(the_alias.asname or the_alias.name.split(".")[0])
        elif isinstance(the_node, ast.If):
            for the_sub in the_node.body + the_node.orelse:
                if isinstance(the_sub, ast.Assign):
                    for the_target in the_sub.targets:
                        if isinstance(the_target, ast.Name):
                            the_names.add(the_target.id)
    return the_names


def screen_substrate_compatibility(requirements: dict[str, set[str]],
                                    pinned_sources: dict[str, str],
                                    live_sources: dict[str, str],
                                    hard_modules: set[str] | None = None) -> tuple[list[str], list[str]]:
    """Screen the substrate's declared surface against what the SiR code imports.

    **THE SCREEN HAS TWO TIERS, AND THE TIER IS THE WHOLE POINT.**

    * **The hard tier is the execution path** - the harness, the integration
      layer, the NEXT-1 scripts and the gate. **A symbol the pinned tree does
      not declare there is a FAILURE**: the pinned tree could not run the
      experiment, so it is worthless as an execution environment.
    * **The whole-repository tier is informational.** Some of the SiR
      repository's modules import substrate symbols that the substrate does not
      own at all - `fly.dynamics.lif_stateful` is the SiR repository's own
      **reference** implementation, kept under `requirements/reference/` and
      copied into a work tree by the prototypes, and it has never existed in
      the Icarus repository. **So a whole-repository gap is a NOTE, never a
      failure**, and a gap in the live tree is a note too, because the live tree
      is what has moved.
    """
    the_failures: list[str] = []
    the_notes: list[str] = []
    for the_module, the_symbols in sorted(requirements.items()):
        the_is_hard = hard_modules is None or the_module in hard_modules
        the_pinned = declared_names(pinned_sources.get(the_module, ""))
        the_live = declared_names(live_sources.get(the_module, ""))
        for the_symbol in sorted(the_symbols):
            if the_symbol not in the_pinned:
                the_message = (f"the PINNED substrate does not declare {the_symbol}, "
                               f"which the SiR code imports from {the_module}")
                if the_is_hard:
                    the_failures.append(the_message)
                else:
                    the_notes.append("NOTE: " + the_message)
            elif the_symbol not in the_live:
                the_notes.append(
                    f"NOTE: the LIVE substrate no longer declares {the_symbol}, "
                    f"which the SiR code imports from {the_module}")
    return the_failures, the_notes


#: **THE EIGHT MODULES THE EXTERNAL ADVANCE BROKE.** D8 REQUIRES THEM TO BE
#: COVERED BY THE EXECUTION-PATH COMPATIBILITY VERIFICATION, SO THEY ARE
#: COLLECTED AGAINST THE PINNED WORKTREE **AS A MECHANICAL CHECK**, NOT
#: DESCRIBED.
AFFECTED_MODULES = (
    "tests/test_m1_coordination_arrangement.py",
    "tests/test_m1_failure_denominator.py",
    "tests/test_m1_mechanism_evidence.py",
    "tests/test_m1_repeatability.py",
    "tests/test_m1_v6_contract.py",
    "tests/test_m1_v6_execution_readiness.py",
    "tests/test_m1_window_grid.py",
    "tests/test_m1_window_seam.py",
)

#: **THE FROZEN LOADERS ARE PARAMETERISED AT THE CALL SITE, NOT BY BEING
#: EDITED.** `src/integration/icarus_real.py` and `src/integration/als_real.py`
#: ARE **BOUND FILES OF THE CLOSED SiR-ICE PACKAGE**, SO EDITING THEM WOULD
#: BREAK ITS 48-FILE BINDING. **THE VERIFIER REQUIRES THEM TO STAY UNTOUCHED AND
#: TO EXPOSE THE PARAMETERISATION NEXT-1's RUNNER USES.**
D8_FROZEN_LOADERS = (
    ("src/integration/icarus_real.py", "def load_real_icarus(repo: Path"),
    ("src/integration/als_real.py", "repo: Path = ALS_SRC"),
)
#: **THE ONE FILE THAT IS NOT BOUND AND SO MAY CARRY THE ENVIRONMENT
#: RESOLUTION**: THE M1 SCRIPT THAT HARD-CODED THE LIVE PATH AND BROKE WHEN THE
#: EXTERNAL REPOSITORY ADVANCED.
D8_ENVIRONMENT_RESOLUTION = (
    ("scripts/m1_repeatability.py", "SIR_NEXT1_PINNED_ICARUS_ROOT"),
)


def verify_affected_module_coverage() -> tuple[list[str], list[str]]:
    """Collect the eight affected modules **against the pinned worktree**.

    **THIS IS THE COVERAGE D8 REQUIRES, AND IT IS EXECUTED, NOT ASSERTED.**
    The modules are the ones the external advance broke: against the live tree
    they cannot even be collected, because the live `fly/plasticity.py` has
    dropped the window constants. **Against the pinned worktree they collect**,
    with the SiR repository's own reference module copied in exactly as the
    prototypes copy it - and that is the proof that the pinned substrate can
    run the SiR code.
    """
    the_failures: list[str] = []
    the_notes: list[str] = []
    import shutil
    import tempfile
    the_repo = EXTERNAL_REPOS["ICARUS"]
    the_commit = PINNED_COMMITS.get("ICARUS")
    if not the_commit:
        the_failures.append("the pinned Icarus commit is not recorded, so the coverage cannot be proved")
        return the_failures, the_notes
    the_temp = Path(tempfile.mkdtemp(prefix="next1_coverage_"))
    the_tree = the_temp / "icarus"
    the_added = subprocess.run(
        ["git", "-C", str(the_repo), "worktree", "add", "--detach", str(the_tree), the_commit],
        capture_output=True, text=True)
    if the_added.returncode != 0:
        the_failures.append(
            f"the pinned worktree could not be created for the coverage check: {the_added.stderr.strip()[:120]}")
        shutil.rmtree(the_temp, ignore_errors=True)
        return the_failures, the_notes
    try:
        the_reference = SIR / "requirements" / "reference" / "lif_stateful.py"
        if the_reference.exists():
            (the_tree / "fly" / "dynamics").mkdir(parents=True, exist_ok=True)
            shutil.copy(the_reference, the_tree / "fly" / "dynamics" / "lif_stateful.py")
        the_env = dict(os.environ)
        the_env.pop("PYTHONPATH", None)
        the_env.pop("PYTHONNOUSERSITE", None)
        the_env["SIR_NEXT1_PINNED_ICARUS_ROOT"] = str(the_tree)
        the_run = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", *AFFECTED_MODULES],
            cwd=str(SIR), capture_output=True, text=True, timeout=1800, env=the_env)
        if the_run.returncode != 0:
            the_failures.append(
                "the eight modules affected by the external advance do NOT collect against the pinned "
                f"worktree: {(the_run.stdout or '') + (the_run.stderr or '')[-400:]}")
        else:
            the_counts = [line for line in (the_run.stdout or "").splitlines()
                          if line.startswith("tests/") and ":" in line]
            the_notes.append(
                f"NOTE: the {len(AFFECTED_MODULES)} modules affected by the external advance collect against the "
                f"pinned worktree ({len(the_counts)} module(s) collected), with the SiR repository's own reference "
                "module copied in as the prototypes copy it")
    finally:
        subprocess.run(["git", "-C", str(the_repo), "worktree", "remove", "--force", str(the_tree)],
                       capture_output=True)
        shutil.rmtree(the_temp, ignore_errors=True)
    return the_failures, the_notes


def verify_the_counts_agree_across_the_documents(the_failures: list[str]) -> None:
    """**THE DOCUMENTS MUST AGREE ON THE DESIGN's ARITHMETIC.**

    **THE SECOND COLD REVIEW FOUND RESIDUAL "TEN CELL-CONDITIONS" AND A
    30-SUMMING AUDIT FORMULA IN THE PROTOCOL AND THE PACKET, WHILE THE
    MATRIX, THE MANIFEST, THE COST MODEL AND THE CHECKLIST ALL SAID
    THIRTEEN AND 24 - **AND NOTHING CAUGHT IT, BECAUSE NO CHECK COMPARED THE
    DOCUMENTS.** **A DESIGN WHOSE COUNT IS STATED IN FIVE PLACES AND CHECKED
    IN NONE IS A DESIGN WHOSE COUNT WILL DRIFT.**
    """
    the_protocol = (SIR / "docs" / "SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md").read_text(encoding="utf-8")
    the_handover = (SIR / "docs" / "SIR_NEXT1_REVIEWER_HANDOVER.md").read_text(encoding="utf-8")
    the_checklist = (SIR / "docs" / "SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md").read_text(encoding="utf-8")
    the_report = (SIR / "docs" / "SIR_NEXT1_INDEPENDENT_REVIEW_REPORT.md").read_text(encoding="utf-8")
    the_documents = {
        "the protocol": the_protocol,
        "the handover": the_handover,
        "the checklist": the_checklist,
        "the review report": the_report,
    }
    # **(i) THE SUPERSEDED COUNT MUST NOT SURVIVE ANYWHERE — **EXCEPT INSIDE A
    # **QUOTATION OF THE DEFECT ITSELF. **THE RESPONSE MATRIX MUST BE ABLE TO
    # **RECORD WHAT THE DEFECT WAS, AND A CHECK THAT FLAGS ITS OWN QUOTATION
    # **WOULD FORBID THE VERY RECORD THAT PREVENTS THE DEFECT FROM BEING
    # **HIDDEN. **SO A QUOTED PHRASE IS NOT A STALE COUNT.**
    for the_name, the_text in the_documents.items():
        the_unquoted = the_text.replace('"Ten cell-conditions"', "").replace('"ten cell-conditions"', "")
        for the_stale in ("the ten cell-conditions", "Ten cell-conditions", "ten cell-conditions"):
            if the_stale in the_unquoted:
                the_failures.append(
                    f"{the_name} still states the superseded cell-condition count ('{the_stale}'); the design has "
                    f"THIRTEEN cell-conditions (4 intact cells + 8 C3 arms + 1 C1 dissociation floor)")
    # **(ii) THE AUDIT's ALLOCATION MUST SUM TO THE DECLARED NUMBER, AND THE
    # **SUMMING FORMULA THAT WAS WRONG MUST NOT SURVIVE.**
    for the_name, the_text in the_documents.items():
        the_unquoted = the_text.replace('"2 per cell-condition + 1 each for the 4 attribution-critical arms"', "")
        for the_stale in ("2 per cell-condition + 1 each", "TWO PER CELL-CONDITION, PLUS ONE EACH"):
            if the_stale in the_unquoted:
                the_failures.append(
                    f"{the_name} still states the audit allocation as '{the_stale}', which sums to THIRTY over "
                    f"thirteen cell-conditions; the allocation that sums to 24 is one per cell-condition (13) + two "
                    f"extra for each of the four attribution-critical arms (8) + two extra for the C3 intact cell (2) "
                    f"+ one extra for the C1 floor (1)")
    # **(iii) THE MANIFEST's MATRIX AND THE COST MODEL MUST AGREE WITH EACH
    # **OTHER AND WITH THE PROTOCOL's DECLARED TOTAL.**
    the_manifest = json.loads(
        (SIR / "authorization" / "ungranted" / "sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_matrix = the_manifest.get("the_matrix", {})
    if isinstance(the_matrix, dict):
        the_total = the_matrix.get("the_total_units") or the_matrix.get("the_units")
        if the_total is not None and int(the_total) != 336:
            the_failures.append(f"the manifest's matrix does not total 336 units: {the_total}")
    if "336 UNITS" not in the_protocol and "336 units" not in the_protocol:
        the_failures.append("the protocol does not state the 336-unit scope")


def verify_the_identity_schema(the_failures: list[str]) -> None:
    """Validate a REAL identity record against the BOUND schema.

    **THE FINDING THIS ENFORCES.** The identity module emits
    `the_pinned_substrate` in every record, and the bound schema forbids
    additional properties - so every D8-bearing record violated the schema while
    the verifier, which only checked key presence, reported PASS. **A verifier
    that checks key presence is not a schema validator.**
    """
    import importlib.util
    import sys
    try:
        import jsonschema
    except ImportError:
        the_failures.append(
            "the jsonschema package is not available, so the identity schema cannot be enforced; a key-presence "
            "check is not a schema validation")
        return
    the_schema = json.loads(
        (SIR / "docs" / "sir_next1" / "NEXT1_EXECUTION_IDENTITY.schema.json").read_text(encoding="utf-8"))
    the_spec = importlib.util.spec_from_file_location(
        "sir_next1_identity_for_schema_check", SIR / "prototypes" / "sir_next1_execution_identity.py")
    the_module = importlib.util.module_from_spec(the_spec)
    assert the_spec.loader is not None
    sys.modules[the_spec.name] = the_module
    the_spec.loader.exec_module(the_module)
    the_digest = "a" * 64
    the_probe = {
        "the_backend_id": "icarus_reference",
        "the_implementation_version": "1.0.0",
        "the_implementation_commit": "b" * 40,
        "the_implementation_digest": the_digest,
        "the_probe_source_digest": the_digest,
        "the_dispatch_count": 1,
        "the_last_dispatch_digest": "c" * 64,
        "the_participating_modules": ("fly.api",),
    }
    # **THE PIN IS NOW **GENUINE**: **A REAL TEMPORARY GIT REPOSITORY, A REAL
    # WORKTREE AT A REAL COMMIT, A REAL IMPORTED MODULE AND THE REAL
    # VERIFICATION OPERATION.** **THE PREVIOUS VERSION OF THIS CHECK BUILT A
    # **SYNTHETIC** PIN RECORD AND SUPPLIED A **FABRICATED** `PINNED` VERDICT,
    # WHICH DEMONSTRATED NOTHING ABOUT THE PIN MECHANISM AT ALL — **THAT WAS
    # ONE OF THE TECHNICAL REVIEW's THREE CRITICAL FINDINGS.**
    the_pinning_spec = importlib.util.spec_from_file_location(
        "sir_next1_pinning_for_schema_check", SIR / "prototypes" / "sir_next1_substrate_pinning.py")
    assert the_pinning_spec is not None and the_pinning_spec.loader is not None
    the_pinning = importlib.util.module_from_spec(the_pinning_spec)
    sys.modules[the_pinning_spec.name] = the_pinning
    the_pinning_spec.loader.exec_module(the_pinning)
    the_pin = None
    the_worktree: Path | None = None
    try:
        the_pin, the_worktree = the_pinning.make_temporary_pinned_substrate(
            the_package_name="the_verifier_pinned_package",
            the_module_name="the_verifier_module")
    except Exception as the_error:  # noqa: BLE001
        the_failures.append(
            f"a genuine temporary pinned substrate could not be created, so the identity schema cannot be "
            f"enforced against a real record ({the_error!r})")
        return
    try:
        the_evidence = the_pinning.verify_pinned_substrate(the_pin)
        the_pin_body = the_pinning.pin_record(the_pin, the_pinning.verify_pinned_modules(the_pin))
        # **(A) THE FABRICATED VERDICT MUST BE REFUSED. **THIS IS THE BYPASS THE
        # **TECHNICAL REVIEW NAMED, AND THE VERIFIER MUST **PROVE** THE CLOSURE
        # **RATHER THAN TRUST IT.**
        try:
            the_module.resolve_execution_identity(
                lambda: the_probe, receipt_digest="d" * 64,
                config_digest="d" * 64, recorded_at_utc="2026-12-12T00:00:00Z",
                the_pin=the_pin_body,
                the_pin_verification={"the_verdict": "PINNED"})
            the_failures.append(
                "a FABRICATED pin-verification verdict was ACCEPTED by the identity resolver; the "
                "fabricated-verdict bypass is open")
        except Exception:
            pass
        try:
            the_record = the_module.resolve_execution_identity(
                lambda: the_probe, receipt_digest="d" * 64,
                config_digest="d" * 64, recorded_at_utc="2026-12-12T00:00:00Z",
                the_pin=the_pin_body,
                the_pin_verification=the_evidence).as_record()
        except Exception as the_error:  # noqa: BLE001
            the_failures.append(
                f"a produced identity record could not be created from the GENUINE verification operation "
                f"({the_error!r})")
            return
        the_errors = sorted(jsonschema.Draft7Validator(the_schema).iter_errors(the_record),
                             key=lambda e: list(e.path))
        for the_error in the_errors[:5]:
            the_failures.append(
                f"a produced identity record violates the bound schema at {list(the_error.path)}: "
                f"{the_error.message[:160]}")
        # **(B) THE SCHEMA MUST REJECT A MISSING OR NULL PIN.**
        for the_mutation, the_label in (("missing", "a record with the pin REMOVED"),
                                        ("null", "a record with a NULL pin")):
            the_mutated = dict(the_record)
            if the_mutation == "missing":
                del the_mutated["the_pinned_substrate"]
            else:
                the_mutated["the_pinned_substrate"] = None
            the_mutation_errors = list(jsonschema.Draft7Validator(the_schema).iter_errors(the_mutated))
            if not the_mutation_errors:
                the_failures.append(f"the bound schema ACCEPTS {the_label}; the pin is not mandatory in the schema")
    finally:
        for the_name in ("the_verifier_pinned_package.the_verifier_module",
                         "the_verifier_pinned_package"):
            sys.modules.pop(the_name, None)
        if the_worktree is not None and the_pin is not None:
            subprocess.run(["git", "-C", str(the_pin.the_repository), "worktree",
                            "remove", "--force", str(the_worktree)], capture_output=True)


def verify_the_owner_decisions_and_the_audit_gate(the_next1_manifest: dict) -> tuple[list[str], list[str]]:
    """Verify the owner's decisions and the audit's integrity gate.

    **THE AUDIT GATE IS CHECKED BECAUSE A GATE THAT CAN BE SOFTENED BY A LATER
    EDIT IS NOT A GATE.** The protocol must carry the suspension rule, the
    "never absorbed into statistical variation" rule, the A8 acceptance
    criterion, and the owner's decision on D1; and the manifest must record D1
    as decided and D8 as still open pending independent approval.
    """
    the_failures: list[str] = []
    the_notes: list[str] = []
    the_text = PROTOCOL.read_text(encoding="utf-8")
    for the_marker, the_message in (
            ("SUSPENDS THE AFFECTED EXECUTION",
             "the protocol no longer requires an audit mismatch to suspend the affected execution"),
            ("ABSORBED INTO",
             "the protocol no longer forbids absorbing an audit mismatch into statistical variation"),
            ("STATISTICAL VARIATION",
             "the protocol no longer states that an audit mismatch is not a statistical term"),
            ("**A8**",
             "the protocol no longer carries the audit's acceptance criterion A8"),
            ("OWNER's DECISION: **336 UNITS**",
             "the protocol no longer records the owner's D1 decision of 336 units")):
        if the_marker not in the_text:
            the_failures.append(the_message)
    the_decisions = the_next1_manifest.get("the_open_decisions", {})
    if "DECIDED" not in str(the_decisions.get("the_D1_the_unit_count_and_its_cost", "")):
        the_failures.append("the manifest does not record D1 as decided")
    # **EVERY DECISION MUST BE RECORDED IN THE MANIFEST - **D8 AND D9 INCLUDED.
    # **THE SECOND COLD REVIEW FOUND THE MANIFEST OMITTED D9 ENTIRELY, WHILE
    # THE PROTOCOL AND THE CHECKLIST BOTH LISTED IT OPEN; THE MANIFEST IS THE
    # ARTEFACT AN AUTHORIZATION WOULD BIND, SO A DECISION THE PROTOCOL CARRIES
    # AND THE MANIFEST DOES NOT IS A DECISION THE GATE WOULD NOT SEE.**
    the_decision_ids = the_decisions.get("the_ids", [])
    for the_decision in ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9"):
        if the_decision not in the_decision_ids:
            the_failures.append(
                f"the manifest's open-decision list does not contain {the_decision}; the protocol and the "
                f"checklist both carry it, and the manifest is what an authorization would bind")
    for the_decision in ("D8", "D9"):
        if not any(the_key.startswith(f"the_{the_decision}") for the_key in the_decisions):
            the_failures.append(f"the manifest does not record {the_decision}'s status")
    if "OPEN" not in str(the_decisions.get("the_D8_the_substrate_pinning", "")):
        the_failures.append(
            "the manifest does not record D8 as open pending independent approval - a mechanically implemented D8 is "
            "not an independently approved D8")
    return the_failures, the_notes


def verify_d8_pinning(the_next1_manifest: dict) -> tuple[list[str], list[str]]:
    """Verify the five properties D8 requires.

    **THE PIN IS READ FROM THE **NEXT-1 MANIFEST**, NOT FROM THE CLOSED
    SiR-ICE PACKAGE.** THE CLOSED PACKAGE IS READ ONLY FOR THE CONSISTENCY
    COMPARISON - WHETHER NEXT-1 PINS THE SAME COMMITS THE FROZEN EVIDENCE
    BINDS - AND FOR ITS OWN BINDING VERIFICATION.

    1. **The manifest identifies the exact pinned substrate commit.**
    2. **The execution process resolves imports from that pinned worktree.**
    3. **No live external path can silently override the pinned implementation.**
    4. **The actual loaded implementation is recorded.**
    5. **A mismatch causes a hard execution failure.**
    """
    the_failures: list[str] = []
    the_notes: list[str] = []
    the_pins = the_next1_manifest.get("the_pinned_substrate")
    if not isinstance(the_pins, dict) or not the_pins:
        the_failures.append("the manifest does not pin the substrates (the_pinned_substrate is absent)")
        return the_failures, the_notes
    the_closed = json.loads(
        (SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json")
        .read_text(encoding="utf-8")).get("the_external_repositories", {})
    for the_name in ("ICARUS", "ALS"):
        the_block = the_pins.get(the_name)
        if not isinstance(the_block, dict):
            the_failures.append(f"the manifest does not pin the {the_name} substrate")
            continue
        for the_key in ("the_repository", "the_commit", "the_root", "the_files", "the_modules"):
            if not the_block.get(the_key):
                the_failures.append(f"the manifest's {the_name} pin is missing {the_key}")
        the_commit = str(the_block.get("the_commit", ""))
        if not re.fullmatch(r"[0-9a-f]{40}", the_commit):
            the_failures.append(f"the manifest's {the_name} pin does not name a commit: {the_commit!r}")
            continue
        the_closed_commit = str(the_closed.get(the_name, {}).get("the_commit", ""))
        if the_closed_commit and the_closed_commit != the_commit:
            the_notes.append(
                f"NOTE: the {the_name} pin ({the_commit[:12]}) differs from the commit the closed package binds "
                f"({the_closed_commit[:12]}), so the equivalence proof must be re-run against the pinned tree")
        # **THE BLOB DIGESTS MUST RE-DERIVE FROM THE REPOSITORY.**
        the_repo = Path(str(the_block.get("the_repository", "")))
        for the_relative, the_expected in sorted(dict(the_block.get("the_files", {})).items()):
            the_blob = subprocess.run(["git", "-C", str(the_repo), "show", f"{the_commit}:{the_relative}"],
                                      capture_output=True).stdout
            if not the_blob:
                the_failures.append(
                    f"the pinned {the_name} file does not exist at the pinned commit: {the_relative}")
            elif hashlib.sha256(the_blob).hexdigest() != the_expected:
                the_failures.append(
                    f"the pinned {the_name} file's blob digest does not re-derive: {the_relative}")
    # **THE COEXISTENCE (the independent review's Option C with MOD-A..G):
    # THE DECLARED COEXISTING TOPS AND THEIR COMPENSATING BINDINGS MUST
    # RE-DERIVE, AND EVERY BOUND COEXISTING FILE MUST ALSO BE A MANIFEST
    # INPUT - so the gate re-hashes it against its blob at the inputs commit
    # (MOD-B: a digest check, not a presence check), and an uncovered loaded
    # coexisting module fails closed at every verification (MOD-C).**
    for the_name in ("ICARUS", "ALS"):
        the_block = the_pins.get(the_name)
        if not isinstance(the_block, dict):
            continue
        the_tops = the_block.get("the_coexisting_tops") or []
        the_bindings = dict(the_block.get("the_coexisting_bindings") or {})
        if bool(the_tops) != bool(the_bindings):
            the_failures.append(
                f"the {the_name} pin declares coexisting tops without a compensating binding (or vice versa)")
        for the_module, the_expected in sorted(the_bindings.items()):
            the_relative = "/".join(the_module.split("."))
            the_candidate = None
            for the_suffix in (".py", "/__init__.py"):
                the_test = the_relative + the_suffix
                if (SIR / the_test).exists():
                    the_candidate = the_test
                    break
            if the_candidate is None:
                the_failures.append(
                    f"the {the_name} pin's coexisting binding names a module that does not resolve to a "
                    f"file under the SIR tree: {the_module}")
                continue
            the_actual = hashlib.sha256(
                (SIR / the_candidate).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            if the_actual != the_expected:
                the_failures.append(
                    f"the {the_name} pin's coexisting binding does not re-derive (the file changed, or the "
                    f"binding is stale): {the_module}")
            if the_candidate not in the_next1_manifest.get("the_inputs", {}):
                the_failures.append(
                    f"a bound coexisting module is NOT a manifest input, so the gate cannot digest it: "
                    f"{the_candidate}")
    # **PROPERTY 2: **THE FROZEN BOUND FILES ARE **NOT EDITED** TO CARRY THE
    # PIN - **THE RUNNER PASSES THE PINNED ROOT TO THEM**, BECAUSE THEY ARE
    # ALREADY PARAMETERISABLE.
    for the_relative, the_marker in D8_FROZEN_LOADERS:
        the_path = SIR / the_relative
        if not the_path.exists():
            the_failures.append(f"the frozen loader is missing: {the_relative}")
            continue
        the_text = the_path.read_text(encoding="utf-8", errors="replace")
        if the_marker not in the_text:
            the_failures.append(
                f"the frozen loader no longer exposes the parameterisation the pin is applied through: "
                f"{the_relative} ({the_marker!r})")
    # **PROPERTY 2 AND 3: **THE EXECUTION PATH RESOLVES FROM THE ENVIRONMENT.
    for the_relative, the_variable in D8_ENVIRONMENT_RESOLUTION:
        the_path = SIR / the_relative
        if not the_path.exists():
            the_failures.append(f"the execution-path file is missing: {the_relative}")
            continue
        the_text = the_path.read_text(encoding="utf-8", errors="replace")
        if the_variable not in the_text:
            the_failures.append(
                f"the execution path does not resolve its substrate root from {the_variable}: {the_relative}")
    # **PROPERTY 4 AND 5: **THE IDENTITY RECORDS THE PIN AND FAILS CLOSED.
    the_identity = (SIR / "prototypes" / "sir_next1_execution_identity.py")
    if not the_identity.exists():
        the_failures.append("the execution-identity module is missing, so the pin cannot be bound to the identity")
    else:
        the_text = the_identity.read_text(encoding="utf-8", errors="replace")
        # **THE MARKERS ARE MATCHED AGAINST A **WHITESPACE-NORMALISED** COPY OF
        # **THE SOURCE, **BECAUSE A MARKER THAT SPANS A LINE BREAK IS NOT
        # **ABSENT — IT IS WRAPPED — **AND A CHECK THAT FAILS ON FORMATTING IS
        # **A FRAGILE CHECK. **THE FIRST VERSION OF THIS CHECK REPORTED A
        # **MISSING REFUSAL THAT WAS PRESENT, MERELY WRAPPED.**
        the_text_flat = " ".join(the_text.split())
        for the_marker, the_message in (
                ("the_pinned_substrate", "the identity record does not carry the pinned substrate"),
                ("the pinned substrate could not be shown to be",
                 "the identity does not fail closed on a pin mismatch"),
                ("the_pin", "the identity resolver does not accept a pin")):
            if the_marker not in the_text_flat:
                the_failures.append(the_message)
    the_pinning = SIR / "prototypes" / "sir_next1_substrate_pinning.py"
    if not the_pinning.exists():
        the_failures.append("the pinned-substrate module is missing")
    else:
        the_text = the_pinning.read_text(encoding="utf-8", errors="replace")
        for the_marker, the_message in (
                ("purge_substrate_modules", "the pin guard does not purge already-imported substrate modules"),
                ("OUTSIDE the pinned", "the pin guard does not check the loaded module's origin"),
                ("does not match the pinned commit's blob", "the pin guard does not check the loaded file's digest")):
            if the_marker not in the_text:
                the_failures.append(the_message)
    # **THE COVERAGE D8 REQUIRES: **THE EIGHT AFFECTED MODULES.
    the_coverage_failures, the_coverage_notes = verify_affected_module_coverage()
    the_failures.extend(the_coverage_failures)
    the_notes.extend(the_coverage_notes)
    return the_failures, the_notes


def verify_external_bindings_by_reconstruction(package: dict) -> list[str]:
    """Verify the external substrate bindings by **reconstruction**, not by the live tree.

    **THE FINDING THIS ENCODES.** The two external repositories are bound in
    **different forms**, and the difference matters:

    * the **ALS** bindings are over the **blob bytes** at the recorded commit -
      platform-independent;
    * the **Icarus** bindings are over the **checked-out (CRLF) bytes** at the
      recorded commit, because that repository's policy is `core.autocrlf=true` -
      platform-dependent, and reproducible only by a checkout under the same
      policy.

    And the Icarus repository has since **advanced to the ICARUS-ARC programme**,
    so its live files no longer match the frozen bindings.

    **So the honest check is reconstructibility: does the pinned commit
    reproduce every bound digest, in either form?** If it does, the substrate
    state is recoverable and the frozen evidence stands. **A binding that
    reproduces in neither form is a real failure and is reported as one.** The
    mixed binding form is reported as an explicit note, because NEXT-1's package
    must bind both substrates in one platform-independent form (decision D8).
    """
    the_findings: list[str] = []
    the_commits = {the_name: the_record["commit"]
                   for the_name, the_record in package.get("the_external_repositories", {}).items()}
    the_forms: dict[str, dict[str, int]] = {}
    for the_prefix, the_repo in EXTERNAL_REPOS.items():
        the_relative = [rel for rel in package["bindings_resolved"] if rel.startswith(f"{the_prefix}/")]
        if not the_relative:
            continue
        the_commit = the_commits.get(the_prefix)
        if not the_commit:
            the_findings.append(f"the {the_prefix} bindings have no recorded commit")
            continue
        the_forms[the_prefix] = {"blob": 0, "checkout": 0}
        the_live_drift = []
        for the_relative_path in the_relative:
            the_file = the_repo / the_relative_path.split("/", 1)[1]
            if not the_file.exists() or sha256(the_file) != package["bindings_resolved"][the_relative_path]:
                the_live_drift.append(the_relative_path)
            the_inner = the_relative_path.split("/", 1)[1]
            the_blob = subprocess.run(["git", "-C", str(the_repo), "show", f"{the_commit}:{the_inner}"],
                                      capture_output=True).stdout
            if not the_blob:
                the_findings.append(
                    f"the {the_prefix} bound file is absent at the pinned commit: {the_relative_path}")
                continue
            if sha256_bytes(the_blob) == package["bindings_resolved"][the_relative_path]:
                the_forms[the_prefix]["blob"] += 1
                continue
            the_checkout = the_blob.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if sha256_bytes(the_checkout) == package["bindings_resolved"][the_relative_path]:
                the_forms[the_prefix]["checkout"] += 1
                continue
            the_findings.append(
                f"the {the_prefix} bound file reproduces in NEITHER form at the pinned commit "
                f"{the_commit}: {the_relative_path}")
        if the_live_drift:
            the_findings.append(
                f"NOTE: the {the_prefix} LIVE TREE has drifted from the frozen bindings for "
                f"{len(the_live_drift)} file(s) ({', '.join(the_live_drift)}) - the repository has moved on since the "
                "package was frozen; the bindings are satisfied by the pinned commit, not by the live tree")
    the_forms_summary = ", ".join(
        f"the {the_prefix}: {the_counts['blob']} by blob bytes and {the_counts['checkout']} by checkout bytes"
        for the_prefix, the_counts in sorted(the_forms.items()))
    if len({tuple(sorted(the_counts.items())) for the_counts in the_forms.values()}) > 1:
        the_findings.append(
            f"NOTE: the two external repositories are bound in DIFFERENT FORMS ({the_forms_summary}) - the binding form is "
            "platform-dependent for at least one of them, and NEXT-1 must bind both in one platform-independent form")
    return the_findings


def verify_the_execution_wiring_and_the_operational_criteria(the_failures: list[str]) -> None:
    """**VERIFY THE TECHNICAL REVIEW's IMPLEMENTATION REQUIREMENTS **AT THE
    SOURCE LEVEL**, AND THE OPERATIONAL D3/D5 CRITERIA IN THE PROTOCOL.

    **THE FINDING THIS ENFORCES.** **THE REVIEW NAMED THREE CRITICAL DEFECTS
    AND TWO MAJOR IMPLEMENTATION REQUIREMENTS, AND **A REQUIREMENT THAT IS NOT
    CHECKED IS A REQUIREMENT THAT CAN SILENTLY UNDO**. **SO THE VERIFIER NOW
    CHECKS THAT THE CORRECTIONS ARE PRESENT IN THE CODE THEY CLAIM TO BE IN —
    **NOT THAT A DOCUMENT SAYS THEY ARE.**
    """
    # **(A) THE RUNNER EXISTS AND IS WIRED AS THE REVIEW REQUIRED.**
    the_runner = SIR / "prototypes" / "sir_next1_runner.py"
    if not the_runner.exists():
        the_failures.append(
            "the NEXT-1 runner does not exist, so I1's execution-path pin wiring cannot be enforced")
        return
    the_runner_text = the_runner.read_text(encoding="utf-8", errors="replace")
    for the_marker, the_message in (
            ("pinned_substrate_from_manifest",
             "the runner does not read the substrate pins from the manifest"),
            ("prepare_pinned_worktree",
             "the runner does not create or verify the exact pinned worktrees"),
            ("purge_substrate_modules",
             "the runner does not purge the previously imported substrate modules"),
            ("pinned_loader_kwargs",
             "the runner does not pass the pinned roots to the parameterisable substrate loaders"),
            ("verify_before_dispatch",
             "the runner does not verify the loaded modules before the dispatch"),
            ("anchor_unit",
             "the runner does not anchor the unit in the ledger at creation"),
            ("finalise",
             "the runner does not gate the finalisation on the post-execution verification")):
        if the_marker not in the_runner_text:
            the_failures.append(f"the NEXT-1 runner: {the_message}")
    # **(B) THE LEDGER MODULE EXISTS AND ANCHORS THE TWO DIGESTS.**
    the_ledger_module = SIR / "prototypes" / "sir_next1_run_ledger.py"
    if not the_ledger_module.exists():
        the_failures.append(
            "the NEXT-1 run-ledger module does not exist, so I2's anchoring at creation cannot be enforced")
    else:
        the_ledger_text = the_ledger_module.read_text(encoding="utf-8", errors="replace")
        for the_marker, the_message in (
                ("the_identity_digest", "the ledger anchor does not carry the identity-record digest"),
                ("the_receipt_digest", "the ledger anchor does not carry the receipt digest"),
                ("append_entry", "the ledger anchor does not use the hash-chained append"),
                ("verify_chain", "the ledger anchor does not verify the chain before appending")):
            if the_marker not in the_ledger_text:
                the_failures.append(f"the NEXT-1 run ledger: {the_message}")
    # **(C) THE IDENTIFIER REFUSES A CALLER-ASSERTED VERDICT, AND THE
    # **VERIFICATION IS A GATE IN FRONT OF THE DISPATCH.**
    the_identity_text = (SIR / "prototypes" / "sir_next1_execution_identity.py").read_text(
        encoding="utf-8", errors="replace")
    # **THE SOURCE-MARKER CHECKS ARE **WHITESPACE-INSENSITIVE**. **A MARKER THAT
    # SPANS A SOURCE LINE BREAK IS NOT ABSENT — IT IS WRAPPED — **AND A CHECK
    # THAT FAILS ON FORMATTING IS A FRAGILE CHECK. **THIS IS THE LESSON FROM THE
    # **FIRST VERSION OF THIS FUNCTION, WHICH REPORTED A MISSING REFUSAL
    # **BECAUSE THE STRING IT LOOKED FOR WAS SPLIT ACROSS TWO LINES.**
    the_identity_flat = " ".join(the_identity_text.split())
    # **THE OLD VERDICT-SNIPPING PATTERN MUST BE **GONE** FROM THE RESOLVER —
    # **AND IT IS CHECKED AS AN **ABSENCE**, WITH THE CORRECT WORDING. **AND THE
    # **POSITIVE** PROOF — **THAT A FABRICATED VERDICT IS REFUSED** — IS
    # **EXECUTED** IN `verify_the_identity_schema`, **BECAUSE A MESSAGE SPLIT
    # ACROSS TWO STRING LITERALS CANNOT BE MATCHED IN THE SOURCE, **AND A CHECK
    # THAT FAILS ON FORMATTING IS A FRAGILE CHECK.**
    if 'the_verdict") != "PINNED"' in the_identity_flat:
        the_failures.append(
            "the identity resolver STILL reads a caller-asserted verdict, so the fabricated-verdict "
            "bypass may be open again")
    if "assert_verification_is_current" not in the_identity_flat:
        the_failures.append(
            "the identity resolver does not re-perform the pin verification, so forged evidence would pass")
    the_pinning_text = (SIR / "prototypes" / "sir_next1_substrate_pinning.py").read_text(
        encoding="utf-8", errors="replace")
    the_pinning_flat = " ".join(the_pinning_text.split())
    for the_marker, the_message in (
            ("def verify_before_dispatch", "the pin has no pre-dispatch verification"),
            ("def dispatch", "the pin has no dispatch guard"),
            ("def finalise", "the pin has no finalisation guard"),
            ("SEAL_VALUE", "the pin's verification evidence is not sealed"),
            ("make_temporary_pinned_substrate",
             "the pinning module has no genuine temporary-substrate fixture, so the verifier would have to "
             "prove the pin with a synthetic one again")):
        if the_marker not in the_pinning_flat:
            the_failures.append(f"the substrate pinning: {the_message}")
    # **(D) THE SCHEMA REQUIRES THE PIN AND DOES NOT ALLOW IT TO BE NULL.**
    the_schema = json.loads(
        (SIR / "docs" / "sir_next1" / "NEXT1_EXECUTION_IDENTITY.schema.json").read_text(encoding="utf-8"))
    if "the_pinned_substrate" not in the_schema.get("required", []):
        the_failures.append("the bound identity schema does not require the pinned substrate")
    if the_schema["properties"]["the_pinned_substrate"].get("type") != "object":
        the_failures.append("the bound identity schema still permits a null pinned substrate")
    # **(E) D3's AND D5's CRITERIA ARE OPERATIONAL, NOT QUALITATIVE.**
    the_protocol_text = PROTOCOL.read_text(encoding="utf-8")
    for the_marker, the_message in (
            ("MAXIMUM ABSOLUTE DEVIATION", "D3's acceptance criterion is not an exact statistic"),
            ("PERMITTED DEVIATION IS **ZERO**", "D3's permitted deviation is not stated"),
            ("DISTINCT DRIVE VALUES", "D5's acceptance criterion is not an exact statistic"),
            ("BEFORE THE FIRST DISPATCH", "D3's and D5's tests are not specified as pre-execution tests"),
            ("**BLOCKED, NOT DEGRADED**", "D3's and D5's fail-closed behaviour is not specified")):
        if the_marker not in the_protocol_text:
            the_failures.append(f"the protocol: {the_message}")
    if "shows no predictive structure" in the_protocol_text:
        the_failures.append(
            "the protocol still contains the qualitative phrase 'shows no predictive structure', which names "
            "no test, no table and no tolerance")


def main() -> int:
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    # 1. THE MANIFEST.
    check(MANIFEST.exists(), "the NEXT-1 manifest does not exist")
    if not MANIFEST.exists():
        print("FAIL: the NEXT-1 manifest does not exist")
        return 1
    the_manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    check("ungranted" in MANIFEST.parts, "the manifest is not under authorization/ungranted/")
    check("NO EXECUTION AUTHORITY" in the_manifest["the_status"], "the manifest does not declare its lack of authority")
    check("AUTHORIZES NOTHING" in the_manifest["the_authorization_kind"],
          "the manifest does not state that it authorizes nothing")

    # 1a. THE DOCUMENTS MUST AGREE ON THE ARITHMETIC. **ADDED AFTER THE SECOND
    # COLD REVIEW FOUND RESIDUAL SUPERSEDED COUNTS THAT NO CHECK CAUGHT.**
    verify_the_counts_agree_across_the_documents(failures)

    # 2. THE INPUT DIGESTS — **AND **THIS IS **THE CHECKOUT-INDEPENDENT FORM**
    # **THE INDEPENDENT REVIEW's FINDING 1 REQUIRED.**
    #
    # **THE REVIEWER's REQUIREMENT: "**USE GIT BLOB IDENTITIES FOR
    # REPOSITORY-BOUND INPUTS [...]. **A CLEAN CHECKOUT SHOULD PRODUCE **THE SAME
    # VERIFICATION RESULT** WITHOUT RELYING ON **THE ORIGINAL WORKING TREE.**"**
    #
    # **SO **THE AUTHORITY IS **THE BLOB**, **AND **THE COMPARISON IS **THE
    # NORMALISED FORM** OF BOTH SIDES: **THE MATERIALISED FILE's NORMALISED
    # DIGEST AGAINST **THE BLOB's NORMALISED DIGEST.**** **THE PREVIOUS CHECK
    # COMPARED **THE RAW WORKING-TREE BYTES** AGAINST **THE RAW DIGEST OF **THE
    # TREE THE MANIFEST WAS BUILT IN**, **WHICH **FAILED IN EVERY CHECKOUT THAT
    # APPLIED A LINE-ENDING POLICY** — **27 OF THE 28 FRESH-CHECKOUT FAILURES.**
    #
    # **THE RAW WORKING-TREE FORM IS STILL RECORDED **AND **STILL CHECKED
    # **WHERE IT IS AUTHORITATIVE** (A FILE WITH NO BLOB FORM), **BUT IT IS **NOT
    # **THE AUTHORITY** FOR A COMMITTED INPUT.
    for the_relative, the_record in the_manifest["the_inputs"].items():
        the_path = SIR / the_relative
        check(the_path.exists(), f"a bound input is missing: {the_relative}")
        the_expected_blob = the_record.get("the_blob_sha256")
        if the_expected_blob:
            # **THE BLOB IS FETCHED **ONCE**, **AND **IT IS THE AUTHORITY.**
            the_blob = subprocess.run(
                ["git", "-C", str(SIR), "show",
                 f"{the_manifest['the_commit_containing_the_inputs']}:{the_relative}"],
                capture_output=True).stdout
            if not the_blob:
                failures.append(f"a bound input is not in the inputs commit: {the_relative}")
            else:
                check(hashlib.sha256(the_blob).hexdigest() == the_expected_blob,
                      f"a bound input's blob at the inputs commit does not match its recorded blob digest: "
                      f"{the_relative}")
                # **AND **THE MATERIALISED FILE **MUST MATCH **THE BLOB's CONTENT,
                # **COMPARED IN **THE NORMALISED FORM** — **SO **THE CHECKOUT's
                # **LINE-ENDING POLICY CANNOT **CHANGE THE VERDICT.**
                if the_path.exists():
                    check(normalised_bytes(the_path.read_bytes()) == normalised_bytes(the_blob),
                          f"a bound input does not match the blob at the inputs commit: {the_relative}")
        elif the_path.exists():
            # **A FILE WITH NO BLOB FORM **HAS NO COMMITED IDENTITY, **SO **THE
            # WORKING-TREE FORM **IS **THE AUTHORITY **FOR IT.**
            check(sha256(the_path) == the_record["the_sha256"],
                  f"a bound input changed since the manifest was built: {the_relative}")

    # 3. THE PROTOCOL DIGEST.
    check(the_manifest["the_protocol_digest"] == sha256(PROTOCOL),
          "the manifest's protocol digest does not match the preregistration on disk")

    # 4. THE COMMIT.
    the_inputs = list(the_manifest["the_inputs"].keys())
    the_live_commit = git("log", "-1", "--format=%H", "--", *the_inputs)
    check(the_manifest["the_inputs_are_committed"] is True,
          "the manifest records that some inputs are uncommitted")
    check(the_manifest["the_commit_containing_the_inputs"] == the_live_commit,
          "the manifest's commit does not match the commit that contains its inputs")

    # 5. THE PREREGISTRATION'S COMPLETENESS.
    the_protocol = PROTOCOL.read_text(encoding="utf-8")
    for the_item in ("NOT AUTHORIZED FOR EXECUTION",
                     "## 2. Requirements F1–F7, with acceptance criteria",
                     "## 3. Hypotheses, with falsifiers",
                     "## 5. Design",
                     "## 6. F7 instrumentation design",
                     "## 7. Sample size, seed allocation, randomization and counterbalancing",
                     "## 8. Evidence and artefact schema",
                     "## 9. Statistical analysis plan",
                     "## 10. Acceptance, rejection, exclusion and incident handling",
                     "## 11. Negative, inconclusive and failed-result handling",
                     "## 12. Reproducibility requirements",
                     "## 13. What NEXT-1 cannot establish",
                     "## 14. The execution gate",
                     "## 15. Source register and traceability"):
        check(the_item in the_protocol, f"the preregistration is missing a required section: {the_item}")
    for the_decision in ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9"):
        check(the_decision in the_protocol, f"the protocol does not carry decision {the_decision}")
    for the_requirement in ("F1", "F2", "F3", "F4", "F5", "F6", "F7"):
        check(f"### {the_requirement} —" in the_protocol, f"the preregistration is missing requirement {the_requirement}")
        check(the_requirement in the_manifest["the_requirements"]["the_ids"],
              f"the manifest does not list requirement {the_requirement}")
    for the_item in ("Acceptance criterion", "Fail-closed behaviour", "Evidence artefact"):
        check(the_protocol.count(the_item) >= 7,
              f"the preregistration does not give every requirement an {the_item.lower()}")
    for the_item in ("Attribution supported", "Attribution not supported (negative)", "Control non-compliance",
                     "Inconclusive", "Instrument incident", "Capacity rule missed"):
        check(the_item in the_protocol, f"the decision table is missing an outcome: {the_item}")
    for the_decision in ("D1", "D2", "D3", "D4", "D5", "D6", "D7"):
        check(the_decision in the_protocol, f"the preregistration does not list the open decision {the_decision}")
    for the_artifact in ("NEXT1_EXECUTION_IDENTITY.schema.json", "NEXT1_UNIT_ENVELOPE.schema.json",
                          "NEXT1_COST_ESTIMATE.json"):
        check(the_artifact in the_protocol, f"the preregistration does not reference {the_artifact}")

    # 6. THE SCHEMAS.
    for the_schema in ("docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json",
                       "docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json"):
        the_path = SIR / the_schema
        check(the_path.exists(), f"a schema is missing: {the_schema}")
        if the_path.exists():
            try:
                json.loads(the_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as the_error:
                failures.append(f"the schema does not parse: {the_schema} ({the_error})")
    the_identity_schema = json.loads(
        (SIR / "docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json").read_text(encoding="utf-8"))
    the_probe = {
        "the_backend_id": "icarus_reference",
        "the_implementation_version": "reference-2026-12-11",
        "the_implementation_commit": "a" * 40,
        "the_implementation_digest": "b" * 64,
        "the_probe_source_digest": "b" * 64,
        "the_dispatch_count": 3,
        "the_last_dispatch_digest": "c" * 64,
        "the_participating_modules": ["ICARUS/fly/api.py"],
    }
    # **THE PIN IS **GENUINE** HERE TOO — **A REAL TEMPORARY GIT REPOSITORY, A
    # REAL PINNED WORKTREE, A REAL IMPORTED MODULE AND THE REAL VERIFICATION
    # OPERATION. **THE PREVIOUS VERSION OF THIS CHECK BUILT A **SYNTHETIC** PIN
    # RECORD AND SUPPLIED A **FABRICATED** `PINNED` VERDICT, **WHICH WAS THE
    # SECOND PLACE THE FABRICATED-VERDICT BYPASS WAS EXERCISED.**
    the_pinning_spec = importlib.util.spec_from_file_location(
        "sir_next1_pinning_for_the_main_check", SIR / "prototypes" / "sir_next1_substrate_pinning.py")
    assert the_pinning_spec is not None and the_pinning_spec.loader is not None
    the_pinning = importlib.util.module_from_spec(the_pinning_spec)
    sys.modules[the_pinning_spec.name] = the_pinning
    the_pinning_spec.loader.exec_module(the_pinning)
    the_main_pin, the_main_worktree = the_pinning.make_temporary_pinned_substrate(
        the_package_name="the_verifier_main_package",
        the_module_name="the_verifier_main_module")
    try:
        the_main_evidence = the_pinning.verify_pinned_substrate(the_main_pin)
        the_pin_body = the_pinning.pin_record(
            the_main_pin, the_pinning.verify_pinned_modules(the_main_pin))
        the_record = identity_mod.resolve_execution_identity(
            backend_probe=lambda: the_probe,
            intended_backend_id="icarus_reference",
            config_digest="d" * 64,
            receipt_digest="e" * 64,
            equivalence_contract=identity_mod.E1_EXACT_BITWISE,
            recorded_at_utc="2026-12-11T00:00:00Z",
            the_pin=the_pin_body,
            the_pin_verification=the_main_evidence)
    finally:
        for the_name in ("the_verifier_main_package.the_verifier_main_module",
                         "the_verifier_main_package"):
            sys.modules.pop(the_name, None)
        subprocess.run(["git", "-C", str(the_main_pin.the_repository), "worktree",
                        "remove", "--force", str(the_main_worktree)], capture_output=True)
    the_body = the_record.as_record()
    for the_key in the_identity_schema["required"]:
        check(the_key in the_body, f"the identity record lacks the schema's required key {the_key}")
    for the_key in the_identity_schema["properties"]:
        check(the_key in the_body, f"the identity record lacks the schema's property {the_key}")
    # **AND THE RECORD MUST VALIDATE AGAINST THE SCHEMA, WHICH IS NOT THE SAME
    # THING AS HAVING THE KEYS.** THE COLD REVIEW FOUND THAT THE MODULE EMITTED
    # `the_pinned_substrate` - WHICH THE SCHEMA FORBADE - WHILE THIS CHECK
    # PASSED, BECAUSE IT ONLY LOOKED FOR KEY PRESENCE. **THE FULL VALIDATION IS
    # PERFORMED BY verify_the_identity_schema() ABOVE, AGAINST A REAL PRODUCED
    # RECORD.**

    # 7. THE INSTRUMENTATION HAS TEETH.
    the_verdict = identity_mod.verify_execution_identity(the_record)
    check(the_verdict["the_pass"] is True, f"a well-formed identity record was rejected: {the_verdict['the_failures']}")
    the_tampered = dict(the_body)
    the_tampered["the_backend_id"] = "icarus_compiled"
    the_verdict = identity_mod.verify_execution_identity(the_tampered)
    check(the_verdict["the_pass"] is False, "a tampered identity record was accepted")
    try:
        identity_mod.resolve_execution_identity(
            backend_probe=lambda: dict(the_probe, the_dispatch_count=0),
            config_digest="d" * 64, receipt_digest="e" * 64,
            the_pin=the_pin_body, the_pin_verification={"the_verdict": "PINNED"})
        failures.append("a probe that reports no dispatch did not fail closed")
    except identity_mod.IdentityEstablishmentError:
        pass

    # 8. **NOTHING HAS BEEN EXECUTED.**
    the_next1_units = list(SIR.glob("results/sir_next1_runs/**/cell_run.json")) if NEXT1_RESULT_ROOT.exists() else []
    check(not the_next1_units, f"NEXT-1 execution artefacts exist: {len(the_next1_units)}")
    check(not NEXT1_RESULT_ROOT.exists() or not any(NEXT1_RESULT_ROOT.rglob("*")),
          "the NEXT-1 result root is not empty")
    the_next1_grants = [p for p in (SIR / "authorization").glob("*next1*grant*.json")]
    check(not the_next1_grants, f"NEXT-1 grant files exist: {[p.name for p in the_next1_grants]}")
    the_ungranted = sorted(p.name for p in (SIR / "authorization/ungranted").glob("*next1*"))
    check(the_ungranted == ["sir_next1_preregistration_manifest.json"],
          f"unexpected NEXT-1 artefacts under authorization/ungranted: {the_ungranted}")

    # 9. **THE HISTORICAL BOUNDARY IS PRESERVED - NOT RETROFITTED.**
    #
    # **THE INDEPENDENT REVIEW's FINDING 1 / I9: "**THE HISTORICAL INVENTORY IS
    # A SEPARATE PROBLEM. A VERIFIER THAT EXPECTS 240 HISTORICAL ARTEFACTS ON
    # DISK CANNOT ESTABLISH THAT HISTORICAL SCOPE FROM A FRESH CHECKOUT IF THOSE
    # ARTEFACTS ARE NOT TRACKED OR REPRESENTED BY A SEPARATELY BOUND INVENTORY.
    # [...] **REQUIRED CORRECTION:** [...] **A TRACKED, DIGEST-BOUND HISTORICAL
    # INVENTORY** FOR THE 240 SiR-ICE ARTEFACTS.****
    #
    # **SO: **THE INVENTORY **IS **THE TRACKED REPRESENTATION** (THE ARTEFACTS
    # THEMSELVES **CANNOT** BE TRACKED — `.gitignore` EXCLUDES `results/*`), **AND
    # **THE VERIFIER CHECKS **THE INVENTORY** — **ITS OWN INTEGRITY, **ITS COUNT,
    # **ITS AGGREGATE, **AND, **WHEN THE ARTEFACTS ARE PRESENT, **THE ARTEFACTS'
    # OWN DIGESTS AGAINST IT.**
    the_inventory_path = SIR / "inventories/sir_ice_historical_inventory.json"
    check(the_inventory_path.exists(),
          "the tracked historical inventory does not exist: inventories/sir_ice_historical_inventory.json")
    if the_inventory_path.exists():
        # **THE INVENTORY's DIGEST IS COMPARED **IN THE NORMALISED FORM** — **THE
        # THIRD INSTANCE OF **THE SAME DEFECT** (A RAW WORKING-TREE DIGEST AS THE
        # AUTHORITY), **AND THE INVENTORY IS **A TEXT FILE**, **SO **A CHECKOUT
        # THAT APPLIED A LINE-ENDING POLICY **MATERIALISED **A DIFFERENT BYTE
        # FORM.****
        the_inventory_digest = hashlib.sha256(
            normalised_bytes(the_inventory_path.read_bytes())).hexdigest()
        the_bound_inventory = the_manifest.get("the_historical_inventory", {})
        check(the_inventory_digest == the_bound_inventory.get("the_normalised_sha256"),
              "the tracked historical inventory does not match the digest the manifest binds")
        the_inventory = json.loads(the_inventory_path.read_text(encoding="utf-8"))
        check(the_inventory.get("the_unit_count") == 240,
              f"the tracked historical inventory holds {the_inventory.get('the_unit_count')} units, not 240")
        # **AND **THE AGGREGATE, **RECOMPUTED FROM **THE INVENTORY ITSELF.**
        the_aggregate = hashlib.sha256()
        for the_record in the_inventory.get("the_artefacts", []):
            the_aggregate.update(the_record["the_relative_path"].encode("utf-8"))
            the_aggregate.update(b"\0")
            the_aggregate.update(the_record["the_sha256"].encode("ascii"))
            the_aggregate.update(b"\n")
        check(the_aggregate.hexdigest() == the_inventory.get("the_aggregate_sha256"),
              "the historical inventory's aggregate digest does not match a recomputation from its own inventory")
        # **AND **THE RETROFITMENT BOUNDARY, **FROM **THE INVENTORY.
        check(not the_inventory.get("the_artefacts_carrying_a_backend_execution_identity"),
              f"backend identity appears to have been retrofitted into "
              f"{len(the_inventory.get('the_artefacts_carrying_a_backend_execution_identity', []))} "
              f"historical artefacts")
        # **AND **WHEN THE ARTEFACTS **ARE** PRESENT, **THEIR OWN DIGESTS ARE
        # **CHECKED AGAINST **THE INVENTORY — **SO **THE MAIN TREE STILL
        # **VERIFIES **THE ARTEFACTS THEMSELVES, **AND **A FRESH CHECKOUT
        # **VERIFIES **THE INVENTORY.
        the_historical = list((SIR / "results/sir_ice_runs").rglob("cell_run.json"))
        if the_historical:
            check(len(the_historical) == the_inventory.get("the_unit_count"),
                  f"the SiR-ICE scope root holds {len(the_historical)} units, but the tracked inventory records "
                  f"{the_inventory.get('the_unit_count')}")
            the_by_path = {p.relative_to(SIR / "results/sir_ice_runs").as_posix(): p
                           for p in the_historical}
            for the_record in the_inventory.get("the_artefacts", []):
                the_artefact = the_by_path.get(the_record["the_relative_path"])
                if the_artefact is None:
                    failures.append(f"the historical artefact the inventory records is absent: "
                                    f"{the_record['the_relative_path']}")
                    continue
                if sha256(the_artefact) != the_record["the_sha256"]:
                    failures.append(f"the historical artefact does not match its inventory digest: "
                                    f"{the_record['the_relative_path']}")

    # 10. THE FROZEN EVIDENCE AND THE PACKAGE ARE UNTOUCHED.
    check(sha256(PACKAGE) == EXPECTED_PACKAGE, "the authorization package digest changed")
    check(sha256(NOVEMBER_PACKAGE) == EXPECTED_NOVEMBER_PACKAGE,
          "the November package (the historical SiR-ICE record) was modified")
    the_package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    for the_relative, the_expected in the_package["bindings_resolved"].items():
        if the_relative.startswith(("ALS/", "ICARUS/")):
            continue  # **THE EXTERNAL REPOS ARE VERIFIED BY RECONSTRUCTION BELOW.**
        the_path = SIR / the_relative
        check(the_path.exists(), f"a bound file is missing: {the_relative}")
        if not the_path.exists():
            continue
        # **THE BOUND FILE'S **BYTE FORM** MUST NOT DEPEND ON **THE CHECKOUT.
        # **THE PACKAGE RECORDS **ONE** DIGEST, **AND **THE MEASUREMENT SHOWS
        # **THAT IT IS **EITHER **THE LF FORM **OR** THE CRLF FORM **OF **THE
        # **SAME CONTENT** — **SO **THE CHECK ACCEPTS **THE FORMS **THAT
        # **REPRESENT **THE SAME CONTENT**, **EXACTLY AS **THE EXTERNAL
        # REPOS' CHECK ABOVE **DOES **FOR **THEIR **BLOBS.**
        the_materialised = the_path.read_bytes()
        the_blob = subprocess.run(["git", "-C", str(SIR), "show", f"HEAD:{the_relative}"],
                                  capture_output=True).stdout
        the_candidates = {
            "the materialised bytes": hashlib.sha256(the_materialised).hexdigest(),
            "the blob's bytes": hashlib.sha256(the_blob).hexdigest() if the_blob else "",
            "the blob's checkout bytes": hashlib.sha256(
                the_blob.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest() if the_blob else "",
        }
        check(the_expected in the_candidates.values(),
              f"a bound file changed: {the_relative}")
    # **THE SUBSTRATE COMPATIBILITY SCREEN: **THE PINNED TREE MUST DECLARE
    # **EVERY SYMBOL THE SiR CODE IMPORTS.
    the_execution_files: list[Path] = []
    for the_glob in EXECUTION_PATH_GLOBS:
        the_execution_files.extend(SIR.glob(the_glob))
    the_execution_requirements = collect_fly_requirements(SIR, the_execution_files)
    the_requirements = collect_fly_requirements(SIR)
    the_icarus = EXTERNAL_REPOS["ICARUS"]
    the_icarus_commit = the_package.get("the_external_repositories", {}).get("ICARUS", {}).get("commit")
    if the_icarus_commit:
        the_pinned_sources: dict[str, str] = {}
        the_live_sources: dict[str, str] = {}
        for the_module in the_requirements:
            the_inner = the_module.replace(".", "/") + ".py"
            the_blob = subprocess.run(["git", "-C", str(the_icarus), "show", f"{the_icarus_commit}:{the_inner}"],
                                      capture_output=True).stdout
            the_pinned_sources[the_module] = the_blob.decode("utf-8", errors="replace")
            the_live_file = the_icarus / the_inner
            the_live_sources[the_module] = (the_live_file.read_text(encoding="utf-8", errors="replace")
                                             if the_live_file.exists() else "")
        # **THE HARD TIER: **THE EXECUTION PATH.
        the_compat_failures, _ = screen_substrate_compatibility(
            the_execution_requirements, the_pinned_sources, the_live_sources,
            hard_modules=set(the_execution_requirements))
        for the_failure in the_compat_failures:
            failures.append(the_failure)
        # **THE INFORMATIONAL TIER: **THE WHOLE REPOSITORY.
        _, the_compat_notes = screen_substrate_compatibility(
            the_requirements, the_pinned_sources, the_live_sources, hard_modules=set())
        for the_note in the_compat_notes:
            print(the_note)
    # **D8: THE FIVE PINNING PROPERTIES, PLUS THE COVERAGE OF THE EIGHT
    # **MODULES THE EXTERNAL ADVANCE BROKE.
    verify_the_identity_schema(failures)
    verify_the_execution_wiring_and_the_operational_criteria(failures)
    the_decision_failures, _ = verify_the_owner_decisions_and_the_audit_gate(the_manifest)
    for the_failure in the_decision_failures:
        failures.append(the_failure)
    the_d8_failures, the_d8_notes = verify_d8_pinning(the_manifest)
    for the_failure in the_d8_failures:
        failures.append(the_failure)
    for the_note in the_d8_notes:
        print(the_note)
    the_external_findings = verify_external_bindings_by_reconstruction(the_package)
    for the_finding in the_external_findings:
        if the_finding.startswith("NOTE:"):
            print(the_finding)
        else:
            failures.append(the_finding)
    the_ledger = subprocess.run(
        [sys.executable, str(SIR / "scripts/sir_ice_execution_ledger.py"), "--verify"],
        capture_output=True, text=True, cwd=str(SIR))
    check(the_ledger.returncode == 0, f"the ledger does not verify: {(the_ledger.stdout or the_ledger.stderr)[:200]}")
    check("127" in (the_ledger.stdout or ""), "the ledger no longer holds 127 entries")

    if failures:
        print(f"FAIL: {len(failures)} check(s) failed")
        for the_failure in failures:
            print(f" - {the_failure}")
        return 1
    print("PASS: the NEXT-1 preregistration package verifies")
    print(f" - the protocol digest: {the_manifest['the_protocol_digest']}")
    print(f" - {len(the_manifest['the_inputs'])} bound inputs; the commit containing them: "
          f"{the_manifest['the_commit_containing_the_inputs']}")
    print(" - F1-F7 each carry an acceptance criterion, an evidence artefact and a fail-closed behaviour")
    print(" - the identity instrumentation accepts a well-attested record, rejects a tampered one, and fails closed")
    print(" - **NO NEXT-1 UNIT HAS BEEN EXECUTED, NO NEXT-1 GRANT EXISTS, AND THE HISTORICAL BACKEND LIMITATION STANDS**")
    print(f" - {len(the_package['bindings_resolved'])} bound files intact; the ledger verifies; the package digest is unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
