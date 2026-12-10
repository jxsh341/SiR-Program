"""Verify the three-workstream deliverables: NEXT-1, engineering evidence, fundraising base.

READ-ONLY. This executes no experiment and writes nothing. It checks that the new
documents exist, that they carry the required sections, that they agree with the
shared derived metrics and the NEXT-1 power analysis, and that the frozen
experimental evidence and the authorization package are untouched.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
DERIVED = SIR / "results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json"
POWER = SIR / "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json"
PACKAGE = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json"
EXPECTED_PACKAGE = "c3aef3b87c6566fc76a397caf7ffe64d8ff2827ad4b50d58abcf40252c664e20"

DOCS = {
    "the_next1_specification": SIR / "docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md",
    "the_workstream_charter": SIR / "docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md",
    "the_engineering_evidence": SIR / "docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md",
    "the_fundraising_evidence_base": SIR / "docs/SIR_FUNDRAISING_EVIDENCE_BASE_2026-12-10.md",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    for name, path in DOCS.items():
        check(path.exists(), f"missing document: {name} ({path})")

    derived = json.loads(DERIVED.read_text(encoding="utf-8"))
    power = json.loads(POWER.read_text(encoding="utf-8"))
    texts = {name: path.read_text(encoding="utf-8") for name, path in DOCS.items() if path.exists()}

    # THE POWER ARTEFACT: the fast exact test must be proved equal to the reference.
    validation = power["the_fast_exact_wilcoxon_validation"]
    check(validation["the_agrees_exactly"] is True, "the fast exact Wilcoxon does not match the reference")
    check(power["the_recommended_seed_count"] == 24, "the recommended seed count is not 24")
    check(power["the_sign_test_floor"]["the_minimum_same_direction_seeds_needed"] == 8,
          "the sign-test floor moved")
    m2_12 = power["the_models"]["M2_observed_shape"]["the_by_seed_count"]["12"]["the_power_holm_significant"]
    check(0.3 < m2_12 < 0.8, "the observed-shape power at n=12 moved materially")

    # THE NEXT-1 SPECIFICATION: every required element.
    spec = texts.get("the_next1_specification", "")
    for item in ("F1", "F2", "F3", "F4", "F5", "F6",
                 "full_content_shuffle", "scale_matched_noise", "stateless_substrate",
                 "pristine_restore", "ideal_drive", "misaligned_drive",
                 "identity dissociation", "outcome-blind drive",
                 "the controls sit at baseline", "stopping conditions", "the falsifier",
                 "24", "DESIGN ONLY", "NOT AUTHORIZED", "regression before spend",
                 "F7", "what NEXT-1 cannot establish"):
        check(item.lower() in spec.lower(), f"the NEXT-1 specification is missing: {item}")
    check("not authorized" in spec.lower() or "NOT AUTHORIZED" in spec, "the NEXT-1 authorization boundary is missing")

    # THE CHARTER: the baseline, the three workstreams, and the governance note.
    charter = texts.get("the_workstream_charter", "")
    for item in ("82bf570", "Scientific", "Engineering", "Commercial",
                 "Non-interference rules", "Dependency order", "governance",
                 "register", "Level 1", "NEXT-1"):
        check(item in charter, f"the charter is missing: {item}")
    check("not** written into" in charter or "is not written into" in charter,
          "the charter does not disclose that the register entry is not applied")

    # THE ENGINEERING DOSSIER: the facts, the boundaries, and the superseded list.
    engineering = texts.get("the_engineering_evidence", "")
    for item in ("ENGINEERING", "40,290", "336,245", "158.5", "4.84", "2.98", "9.41",
                 "3.59", "3.28", "3.32", "3.08", "2.28", "3.95", "7.00", "2.61",
                 "189.7", "72.8", "113.0", "258.8", "path gate", "mutation",
                 "What is NOT proven", "Superseded sources", "WITHDRAWN",
                 "Contract E1", "Contract E2", "4.81", "0.83", "0.2", "18 tests",
                 "1,863", "11/11", "no substrate backend", "memory bus",
                 "background-class", "Pinning is output-neutral", "47 of 47"):
        check(item in engineering, f"the engineering dossier is missing: {item}")

    # THE FUNDRAISING BASE: the boundary, the prohibitions, the safe language.
    fundraising = texts.get("the_fundraising_evidence_base", "")
    for item in ("Level 1", "must NOT be made", "Holm-adjusted p", "5/12", "0.078125",
                 "MN9_L", "safe positioning", "diligence gaps", "no external document",
                 "GNN + state-space-model", "GNG521", "run-007", "ADMISSION_UNSAFE", "1,863",
                 "DESIGN ONLY", "all six categories were demonstrated",
                 "recourse" if False else "reconciled BEFORE any investor use",
                 "no substrate backend", "external replication"):
        check(item.lower() in fundraising.lower(), f"the fundraising evidence base is missing: {item}")
    # **THE ALS MUST NOT BE DESCRIBED AS A SPIKING NETWORK.
    for wrong in ("a spiking artificial nervous system", "spiking artificial CNS"):
        check(wrong.lower() not in fundraising.lower(),
              f"the fundraising base mis-describes the ALS as spiking: {wrong!r}")
    check("not a spiking network" in fundraising, "the fundraising base does not state the ALS's architecture correctly")
    for prohibited in ("AGI", "human-equivalent", "general or episodic memory", "Level 2 achieved"):
        check(prohibited in fundraising, f"the fundraising base does not name the prohibited claim: {prohibited}")

    # THE SHARED NUMBERS MUST AGREE WITH THE DERIVED METRICS.
    interaction = derived["primary_contrasts_on_L1"]["I"]
    check(abs(interaction["mean_difference"] - 0.2899305555555556) < 1e-12, "the derived interaction moved")
    for name in ("the_next1_specification", "the_workstream_charter", "the_fundraising_evidence_base"):
        text = texts[name]
        check("+0.2899" in text, f"{name}: missing the shared interaction estimate")
        check("0.078125" in text, f"{name}: missing the shared Holm-adjusted p")
        check("+0.1337" in text or "0.1337" in text, f"{name}: missing the corrected R3 mean")
    check("2/12" in fundraising and "5/12" in fundraising, "the fundraising base is missing the baseline counts")
    # **THE ENGINEERING DOSSIER MUST **NOT** CARRY THE COGNITIVE NUMBERS. **THAT IS
    # THE BOUNDARY BEING TESTED, NOT A MISSING VALUE.
    for cognitive in ("0.2899", "0.078125", "Holm", "L1", "R3", "probe accuracy"):
        check(cognitive not in engineering,
              f"the engineering dossier carries the cognitive quantity {cognitive!r}, which breaks the separation")

    # THE FROZEN EVIDENCE AND THE AUTHORIZATION PACKAGE ARE UNTOUCHED.
    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    check(sha256(PACKAGE) == EXPECTED_PACKAGE, "the authorization package digest changed")
    for relative, expected in package["bindings_resolved"].items():
        if relative.startswith("ALS/"):
            path = Path(r"C:\Users\user\Artificial Learning System\artificial_cns") / relative.split("/", 1)[1]
        elif relative.startswith("ICARUS/"):
            path = Path(r"C:\Users\user\fly-cognition") / relative.split("/", 1)[1]
        else:
            path = SIR / relative
        check(path.exists(), f"bound file missing: {relative}")
        if path.exists():
            check(sha256(path) == expected, f"bound file changed: {relative}")

    # THE INSTRUMENT FILES THE NEXT-1 SPECIFICATION NAMES MUST NOT HAVE BEEN TOUCHED.
    for relative in ("prototypes/sir_ice_harness.py", "prototypes/sir_ice_analyser.py"):
        check(relative in package["bindings_resolved"], f"{relative} is expected to be bound")
        check(sha256(SIR / relative) == package["bindings_resolved"][relative],
              f"the instrument file was modified: {relative}")

    status = subprocess.run(["git", "-C", str(SIR), "status", "--porcelain"],
                            capture_output=True, text=True).stdout.strip()
    allowed = {
        "docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md",
        "docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md",
        "docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md",
        "docs/SIR_FUNDRAISING_EVIDENCE_BASE_2026-12-10.md",
        "scripts/sir_verify_three_workstream_deliverables.py",
        "docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md",
        "docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md",
        "docs/SIR_FUNDRAISING_EVIDENCE_BASE_2026-12-10.md",
        "scripts/sir_next1_power_analysis.py",
        "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json",
        "scripts/sir_verify_three_workstream_deliverables.py",
    }
    for line in status.splitlines():
        if not line.strip():
            continue
        relative = line.split(None, 1)[-1].strip().strip('"').replace("\\", "/")
        check(relative in allowed, f"an unexpected working-tree change exists: {relative}")

    if failures:
        print(f"FAIL: {len(failures)} check(s) failed")
        for failure in failures:
            print(f" - {failure}")
        return 1
    print("PASS: all three-workstream deliverable checks")
    print(" - NEXT-1 specification carries F1-F7, every arm, the acceptance and stopping criteria, and the seed count")
    print(f" - the power analysis recommends {power['the_recommended_seed_count']} seeds and its fast exact test matches the reference")
    print(" - the charter fixes 82bf570 as the baseline and discloses that the register entry is not applied")
    print(" - the engineering dossier carries the measured facts, the boundaries and the superseded list")
    print(" - the fundraising base carries the prohibitions and the safe positioning language")
    print(f" - {len(package['bindings_resolved'])} bound files intact; package digest unchanged; instrument files untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
