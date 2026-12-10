"""NEXT-1 power analysis: how many seeds does the frozen statistical plan need?

DESIGN ONLY. This executes no substrate, trains nothing and runs no experiment.

TWO QUANTITIES ARE KEPT SEPARATE, BECAUSE THEY ARE DIFFERENT MEASUREMENTS:

* the INTERACTION is a per-seed difference of L1 changes, and its power is
  simulated from the discrete per-seed structure actually observed in SiR-ICE
  (a seed shows the full +0.5 gain or nothing, not a smooth distribution);
* the CAPABILITY RULE is stated on raw P2 accuracy against the exact test
  baseline, which is NOT the same measurement as L1, so its probability is
  computed from a separate per-seed model of the baseline exceedance.

A FAST EXACT WILCOXON IS USED FOR THE SIMULATION AND IS VALIDATED AGAINST THE
BOUND ANALYSER's REFERENCE ENUMERATION (which costs 2^n and is therefore
intractable inside a Monte-Carlo loop). The validation is recorded in the output
artefact and must agree EXACTLY.

A DESIGN CONSTRAINT FALLS OUT: at n = 24 the reference enumeration would make
ONE final analysis call cost hundreds of millions of inner steps, so the exact
test's implementation must itself be frozen and validated before the run.

Usage: python scripts/sir_next1_power_analysis.py
"""
from __future__ import annotations

import json
import random
import statistics
import sys
from math import comb
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIR))

from prototypes.sir_ice_analyser import holm_correction, sign_test, wilcoxon_signed_rank_exact  # noqa: E402

OUT = SIR / "results/sir_next1_design/NEXT1_POWER_ANALYSIS.json"
FAMILY = ("C1-C0", "C2-C0", "C3-C1", "C3-C2", "I")
REPS = 20000
SEED = 20261210
CAPABILITY_NUMERATOR = 10
CAPABILITY_DENOMINATOR = 12


def average_ranks_scaled(values: list[float]) -> list[int]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        scaled = i + j + 2
        for k in range(i, j + 1):
            ranks[order[k]] = scaled
        i = j + 1
    return ranks


def fast_exact_wilcoxon_p(differences: list[float]) -> float:
    """The exact two-sided Wilcoxon signed-rank p-value, by subset-sum counting."""
    nonzero = [d for d in differences if d != 0.0]
    n = len(nonzero)
    if n == 0:
        return 1.0
    ranks = average_ranks_scaled([abs(d) for d in nonzero])
    positive = sum(r for r, d in zip(ranks, nonzero) if d > 0)
    total = sum(ranks)
    statistic = min(positive, total - positive)
    counts: dict[int, int] = {0: 1}
    for rank in ranks:
        updated: dict[int, int] = dict(counts)
        for subtotal, count in counts.items():
            updated[subtotal + rank] = updated.get(subtotal + rank, 0) + count
        counts = updated
    extreme = sum(c for value, c in counts.items() if value <= statistic or value >= total - statistic)
    return extreme / sum(counts.values())


def validate_against_reference(rng: random.Random, trials: int = 300) -> dict:
    worst = 0.0
    for _ in range(trials):
        n = rng.randint(1, 12)
        vector = [rng.choice([0.0, 0.25, 0.5, -0.5, -0.25, rng.uniform(-1, 1)]) for _ in range(n)]
        worst = max(worst, abs(wilcoxon_signed_rank_exact(vector)["p_value"] - fast_exact_wilcoxon_p(vector)))
    return {"the_vectors_checked": trials, "the_max_absolute_difference": worst,
            "the_agrees_exactly": worst == 0.0}


def exact_sign_floor(n_nonzero: int) -> float:
    return 2.0 * (0.5 ** n_nonzero)


def min_same_direction_seeds(family_size: int = 5) -> int:
    for k in range(1, 60):
        if exact_sign_floor(k) * family_size < 0.05:
            return k
    raise RuntimeError("no solution")


