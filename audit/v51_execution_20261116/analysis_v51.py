"""The PREREGISTERED analysis of the V5.1 execution -- derived from the
RECORDED ENDPOINTS, never from the unit status (frozen finding F1).

McNemar exact, paired by seed, two-sided alpha=0.05, b>=6 of 8.
Clopper-Pearson 95% CI per arm, no pooling.
"""
import json, sys
from collections import defaultdict
from math import comb

ROOT = "C:/Users/user/SIR program"
U = json.load(open(ROOT + "/results/m1_stage3_v51/execution/units.json", encoding="utf-8"))
ARMS = ["e2e-md", "e2e-md-als-off", "e2e-md-als-blanked", "e2e-md-als-shuffled",
        "e2e-md-no-perturbation", "e2e-md-icarus-only", "e2e-md-stateless"]
NAMES = {"e2e-md": "A1 intact ALS", "e2e-md-als-off": "A2 ALS off",
         "e2e-md-als-blanked": "A3 blanked at retrieval", "e2e-md-als-shuffled": "A4 shuffled",
         "e2e-md-no-perturbation": "A5 no perturbation", "e2e-md-icarus-only": "A6 Icarus only",
         "e2e-md-stateless": "A7 stateless"}

by = defaultdict(dict)
for x in U:
    by[x["arm"]][int(x["unit_id"].rsplit("seed", 1)[1])] = x

def mcnemar_exact(b, c):
    """Two-sided exact McNemar p for discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)

def clopper_pearson(k, n, alpha=0.05):
    """Exact binomial (Clopper-Pearson) CI."""
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi

print("=" * 100)
print("V5.1 PREREGISTERED ANALYSIS -- from the RECORDED ENDPOINTS")
print("=" * 100)
print()
print("PER-ARM PRIMARY ENDPOINT (md_complete) AND ITS 95% CI")
print(f"   {'arm':30s} {'md_complete':>12s}   {'Clopper-Pearson 95% CI':>26s}")
summary = {}
for a in ARMS:
    seeds = sorted(by[a])
    k = sum(1 for s in seeds if by[a][s]["endpoints"].get("complete_after_perturbation")
            and by[a][s]["endpoints"].get("memory_readback_used")
            and by[a][s]["endpoints"].get("recovered_after_perturbation")
            and by[a][s]["endpoints"].get("journal_chain_valid")
            and by[a][s]["endpoints"].get("no_error_events")
            and by[a][s]["endpoints"].get("repeated_completed_actions") == 0)
    lo, hi = clopper_pearson(k, len(seeds))
    summary[a] = k
    print(f"   {NAMES[a]:30s} {k:>5d}/8    [{lo:.3f}, {hi:.3f}]")
print()
print("PAIRWISE PRIMARY CONTRASTS -- McNemar exact, paired by seed, two-sided alpha=0.05")
print(f"   {'contrast':52s} {'b':>3s} {'c':>3s} {'p':>10s}  {'sig':>4s}")
def md(a, s):
    e = by[a][s]["endpoints"]
    return bool(e.get("complete_after_perturbation") and e.get("memory_readback_used")
                and e.get("recovered_after_perturbation") and e.get("journal_chain_valid")
                and e.get("no_error_events") and e.get("repeated_completed_actions") == 0)
contrasts = [("e2e-md","e2e-md-als-off"), ("e2e-md","e2e-md-als-blanked"),
             ("e2e-md","e2e-md-als-shuffled"), ("e2e-md","e2e-md-no-perturbation"),
             ("e2e-md","e2e-md-icarus-only"), ("e2e-md","e2e-md-stateless"),
             ("e2e-md-als-off","e2e-md-stateless")]
for x, y in contrasts:
    seeds = sorted(set(by[x]) & set(by[y]))
    b = sum(1 for s in seeds if md(x, s) and not md(y, s))
    c = sum(1 for s in seeds if md(y, s) and not md(x, s))
    p = mcnemar_exact(b, c)
    sig = "YES" if (p < 0.05 and max(b, c) >= 6) else "no"
    print(f"   {NAMES[x] + ' vs ' + NAMES[y]:52s} {b:>3d} {c:>3d} {p:>10.7f}  {sig:>4s}")
print()
print("THE MANIPULATION AUDIT -- was each intended manipulation actually applied?")
for a in ARMS:
    ms = [by[a][s].get("memory_manipulation") or {} for s in sorted(by[a])]
    applied = {}
    for m in ms:
        applied[m.get("applied")] = applied.get(m.get("applied"), 0) + 1
    print(f"   {NAMES[a]:30s} requested={ms[0].get('requested'):10s} applied={applied}")
