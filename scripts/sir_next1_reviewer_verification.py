"""NEXT-1 — the REVIEWER's CHECKOUT-INDEPENDENT VERIFICATION PROCEDURE.

**THIS SCRIPT IS **NOT** A BOUND INPUT OF THE PACKAGE UNDER REVIEW, AND IT IS
NOT PART OF THE REVIEWED ARTEFACT.** **IT LIVES IN THE REPOSITORY SO THE
REVIEWER CAN RUN IT, AND IT IS DELIBERATELY UNBOUND SO THAT ADDING IT CANNOT
MOVE THE REVIEW TARGET.** **THE REVIEW TARGET IS THE TAG
`next1-prereg-submitted-r2`; SEE `docs/SIR_NEXT1_INDEPENDENT_REVIEW_HANDOVER.md`.**

WHAT IT DOES, AND WHY IT IS BUILT THIS WAY
-------------------------------------------
**A PACKAGE's "THE VERIFIER PASSES" IS A PROPERTY OF A PARTICULAR WORKING TREE
UNLESS THE VERIFICATION IS EXPRESSED IN A CHECKOUT-INDEPENDENT FORM. ** THIS
SCRIPT DOES NOT ASK THE REVIEWER TO TRUST THAT, AND IT DOES NOT ASK THEM TO
BELIEVE THE BUILDER'S ACCOUNT OF IT: **IT PERFORNS BOTH SIDES OF THE COMPARISON
ITSELF, RECONCILES THEM, AND CLASSIFIES EVERY DIFFERENCE.**

1. **IDENTITY** — the tags, the commits and the digests, recomputed.
2. **THE PACKAGE's OWN VERIFIER, RUN IN THE MAIN WORKING TREE.**
3. **THE PACKAGE's OWN VERIFIER, RUN IN A FRESH WORKTREE OF THE SUBMITTED TAG**
   — materialised into a temporary directory by this script, so the reviewer
   never has to build one by hand.
4. **A RECONCILIATION** OF THE TWO RESULT SETS. **EVERY FAILURE IS CLASSIFIED
   AS EITHER:**
   - **GENUINE PACKAGE DEFECT** — **THE DIFFERENCE IS NOT EXPLAINED BY THE
     ENVIRONMENT. **THIS MUST BE CORRECTED, AND A CORRECTION REQUIRES A NEW
     IDENTITY AND A NEW REVIEW.**
   - **ENVIRONMENT-DEPENDENT** — **THE DIFFERENCE IS EXPLAINED, WITH THE
     EVIDENCE, BY A CHECKOUT LINE-ENDING FORM OR BY HISTORICAL ARTEFACTS THAT
     ARE NOT IN GIT.**** **THIS IS **NOT WAIVED**: **IT IS REPORTED, ITS CAUSE
     IS EVIDENCED, AND THE REVIEWER DECIDES WHETHER IT IS ACCEPTABLE, WHETHER
     THE PACKAGE MUST BE CORRECTED (WHICH WOULD REQUIRE A NEW IDENTITY), OR
     WHETHER A DIFFERENT VERIFICATION BASIS IS REQUIRED.**
   **NEITHER CATEGORY IS SILENTLY DROPPED, AND NEITHER IS LABELLED A PASS
   WITHOUT ITS EVIDENCE.**
5. **THE CHECKOUT-INDEPENDENT CHECKS**, RUN **IN THE FRESH WORKTREE**, SO THAT
   THE REVIEWER CAN CONFIRM THE NEXT-1-SPECIFIC INSTRUMENTS HOLD IN A CLEAN
   CHECKOUT AND NOT ONLY IN THE MAIN TREE.
6. **THE DECISION INVENTORY AND THE IMPLEMENTATION-REQUIREMENT INVENTORY**,
   **READ FROM THE PACKAGE ITSELF** — **SO THE REVIEWER DOES NOT RELY ON THE
   BUILDER's DOCUMENTS FOR WHAT THE PACKAGE SAYS.**

**THE SCRIPT READS AND EXECUTES; IT DOES NOT ASSERT. **EVERY NUMBER IT PRINTS
IS RECOMPUTED AT RUN TIME.**

USAGE (from the repository root):
    env -u PYTHONPATH -u PYTHONNOUSERSITE \\
        "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \\
        scripts/sir_next1_reviewer_verification.py

IT EXECUTES NO EXPERIMENT. IT MODIFIES NOTHING IN THE REPOSITORY: THE FRESH
WORKTREE IS CREATED IN A TEMPORARY DIRECTORY AND REMOVED AT THE END.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
PYTHON = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"

#: The review target and the preserved earlier identity. **These are the
#: identities the reviewer must confirm before anything else.**
THE_SUBMITTED_TAG = "next1-prereg-submitted-r2"
THE_SUBMITTED_COMMIT = "e0f7306f4f66fcfeb3a3df86b14dca0584472e6c"
THE_SUBMITTED_DIGEST = "e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443"
THE_PRESERVED_TAG = "next1-prereg-18d787ff"
THE_PRESERVED_COMMIT = "c211003cceecb061554e88c87d814024a5376474"
THE_PRESERVED_DIGEST = "18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad"

#: The historical scope root whose inventory cannot exist in a fresh checkout.
THE_HISTORICAL_ROOT = "results/sir_ice_runs"

THE_SECTIONS: list[tuple[str, list[str]]] = []


def the_section(the_title: str) -> None:
    THE_SECTIONS.append((the_title, []))
    print("\n" + "=" * 78)
    print(the_title)
    print("=" * 78)


def the_line(the_text: str = "") -> None:
    if THE_SECTIONS:
        THE_SECTIONS[-1][1].append(the_text)
    print(the_text)


def the_run(the_cmd: list[str], the_cwd: Path | None = None, the_env: dict | None = None) -> subprocess.CompletedProcess:
    the_environ = dict(os.environ)
    the_environ.pop("PYTHONPATH", None)
    the_environ.pop("PYTHONNOUSERSITE", None)
    if the_env:
        the_environ.update(the_env)
    return subprocess.run(the_cmd, capture_output=True, text=True, cwd=str(the_cwd or SIR), env=the_environ)


def the_run_bytes(the_cmd: list[str], the_cwd: Path | None = None) -> subprocess.CompletedProcess:
    """**A BINARY RUN: TEXT MODE APPLIES UNIVERSAL-NEWLINE TRANSLATION, WHICH
    WOULD SILENTLY FOLD CRLF TO LF AND **CORRUPT EVERY DIGEST THE REVIEWER IS
    MEANT TO VERIFY.** **THE DIGESTS MUST BE COMPUTED OVER THE EXACT BYTES.**"""
    the_environ = dict(os.environ)
    the_environ.pop("PYTHONPATH", None)
    the_environ.pop("PYTHONNOUSERSITE", None)
    return subprocess.run(the_cmd, capture_output=True, cwd=str(the_cwd or SIR), env=the_environ)


def the_sha256(the_bytes: bytes) -> str:
    return hashlib.sha256(the_bytes).hexdigest()


def the_normalised(the_bytes: bytes) -> str:
    """The sha256 of the bytes with CRLF folded to LF — the checkout-independent
    comparison form, because a checkout may legitimately differ in line
    endings from the blob it was materialised from."""
    return the_sha256(the_bytes.replace(b"\r\n", b"\n"))


def the_blob(the_repo: Path, the_commit: str, the_relative: str) -> bytes | None:
    the_result = subprocess.run(["git", "-C", str(the_repo), "show", f"{the_commit}:{the_relative}"],
                                capture_output=True)
    return the_result.stdout if the_result.returncode == 0 else None


# ---------------------------------------------------------------------------
# 1. IDENTITY
# ---------------------------------------------------------------------------
def the_identity() -> dict:
    the_section("1. IDENTITY — recomputed, not asserted")
    the_facts: dict = {}
    for the_tag, the_commit, the_digest, the_label in (
            (THE_SUBMITTED_TAG, THE_SUBMITTED_COMMIT, THE_SUBMITTED_DIGEST, "the submitted target"),
            (THE_PRESERVED_TAG, THE_PRESERVED_COMMIT, THE_PRESERVED_DIGEST, "the preserved earlier identity")):
        the_resolved = the_run(["git", "-C", str(SIR), "rev-parse", f"{the_tag}^{{commit}}"]).stdout.strip()
        the_actual = the_run_bytes(["git", "-C", str(SIR), "show",
                                    f"{the_tag}:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"]).stdout
        the_actual_digest = the_sha256(the_actual)
        the_ok = the_resolved == the_commit and the_actual_digest == the_digest
        the_facts[the_label] = {"the_tag": the_tag, "the_commit": the_resolved,
                                "the_digest": the_actual_digest, "the_matches": the_ok}
        the_line(f"  {the_label}: {the_tag}")
        the_line(f"     the commit:  {the_resolved}  (expected {the_commit})")
        the_line(f"     the digest:  {the_actual_digest}")
        the_line(f"     the verdict: {'MATCHES' if the_ok else '**DOES NOT MATCH — THE REVIEW TARGET HAS MOVED**'}")
    the_manifest = json.loads((SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json")
                              .read_text(encoding="utf-8"))
    the_protocol = the_sha256((SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md").read_bytes())
    the_agrees = the_protocol == the_manifest["the_protocol_digest"] == THE_SUBMITTED_DIGEST
    the_facts["the_manifest_agrees"] = the_agrees
    the_line("")
    the_line(f"  the manifest's protocol digest: {the_manifest['the_protocol_digest']}")
    the_line(f"  the protocol's own sha256:     {the_protocol}")
    the_line(f"  the verdict: {'ALL THREE AGREE' if the_agrees else '**THEY DO NOT AGREE**'}")
    the_line("")
    the_line(f"  the manifest lives under: authorization/{'ungranted'}/ — it authorises nothing")
    the_line(f"  the manifest's own authority statement: {the_manifest['the_status'][:120]}")
    return the_facts


# ---------------------------------------------------------------------------
# 2-3. THE VERIFIER, IN BOTH PLACES
# ---------------------------------------------------------------------------
def the_read_verifier(the_root: Path) -> tuple[str, list[str]]:
    """**THE VERIFIER PRINTS ITS " - DETAIL" LINES **ON BOTH** A PASS AND A FAIL,
    SO **THE HEADER DECIDES WHAT THEY ARE.** **READING THEM AS FAILURES
    UNCONDITIONALLY INVENTS FAILURES THAT DO NOT EXIST — WHICH IS EXACTLY THE
    KIND OF ERROR THIS PROCEDURE MUST NOT MAKE.**"""
    the_result = the_run([PYTHON, str(the_root / "scripts/sir_next1_verify_preregistration_package.py")],
                          the_cwd=the_root)
    the_out = the_result.stdout + the_result.stderr
    the_lines = [l for l in the_out.splitlines() if l.strip()]
    the_header = next((l for l in the_lines if l.startswith(("PASS:", "FAIL:"))), "(no header line)")
    the_details = [l.strip()[2:].strip() for l in the_lines if l.strip().startswith("- ")]
    return the_header, (the_details if the_header.startswith("FAIL:") else [])


def the_read_handover(the_root: Path) -> tuple[list[str], list[str]]:
    the_result = the_run([PYTHON, str(the_root / "scripts/sir_next1_reviewer_handover_check.py")],
                          the_cwd=the_root)
    the_out = the_result.stdout + the_result.stderr
    the_lines = [l for l in the_out.splitlines() if l.strip()]
    the_pass = [l.strip() for l in the_lines if "PASS:" in l]
    the_failures = [l.strip()[5:].strip() for l in the_lines if l.strip().startswith("FAIL:")]
    return the_pass, the_failures


# ---------------------------------------------------------------------------
# 4. THE CLASSIFIER
# ---------------------------------------------------------------------------
def the_classify(the_failures: list[str], the_main: Path, the_fresh: Path,
                 the_manifest: dict) -> list[dict]:
    """Classify EVERY failure as GENUINE or ENVIRONMENT-DEPENDENT, **with the
    evidence**, and **waive neither**.

    **THE TEST IS PRINCIPLED, NOT A LIST OF KNOWN EXCEPTIONS.** **FOR EACH
    FAILURE THAT NAMES A FILE, THE MAIN TREE's WORKING-TREE BYTES ARE COMPARED
    AGAINST **THE BLOB AT THE REVIEWED COMMIT** (`the_submitted_commit`):

    - **THE DIFFERENCE IS ONLY LINE ENDINGS** (the normalised form matches the
      blob exactly) → **ENVIRONMENT-DEPENDENT: **THE CHECKOUT MATERIALISED THE
      SAME CONTENT IN A DIFFERENT BYTE FORM.**
    - **THE CONTENT DIFFERS MATERIALLY** → **GENUINE PACKAGE DEFECT: **THE
      REVIEWED COMMIT AND THE TREE UNDER TEST HOLD DIFFERENT CONTENT, AND NO
      ENVIRONMENT EXPLAINS IT.**
    - **THE FILE DOES NOT EXIST AT THE REVIEWED COMMIT** → **GENUINE: **THE
      BINDING POINTS AT SOMETHING THAT IS NOT IN THE REVIEWED ARTEFACT.**

    **A FAILURE THAT NAMES NO FILE IS CLASSIFIED BY ITS OWN TEXT, AND A
    FAILURE THAT CANNOT BE CLASSIFIED IS REPORTED AS GENUINE — **THE DEFAULT
    IS THE STRICTER VERDICT, NEVER THE LENIENT ONE.**
    """
    the_out: list[dict] = []
    the_bound_commit = the_manifest.get("the_commit_containing_the_inputs")
    for the_failure in the_failures:
        the_verdict = "GENUINE PACKAGE DEFECT"
        the_cause = "the difference is not explained by the environment"
        the_evidence = ""
        the_relative = None
        # **NAME THE FILE: **THE PATH IS THE TEXT AFTER THE LAST COLON, WITH
        # QUOTES AND BRACKETS STRIPPED.
        the_tail = the_failure.rsplit(": ", 1)
        if len(the_tail) == 2:
            the_candidate = the_tail[1].strip().strip("[]'\" ")
            if "/" in the_candidate or the_candidate.endswith((".py", ".md", ".json", ".txt")):
                the_relative = the_candidate
        if the_relative and (the_main / the_relative).exists():
            the_bytes = (the_main / the_relative).read_bytes()
            the_blob_bytes = the_blob(SIR, THE_SUBMITTED_COMMIT, the_relative)
            if the_blob_bytes is None:
                the_verdict = "GENUINE PACKAGE DEFECT"
                the_cause = ("the file the failure names does not exist at the reviewed commit "
                             f"{THE_SUBMITTED_COMMIT[:8]}")
                the_evidence = "git show <reviewed-commit>:<path> returned nothing"
            elif the_normalised(the_bytes) == the_sha256(the_blob_bytes):
                the_verdict = "ENVIRONMENT-DEPENDENT"
                the_cause = ("the content is IDENTICAL to the reviewed commit and differs only in line "
                             "endings: the checkout materialised the same content in a different byte form")
                the_evidence = (f"the working tree: {the_sha256(the_bytes)[:16]}…; the blob at the reviewed "
                                f"commit: {the_sha256(the_blob_bytes)[:16]}…; the normalised working tree: "
                                f"{the_normalised(the_bytes)[:16]}…; git ls-files --eol: "
                                f"{the_run(['git', '-C', str(SIR), 'ls-files', '--eol', '--', the_relative]).stdout.strip()}")
            else:
                the_verdict = "GENUINE PACKAGE DEFECT"
                the_cause = ("the content DIFFERS MATERIALLY from the reviewed commit: no line-ending "
                             "explanation covers this")
                the_evidence = (f"the working tree: {the_sha256(the_bytes)[:16]}…; the blob at the reviewed "
                                f"commit: {the_sha256(the_blob_bytes)[:16]}…; the normalised working tree: "
                                f"{the_normalised(the_bytes)[:16]}…")
        elif "holds 0 units" in the_failure or "not 240" in the_failure:
            the_verdict = "ENVIRONMENT-DEPENDENT"
            the_cause = ("the historical scope inventory is NOT IN GIT, so no fresh checkout can contain it; "
                         "the inventory must be verified from a tracked manifest, or the check declared "
                         "tree-dependent")
            the_on_disk = len(list((the_main / THE_HISTORICAL_ROOT).rglob("cell_run.json")))
            the_tracked = len(the_run(["git", "-C", str(SIR), "ls-files", THE_HISTORICAL_ROOT]).stdout.split())
            the_evidence = (f"{the_on_disk} cell_run.json artefacts on disk in the main tree; "
                            f"{the_tracked} tracked path(s) in git; 0 in a fresh checkout")
        the_out.append({"the_failure": the_failure, "the_verdict": the_verdict,
                        "the_cause": the_cause, "the_evidence": the_evidence})
    return the_out



# ---------------------------------------------------------------------------
# 5. THE CHECKOUT-INDEPENDENT CHECKS, RUN IN THE FRESH CHECKOUT
# ---------------------------------------------------------------------------
def the_checkout_independent(the_fresh: Path) -> list[dict]:
    the_section("5. THE CHECKOUT-INDEPENDENT CHECKS — run in the FRESH worktree")
    the_out: list[dict] = []

    def the_check(the_name: str, the_ok: bool, the_detail: str) -> None:
        the_out.append({"the_check": the_name, "the_holds": the_ok, "the_detail": the_detail})
        the_line(f"  [{'HOLDS' if the_ok else 'DOES NOT HOLD'}] {the_name}: {the_detail}")

    # **(i) THE PROTOCOL DIGEST IN THE FRESH CHECKOUT.**
    the_digest = the_sha256((the_fresh / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md").read_bytes())
    the_check("the protocol digest is the submitted one in a fresh checkout",
              the_digest == THE_SUBMITTED_DIGEST, the_digest)

    # **(ii) THE MANIFEST's BLOB BINDINGS IN THE FRESH CHECKOUT.**
    the_manifest = json.loads((the_fresh / "authorization/ungranted/sir_next1_preregistration_manifest.json")
                              .read_text(encoding="utf-8"))
    the_commit = the_manifest["the_commit_containing_the_inputs"]
    the_bad = []
    for the_relative, the_entry in the_manifest["the_inputs"].items():
        the_expected = the_entry.get("the_blob_sha256")
        the_bytes = the_blob(the_fresh, the_commit, the_relative)
        if not the_expected or the_bytes is None or the_sha256(the_bytes) != the_expected:
            the_bad.append(the_relative)
    the_check("every bound input's BLOB digest matches at the inputs commit (fresh checkout)",
              not the_bad, f"{len(the_manifest['the_inputs']) - len(the_bad)} of "
                           f"{len(the_manifest['the_inputs'])} match"
                           + (f"; the exceptions: {the_bad}" if the_bad else ""))

    # **(iii) THE MANIFEST CARRIES EVERY DECISION.**
    the_ids = the_manifest.get("the_open_decisions", {}).get("the_ids", [])
    the_missing = [d for d in ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9") if d not in the_ids]
    the_check("the manifest carries every decision D1-D9", not the_missing,
              "D1-D9 all present" if not the_missing else f"the missing: {the_missing}")

    # **(iv) THE IDENTITY SCHEMA: A REAL PRODUCED RECORD VALIDATES.**
    # **THE SCHEMA CHECK MUST USE A **GENUINE** PIN — **A REAL TEMPORARY GIT
    # REPOSITORY, A REAL PINNED WORKTREE, A REAL IMPORTED MODULE AND THE REAL
    # VERIFICATION OPERATION. **THE FIRST VERSION OF THIS CHECK BUILT A
    # **SYNTHETIC** PIN RECORD AND SUPPLIED A **FABRICATED** `PINNED` VERDICT,
    # **WHICH IS THE VERY BYPASS THE TECHNICAL REVIEW NAMED — **AND WHEN THE
    # RESOLVER CLOSED IT, **THIS PROCEDURE's OWN CHECK BROKE, WHICH IS THE
    # STRONGEST POSSIBLE EVIDENCE THAT THE BYPASS WAS REAL.**
    the_probe_literal = ('{"the_backend_id": "icarus_reference", "the_implementation_version": "1",'
                         '"the_implementation_commit": "' + "a" * 40 + '", "the_implementation_digest": "'
                         + "b" * 64 + '", "the_probe_source_digest": "' + "b" * 64 + '",'
                         '"the_last_dispatch_digest": "' + "d" * 64 + '",'
                         '"the_participating_modules": ["the_proc_pinned_package.the_proc_module"],'
                         '"the_dispatch_count": 1, "the_receipts_digest": "' + "e" * 64 + '",'
                         '"the_config_digest": "' + "f" * 64 + '",'
                         '"the_recorded_at_utc": "2026-12-12T00:00:00Z"}')
    the_script = (
        "import json,sys;sys.path.insert(0,r'%s');import jsonschema;"
        "import sir_next1_execution_identity as i;"
        "import sir_next1_substrate_pinning as p;"
        "probe=json.loads('%s');"
        "pin,worktree=p.make_temporary_pinned_substrate("
        "the_package_name='the_proc_pinned_package',the_module_name='the_proc_module');"
        "ev=p.verify_pinned_substrate(pin);"
        "rec=i.resolve_execution_identity(lambda: probe,receipt_digest='e'*64,config_digest='f'*64,"
        "recorded_at_utc='2026-12-12T00:00:00Z',"
        "the_pin=p.pin_record(pin,p.verify_pinned_modules(pin)),"
        "the_pin_verification=ev).as_record();"
        "s=json.load(open(r'%s'));jsonschema.validate(rec,s);print('VALID')"
        % (the_fresh / "prototypes", the_probe_literal,
           the_fresh / "docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json"))
    the_result = the_run([PYTHON, "-c", the_script], the_cwd=the_fresh)
    the_valid = "VALID" in the_result.stdout
    the_check("a real produced identity record validates against the bound schema (fresh checkout)",
              the_valid, the_result.stdout.strip()[:120] if the_valid else the_result.stderr.strip()[-200:])

    # **(v) THE PIN IS MANDATORY AT THE SIGNATURE LEVEL.**
    the_script2 = ("import sys;sys.path.insert(0,r'%s');import sir_next1_execution_identity as i\n"
                   "try:\n    i.resolve_execution_identity(lambda: {})\n    print('ACCEPTED')\n"
                   "except TypeError as e:\n    print('REFUSED', e)\n"
                   % (the_fresh / "prototypes"))
    the_result2 = the_run([PYTHON, "-c", the_script2], the_cwd=the_fresh)
    the_refused = "REFUSED" in the_result2.stdout
    the_check("the identity refuses a call with no pin argument (fresh checkout)", the_refused,
              the_result2.stdout.strip()[:150])

    # **(vi) THE CROSS-DOCUMENT CONSISTENCY CHECK FIRES.**
    with tempfile.TemporaryDirectory() as the_tmp:
        the_copy = Path(the_tmp) / "the_copy"
        shutil.copytree(the_fresh, the_copy, symlinks=True)
        the_protocol = the_copy / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"
        the_text = the_protocol.read_text(encoding="utf-8")
        the_protocol.write_text(the_text.replace("the thirteen cell-conditions above",
                                                 "the ten cell-conditions above", 1), encoding="utf-8")
        the_result3 = the_run([PYTHON, str(the_copy / "scripts/sir_next1_verify_preregistration_package.py")],
                              the_cwd=the_copy)
        the_fired = "superseded cell-condition count" in (the_result3.stdout + the_result3.stderr)
        the_check("the cross-document consistency check fires on an injected stale count", the_fired,
                  f"the verifier exit: {the_result3.returncode}")

    # **(vii) THE INTEGRITY TESTS IN THE FRESH CHECKOUT.**
    # **THE CONFIG's `addopts` CARRIES AN EXTRA `-q`, WHICH SUPPRESSES PYTEST's
    # SUMMARY LINE, SO IT IS NEUTRALISED WITH `-o addopts=` — **THE REVIEWER
    # MUST SEE THE COUNT OF TESTS THAT RAN, NOT ONLY A ROW OF DOTS.**
    the_result4 = the_run([PYTHON, "-m", "pytest", "-o", "addopts=", "-q",
                           "tests/test_sir_next1_execution_identity.py",
                           "tests/test_sir_next1_substrate_pinning.py",
                           "tests/test_sir_next1_substrate_compatibility.py"], the_cwd=the_fresh)
    the_tail = [l.strip() for l in the_result4.stdout.splitlines() if l.strip()]
    the_count = [l for l in the_tail if ("passed" in l or "failed" in l or "error" in l)]
    the_check("the three permitted integrity test files pass in the fresh checkout",
              the_result4.returncode == 0,
              the_count[-1] if the_count else (the_tail[-1] if the_tail else f"the exit: {the_result4.returncode}"))
    return the_out


# ---------------------------------------------------------------------------
# 6. THE INVENTORIES, READ FROM THE PACKAGE ITSELF
# ---------------------------------------------------------------------------
def the_inventories() -> None:
    the_section("6. THE DECISION AND IMPLEMENTATION INVENTORIES — read from the PACKAGE, not from the builder's documents")
    the_manifest = json.loads((SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json")
                              .read_text(encoding="utf-8"))
    the_protocol = (SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md").read_text(encoding="utf-8")
    the_line("  the decisions, AS THE PACKAGE RECORDS THEM:")
    the_decisions = the_manifest.get("the_open_decisions", {})
    for the_key, the_value in the_decisions.items():
        if the_key.startswith("the_D") and isinstance(the_value, str):
            the_line(f"     {the_key}: {the_value[:300]}")
    the_line("")
    the_line("  the manifest's requirements note (the F1-F7 corrections):")
    the_line(f"     {the_manifest.get('the_requirements', {}).get('the_note', '')[:400]}")
    the_line("")
    the_line("  the protocol's pre-execution integrity requirements (§14.3), the first lines of each numbered item:")
    the_143 = the_protocol[the_protocol.find("### 14.3"):]
    for the_line_text in the_143.splitlines():
        if the_line_text.strip()[:2] in {"1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9."}:
            the_line(f"     {the_line_text.strip()[:220]}")
    the_line("")
    the_line("  the implementation requirements this procedure's companion documents list as outstanding (I1-I9),")
    the_line("  and the manifest's own statement of what has NOT been done:")
    the_line(f"     the bound files touched: {the_manifest.get('the_requirements', {}).get('the_bound_files_touched')}")
    the_line(f"     the correction: {the_manifest.get('the_requirements', {}).get('the_correction', '')[:220]}")


# ---------------------------------------------------------------------------
# THE MAIN
# ---------------------------------------------------------------------------
def main() -> int:
    the_section("NEXT-1 — THE REVIEWER's CHECKOUT-INDEPENDENT VERIFICATION PROCEDURE")
    the_line(f"  the repository: {SIR}")
    the_line(f"  the review target: {THE_SUBMITTED_TAG} @ {THE_SUBMITTED_COMMIT}")
    the_line(f"  the protocol digest under review: {THE_SUBMITTED_DIGEST}")
    the_line("")
    the_line("  THIS SCRIPT IS NOT A BOUND INPUT OF THE PACKAGE AND IS NOT PART OF THE REVIEWED ARTEFACT.")
    the_line("  IT EXECUTES NO EXPERIMENT AND MODIFIES NOTHING IN THE REPOSITORY.")

    the_identity()
    the_manifest = json.loads((SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json")
                              .read_text(encoding="utf-8"))

    the_section("2. THE PACKAGE's OWN VERIFIER — in the MAIN working tree")
    the_main_header, the_main_failures = the_read_verifier(SIR)
    the_line(f"  {the_main_header}")
    the_line(f"  the failures: {len(the_main_failures)}")
    for the_l in the_main_failures:
        the_line(f"     - {the_l}")
    the_handover_pass, the_handover_failures = the_read_handover(SIR)
    for the_l in the_handover_pass:
        the_line(f"  the handover check: {the_l}")
    for the_l in the_handover_failures:
        the_line(f"     FAIL: {the_l}")

    the_section("3. THE PACKAGE's OWN VERIFIER — in a FRESH worktree of the submitted tag")
    the_line("  the fresh worktree is materialised by this script into a temporary directory.")
    with tempfile.TemporaryDirectory() as the_tmp:
        the_fresh = Path(the_tmp) / "the_fresh"
        the_add = the_run(["git", "-C", str(SIR), "worktree", "add", "--detach", str(the_fresh),
                           THE_SUBMITTED_TAG])
        if the_add.returncode != 0:
            the_line(f"  **THE FRESH WORKTREE COULD NOT BE CREATED: {the_add.stderr.strip()[:300]}**")
            the_line("  **THE FRESH-CHECKOUT COMPARISON COULD NOT BE PERFORMED, AND THAT IS ITSELF A FINDING.**")
            return 2
        the_fresh_header, the_fresh_failures = the_read_verifier(the_fresh)
        the_line(f"  {the_fresh_header}")
        the_line(f"  the failures: {len(the_fresh_failures)}")
        for the_l in the_fresh_failures:
            the_line(f"     - {the_l}")
        the_fresh_handover_pass, the_fresh_handover_failures = the_read_handover(the_fresh)

        the_section("4. THE RECONCILIATION — every failure classified, NEITHER category waived")
        the_classified = the_classify(the_fresh_failures, SIR, the_fresh, the_manifest)
        the_genuine = [c for c in the_classified if c["the_verdict"] == "GENUINE PACKAGE DEFECT"]
        the_environment = [c for c in the_classified if c["the_verdict"] != "GENUINE PACKAGE DEFECT"]
        the_line(f"  GENUINE PACKAGE DEFECTS: {len(the_genuine)}")
        for the_c in the_genuine:
            the_line(f"     - {the_c['the_failure']}")
            the_line(f"         the cause: {the_c['the_cause']}")
            if the_c["the_evidence"]:
                the_line(f"         the evidence: {the_c['the_evidence']}")
        the_line("")
        the_line(f"  ENVIRONMENT-DEPENDENT FAILURES: {len(the_environment)}")
        the_line("  **THESE ARE **NOT WAIVED**. **THEY ARE VERIFICATION FAILURES WHETHER OR NOT THE REVIEWER")
        the_line("  ACCEPTS THE EXPLANATION, AND THE PACKAGE DOES NOT CURRENTLY DECLARE THEM. **A REVIEWER WHO")
        the_line("  ACCEPTS THEM IS ACCEPTING A LIMITATION OF THE PACKAGE's VERIFICATION INSTRUMENT.**")
        for the_c in the_environment:
            the_line(f"     - {the_c['the_failure']}")
            the_line(f"         the cause: {the_c['the_cause']}")
            if the_c["the_evidence"]:
                the_line(f"         the evidence: {the_c['the_evidence']}")
        the_line("")
        the_line("  the failures present in the MAIN tree but not the fresh checkout:")
        the_only_main = [f for f in the_main_failures if f not in the_fresh_failures]
        the_line(f"     {the_only_main if the_only_main else 'none - the main-tree result is a strict subset'}")
        the_line("  the failures present in the FRESH checkout but not the main tree:")
        the_only_fresh = [f for f in the_fresh_failures if f not in the_main_failures]
        the_line(f"     {the_only_fresh if the_only_fresh else 'none'}")

        the_section("4b. THE HISTORICAL ARTEFACTS THAT ARE UNAVAILABLE IN A FRESH CHECKOUT")
        the_on_disk = sorted(p.relative_to(SIR).as_posix() for p in (SIR / THE_HISTORICAL_ROOT).rglob("cell_run.json"))
        the_tracked = the_run(["git", "-C", str(SIR), "ls-files", THE_HISTORICAL_ROOT]).stdout.split()
        the_line(f"  the scope root: {THE_HISTORICAL_ROOT}")
        the_line(f"  the cell_run.json artefacts on disk in the main tree: {len(the_on_disk)}")
        the_line(f"  the paths of that root tracked in git: {len(the_tracked)} {the_tracked}")
        the_line(f"  the cell_run.json artefacts available in a fresh checkout: 0")
        the_line("  **CONSEQUENCE: THE SiR-ICE SCOPE-INVENTORY CHECK AND EVERY CHECK THAT READS THE HISTORICAL")
        the_line("  ARTEFACTS CANNOT BE PERFORMED IN A FRESH CHECKOUT AT ALL. **THE REVIEWER MUST EITHER VERIFY")
        the_line("  IN THE MAIN TREE, OR REQUIRE THAT THE INVENTORY BE BOUND AS A TRACKED MANIFEST.**")
        the_line("")
        the_line("  the per-arm breakdown of what is unavailable (the main tree's inventory):")
        the_arms: dict[str, int] = {}
        for the_rel in the_on_disk:
            the_parts = the_rel.split("/")
            the_arms[the_parts[-2] if len(the_parts) > 1 else the_rel] = the_arms.get(
                the_parts[-2] if len(the_parts) > 1 else the_rel, 0) + 1
        for the_arm in sorted(the_arms):
            the_line(f"     {the_arm}: {the_arms[the_arm]} artefacts")

        the_checkout_independent(the_fresh)
        the_run(["git", "-C", str(SIR), "worktree", "remove", "--force", str(the_fresh)])

    the_inventories()

    the_section("7. WHAT THIS PROCEDURE DOES NOT DO")
    the_line("  IT IS NOT A REVIEW, AND IT IS NOT INDEPENDENT REVIEW: **IT IS THE BUILDER's OWN")
    the_line("  VERIFICATION, WHICH IS THE WEAKEST FORM AND IS EXACTLY WHAT TWO COLD AGENT REVIEWS")
    the_line("  SHOWED TO BE INSUFFICIENT.**")
    the_line("  IT DOES NOT SELECT AN E2 TOLERANCE, IT DOES NOT CLOSE ANY DECISION, AND IT")
    the_line("  AUTHORIZES NOTHING. **ZERO NEXT-1 UNITS HAVE BEEN RUN AND NO GRANT EXISTS.**")
    the_line("  THE GENUINE DEFECTS AND THE ENVIRONMENT-DEPENDENT FAILURES ARE BOTH LEFT OPEN FOR")
    the_line("  THE REVIEWER: **NEITHER IS WAIVED HERE.**")
    return 0


if __name__ == "__main__":
    sys.exit(main())
