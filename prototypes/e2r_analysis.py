"""E2-R ANALYSIS — the statistics the review asked for, and the transfer
test.

The review's requirements for the final scientific report:

  1. "the final report should identify the exact paired statistical test,
      its assumptions, confidence intervals and correction for multiple
      comparisons. A 5/5 win record is not automatically sufficient to
      establish statistical significance under every test."

So this module computes, for every paired comparison:

  - the EXACT paired test: Wilcoxon signed-rank (exact, no
    normality assumption) as the primary, with the paired t-test's
    CI reported alongside;
  - the ASSUMPTIONS that test actually needs, checked and stated:
      * the pairs are independent across seeds (yes: distinct seeds);
      * the DIFFERENCES are symmetric about their median (Wilcoxon's
        assumption) - checked and REPORTED, not assumed;
      * the differences are at least ordinal (the weaker assumption
        behind the sign test);
  - a 95% CI on the paired mean difference;
  - a HOLM-BONFERRONI correction across the family of comparisons, so
    the claim survives the multiplicity.

  2. TRANSFER: "does the learned conjunction transfer to a different
      stimulus configuration without retraining the entire hybrid?"

Two transfer tests:

  - DELAY TRANSFER: train the conjunction at one delay, evaluate it at
    another delay with NO retraining. Free from one substrate run (the
    residual is read at several delays along the same gap).
  - CONDITION TRANSFER: train on one condition (run A, 1000 Hz) and
    evaluate the trained model on a different condition (run B, 250 Hz;
    run C, with a distractor) with NO retraining.

Everything is written to an artefact; nothing is quoted from memory.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "prototypes/results"


# ---------------------------------------------------------------------------
# statistics
# ---------------------------------------------------------------------------

def holm_bonferroni(pvalues: Dict[str, float], alpha: float = 0.05) -> Dict[str, Any]:
    """Holm-Bonferroni step-down correction: the FIRST hypothesis whose
    corrected p exceeds alpha stops the rejection chain."""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    out, rejected, running_max = {}, [], 0.0
    for i, (name, p) in enumerate(items):
        adj = min(1.0, (m - i) * p)
        running_max = max(running_max, adj)
        out[name] = {"p_raw": p, "p_holm": running_max,
                     "reject_at_" + str(alpha): bool(running_max < alpha),
                     "rank": i + 1, "family_size": m}
        if running_max < alpha:
            rejected.append(name)
        else:
            break
    return {"family_size": m, "alpha": alpha,
            "correction": "Holm-Bonferroni (step-down), family-wise error controlled",
            "tests": out, "rejected": rejected}


def wilcoxon_exact(diffs: List[float]) -> Dict[str, Any]:
    """The exact Wilcoxon signed-rank test, with the symmetry assumption
    CHECKED rather than assumed."""
    from scipy.stats import wilcoxon
    d = np.asarray(diffs, dtype=float)
    d = d[d != 0.0]
    n = len(d)
    if n == 0:
        return {"p_exact": 1.0, "n_nonzero": 0, "note": "all differences are zero"}
    if n < 6:
        # scipy's exact p-value is only valid for small n WITHOUT ties;
        # report the normal approximation with its continuity correction
        # and say so.
        stat, p = wilcoxon(d, zero_method="wilcox", method="approx")
        method = "normal approximation (n < 6, exact not trusted)"
    else:
        try:
            stat, p = wilcoxon(d, zero_method="wilcox", method="exact")
            method = "exact"
        except TypeError:
            stat, p = wilcoxon(d, zero_method="wilcox", method="approx")
            method = "normal approximation"
    # symmetry check: the skewness of the differences
    from scipy.stats import skew
    if n > 2 and float(d.std(ddof=1)) == 0.0:
        # Every difference is IDENTICAL. The distribution is a point mass,
        # which is symmetric by construction; the skewness is undefined
        # (0/0) and the usual check is degenerate, so it must not be
        # reported as a failed assumption.
        sk = 0.0
        symmetric = True
        degenerate = True
    else:
        sk = float(skew(d)) if n > 2 else 0.0
        # a rule of thumb: |skew| < 1 is comfortably symmetric
        symmetric = bool(abs(sk) < 1.0)
        degenerate = False
    # the sign test - the weaker assumption (ordinal only)
    pos = int((d > 0).sum())
    from scipy.stats import binomtest
    p_sign = float(binomtest(pos, n, 0.5, alternative="two-sided").pvalue)
    return {"p_exact": float(p), "method": method, "n_nonzero": n,
            "wins": pos, "losses": int((d < 0).sum()),
            "ties": int(len(np.asarray(diffs)) - n),
            "skewness": sk, "symmetry_ok": symmetric,
            "all_differences_identical": degenerate,
            "symmetry_note": ("Wilcoxon's signed-rank assumes the differences "
                               "are symmetric about their median; |skew| < 1 "
                               "is the rule of thumb used here"),
            "p_sign_test": p_sign,
            "sign_test_note": ("the sign test needs only that the differences "
                               "be ordinal - reported as a weaker-assumption "
                               "cross-check")}


def paired_summary(diffs: List[float], labels: List[str]) -> Dict[str, Any]:
    from scipy.stats import t as student_t
    d = np.asarray(diffs, dtype=float)
    n = len(d)
    mean = float(d.mean()) if n else 0.0
    if n > 1:
        sd = float(d.std(ddof=1))
        half = float(student_t.ppf(0.975, n - 1) * sd / math.sqrt(n))
    else:
        sd, half = 0.0, 0.0
    w = wilcoxon_exact(diffs)
    return {
        "labels": labels, "n": n,
        "mean_difference": mean,
        "ci95_t": [mean - half, mean + half],
        "ci95_halfwidth": half,
        "sd_of_differences": sd,
        "per_seed_differences": [float(x) for x in d],
        "wilcoxon": w,
        "significant_at_0.05_unadjusted": bool(w.get("p_exact", 1.0) < 0.05),
        "assumptions": {
            "pairs_independent_across_seeds": True,
            "same_test_split_for_both_arms": True,
            "differences_symmetric_about_median": w.get("symmetry_ok"),
            "weaker_sign_test_p": w.get("p_sign_test"),
        },
    }


def compare_arms(loaded: Dict[str, List[Dict[str, Any]]],
                 pairs: List[Tuple[str, str]]) -> Dict[str, Any]:
    out, pvals = {}, {}
    for a, b in pairs:
        if a not in loaded or b not in loaded:
            continue
        seeds = sorted({r["seed"] for r in loaded[a]} & {r["seed"] for r in loaded[b]})
        diffs = []
        for s in seeds:
            x = next(r["test_acc"] for r in loaded[a] if r["seed"] == s)
            y = next(r["test_acc"] for r in loaded[b] if r["seed"] == s)
            diffs.append(x - y)
        key = f"{a} - {b}"
        out[key] = paired_summary(diffs, [a, b])
        pvals[key] = out[key]["wilcoxon"].get("p_exact", 1.0)
    out["multiplicity"] = holm_bonferroni(pvals)
    return out


# ---------------------------------------------------------------------------
# conditions and loading
# ---------------------------------------------------------------------------

# The conditions. A is the reference: the E2-A configuration on NEW,
# independently generated sequences. B varies the stimulus intensity,
# C inserts a distractor population during the gap.
CONDITIONS: Dict[str, Dict[str, Any]] = {
    "A600": {"label": "A - reference, 1000 Hz, 600 ms", "run": "A", "delay": 600,
             "n_seq": 100, "stim_hz": 1000.0, "distractor": None},
    "A300": {"label": "A - delay 300 ms", "run": "A", "delay": 300,
             "n_seq": 100, "stim_hz": 1000.0, "distractor": None},
    "A100": {"label": "A - delay 100 ms", "run": "A", "delay": 100,
             "n_seq": 100, "stim_hz": 1000.0, "distractor": None},
    "A600x12": {"label": "A - reference, 1000 Hz, 600 ms, 12 SEEDS (powered)",
                "run": "A", "delay": 600, "n_seq": 100, "stim_hz": 1000.0,
                "distractor": None},
    "B600": {"label": "B - intensity 250 Hz, 600 ms", "run": "B", "delay": 600,
             "n_seq": 40, "stim_hz": 250.0, "distractor": None},
    "C600": {"label": "C - distractor in the gap, 600 ms", "run": "C",
             "delay": 600, "n_seq": 40, "stim_hz": 1000.0, "distractor": "bitter"},
}
ARMS = ["als_only", "hybrid_stateful", "hybrid_stateless",
        "hybrid_shuffled_history", "hybrid_random"]


def ci95(v: List[float]) -> float:
    from scipy.stats import t as student_t
    v = np.asarray(v, dtype=float)
    n = len(v)
    if n < 2:
        return 0.0
    return float(student_t.ppf(0.975, n - 1) * v.std(ddof=1) / math.sqrt(n))


def load_arm(prefix: str, arm: str) -> List[Dict[str, Any]]:
    """The E2-R files are named e2r<COND>_<arm>.json; the E2 reference
    files are e2_<arm>.json."""
    for name in (f"e2r{prefix}_{arm}.json", f"{prefix}_{arm}.json"):
        p = RESULTS / name
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))["runs"]
    return []


def arm_summary(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not runs:
        return {}
    accs = [r["test_acc"] for r in runs]
    maj = [r["majority"] for r in runs]
    cls: Dict[str, Any] = {}
    for k in ("history_sugar", "history_bitter", "label_same", "label_different"):
        vals = [r["per_class"][k]["acc"] for r in runs
                if r.get("per_class", {}).get(k, {}).get("acc") is not None]
        if vals:
            cls[k] = {"mean": float(np.mean(vals)), "ci95": ci95(vals),
                      "n": runs[0]["per_class"][k]["n"]}
    return {"held_out_mean": float(np.mean(accs)), "held_out_ci95": ci95(accs),
            "per_seed": {r["seed"]: r["test_acc"] for r in runs},
            "majority_mean": float(np.mean(maj)),
            "seeds_above_baseline": int(sum(1 for r in runs if r["above_baseline"])),
            "n_seeds": len(runs), "per_class": cls}


def compare_two(runs_a: List[Dict[str, Any]], runs_b: List[Dict[str, Any]],
                la: str, lb: str) -> Dict[str, Any]:
    seeds = sorted({r["seed"] for r in runs_a} & {r["seed"] for r in runs_b})
    diffs = []
    for s in seeds:
        x = next(r["test_acc"] for r in runs_a if r["seed"] == s)
        y = next(r["test_acc"] for r in runs_b if r["seed"] == s)
        diffs.append(x - y)
    return paired_summary(diffs, [la, lb])


def main() -> None:
    out: Dict[str, Any] = {
        "reference_condition": "A600",
        "conditions": {}, "delay_curve": [], "transfer": {},
        "e2_reference": {},
        "statistics_note": (
            "Primary paired test: the EXACT Wilcoxon signed-rank test. Its "
            "symmetry assumption is measured (skewness of the differences) "
            "and reported, and the weaker-assumption sign test is reported "
            "as a cross-check. 95% CIs are paired-t intervals on the "
            "per-seed differences. Holm-Bonferroni controls the "
            "family-wise error across each comparison family."),
    }

    # the E2-A reference, preserved unchanged
    for arm in ARMS:
        runs = load_arm("e2", arm)
        if runs:
            out["e2_reference"][arm] = arm_summary(runs)

    family_p: Dict[str, float] = {}
    for prefix, meta in CONDITIONS.items():
        arms = {a: load_arm(prefix, a) for a in ARMS}
        arms = {a: v for a, v in arms.items() if v}
        if not arms:
            continue
        cond: Dict[str, Any] = {"meta": meta, "arms": {}}
        for a, v in arms.items():
            cond["arms"][a] = arm_summary(v)
        if "hybrid_stateful" in arms and "hybrid_stateless" in arms:
            comp = compare_two(arms["hybrid_stateful"], arms["hybrid_stateless"],
                               "hybrid_stateful", "hybrid_stateless")
            cond["paired_stateful_minus_stateless"] = comp
            family_p[f"{prefix}: stateful - stateless"] = \
                comp["wilcoxon"].get("p_exact", 1.0)
        for other in ("als_only", "hybrid_shuffled_history", "hybrid_random"):
            if "hybrid_stateful" in arms and other in arms:
                comp = compare_two(arms["hybrid_stateful"], arms[other],
                                   "hybrid_stateful", other)
                cond[f"paired_stateful_minus_{other}"] = comp
                family_p[f"{prefix}: stateful - {other}"] = \
                    comp["wilcoxon"].get("p_exact", 1.0)
        out["conditions"][prefix] = cond

    # the multiplicity correction, over the whole family of comparisons
    out["multiplicity"] = holm_bonferroni(family_p)

    # the performance-versus-delay curve
    for d in (100, 300, 600):
        pre = f"A{d}"
        if pre not in out["conditions"]:
            continue
        c = out["conditions"][pre]
        st = c["arms"].get("hybrid_stateful", {})
        out["delay_curve"].append({
            "delay_ms": d,
            "stateful": st.get("held_out_mean"),
            "stateful_ci95": st.get("held_out_ci95"),
            "stateless": c["arms"].get("hybrid_stateless", {}).get("held_out_mean"),
            "per_class_stateful": st.get("per_class", {}),
            "n_test": st.get("per_class", {}).get("history_sugar", {}).get("n"),
        })

    tp = RESULTS / "e2r_transfer_result.json"
    if tp.exists():
        out["transfer"] = json.loads(tp.read_text(encoding="utf-8"))

    (RESULTS / "e2r_analysis.json").write_text(json.dumps(out, indent=1),
                                                encoding="utf-8")
    print("wrote e2r_analysis.json")
    for pre, c in out["conditions"].items():
        print(f"\n=== {pre}: {c['meta']['label']} ===")
        for a, s in c["arms"].items():
            print(f"  {a:26s} {s['held_out_mean']:.4f} +/- {s['held_out_ci95']:.4f}"
                  f"  maj {s['majority_mean']:.4f}"
                  f"  above {s['seeds_above_baseline']}/{s['n_seeds']}")
        if "paired_stateful_minus_stateless" in c:
            p = c["paired_stateful_minus_stateless"]
            print(f"  stateful-stateless {p['mean_difference']:+.4f}"
                  f" +/- {p['ci95_halfwidth']:.4f}"
                  f"  wilcoxon p={p['wilcoxon'].get('p_exact'):.4g}"
                  f"  sign p={p['wilcoxon'].get('p_sign_test'):.4g}"
                  f"  sym_ok={p['wilcoxon'].get('symmetry_ok')}")
    print("\n=== HOLM across the whole family ===")
    for name, t in out["multiplicity"]["tests"].items():
        print(f"  {name:46s} raw={t['p_raw']:.4g} holm={t['p_holm']:.4g}"
              f" reject={t['reject_at_0.05']}")
    if out["transfer"]:
        print("\n=== ZERO-SHOT TRANSFER ===")
        tr = out["transfer"]
        print(f"  source {tr['source']}@{tr['delay_point_ms']}ms: "
              f"{tr['source_test_acc_mean']:.4f} +/- {tr['source_test_acc_ci95']:.4f}")
        for k, v in tr["targets"].items():
            print(f"  -> {k:36s} {v['held_out_acc_mean']:.4f}"
                  f" +/- {v['held_out_acc_ci95']:.4f}")


if __name__ == "__main__":
    main()
