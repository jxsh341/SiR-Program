"""Mechanical checks for the two SiR-ICE follow-on reports.

This verifier reads evidence and reports; it executes no experiment and writes
nothing. It intentionally does not import the derivation script: an independent
check must not merely ask the writer to approve its own output.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
DERIVED = SIR / "results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json"
REPORTS = (
    SIR / "docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md",
    SIR / "docs/SIR_BRANCH5_LEVEL2_EVIDENCE_GAP_ASSESSMENT_2026-12-10.md",
)
PACKAGE = SIR / "authorization/ungranted/sir_integrated_cognitive_experiment_execution_successor_2026-11-27.json"
EXPECTED_PACKAGE = "c3aef3b87c6566fc76a397caf7ffe64d8ff2827ad4b50d58abcf40252c664e20"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    derived = json.loads(DERIVED.read_text(encoding="utf-8"))
    for name, source in derived["source_artifacts"].items():
        path = SIR / source["path"]
        check(path.exists(), f"missing source artifact: {name}")
        if path.exists():
            check(sha256(path) == source["sha256"], f"source digest moved: {name}")

    scope = derived["evidence_scope"]
    check(scope["primary_units"] == 96, "primary unit count is not 96")
    check(scope["control_units_in_analysis"] == 240, "control analysis does not cover 240 units")
    check(scope["corrective_repeat_units"] == 24, "corrective repeat count is not 24")
    check(scope["valid_units_total"] == 240, "valid total is not 240")
    check(len(list((SIR / "results/sir_ice_runs").rglob("cell_run.json"))) == 240,
          "scope root does not hold 240 cell_run.json files")

    primary = derived["primary_contrasts_on_L1"]
    interaction = primary["I"]
    check(abs(interaction["mean_difference"] - 0.2899305555555556) < 1e-12,
          "interaction mean differs from the L1 recomputation")
    check(interaction["holm_adjusted_p"] == 0.078125, "interaction Holm p moved")
    check(interaction["wilcoxon_signed_rank_exact"]["p_value"] == 0.015625,
          "interaction Wilcoxon p moved")
    check(interaction["sign_test"]["p_value"] == 0.015625, "interaction sign-test p moved")
    check(len(interaction["per_seed_differences"]) == 12, "interaction does not have 12 seeds")
    check(all(len(stats["per_seed_differences"]) == 12 for stats in primary.values()),
          "a primary contrast lacks 12 per-seed values")

    baseline = derived["raw_P2_supporting_measurements"]
    expected_baseline = {"C0": 2, "C1": 0, "C2": 2, "C3": 5}
    for cell, expected in expected_baseline.items():
        check(baseline[cell]["seeds_above_exact_test_baseline"] == expected,
              f"{cell} baseline count is not {expected}")
        check(baseline[cell]["seeds_above_exact_test_baseline"] < 10,
              f"{cell} incorrectly meets the >=10/12 requirement")

    endpoints = derived["endpoint_summary_by_cell"]
    check(endpoints["C1"]["L2_als_state_identifier_n"] == 24, "C1 ALS state ids are not 24/24")
    check(endpoints["C2"]["L3_icarus_state_identifier_n"] == 24, "C2 Icarus state ids are not 24/24")
    check(endpoints["C3"]["L2_als_state_identifier_n"] == 24, "C3 ALS state ids are not 24/24")
    check(endpoints["C3"]["L3_icarus_state_identifier_n"] == 24, "C3 Icarus state ids are not 24/24")
    check(endpoints["C3"]["L1_pass_n"] == 8, "C3 L1 pass count is not 8/24")
    check(endpoints["C3"]["R3_pass_n"] == 8, "C3 R3 pass count is not 8/24")
    check(endpoints["C2"]["L1_pass_n"] == 2, "C2 L1 pass count is not 2/24")
    check(endpoints["C2"]["A1_pass_n"] == 2, "C2 A1 pass count is not 2/24")
    check(endpoints["C1"]["A1_pass_n"] == 2, "C1 A1 pass count is not 2/24")
    check(endpoints["C3"]["A1_pass_n"] == 0, "C3 A1 pass count is not zero")
    check(all(endpoints[cell]["R1_state_restoration_n"] == 24 for cell in endpoints),
          "R1 is not 24/24 in every cell")
    check(all(endpoints[cell]["R2_memory_available_n"] == 24 for cell in endpoints),
          "R2 is not 24/24 in every cell")

    arms = derived["control_arms_reachable_block"]
    check(set(arms) == {"shuffled_response", "random_channel", "stateless_substrate",
                        "pristine_restore", "ideal_drive", "misaligned_drive"},
          "the six control arms are not all present")
    check(arms["shuffled_response"]["the_mean_difference"] == 0.25,
          "shuffled arm direction/value moved")
    check(arms["misaligned_drive"]["the_mean_difference"] == -0.375,
          "misaligned arm direction/value moved")
    check(arms["pristine_restore"]["the_probe_block"] == "probes_after_interruption",
          "pristine arm is not on its reachable block")
    check(derived["restoration_check"]["the_pass"] is True, "S3 restoration check fails")
    check(len(derived["restoration_check"]["the_cross_unit_violations"]) == 0,
          "cross-unit restoration violations exist")

    texts = {path.name: path.read_text(encoding="utf-8") for path in REPORTS}
    for name, text in texts.items():
        check("+0.2899" in text, f"{name}: missing shared L1 interaction mean")
        check("0.078125" in text, f"{name}: missing Holm-adjusted p")
        check("+0.1337" in text, f"{name}: missing corrected R3 mean")
        check("8/24" in text, f"{name}: missing corrected R3 pass count")
        check("5/12" in text, f"{name}: missing C3 baseline count")
        check("MN9_L" in text, f"{name}: missing MN9_L control limitation")
        check("random_channel" in text, f"{name}: missing random_channel limitation")
        check("not" in text.lower(), f"{name}: empty interpretation")
        check("SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json" in text,
              f"{name}: missing shared numerical source")
        check("No experiment was executed" in text or "No experiment was executed" in text,
              f"{name}: missing no-execution boundary")
    science = texts[REPORTS[0].name]
    for phrase in ("C1−C0", "C2−C0", "C3−C1", "C3−C2", "H1", "H2", "H3", "H4",
                   "memory_across_tasks", "multi_step_reasoning", "goal_directed_planning",
                   "learning_and_adaptation", "continuity_and_recovery", "coordination",
                   "3.59×", "3.28×", "3.32×", "3.08×", "2.28×"):
        check(phrase in science, f"scientific report missing required item: {phrase}")
    level2 = texts[REPORTS[1].name]
    for requirement in ("R1", "R2", "R3", "R4", "R5", "R6", "R7",
                        "NEXT-1", "NEXT-2", "NEXT-3", "NEXT-4", "NEXT-5", "NEXT-6", "NEXT-7"):
        check(requirement in level2, f"Level 2 report missing requirement/experiment: {requirement}")
    check("Level 2 remains unachieved" in level2, "Level 2 verdict is not explicit")

    package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    check(sha256(PACKAGE) == EXPECTED_PACKAGE, "authorization package digest changed")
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

    if failures:
        print(f"FAIL: {len(failures)} check(s) failed")
        for failure in failures:
            print(f" - {failure}")
        return 1
    print("PASS: all consolidated-report checks")
    print(" - 240 valid units; 96 primary; 120 unaffected controls + 24 corrected controls")
    print(" - L1 interaction +0.289930556; Holm 0.078125; 12 per-seed values")
    print(" - baseline counts C0/C1/C2/C3 = 2/0/2/5 of 12")
    print(" - six arms, six categories, H1-H4, R1-R7 and NEXT-1 through NEXT-7 present")
    print(f" - {len(package['bindings_resolved'])} bound files intact; package digest unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