def seeds_required_for_capability(n: int) -> int:
    return -(-CAPABILITY_NUMERATOR * n // CAPABILITY_DENOMINATOR)


def binomial_at_least(k: int, n: int, p: float) -> float:
    total = 0.0
    for successes in range(k, n + 1):
        total += comb(n, successes) * (p ** successes) * ((1.0 - p) ** (n - successes))
    return total


def draw(rng: random.Random, outcomes: list[tuple[float, float]]) -> float:
    roll = rng.random()
    cumulative = 0.0
    for value, probability in outcomes:
        cumulative += probability
        if roll < cumulative:
            return value
    return outcomes[-1][0]


def run_once(model: dict, n: int, rng: random.Random) -> dict:
    c0 = [0.0] * n
    c1 = [draw(rng, model["c1"]) for _ in range(n)]
    c2 = [draw(rng, model["c2"]) for _ in range(n)]
    c3 = [draw(rng, model["c3"]) for _ in range(n)]
    contrasts: dict[str, list[float]] = {name: [] for name in FAMILY}
    for index in range(n):
        contrasts["C1-C0"].append(c1[index] - c0[index])
        contrasts["C2-C0"].append(c2[index] - c0[index])
        contrasts["C3-C1"].append(c3[index] - c1[index])
        contrasts["C3-C2"].append(c3[index] - c2[index])
        contrasts["I"].append(c3[index] - c1[index] - c2[index] + c0[index])
    raw = {name: fast_exact_wilcoxon_p(values) for name, values in contrasts.items()}
    holm = holm_correction(raw)
    return {
        "the_interaction_holm_p": holm["I"],
        "the_interaction_mean": statistics.mean(contrasts["I"]),
        "the_nonzero_seeds": len([v for v in contrasts["I"] if v != 0.0]),
        "the_holm_significant": holm["I"] < 0.05,
    }


def main() -> int:
    rng = random.Random(SEED)
    validation = validate_against_reference(random.Random(SEED + 1))
    if not validation["the_agrees_exactly"]:
        raise SystemExit(f"the fast exact Wilcoxon does not match the reference: {validation}")
    models = {
        "M1_capability_target": {
            "the_description": "the capability rule is met: 10 of 12 seeds show the full +0.5 C3 gain",
            "c1": [(0.0, 0.75), (-0.5, 0.25)],
            "c2": [(0.0, 0.92), (0.5, 0.08)],
            "c3": [(0.5, 0.90), (0.0, 0.10)],
            "p_above_baseline": 0.90,
        },
        "M2_observed_shape": {
            "the_description": "the shape actually observed in SiR-ICE: 7 of 12 seeds positive at +0.5, the rest zero",
            "c1": [(0.0, 0.75), (-0.5, 0.25)],
            "c2": [(0.0, 0.83), (0.5, 0.08), (-0.5, 0.09)],
            "c3": [(0.5, 0.583), (0.0, 0.417)],
            "p_above_baseline": 0.42,
        },
        "M3_intermediate": {
            "the_description": "a decisive but not overwhelming effect: 9 of 12 seeds positive at +0.5",
            "c1": [(0.0, 0.80), (-0.5, 0.20)],
            "c2": [(0.0, 0.90), (0.5, 0.10)],
            "c3": [(0.5, 0.75), (0.0, 0.25)],
            "p_above_baseline": 0.75,
        },
    }
    seed_counts = (12, 16, 20, 24, 32)
    results = {}
    for name, model in models.items():
        per_n = {}
        for n in seed_counts:
            runs = [run_once(model, n, rng) for _ in range(REPS)]
            power = sum(1 for r in runs if r["the_holm_significant"]) / REPS
            needed = seeds_required_for_capability(n)
            capability = binomial_at_least(needed, n, model["p_above_baseline"])
            per_n[str(n)] = {
                "the_reps": REPS,
                "the_seeds_required_for_the_capability_rule": needed,
                "the_power_holm_significant": power,
                "the_probability_of_meeting_the_capability_rule": capability,
                "the_mean_interaction": statistics.mean(r["the_interaction_mean"] for r in runs),
                "the_mean_nonzero_seeds": statistics.mean(r["the_nonzero_seeds"] for r in runs),
            }
        results[name] = {"the_model": model, "the_by_seed_count": per_n}

    # THE RECOMMENDATION RULE, STATED BEFORE THE NUMBERS ARE READ:
    # (a) the seed count must be a MULTIPLE OF 12, so the capability rule keeps
    #     exactly the same ratio and is not inflated by a ceiling;
    # (b) the design must be powered for the effect it REQUIRES (M1) and for
    #     the effect SiR-ICE ACTUALLY OBSERVED (M2), so that a null result is
    #     informative rather than ambiguous; and
    # (c) the capability rule must be met with at least 0.85 probability.
    recommended = None
    the_candidates = [n for n in seed_counts if n % 12 == 0]
    for n in the_candidates:
        m1 = results["M1_capability_target"]["the_by_seed_count"][str(n)]
        m2 = results["M2_observed_shape"]["the_by_seed_count"][str(n)]
        if (m1["the_power_holm_significant"] >= 0.80
                and m2["the_power_holm_significant"] >= 0.80
                and m1["the_probability_of_meeting_the_capability_rule"] >= 0.85):
            recommended = n
            break

    report = {
        "schema": "sir-next1-power-analysis-v1",
        "the_purpose": "how many seeds NEXT-1 needs, under the FROZEN analysis plan",
        "the_no_execution": True,
        "the_frozen_analysis": {
            "the_primary": "exact Wilcoxon signed-rank over per-seed L1 differences",
            "the_cross_check": "exact sign test",
            "the_multiplicity": "Holm over the family of five contrasts",
            "the_alpha": 0.05,
            "the_capability_rule": ">= 10/12 seeds above the exact test baseline in C3, scaled by the same ratio if n changes",
            "the_statistics_source": "prototypes/sir_ice_analyser.py's own exact functions",
            "the_two_quantities_are_separate": ("the interaction is built from L1 changes; the capability rule is stated on raw "
                                                "P2 accuracy against the exact test baseline. They are different measurements "
                                                "and are modelled separately here."),
        },
        "the_fast_exact_wilcoxon_validation": {
            **validation,
            "the_why": ("the reference enumerates 2^n sign assignments, so it is intractable inside a Monte-Carlo loop; "
                        "the fast implementation counts the same null distribution by dynamic programming and must agree "
                        "with the reference EXACTLY, which is checked here"),
            "the_reference_cost": "2^n inner steps per call",
            "the_consequence": ("at n = 24 one final analysis call on the reference enumeration costs hundreds of millions "
                                "of inner steps, so NEXT-1 must FREEZE which exact implementation is bound, and prove the "
                                "equivalence on every vector it analyses"),
        },
        "the_sign_test_floor": {
            "the_formula": "two-sided exact sign-test p = 2 * 0.5^k for k non-zero differences all pointing one way",
            "the_floor_at_12_seeds": exact_sign_floor(12),
            "the_raw_p_that_can_survive_holm": 0.05 / 5,
            "the_minimum_same_direction_seeds_needed": min_same_direction_seeds(),
            "the_reading": ("at least "
                            f"{min_same_direction_seeds()} non-zero same-direction seeds are required before a contrast can "
                            "pass the worst-case Holm rank, so an effect whose consistency is only 7 of 12 seeds - the "
                            "shape SiR-ICE actually showed - CANNOT reach family-wise significance at n = 12 at all"),
        },
        "the_models": results,
        "the_recommended_seed_count": recommended,
        "the_reading": (
            "M1 is the regime NEXT-1 must reach: the capability rule is met. M2 is the regime SiR-ICE actually occupied, "
            "and it shows why the earlier experiment could not have produced a family-wise significant interaction even if "
            "its point estimate had been larger. The seed count is chosen from M1, because a design that cannot detect the "
            "effect it is required to detect is not a decisive experiment. The probability of meeting the capability rule "
            "is reported separately, because a rule of the form '>=10 of 12' needs more seeds than 12 to be a stable "
            "target rather than a coin flip."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    print(f"the fast exact Wilcoxon agrees with the reference on {validation['the_vectors_checked']} vectors: "
          f"{validation['the_agrees_exactly']}")
    print(f"the minimum same-direction seeds for Holm: {min_same_direction_seeds()}")
    print(f"the recommended seed count: {recommended}")
    for name, block in results.items():
        for n, stats in block["the_by_seed_count"].items():
            print(f"{name:24} n={n:>2}: power(Holm) {stats['the_power_holm_significant']:.3f} | "
                  f"P(capability rule) {stats['the_probability_of_meeting_the_capability_rule']:.3f} | "
                  f"the mean I {stats['the_mean_interaction']:+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
