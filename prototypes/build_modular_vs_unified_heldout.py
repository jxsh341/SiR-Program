"""
Modular vs Unified Cognitive Index under the held-out protocol.

Reads:
  prototypes/results/stage13a_synthetic_proper_splits.json   (modular, Stage 7-C)
  prototypes/results/stage13d_unified_heldout.json            (unified, Stage 8)
  prototypes/results/stage7c_cognitive_benchmark_hierarchical.json  (legacy modular)
  prototypes/results/stage8_unified_architecture.json               (legacy unified)

Produces the headline comparison the audit flagged as missing: the
modular-over-unified conclusion with BOTH indices computed from held-out
test accuracy instead of best-epoch accuracy.

The Cognitive Index normalisation is identical to the original report:
score = clip((acc - 0.5) / 0.5, 0, 1), adaptation = mean of phase A and
phase B, index = mean of the four capacity scores.

Run:  python -u prototypes/build_modular_vs_unified_heldout.py
"""

import os
import json
import numpy as np

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(PROJECT_ROOT, 'prototypes', 'results')


def load(name):
    p = os.path.join(RESULTS, name)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def load_merged(names):
    """Load one or more result files and merge their per_seed lists.

    Stage 13-D may be split across parallel single-threaded jobs, each
    writing its own part file. Merge them by seed value, sorted.
    """
    merged = []
    seen = set()
    for name in names:
        d = load(name)
        if not d:
            continue
        for ps in d.get('per_seed', []):
            if ps['seed'] in seen:
                continue
            seen.add(ps['seed'])
            merged.append(ps)
    if not merged:
        return None
    merged.sort(key=lambda s: s['seed'])
    return {'per_seed': merged,
            'parts': [n for n in names if load(n)]}


def norm(acc):
    return max(0.0, min(1.0, (acc - 0.5) / 0.5))


def index_from_per_seed(per_seed, key='held_out_acc'):
    """Cognitive Index from per-seed held-out accuracies."""
    mem = np.mean([norm(s['memory'][key]) for s in per_seed])
    perc = np.mean([norm(s['perception'][key]) for s in per_seed])
    reas = np.mean([norm(s['reasoning'][key]) for s in per_seed])
    adapt = np.mean([
        (norm(s['adaptation']['phase_A_held_out']) +
         norm(s['adaptation']['phase_B_held_out'])) / 2
        for s in per_seed])
    return {
        'memory_score': float(mem), 'perception_score': float(perc),
        'reasoning_score': float(reas), 'adaptation_score': float(adapt),
        'aggregate': float((mem + perc + reas + adapt) / 4),
    }


def t_ci(values):
    from scipy.stats import t as student_t
    v = np.asarray(values, dtype=float)
    n = len(v)
    m = float(v.mean())
    if n < 2:
        return m, 0.0
    sd = float(v.std(ddof=1))
    return m, float(student_t.ppf(0.975, n - 1) * sd / np.sqrt(n))


def index_per_seed(per_seed, key='held_out_acc'):
    """One Cognitive Index per seed, so the index itself gets a CI."""
    out = []
    for s in per_seed:
        out.append(index_from_per_seed([s], key)['aggregate'])
    return out


