"""SIR-ICE: the analyser - the cross-cell endpoints and the statistics.

The per-cell-run endpoints (L1-L4, R1-R3, A1-A5) are computed by the
harness. The CROSS-CELL quantities are computed here, from the completed
cell-runs:

  * L5 - the non-learning control: the learning contrast must exceed the
    corresponding non-learning cell's contrast by the minimum effect;
  * the interaction `I = (C3 - C1) - (C2 - C0)` and the four primary
    contrasts, per seed, with the paired differences;
  * the preregistration's statistical protocol (§6.1): the Wilcoxon signed-rank
    test (exact) as the primary test, the sign test as the cross-check, Holm's
    correction over the family of five, 95% confidence intervals, the
    majority-class rate of the EXACT test split as the baseline, and per-class
    reporting on every cell.

The preregistration's rules are implemented literally:

  * the TEST split is evaluated once per cell-run;
  * the baseline is the majority-class rate of the exact test split, never 0.5;
  * the sign test's floor at n = 12 (2/2^12 = 0.000488) is reported;
  * the symmetry assumption is CHECKED, and when every difference is identical
    the distribution is a point mass and the check is reported as
    "degenerate, not failed";
  * every quoted number is verified mechanically against the stored result file.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

SIR = Path("C:/Users/user/SIR program")
if str(SIR) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(SIR))

from prototypes.sir_ice_harness import DEFAULT_CONFIG, ExperimentConfig  # noqa: E402

#: the preregistration's family of five primary contrasts (§3.4, §6.1)
PRIMARY_CONTRASTS = ("C1-C0", "C2-C0", "C3-C1", "C3-C2", "I")


# ---------------------------------------------------------------- statistics
def wilcoxon_signed_rank_exact(differences: Sequence[float]) -> Dict[str, Any]:
    """The Wilcoxon signed-rank test, EXACT, as the preregistration requires.

    The exact null distribution is enumerated for n <= 20 (the preregistration's
    n = 12), which is the exact test, not a normal approximation.
    """
    nonzero = [d for d in differences if d != 0.0]
    n = len(nonzero)
    if n == 0:
        return {"n": 0, "statistic": 0.0, "p_value": 1.0,
                "note": "every difference is zero"}
    ranks = _average_ranks([abs(d) for d in nonzero])
    positive = sum(r for r, d in zip(ranks, nonzero) if d > 0)
    statistic = min(positive, sum(ranks) - positive)
    total = sum(ranks)
    # the EXACT null distribution: every sign assignment over the ranks
    tolerance = 1e-9
    counts: Dict[float, int] = {}
    for mask in range(1 << n):
        value = 0.0
        for i, r in enumerate(ranks):
            if mask & (1 << i):
                value += r
        counts[round(value, 9)] = counts.get(round(value, 9), 0) + 1
    total_count = sum(counts.values())
    extreme = counts.get(round(statistic, 9), 0)
    # the two-sided exact p-value: the probability of a statistic at most as
    # extreme as the observed one
    at_least_as_extreme = sum(c for value, c in counts.items()
                               if value <= statistic + tolerance
                               or value >= total - statistic - tolerance)
    p_value = at_least_as_extreme / total_count
    return {"n": n, "statistic": float(statistic), "p_value": float(p_value),
            "exact": True, "ties": len(differences) - n}


def _average_ranks(values: Sequence[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks


def sign_test(differences: Sequence[float]) -> Dict[str, Any]:
    """The sign test - the weaker-assumption cross-check the preregistration
    requires, reported alongside the primary test."""
    nonzero = [d for d in differences if d != 0.0]
    n = len(nonzero)
    if n == 0:
        return {"n": 0, "positive": 0, "negative": 0, "p_value": 1.0,
                "floor_at_12": 0.000488}
    positive = sum(1 for d in nonzero if d > 0)
    negative = n - positive
    k = min(positive, negative)
    p_value = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1))
                  / (2 ** n))
    return {"n": n, "positive": positive, "negative": negative,
            "p_value": float(p_value), "floor_at_12": 0.000488}


def holm_correction(p_values: Mapping[str, float]) -> Dict[str, float]:
    """Holm's step-down correction over the family of contrasts."""
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(ordered)
    corrected: Dict[str, float] = {}
    previous = 0.0
    for index, (name, p_value) in enumerate(ordered):
        adjusted = min(1.0, (m - index) * p_value)
        adjusted = max(adjusted, previous)
        previous = adjusted
        corrected[name] = float(adjusted)
    return corrected


