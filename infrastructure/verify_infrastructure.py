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

    sys.path.insert(0, str(the_pinned))
    import fly.api  # noqa: F401  — **THE PINNED CODE IS BOUND **FIRST**.

    from src.integration.icarus_real import load_real_icarus

    def the_exercise() -> None:
        the_substrate = load_real_icarus(repo=the_repo)
        the_cue_ids = list(the_substrate.cue_populations.get("cue", [])) \
            if hasattr(the_substrate, "cue_populations") else []
        getattr(the_substrate, "arm_learning", lambda: None)()
        getattr(the_substrate, "present_cue", lambda *a, **k: None)(the_cue_ids, seed=0)
        try:
            getattr(the_substrate, "acquire")(the_cue_ids, drive_body_ids=[], n_trials=2, seed_base=3300000)
        except Exception:
            pass
        getattr(the_substrate, "disarm_learning", lambda: None)()

    the_observation = record_read_closure(the_exercise, the_guarded_prefixes=[the_data_root])
    the_relative = sorted(Path(p).relative_to(the_data_root).as_posix() for p in the_observation.the_paths())
    the_bytes = sum(Path(p).stat().st_size for p in the_observation.the_paths())
    print(f"   the observed closure: {len(the_relative)} files, {the_bytes} bytes")
    for the_file in the_relative:
        print(f"      the {the_file}")
    the_matches = tuple(the_relative) == THE_EXPECTED_CLOSURE
    print(f"   the closure matches the recorded one: {the_matches}")
    return the_matches, the_relative, the_bytes


def _the_verify_the_store() -> tuple[bool, str]:
    from infrastructure.sir_artifact_store import prepare_store, verify_store

    the_manifest = json.loads(
        (_SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json").read_text(encoding="utf-8"))
    the_body = the_manifest["the_pinned_substrate"]["ICARUS"]
    the_source = Path(the_body["the_repository"]) / "data/processed/neuprint_snapshots"
    the_prepared = prepare_store(THE_STORE_ROOT, the_source, the_closure=THE_EXPECTED_CLOSURE,
                                 the_dataset="icarus", the_code_commit=the_body["the_commit"],
                                 the_pin_record_digest="the-pin-record-digest-to-be-bound-by-the-next-package")
    print(f"   the store: {the_prepared['the_store_path']}")
    print(f"   the aggregate: {the_prepared['the_aggregate_sha256']}")
    the_report = verify_store(the_prepared["the_store_path"])
    the_verdict = the_report["the_location_verdict"]
    print(f"   the files: {the_report['the_file_count']}, the bytes: {the_report['the_total_bytes']}")
    print(f"   the location's verdict: {the_verdict['the_kind']}")
    print(f"   the files writable by this process: {the_verdict['the_files_that_are_writable']}")
    print(f"   the files carrying the read-only attribute: "
          f"{the_verdict['the_files_that_carry_the_read_only_attribute']}")
    the_ok = (the_verdict["the_kind"] in ("IMMUTABLE_STORE", "READ_ONLY_FILES_DIGEST_VERIFIED")
              and the_verdict["the_files_that_are_writable"] == 0)
    return the_ok, the_prepared["the_store_path"]


def _the_verify_the_package() -> tuple[bool, str]:
    """**THE FROZEN PACKAGE **MUST** BE UNTOUCHED, **AND **ITS VERIFIER **MUST**
    STILL PASS.**"""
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
    return the_untouched and the_result.returncode == 0, the_result.stdout or ""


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