def main():
    modular = load('stage13a_synthetic_proper_splits.json')
    unified = load_merged([
        'stage13d_unified_heldout.json',
        'stage13d_unified_heldout_part1.json',
        'stage13d_unified_heldout_part2.json',
        'stage13d_unified_heldout_part3.json',
    ])
    legacy_mod = load('stage7c_cognitive_benchmark_hierarchical.json')
    legacy_uni = load('stage8_unified_architecture.json')

    print("=" * 78)
    print("MODULAR vs UNIFIED — COGNITIVE INDEX")
    print("=" * 78)

    print("\n### Legacy (best-epoch on evaluation split, single seed)\n")
    print("| Architecture | Memory | Perception | Reasoning | Adaptation | Cognitive Index |")
    print("|---|---|---|---|---|---|")
    for label, d in [('Modular (Stage 7-C)', legacy_mod), ('Unified (Stage 8)', legacy_uni)]:
        if not d:
            continue
        ci = d['cognitive_index']
        print(f"| {label} | {ci['memory_score']:.4f} | {ci['perception_score']:.4f} | "
              f"{ci['reasoning_score']:.4f} | {ci['adaptation_score']:.4f} | "
              f"**{ci['aggregate']:.4f}** |")
    if legacy_mod and legacy_uni:
        gap = legacy_mod['cognitive_index']['aggregate'] - legacy_uni['cognitive_index']['aggregate']
        print(f"\n  Legacy gap (modular − unified): **{gap:+.4f}**")

    if not modular or not unified:
        print("\n### Held-out: results not available yet")
        return

    m_ci = index_from_per_seed(modular['per_seed'])
    u_ci = index_from_per_seed(unified['per_seed'])
    m_vals = index_per_seed(modular['per_seed'])
    u_vals = index_per_seed(unified['per_seed'])
    m_mean, m_half = t_ci(m_vals)
    u_mean, u_half = t_ci(u_vals)

    print("\n### Held-out test (5 seeds, 95% CI)\n")
    print("| Architecture | Memory | Perception | Reasoning | Adaptation | Cognitive Index (95% CI) |")
    print("|---|---|---|---|---|---|")
    print(f"| Modular (Stage 13-A) | {m_ci['memory_score']:.4f} | {m_ci['perception_score']:.4f} | "
          f"{m_ci['reasoning_score']:.4f} | {m_ci['adaptation_score']:.4f} | "
          f"**{m_mean:.4f} ± {m_half:.4f}** |")
    print(f"| Unified (Stage 13-D) | {u_ci['memory_score']:.4f} | {u_ci['perception_score']:.4f} | "
          f"{u_ci['reasoning_score']:.4f} | {u_ci['adaptation_score']:.4f} | "
          f"**{u_mean:.4f} ± {u_half:.4f}** |")

    gap = m_mean - u_mean
    print(f"\n  Held-out gap (modular − unified): **{gap:+.4f}**")

    # Paired comparison: same seeds, so compare per-seed differences.
    diffs = [m - u for m, u in zip(m_vals, u_vals)]
    d_mean, d_half = t_ci(diffs)
    print(f"  Paired per-seed difference: **{d_mean:+.4f} ± {d_half:.4f}** "
          f"(modular wins {sum(1 for d in diffs if d > 0)}/{len(diffs)} seeds)")

    print("\n### Per-capacity held-out means\n")
    print("| Capacity | Modular | Unified | Difference |")
    print("|---|---|---|---|")
    for cap, key in [('Memory', 'memory'), ('Perception', 'perception'),
                     ('Reasoning (delay 5)', 'reasoning')]:
        m = np.mean([s[key]['held_out_acc'] for s in modular['per_seed']])
        u = np.mean([s[key]['held_out_acc'] for s in unified['per_seed']])
        print(f"| {cap} | {m:.4f} | {u:.4f} | {m - u:+.4f} |")
    for cap, key in [('Adaptation phase A', 'phase_A_held_out'),
                     ('Adaptation phase B', 'phase_B_held_out'),
                     ('Adaptation retention', 'phase_A_retention_after_B')]:
        m = np.mean([s['adaptation'][key] for s in modular['per_seed']])
        u = np.mean([s['adaptation'][key] for s in unified['per_seed']])
        print(f"| {cap} | {m:.4f} | {u:.4f} | {m - u:+.4f} |")

    out = {
        'legacy': {
            'modular_index': legacy_mod['cognitive_index'] if legacy_mod else None,
            'unified_index': legacy_uni['cognitive_index'] if legacy_uni else None,
        },
        'heldout': {
            'modular_index': m_ci, 'unified_index': u_ci,
            'modular_index_mean': m_mean, 'modular_index_ci95': m_half,
            'unified_index_mean': u_mean, 'unified_index_ci95': u_half,
            'gap': gap,
            'paired_difference_mean': d_mean, 'paired_difference_ci95': d_half,
            'modular_wins_seeds': sum(1 for d in diffs if d > 0),
            'n_seeds': len(diffs),
            'per_seed_modular': m_vals, 'per_seed_unified': u_vals,
        },
    }
    path = os.path.join(RESULTS, 'stage13_modular_vs_unified_heldout.json')
    with open(path, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved to {path}")


if __name__ == '__main__':
    main()
