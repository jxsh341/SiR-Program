"""**SiR's INFRASTRUCTURE VERIFICATION — **ONE COMMAND, REPRODUCIBLE FROM A COLD
CHECKOUT.**

**WHY THIS EXISTS (2026-12-12):** **THE OWNER's REVIEW SAID: "**THE 30/30
INFRASTRUCTURE TESTS AND UNCHANGED PACKAGE DIGEST ARE ENCOURAGING, BUT I AM
TREATING THOSE AS **REPORTED RESULTS** RATHER THAN **INDEPENDENTLY REPRODUCED
VERIFICATION**."** **AND **THE CORRECT RESPONSE TO THAT IS **NOT** TO ASSERT
MORE — **IT IS TO MAKE THE RESULTS REPRODUCIBLE BY THE REVIEWER.**

**SO THIS SCRIPT DOES EVERYTHING THE REVIEWER WOULD OTHERWISE HAVE TO TAKE ON
TRUST:**

1. **RUNS THE INFRASTRUCTURE TEST SUITE** **AND REPORTS THE EXACT COUNT.**
2. **RE-DERIVES THE SUBSTRATE's READ CLOSURE **BY TRACING A REAL LOAD AND A
   REAL CUE-PRESENTATION AND ACQUISITION PATH** — **SO THE CLOSURE IS **NOT**
   DECLARED, **IT IS OBSERVED** — **AND IT COMPARES THE OBSERVATION AGAINST THE
   STORE's CONTENTS.**
3. **RE-PREPARES **AND** VERIFIES THE CONTENT-ADDRESSED STORE**, **REPORTING
   THE LOCATION's VERDICT** — **WHICH IS **NOT** ALLOWED TO OVERSTATE WHAT THE
   FILESYSTEM GUARANTEES.**
4. **RE-CHECKS THAT **THE FROZEN PACKAGE IS UNTOUCHED** — **THE BOUND INPUTS
   AGAINST THE REVIEWED TAG — **AND THAT THE PACKAGE VERIFIER STILL PASSES.**

**IT EXITS NON-ZERO ON ANY FAILURE, **AND **IT PRINTS **EVERY** NUMBER IT
CLAIMS, **SO **A REVIEWER CAN COMPARE THE OUTPUT RATHER THAN TRUST IT.**

**USAGE:**

```
python infrastructure/verify_infrastructure.py
```

**IT RUNS **NO EXPERIMENT, **LAUNCHES **NO** UNIT, **AND **MODIFIES **NOTHING**
IN THE PACKAGE UNDER REVIEW.**
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

_SIR = Path(__file__).resolve().parents[1]
if str(_SIR) not in sys.path:
    sys.path.insert(0, str(_SIR))

# **THE IMPORT IS **AFTER **THE PATH SET-UP, **BECAUSE **THE SCRIPT IS RUN AS
# `python infrastructure/verify_infrastructure.py`, **AND **THEN `sys.path[0]` IS
# **THE `infrastructure` DIRECTORY ITSELF**, **NOT **THE REPOSITORY ROOT.
from infrastructure.sir_data_identity import _the_aggregate_digest, raw_sha256  # noqa: E402

THE_STORE_ROOT = Path.home() / ".sir_next1_store"
THE_EXPECTED_CLOSURE = (
    "run-007/connectivity_matrix_signed.npz",
    "run-007/connectivity_nodes.npy",
    "wp6c_grn_seeds.json",
)


def _the_section(the_title: str) -> None:
    print()
    print("=" * 78)
    print(f"   {the_title}")
    print("=" * 78)


def _the_run_the_tests() -> tuple[bool, str]:
    print("   the suite: infrastructure/tests/")
    the_result = subprocess.run(
        [sys.executable, "-m", "pytest", "infrastructure/tests/", "-q"],
        cwd=str(_SIR), capture_output=True, text=True)
    the_tail = (the_result.stdout or "").strip().splitlines()[-3:]
    for the_line in the_tail:
        print(f"   {the_line}")
    return the_result.returncode == 0, (the_result.stdout or "")


def _the_derive_the_closure() -> tuple[bool, list[str], int]:
    """**RE-DERIVE THE CLOSURE **BY OBSERVING** A REAL LOAD **AND** A REAL
    CUE-PRESENTATION AND ACQUISITION PATH.****
    **THE OBSERVATION IS **NOT** A DECLARATION.**"""
    from infrastructure.sir_read_guard import record_read_closure

    the_manifest = json.loads(
        (_SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_body = the_manifest["the_pinned_substrate"]["ICARUS"]
    the_repo = Path(the_body["the_repository"])
    the_pinned = Path(the_body["the_root"])
    the_data_root = the_repo / "data/processed/neuprint_snapshots"
    # **THE DATA ROOT MUST BE **THE ONE THE PINNED SUBSTRATE ITSELF NAMES** —
    # **THE PINNED `fly/api.py` DEFINES `BASE` AS
    # `.../data/processed/neuprint_snapshots/run-007`, **SO **A MISSPELLING OF
    # **THE PARENT DIRECTORY **MUST **FAIL LOUDLY **HERE** RATHER THAN SILENTLY
    # READING THE WRONG PLACE. **THE MISSPELLING `neuprunt` WAS **IN THIS FILE**
    # AND **THE SCRIPT ITSELF CAUGHT IT.**
    the_pinned_api = (the_pinned / "fly" / "api.py").read_text(encoding="utf-8", errors="replace")
    if "neuprint_snapshots" not in the_pinned_api:
        raise RuntimeError(f"the pinned substrate does not name neuprint_snapshots, so the data root this "
                           f"script derives is not the one the substrate uses: {the_pinned_api[:200]}")

    sys.path.insert(0, str(the_pinned))
    import fly.api  # noqa: F401  — **THE PINNED CODE IS BOUND **FIRST**.

    from src.integration.icarus_real import load_real_icarus

    def the_exercise() -> None:
        """**THE LOAD, **A CUE PRESENTATION **AND** A **SUCCESSFUL** ACQUISITION.

        **THE REVIEWER's CORRECTION (2026-12-12): "**DISTINGUISH SUCCESSFUL
        ACQUISITION FROM ATTEMPTED ACQUISITION. RECORD THE ACQUISITION RESULT AND
        FAIL THE CLOSURE VERIFICATION IF ACQUISITION FAILS.**"****

        **AND THE CORRECTION EXPOSED **A REAL DEFECT IN THIS SCRIPT**: **IT READ
        `cue_populations.get("cue", [])`, **BUT `cue_populations` HOLDS **THE FOUR
        DISTINCT SENSORY LOCATIONS**, **NOT THE CUE POPULATION — **SO **THE LIST
        WAS **EMPTY**, **THE ACQUISITION WAS **AN ATTEMPT ON NOTHING**, **AND
        **THE `except Exception: pass` **HID **IT.**** **THE CUE POPULATION IS
        `populations["cue"]`, **AND **AN EMPTY ONE IS NOW **A FAILURE**, **NOT A
        SILENT NO-OP.**
        """
        the_substrate = load_real_icarus(repo=the_repo)
        the_cue_ids = list(the_substrate.populations.get("cue", []))
        if not the_cue_ids:
            raise RuntimeError(
                "the substrate's CUE population is empty, so no acquisition can be meaningful: the closure "
                "would be established against a path that does nothing")
        the_presented = the_substrate.present_cue(the_cue_ids, seed=0)
        # **THE PRESENTATION's CONTRACT HAS NO `id`: **IT CARRIES THE CUE, THE
        # READOUT, **WHETHER ANYTHING WAS RETRIEVED, **THE WEIGHT HASH **AND
        # THE TRIAL INDEX. **AND `retrieved` IS **FALSE** WHEN NOTHING HAS BEEN
        # LEARNED YET — **WHICH IS **CORRECT**, **NOT **A FAILURE. **SO **THE
        # CHECK IS **THAT THE CONTRACT CAME BACK**, **NOT **THAT SOMETHING WAS
        # RETRIEVED.**
        the_presented_fields = ("schema_version", "cue", "readout_hz", "retrieved",
                                "weight_hash", "trial_index")
        if not isinstance(the_presented, dict):
            raise RuntimeError(f"the cue presentation did not return a contract: {the_presented!r}")
        for the_field in the_presented_fields:
            if the_field not in the_presented:
                raise RuntimeError(f"the cue presentation's contract has no {the_field!r}: {the_presented!r}")
        if list(the_presented["cue"]) != list(the_cue_ids):
            raise RuntimeError(f"the cue presentation was asked for {the_cue_ids} and returned "
                               f"{the_presented['cue']}: the substrate did not present the requested cue")
        the_substrate.arm_learning()
        try:
            the_acquired = the_substrate.acquire(the_cue_ids, drive_body_ids=[], n_trials=2,
                                                 seed_base=3300000)
        finally:
            the_substrate.disarm_learning()
        # **THE ACQUISITION MUST HAVE **SUCCEEDED**: **THE SUBSTRATE's CONTRACT
        # CARRIES ITS ASSOCIATION id, ITS WEIGHT HASH **AND** THE TRIAL INDEX
        # IT ADVANCED TO.
        if not isinstance(the_acquired, dict):
            raise RuntimeError(f"the acquisition did not return the substrate's contract: {the_acquired!r}")
        for the_field in ("id", "weight_hash", "trial_index"):
            if the_field not in the_acquired:
                raise RuntimeError(f"the acquisition result has no {the_field!r}: {the_acquired!r}")
        if int(the_acquired["trial_index"]) < 1:
            raise RuntimeError(f"the acquisition advanced no trial: {the_acquired!r}")
        print(f"   the acquisition SUCCEEDED: the association {the_acquired['id']!r}, the trial index "
              f"{the_acquired['trial_index']}, the weight hash {str(the_acquired['weight_hash'])[:16]}…")
        print(f"   the cue presentation SUCCEEDED: the cue {the_presented['cue']}, the readout "
              f"{the_presented['readout_hz']} Hz, the retrieved flag {the_presented['retrieved']} "
              f"(nothing has been learned yet, so **False** is the correct value)")

    the_observation = record_read_closure(the_exercise, the_guarded_prefixes=[the_data_root])
    the_relative = sorted(Path(p).relative_to(the_data_root).as_posix() for p in the_observation.the_paths())
    the_bytes = sum(Path(p).stat().st_size for p in the_observation.the_paths())
    print(f"   the observed closure: {len(the_relative)} files, {the_bytes} bytes")
    for the_file in the_relative:
        print(f"      the {the_file}")
    the_matches = tuple(the_relative) == THE_EXPECTED_CLOSURE
    print(f"   the closure matches the recorded one: {the_matches}")
    print("   the guard COVERS: builtins.open, io.open and os.open — which covers Path.read_text and")
    print("      read_bytes, numpy.load, zipfile, pickle, json and pandas.")
    print("   the guard DOES **NOT** COVER: a native extension opening a file through the C runtime, a")
    print("      memory-mapped region, or another process's access. **THE CLOSURE IS THEREFORE A")
    print("      PYTHON-LEVEL OBSERVATION**, **AND **THE STORE's INDEPENDENT DIGEST VERIFICATION **AND**")
    print("      THE READ-ONLY ATTRIBUTE **ARE **THE COMPLEMENTARY CONTROLS** — **NOT **THE GUARD ALONE.**")
    return the_matches, the_relative, the_bytes


def _the_verify_the_store() -> tuple[bool, str]:
    """**VERIFY THE STORE **READ-ONLY**; **PREPARE **ONLY** IF IT IS ABSENT.

    **THE REVIEWER's CORRECTION (2026-12-12): "**THE VERIFICATION COMMAND ALSO
    INVOKES `prepare_store()` EVERY TIME, RATHER THAN MERELY VERIFYING THE
    EXISTING STORE**" **AND **"**IF AN EXISTING STORE FAILS VERIFICATION,
    PRESERVE IT FOR INVESTIGATION AND PREPARE A SEPARATE REPLACEMENT.**"****

    **SO: **AN EXISTING STORE IS **NEVER** PREPARED OVER; **IT IS **VERIFIED**,
    **AND **IF IT FAILS, **IT IS LEFT EXACTLY WHERE IT IS** AND THE FAILURE IS
    REPORTED.**
    """
    from infrastructure.sir_artifact_store import prepare_store, verify_store

    the_manifest = json.loads(
        (_SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_body = the_manifest["the_pinned_substrate"]["ICARUS"]
    the_source = Path(the_body["the_repository"]) / "data/processed/neuprint_snapshots"

    # **THE EXPECTED PATH, **COMPUTED **FROM **THE SOURCE's DIGESTS — **A
    # READ-ONLY MEASUREMENT, **AND **THE MEASUREMENT THE PATH IS NAMED BY.
    the_records = {}
    for the_relative in THE_EXPECTED_CLOSURE:
        the_file = the_source / the_relative
        the_records[the_relative] = {"the_raw_sha256": raw_sha256(the_file),
                                     "the_bytes": the_file.stat().st_size}
    the_expected_aggregate = _the_aggregate_digest(the_records)
    the_expected_path = THE_STORE_ROOT / "icarus" / the_expected_aggregate

    if the_expected_path.exists():
        print(f"   the store EXISTS: {the_expected_path}")
        print("   **it is VERIFIED, NOT RE-PREPARED — **preparation is write-once and refuses to "
              "overwrite a digest-addressed store**")
    else:
        print(f"   the store is ABSENT: {the_expected_path}")
        print("   **it is PREPARED now, **AND **IT WILL BE WRITE-ONCE FROM HERE ON**")
        prepare_store(THE_STORE_ROOT, the_source, the_closure=THE_EXPECTED_CLOSURE,
                      the_dataset="icarus", the_code_commit=the_body["the_commit"],
                      the_code_tag="sir-next1-pinned-d403a39",
                      the_pin_record_digest="the-pin-record-digest-to-be-bound-by-the-next-package")

    try:
        the_report = verify_store(the_expected_path)
    except Exception as the_error:
        print(f"   the store FAILED VERIFICATION AND HAS BEEN **PRESERVED FOR INVESTIGATION**: {the_error}")
        print(f"   it remains at: {the_expected_path}")
        print("   **a replacement must be prepared under a DIFFERENT store root, **NOT** over this one**")
        return False, str(the_expected_path)

    the_verdict = the_report["the_location_verdict"]
    print(f"   the aggregate: {the_report['the_aggregate_sha256']}")
    print(f"   the files: {the_report['the_file_count']}, the bytes: {the_report['the_total_bytes']}")
    print(f"   the location's verdict: {the_verdict['the_kind']}")
    print(f"   the files writable by this process: {the_verdict['the_files_that_are_writable']}")
    print(f"   the files carrying the read-only attribute: "
          f"{the_verdict['the_files_that_carry_the_read_only_attribute']}")
    print(f"   the verification changed nothing: {the_report['the_verification_is_read_only']}")

    # **THE BINDING, **AND **THE INTERIM STATE IS DISCLOSED, **NOT **PAPERED OVER.
    the_binding = the_report["the_binding_report"]
    print(f"   the binding report: {the_binding['the_state']}")
    print(f"   the binding note: {the_binding.get('the_note', '(the store carries an interim binding)')}")
    print("   **NOTE: **NO EXECUTION IDENTITY EXISTS TO COMPARE AGAINST YET** — **THE COMPARISON "
          "MECHANISM IS IN `verify_store(..., the_execution_identity=...)`, **AND **THE NEXT PACKAGE MUST")
    print("      SUPPLY **THE REAL IDENTITY** SO THAT **THE TAG, **THE COMMIT, **THE PIN RECORD's DIGEST "
          "AND **THE DATA AGGREGATE **ARE COMPARED AGAINST **THE IDENTITY THAT IS RUNNING.**")
    print("   **NOTE: THE PIN RECORD's DIGEST IN THE STORE IS **A PLACEHOLDER** — "
          "`the-pin-record-digest-to-be-bound-by-the-next-package` — **SO **THE STORE DEMONSTRATES")
    print("      CONTENT-ADDRESSED STORAGE AND DIGEST VERIFICATION, **NOT** A COMPLETED CODE/DATA "
          "BINDING. **THE NEXT PACKAGE MUST BIND **THE TAG **AND** THE COMMIT **AND** THE PIN RECORD's")
    print("      DIGEST **AND** THE DATA AGGREGATE **INTO **THE EXECUTION IDENTITY.**")
    the_ok = (the_verdict["the_kind"] in ("IMMUTABLE_STORE", "READ_ONLY_FILES_DIGEST_VERIFIED")
              and the_verdict["the_files_that_are_writable"] == 0)
    return the_ok, str(the_expected_path)


def _the_verify_the_package() -> tuple[bool, str]:
    """**THE FROZEN PACKAGE **MUST** BE UNTOUCHED, **AND **ITS FAILURES **MUST**
    BE CLASSIFIED — **NOT COUNTED.

    **THE COLD-CHECKOUT RUN (2026-12-12) CAUGHT **A REAL DEFECT IN THIS
    SCRIPT**: **IT TREATED THE PACKAGE VERIFIER's NON-ZERO EXIT AS A PACKAGE
    FAILURE. **BUT **IN A FRESH CHECKOUT **THE VERIFIER REPORTS **THE 28 KNOWN
    ENVIRONMENT-DEPENDENT FAILURES** — **THE LINE-ENDING AND HISTORICAL-INVENTORY
    DIFFERENCES **THAT THE REVIEWER's OWN PROCEDURE CLASSIFIES — **SO **A COLD
    CHECKOUT **ALWAYS** "FAILED" **UNDER **THE OLD RULE, **WHICH **IS **WRONG.

    **SO **THE CHECK IS NOW: **ZERO **GENUINE** PACKAGE DEFECTS**, **AS
    CLASSIFIED BY **THE REVIEWER's OWN PROCEDURE** — **WHICH IS **THE SAME
    CLASSIFIER **THE REVIEWER USES, **NOT **A SECOND RULE WRITTEN HERE.**
    """
    the_manifest = json.loads(
        (_SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_bound = sorted(the_manifest["the_inputs"].keys())
    the_diff = subprocess.run(
        ["git", "diff", "next1-prereg-submitted-r2", "HEAD", "--stat", "--", *the_bound],
        cwd=str(_SIR), capture_output=True, text=True).stdout.strip()
    print(f"   the bound inputs: {len(the_bound)}")
    print(f"   the diff against the reviewed tag: {the_diff or '(EMPTY)'}")
    the_untouched = not the_diff

    the_result = subprocess.run(
        [sys.executable, "scripts/sir_next1_verify_preregistration_package.py"],
        cwd=str(_SIR), capture_output=True, text=True)
    for the_line in (the_result.stdout or "").splitlines():
        if the_line.startswith("PASS") or the_line.startswith("FAIL") or "protocol digest" in the_line:
            print(f"   {the_line.strip()}")

    # **THE CLASSIFICATION — **RUN **THE REVIEWER's OWN PROCEDURE, **WHICH
    # **MATERIALISES **A FRESH WORKTREE **OF **THE SUBMITTED TAG **AND
    # **CLASSIFIES **EVERY FAILURE.****
    the_review = subprocess.run(
        [sys.executable, "scripts/sir_next1_reviewer_verification.py"],
        cwd=str(_SIR), capture_output=True, text=True)
    the_genuine = None
    the_environment = None
    for the_line in (the_review.stdout or "").splitlines():
        the_stripped = the_line.strip()
        if the_stripped.startswith("GENUINE PACKAGE DEFECTS:"):
            the_genuine = int(the_stripped.split(":")[-1].strip())
        elif the_stripped.startswith("ENVIRONMENT-DEPENDENT FAILURES:"):
            the_environment = int(the_stripped.split(":")[-1].strip())
    if the_genuine is None:
        print("   **THE CLASSIFICATION COULD NOT BE READ, **AND **THAT IS ITSELF A FINDING: **THE PACKAGE's")
        print("      STATE **CANNOT** BE ESTABLISHED, **SO **IT IS **NOT** REPORTED AS PASSING.**")
        return False, the_result.stdout or ""
    print(f"   the GENUINE package defects: {the_genuine}")
    print(f"   the environment-dependent failures: {the_environment}")
    print("   **THE ENVIRONMENT-DEPENDENT FAILURES ARE **NOT WAIVED** — **THEY ARE THE REVIEWER's TO")
    print("      ACCEPT, **AND **THEY ARE WHY A FRESH CHECKOUT's RAW EXIT CODE **IS NOT** A PACKAGE VERDICT.**")
    return the_untouched and the_genuine == 0, the_result.stdout or ""


def main() -> int:
    print("SiR's INFRASTRUCTURE VERIFICATION")
    print(f"   the repository: {_SIR}")
    print(f"   the python: {sys.executable}")
    print(f"   the reviewed tag: next1-prereg-submitted-r2")

    _the_section("1. THE INFRASTRUCTURE TEST SUITE")
    the_tests_ok, _ = _the_run_the_tests()

    _the_section("2. THE SUBSTRATE's READ CLOSURE, **RE-DERIVED BY OBSERVATION**")
    the_closure_ok, the_closure, the_bytes = _the_derive_the_closure()

    _the_section("3. THE CONTENT-ADDRESSED STORE")
    the_store_ok, the_store_path = _the_verify_the_store()

    _the_section("4. THE FROZEN PACKAGE")
    the_package_ok, _ = _the_verify_the_package()

    _the_section("THE RESULT")
    for the_label, the_value in (("the test suite", the_tests_ok),
                                  ("the observed closure", the_closure_ok),
                                  ("the store", the_store_ok),
                                  ("the frozen package", the_package_ok)):
        print(f"   the {the_label}: {'PASS' if the_value else 'FAIL'}")
    the_all = the_tests_ok and the_closure_ok and the_store_ok and the_package_ok
    print()
    print(f"   the closure: {len(the_closure)} files, {the_bytes} bytes")
    print(f"   the store: {the_store_path}")
    print("   the VERDICT:", "PASS" if the_all else "FAIL")
    print()
    print("   NO EXPERIMENT WAS RUN. NO UNIT WAS LAUNCHED. THE PACKAGE UNDER REVIEW IS UNCHANGED.")
    return 0 if the_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