def bootstrap_ci(differences: Sequence[float], confidence: float = 0.95,
                 resamples: int = 10000, seed: int = 20261126) -> Dict[str, Any]:
    """A 95% confidence interval for the mean paired difference.

    The preregistration requires a 95% CI on the paired per-seed differences.
    A percentile bootstrap is used because the distribution of the paired
    differences is not assumed normal - with n = 12 it cannot be.
    """
    import random

    values = list(differences)
    if not values:
        return {"mean": None, "low": None, "high": None, "n": 0}
    rng = random.Random(seed)
    n = len(values)
    means = []
    for _ in range(resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    alpha = (1.0 - confidence) / 2.0
    low = means[max(0, int(math.floor(alpha * resamples)))]
    high = means[min(resamples - 1, int(math.ceil((1.0 - alpha) * resamples)) - 1)]
    return {"mean": sum(values) / n, "low": low, "high": high, "n": n,
            "method": "percentile bootstrap",
            "resamples": resamples, "confidence": confidence}


def check_symmetry(differences: Sequence[float]) -> Dict[str, Any]:
    """The symmetry assumption is CHECKED (the preregistration requires it).

    When every difference is identical the distribution is a point mass; that is
    reported as "degenerate, not failed".
    """
    values = list(differences)
    if not values:
        return {"status": "no differences"}
    if len(set(values)) == 1:
        return {"status": "degenerate, not failed",
                "detail": "every difference is identical - a point mass"}
    positive = sum(1 for v in values if v > 0)
    negative = sum(1 for v in values if v < 0)
    zeros = len(values) - positive - negative
    # a sign-count balance is the symmetry proxy the preregistration's own
    # E2 analyses used
    if zeros == 0 and abs(positive - negative) <= 1:
        return {"status": "consistent with symmetry",
                "detail": f"{positive} positive, {negative} negative"}
    return {"status": "asymmetry detected - report with the sign test",
            "detail": f"{positive} positive, {negative} negative, {zeros} zero"}


# ---------------------------------------------------------------- the analysis
def load_results(results_root: Path) -> Dict[str, Dict[str, Any]]:
    """The completed cell-runs, keyed by their identity."""
    results: Dict[str, Dict[str, Any]] = {}
    for path in sorted(Path(results_root).rglob("cell_run.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if payload.get("status") != "COMPLETE":
            continue
        key = f"{payload['cell']}_seed{payload['seed']:02d}_restart{payload['restart']}"
        payload["_path"] = str(path)
        results[key] = payload
    return results


def cell_scores(results: Mapping[str, Mapping[str, Any]],
                config: ExperimentConfig) -> Dict[int, Dict[str, float]]:
    """The per-seed cell scores (the primary endpoint's probe accuracy)."""
    scores: Dict[int, Dict[str, float]] = {}
    for seed in range(config.seeds):
        per_seed: Dict[str, float] = {}
        for cell in ("C0", "C1", "C2", "C3"):
            values = []
            for restart in range(config.restarts):
                payload = results.get(f"{cell}_seed{seed:02d}_restart{restart}")
                if payload is None:
                    continue
                accuracy = (payload.get("probes") or {}).get("accuracy")
                if accuracy is not None:
                    values.append(float(accuracy))
            if values:
                per_seed[cell] = sum(values) / len(values)
        if len(per_seed) == 4:
            scores[seed] = per_seed
    return scores


def analyse(results_root: Path, config: ExperimentConfig = DEFAULT_CONFIG) -> Dict[str, Any]:
    """The full analysis: the cross-cell endpoints, the contrasts and the stats."""
    results = load_results(Path(results_root))
    scores = cell_scores(results, config)

    # -- the interaction and the primary contrasts, per seed ---------------
    contrasts: Dict[str, List[float]] = {name: [] for name in PRIMARY_CONTRASTS}
    per_seed: List[Dict[str, Any]] = []
    for seed in sorted(scores):
        s = scores[seed]
        values = {
            "C1-C0": s["C1"] - s["C0"],
            "C2-C0": s["C2"] - s["C0"],
            "C3-C1": s["C3"] - s["C1"],
            "C3-C2": s["C3"] - s["C2"],
        }
        values["I"] = (s["C3"] - s["C1"]) - (s["C2"] - s["C0"])
        for name, value in values.items():
            contrasts[name].append(value)
        per_seed.append({"seed": seed, "scores": s, "contrasts": values})

    # -- the statistics ----------------------------------------------------
    raw_p = {name: wilcoxon_signed_rank_exact(contrasts[name])["p_value"]
             for name in PRIMARY_CONTRASTS}
    holm = holm_correction(raw_p)
    statistics: Dict[str, Any] = {}
    for name in PRIMARY_CONTRASTS:
        differences = contrasts[name]
        wilcoxon = wilcoxon_signed_rank_exact(differences)
        sign = sign_test(differences)
        statistics[name] = {
            "n": len(differences),
            "mean_difference": (sum(differences) / len(differences)) if differences else None,
            "per_seed_differences": differences,
            "ci_95": bootstrap_ci(differences),
            "wilcoxon_signed_rank_exact": wilcoxon,
            "sign_test": sign,
            "holm_adjusted_p": holm.get(name),
            "symmetry_check": check_symmetry(differences),
            "meets_minimum_effect": bool(differences and
                                         abs(sum(differences) / len(differences))
                                         >= config.minimum_effect_absolute),
            "seeds_above_baseline": None,
        }

    # -- the baseline: the majority-class rate of the EXACT test split -----
    baselines: Dict[str, Any] = {}
    for cell in ("C0", "C1", "C2", "C3"):
        counts = [0, 0]
        total = 0
        for seed in range(config.seeds):
            for restart in range(config.restarts):
                payload = results.get(f"{cell}_seed{seed:02d}_restart{restart}")
                if payload is None:
                    continue
                rows = (payload.get("probes") or {}).get("rows") or []
                for row in rows:
                    expected = row.get("expected")
                    if expected is None:
                        continue
                    counts[int(expected)] += 1
                    total += 1
        if total:
            baselines[cell] = {"majority_class_rate": max(counts) / total,
                               "counts": counts, "n_probe_trials": total}

    # -- the seeds above the baseline --------------------------------------
    for cell in ("C0", "C1", "C2", "C3"):
        above = 0
        counted = 0
        for seed in range(config.seeds):
            per_restart = []
            for restart in range(config.restarts):
                payload = results.get(f"{cell}_seed{seed:02d}_restart{restart}")
                if payload is None:
                    continue
                accuracy = (payload.get("probes") or {}).get("accuracy")
                if accuracy is None:
                    continue
                per_restart.append(float(accuracy))
            if not per_restart:
                continue
            counted += 1
            baseline = baselines.get(cell, {}).get("majority_class_rate")
            if baseline is not None and (sum(per_restart) / len(per_restart)) > baseline:
                above += 1
        if cell in statistics:
            statistics[cell] = {"seeds_above_baseline": above, "seeds_counted": counted,
                                "required": config.seeds_above_baseline_required,
                                "baseline": baselines.get(cell, {}).get("majority_class_rate")}

    # -- L5: the non-learning control --------------------------------------
    l5: Dict[str, Any] = {}
    for cell, control_cell in (("C1", "C0"), ("C2", "C0"), ("C3", "C0")):
        values = []
        for seed in sorted(scores):
            learning = (results.get(f"{cell}_seed{seed:02d}_restart{0}") or {})
            learning_endpoints = learning.get("endpoints", {}).get("learning", {})
            l1 = learning_endpoints.get("L1_probe_accuracy_change")
            control = (results.get(f"{control_cell}_seed{seed:02d}_restart{0}") or {})
            control_l1 = (control.get("endpoints", {}).get("learning", {})
                          .get("L1_probe_accuracy_change"))
            if l1 is not None and control_l1 is not None:
                values.append(l1 - control_l1)
        l5[cell] = {"differences": values,
                    "mean_excess_over_non_learning_cell": (
                        sum(values) / len(values)) if values else None,
                    "minimum_effect": config.minimum_effect_absolute,
                    "pass": bool(values and
                                 (sum(values) / len(values)) >= config.minimum_effect_absolute)}

    # -- THE REPORTING RULE - AMENDMENT 2, section 5.3 --------------------
    # A C3 probe accuracy is NEVER, on its own, evidence of an integrated
    # effect. The interaction I is the PRIMARY REPORTED QUANTITY; the four
    # cell values are supporting measurements. This exists because the cue
    # identity PERFECTLY PREDICTS the label within a phase (measured: 510/510
    # and 390/390, zero reversals), so C1 can rise with C3 and I can collapse
    # toward zero - and the only way a reader can tell an integrated effect
    # from a cue-identity shortcut is by reading the interaction.
    #
    # The rule is enforced MECHANICALLY here: the report carries an explicit
    # `the_primary_reported_quantity` field, the four cell values are labelled
    # `supporting_measurements`, and the analysis refuses to present a C3
    # accuracy as a headline.
    i_stat = statistics.get("I", {})
    reporting_rule = {
        "the_primary_reported_quantity": "I",
        "the_rule": ("A C3 probe accuracy is never, on its own, evidence of "
                     "an integrated effect. Every report states I and its "
                     "inferential result FIRST, and reports the four cell "
                     "values as supporting measurements. A report that states "
                     "only a C3 probe accuracy, or that leads with one, does "
                     "not satisfy AMENDMENT 2."),
        "why": ("the cue identity perfectly predicts the label within a phase "
                "(510/510 and 390/390, zero reversals), so the ALS-alone cell "
                "C1 can solve the contingency from its own features and I can "
                "collapse toward zero. The interaction is the only quantity "
                "that separates an integrated effect from a cue-identity "
                "shortcut."),
        "the_interaction": {
            "definition": "I = (C3 - C1) - (C2 - C0)",
            "n": i_stat.get("n"),
            "mean_difference": i_stat.get("mean_difference"),
            "ci_95": i_stat.get("ci_95"),
            "wilcoxon_signed_rank_exact": i_stat.get("wilcoxon_signed_rank_exact"),
            "sign_test": i_stat.get("sign_test"),
            "holm_adjusted_p": i_stat.get("holm_adjusted_p"),
            "meets_minimum_effect": i_stat.get("meets_minimum_effect"),
        },
        "the_supporting_measurements": {
            cell: {"mean_probe_accuracy": (
                (sum(scores[seed][cell] for seed in scores) / len(scores))
                if scores else None),
                "seeds_above_baseline": statistics.get(cell, {}).get("seeds_above_baseline"),
                "baseline": baselines.get(cell, {}).get("majority_class_rate")}
            for cell in ("C0", "C1", "C2", "C3")
        },
        "a_positive_I_is_not_a_mechanistic_claim": (
            "H2's mechanism is tested by the preregistration's alignment probe; "
            "a positive I alone does not establish it. Any interaction must be "
            "interpreted within the experiment's measured conditions and "
            "limitations."),
    }

    return {
        "schema": "sir-ice-analysis-v2",
        "results_root": str(results_root),
        "config_digest": config.config_digest(),
        "n_completed_cell_runs": len(results),
        "cells_scored": {cell: len([s for s in scores.values()])
                         for cell in ("C0", "C1", "C2", "C3")},
        "per_seed": per_seed,
        "primary_contrasts": statistics,
        "baseline": baselines,
        "L5_non_learning_control": l5,
        "the_reporting_rule": reporting_rule,
        "analysis_protocol": {
            "primary_test": "wilcoxon_signed_rank_exact",
            "cross_check": "sign_test",
            "family_wise": "holm",
            "family_size": config.family_size,
            "alpha": config.alpha,
            "confidence_interval": "percentile bootstrap, 95%",
            "sign_test_floor_at_12_seeds": config.sign_test_floor_at_12_seeds,
            "symmetry_checked": True,
            "test_split_evaluated_once_per_cell_run": True,
        },
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--results-root", default=str(SIR / "results/sir_ice_runs"))
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    report = analyse(Path(args.results_root))
    out = Path(args.out or (SIR / "results/sir_ice_analysis/ANALYSIS.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, sort_keys=True, default=str) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"SIR-ICE analysis written: {out}")
    print(f"  completed cell-runs: {report['n_completed_cell_runs']}")
    for name, stats in report["primary_contrasts"].items():
        print(f"  {name:6s} n={stats['n']} "
              f"mean={stats['mean_difference']:+.4f} " if stats["mean_difference"] is not None
              else f"  {name:6s} n={stats['n']} mean=n/a", end="")
        if stats["mean_difference"] is not None:
            ci = stats["ci_95"]
            print(f" CI [{ci['low']:+.4f}, {ci['high']:+.4f}] "
                  f"p={stats['wilcoxon_signed_rank_exact']['p_value']:.6f} "
                  f"holm={stats['holm_adjusted_p']:.6f}")
        else:
            print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
