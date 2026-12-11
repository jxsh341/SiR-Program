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
  6. the identity instrumentation works: a well-attested probe is accepted, a
     tampered record is rejected, and a probe that cannot establish identity
     fails closed;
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
import json
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))

from prototypes import sir_next1_execution_identity as identity_mod  # noqa: E402

MANIFEST = SIR / "authorization/ungranted/sir_next1_preregistration_manifest.json"
PROTOCOL = SIR / "docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"
PACKAGE = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json"
EXPECTED_PACKAGE = "c3aef3b87c6566fc76a397caf7ffe64d8ff2827ad4b50d58abcf40252c664e20"
NEXT1_RESULT_ROOT = SIR / "results/sir_next1_runs"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(SIR), *args], capture_output=True, text=True).stdout.strip()


EXTERNAL_REPOS = {
    "ALS": Path(r"C:\Users\user\Artificial Learning System\artificial_cns"),
    "ICARUS": Path(r"C:\Users\user\fly-cognition"),
}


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
                f"the {the_prefix} LIVE TREE has drifted from the frozen bindings for "
                f"{len(the_live_drift)} file(s) ({', '.join(the_live_drift)}) - the repository has moved on since the "
                "package was frozen; the bindings are satisfied by the pinned commit, not by the live tree")
    the_forms_summary = ", ".join(
        f"the {the_prefix}: {the_counts['blob']} by blob bytes and {the_counts['checkout']} by checkout bytes"
        for the_prefix, the_counts in sorted(the_forms.items()))
    if len({tuple(sorted(the_counts.items())) for the_counts in the_forms.values()}) > 1:
        the_findings.append(
            f"the two external repositories are bound in DIFFERENT FORMS ({the_forms_summary}) - the binding form is "
            "platform-dependent for at least one of them, and NEXT-1 must bind both in one platform-independent form")
    return the_findings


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

    # 2. THE INPUT DIGESTS.
    for the_relative, the_record in the_manifest["the_inputs"].items():
        the_path = SIR / the_relative
        check(the_path.exists(), f"a bound input is missing: {the_relative}")
        if the_path.exists():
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
    the_record = identity_mod.resolve_execution_identity(
        backend_probe=lambda: the_probe,
        intended_backend_id="icarus_reference",
        config_digest="d" * 64,
        receipt_digest="e" * 64,
        equivalence_contract=identity_mod.E1_EXACT_BITWISE,
        recorded_at_utc="2026-12-11T00:00:00Z")
    the_body = the_record.as_record()
    for the_key in the_identity_schema["required"]:
        check(the_key in the_body, f"the identity record lacks the schema's required key {the_key}")
    for the_key in the_identity_schema["properties"]:
        check(the_key in the_body, f"the identity record lacks the schema's property {the_key}")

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
            config_digest="d" * 64, receipt_digest="e" * 64)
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
    the_historical = list((SIR / "results/sir_ice_runs").rglob("cell_run.json"))
    check(len(the_historical) == 240, f"the SiR-ICE scope root holds {len(the_historical)} units, not 240")
    the_with_identity = [p for p in the_historical
                          if "the_execution_identity" in p.read_text(encoding="utf-8")]
    check(not the_with_identity,
          f"backend identity appears to have been retrofitted into {len(the_with_identity)} historical artefacts")

    # 10. THE FROZEN EVIDENCE AND THE PACKAGE ARE UNTOUCHED.
    check(sha256(PACKAGE) == EXPECTED_PACKAGE, "the authorization package digest changed")
    the_package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    for the_relative, the_expected in the_package["bindings_resolved"].items():
        if the_relative.startswith(("ALS/", "ICARUS/")):
            continue  # **THE EXTERNAL REPOS ARE VERIFIED BY RECONSTRUCTION BELOW.**
        the_path = SIR / the_relative
        check(the_path.exists(), f"a bound file is missing: {the_relative}")
        if the_path.exists():
            check(sha256(the_path) == the_expected, f"a bound file changed: {the_relative}")
    the_external_findings = verify_external_bindings_by_reconstruction(the_package)
    for the_finding in the_external_findings:
        if "LIVE TREE has drifted" in the_finding:
            print(f"NOTE: {the_finding}")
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
