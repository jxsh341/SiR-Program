"""Derive the shared metrics for the SiR-ICE interpretation and Level 2 gap report.

READ-ONLY against every experimental artefact. This script executes no substrate,
trains nothing and changes no frozen result. It reads the corrected reanalysis and
control-arm analysis, and writes ONE NEW derived report.

Two distinctions are enforced:
* Amendment 2 §5.1 defines the interaction's cell inputs as L1 changes, whereas
  ANALYSIS.json's `cell_scores` uses raw P2 accuracy. Both are preserved; the
  preregistered L1-based recomputation is the report's primary analysis.
* The shuffled-response control leaves MN9_L intact, although Amendment 2 §4.3
  identifies MN9_L as the only cue-specific signal at the cue-only probe. Its
  result is therefore a limitation on the control, not a passed attribution test.
"""
from __future__ import annotations

import hashlib
import json
import statistics
import sys
from pathlib import Path
from typing import Iterable

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))

from prototypes.sir_ice_analyser import (  # noqa: E402
    bootstrap_ci,
    check_symmetry,
    holm_correction,
    sign_test,
    wilcoxon_signed_rank_exact,
)

OUT = SIR / "results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json"
SOURCE_NAMES = (
    "REANALYSIS_OF_THE_COMPLETED_UNITS.json",
    "ANALYSIS.json",
    "CONTROL_ARM_ANALYSIS.json",
    "TWELFTH_PRISTINE_RESTORE_REPEAT.json",
    "SIX_ARM_CONSOLIDATION.json",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mean(values: Iterable[float]) -> float:
    items = list(values)
    if not items:
        raise ValueError("mean() requires at least one value")
    return float(statistics.mean(items))


def main() -> int:
    source_dir = SIR / "results/sir_ice_analysis"
    reanalysis = json.loads((source_dir / SOURCE_NAMES[0]).read_text(encoding="utf-8"))
    old_analysis = json.loads((source_dir / SOURCE_NAMES[1]).read_text(encoding="utf-8"))
    controls = json.loads((source_dir / SOURCE_NAMES[2]).read_text(encoding="utf-8"))
    repeat = json.loads((source_dir / SOURCE_NAMES[3]).read_text(encoding="utf-8"))

    by_seed = {}
    for unit in reanalysis["the_units"]:
        cell, seed_restart = unit["the_identity"].split("_seed")
        seed = int(seed_restart.split("_restart")[0])
        by_seed.setdefault(seed, {}).setdefault(cell, []).append(unit)

    contrast_names = ("C1-C0", "C2-C0", "C3-C1", "C3-C2", "I")
    differences = {name: [] for name in contrast_names}
    per_seed_l1 = []
    for seed, cells in sorted(by_seed.items()):
        scores = {
            cell: mean(u["the_corrected_endpoints"]["learning"]["L1_probe_accuracy_change"]
                       for u in cells[cell])
            for cell in ("C0", "C1", "C2", "C3")
        }
        values = {
            "C1-C0": scores["C1"] - scores["C0"],
            "C2-C0": scores["C2"] - scores["C0"],
            "C3-C1": scores["C3"] - scores["C1"],
            "C3-C2": scores["C3"] - scores["C2"],
            "I": scores["C3"] - scores["C1"] - scores["C2"] + scores["C0"],
        }
        for name, value in values.items():
            differences[name].append(value)
        per_seed_l1.append({"seed": seed, "L1_scores": scores, "contrasts": values})

    raw_p = {name: wilcoxon_signed_rank_exact(values)["p_value"]
             for name, values in differences.items()}
    holm = holm_correction(raw_p)
    primary = {}
    for name, values in differences.items():
        primary[name] = {
            "n": len(values),
            "mean_difference": mean(values),
            "per_seed_differences": values,
            "ci_95": bootstrap_ci(values),
            "wilcoxon_signed_rank_exact": wilcoxon_signed_rank_exact(values),
            "sign_test": sign_test(values),
            "holm_adjusted_p": holm[name],
            "symmetry_check": check_symmetry(values),
            "meets_minimum_effect": abs(mean(values)) >= 0.10,
        }

    endpoint_summary = {}
    supporting_p2 = {}
    per_seed_endpoints = []
    for cell in ("C0", "C1", "C2", "C3"):
        units = [u for seed in by_seed.values() for u in seed[cell]]
        endpoints = [u["the_corrected_endpoints"] for u in units]
        accuracies = [u["the_corrected_probe_accuracy"] for u in units]

        def endpoint_values(path):
            result = []
            for endpoint in endpoints:
                item = endpoint
                for key in path:
                    item = item.get(key, {}) if isinstance(item, dict) else None
                if item is not None:
                    result.append(item)
            return result

        endpoint_summary[cell] = {
            "n_units": len(units),
            "L1_mean": mean(endpoint_values(["learning", "L1_probe_accuracy_change"])),
            "L1_pass_n": sum(endpoint_values(["learning", "L1_pass"])),
            "learned_flag_n": sum(endpoint_values(["learning", "learned"])),
            "L2_als_state_identifier_n": sum(endpoint_values(["learning", "L2_als_state_identifier"])),
            "L3_icarus_state_identifier_n": sum(endpoint_values(["learning", "L3_icarus_state_identifier"])),
            "R1_state_restoration_n": sum(endpoint_values(["retention", "R1_state_restoration"])),
            "R2_memory_available_n": sum(endpoint_values(["retention", "R2_memory_available"])),
            "R3_vs_pristine_mean": mean(endpoint_values(["retention", "R3_vs_pristine_restore"])),
            "R3_pass_n": sum(endpoint_values(["retention", "R3_pass"])),
            "R3_drop_mean": mean(endpoint_values(["retention", "R3_drop"])),
            "A1_mean": mean(endpoint_values(["adaptation", "A1_change"])),
            "A1_pass_n": sum(endpoint_values(["adaptation", "A1_pass"])),
            "A4_state_changed_n": sum(endpoint_values(["adaptation", "A4_state_changed"])),
            "A5_contrast_mean": mean(endpoint_values(["adaptation", "A5_erasure_contrast", "contrast"])),
            "A5_pass_n": sum(endpoint_values(["adaptation", "A5_erasure_contrast", "pass"])),
        }
        seed_means = [mean(u["the_corrected_probe_accuracy"]["probes"] for u in by_seed[seed][cell])
                      for seed in sorted(by_seed)]
        supporting_p2[cell] = {
            "unit_mean_probe_accuracy": mean(a["probes"] for a in accuracies),
            "per_seed_mean_probe_accuracy": seed_means,
            "seeds_above_exact_test_baseline": sum(value > 0.5 for value in seed_means),
            "seeds_counted": len(seed_means),
            "required": 10,
            "baseline": 0.5,
        }

    for seed, cells in sorted(by_seed.items()):
        per_seed_endpoints.append({
            "seed": seed,
            "R3_vs_pristine": {
                cell: mean(u["the_corrected_endpoints"]["retention"]["R3_vs_pristine_restore"]
                           for u in cells[cell]) for cell in ("C0", "C1", "C2", "C3")
            },
            "A1_change": {
                cell: mean(u["the_corrected_endpoints"]["adaptation"]["A1_change"]
                           for u in cells[cell]) for cell in ("C0", "C1", "C2", "C3")
            },
        })

    report = {
        "schema": "sir-ice-consolidated-derived-metrics-v1",
        "evidence_scope": {
            "primary_units": reanalysis["the_n_units"],
            "control_units_in_analysis": controls["the_n_units"],
            "corrective_repeat_units": repeat["the_n_units"],
            "valid_units_total": 240,
            "no_execution": True,
            "no_experimental_artefact_modified": True,
        },
        "source_artifacts": {
            name: {"path": f"results/sir_ice_analysis/{name}", "sha256": sha256(source_dir / name)}
            for name in SOURCE_NAMES
        },
        "method": {
            "primary_basis": "Amendment 2 §5.1: each C is the L1 after-minus-before probe accuracy change",
            "statistics": "the bound analyser's own exact Wilcoxon, sign test, Holm, bootstrap CI and symmetry functions",
            "baseline_rule": "majority-class rate of the exact test split; 0.5 in all four cells",
            "minimum_effect": 0.10,
            "required_seeds_above_baseline": 10,
            "sign_test_floor_at_12_seeds": 0.000488,
        },
        "primary_contrasts_on_L1": primary,
        "per_seed_on_L1": per_seed_l1,
        "existing_ANALYSIS_raw_P2_primary_contrasts": old_analysis["primary_contrasts"],
        "raw_P2_supporting_measurements": supporting_p2,
        "endpoint_summary_by_cell": endpoint_summary,
        "per_seed_retention_and_adaptation": per_seed_endpoints,
        "control_arms_P2": controls["the_control_arms"],
        "control_arms_reachable_block": controls["the_control_arms_on_their_reachable_block"],
        "restoration_check": controls["the_S3_restoration_check"],
        "corrective_repeat": {
            "R3_gap": repeat["the_R3_gap"],
            "probe_blocks": repeat["the_probe_blocks"],
            "bound_verifier": repeat["the_bound_verifier"],
        },
        "analysis_discrepancies_preserved": [
            {
                "id": "D-PRIMARY-1",
                "finding": "ANALYSIS.json computes primary contrasts from raw P2 accuracy (`cell_scores` reads `probes.accuracy`), while Amendment 2 §5.1 defines each C as the L1 change.",
                "handling": "The report uses the L1-based recomputation above and preserves the raw-P2 analysis for comparison; no result file is rewritten and no unit is re-executed.",
            },
            {
                "id": "D-BASELINE-1",
                "finding": "ANALYSIS.json's supporting-measurement block carries null `seeds_above_baseline` values.",
                "handling": "This artifact recomputes the counts from the corrected per-seed P2 accuracies; C0/C1/C2/C3 = 2/0/2/5 of 12 respectively.",
            },
            {
                "id": "D-CONTROL-1",
                "finding": "The shuffled-response arm permutes cue/sugar/bitter but leaves MN9_L intact. Amendment 2 §4.3 identifies MN9_L as the only cue-specific signal at the cue-only probe. The arm also OUTPERFORMS C3 by +0.2500 instead of sitting at baseline.",
                "handling": "The arm is a limited attribution control, not evidence that intact response content is necessary; the preregistered requirement that shuffled/random controls sit at baseline is not met.",
            },
            {
                "id": "D-CONTROL-2",
                "finding": "random_channel's behavioural result is informative, but its delivery receipt records substrate rates before the channel is replaced and cannot establish what ALS received.",
                "handling": "The limitation is preserved; no claim about the received noise is made from that receipt.",
            },
        ],
        "not_established": [
            "family-wise significance of the interaction (Holm-adjusted p = 0.078125 > 0.05)",
            "the >=10/12 seeds-above-baseline capability requirement in every cell (C0/C1/C2/C3 = 2/0/2/5)",
            "adaptation under the changed contingency",
            "general reasoning, general/episodic memory, or SiR Level 2",
        ],
    }
    OUT.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    print(f"primary units: {report['evidence_scope']['primary_units']}; control analysis units: {report['evidence_scope']['control_units_in_analysis']}")
    for name, stats in primary.items():
        print(f"{name}: mean={stats['mean_difference']:+.9f}; Holm={stats['holm_adjusted_p']}")
    print("P2 seeds above baseline:", {k: v["seeds_above_exact_test_baseline"] for k, v in supporting_p2.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
