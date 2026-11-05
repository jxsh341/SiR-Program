"""
Merge the per-arm ablation result files into one table, with paired
per-seed differences.

The ablation runs each arm in its own process (they have very different
costs), so the results arrive as separate JSON files. This merges them and
computes the comparisons.

THE STATISTIC
-------------
For every comparison between two arms, the PAIRED per-seed difference with
a 95% CI is reported, plus the win/loss/tie counts. The difference of two
point estimates is NOT the statistic for comparing two systems on the same
data (Stage 13-D's lesson).

Every arm is also scored against the split's own majority-class baseline,
never against a hard-coded 0.5 (Stage 13-E's lesson).

Usage:
  python prototypes/merge_ablation.py
"""

import os
import sys
import json

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, 'results')

ARMS = ['als_alone', 'icarus_alone', 'forward_only', 'reverse_only',
        'bidirectional', 'bidirectional_consolidation']

FILES = ['ablation_solo.json', 'ablation_forward.json',
         'ablation_reverse.json', 'ablation_bidirectional.json',
         'ablation_consol.json']


def ci95(values):
    from scipy.stats import t as student_t
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float(v.mean()), 0.0
    sd = float(v.std(ddof=1))
    return (float(v.mean()),
            float(student_t.ppf(0.975, len(v) - 1) * sd / np.sqrt(len(v))))


def load_all():
    arms = {}
    for name in FILES:
        path = os.path.join(RESULTS_DIR, name)
        if not os.path.exists(path):
            print(f"  (missing: {name})")
            continue
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        for arm, entry in data.get('arms', {}).items():
            if not entry.get('per_seed'):
                continue
            arms.setdefault(arm, []).extend(entry['per_seed'])
    return arms


def paired(a_rows, b_rows):
    a = {r['seed']: r['test_acc'] for r in a_rows}
    b = {r['seed']: r['test_acc'] for r in b_rows}
    common = sorted(set(a) & set(b))
    if not common:
        return None
    diffs = [b[s] - a[s] for s in common]
    m, c = ci95(diffs)
    wins = sum(1 for d in diffs if d > 1e-9)
    losses = sum(1 for d in diffs if d < -1e-9)
    ties = len(diffs) - wins - losses
    return {'seeds': common, 'diffs': diffs, 'mean': m, 'ci95': c,
            'wins': wins, 'losses': losses, 'ties': ties, 'n': len(diffs),
            'excludes_zero': bool(abs(m) - c > 0),
            'verdict': ('SIGNIFICANT' if abs(m) - c > 0
                        else 'not significant (CI spans zero)')}


def main():
    print("=" * 78)
    print("MERGED ABLATION: ALS <-> ICARUS INTEGRATION")
    print("=" * 78)
    arms = load_all()
    if not arms:
        print("  no arm results found")
        return 1

    summary = {}
    print("\nPER-ARM HELD-OUT (5 seeds, 95% CI, vs each split's majority "
          "baseline)")
    print("-" * 78)
    print(f"{'arm':<30}{'held-out':<22}{'majority':<14}{'seeds above'}")
    for arm in ARMS:
        rows = arms.get(arm)
        if not rows:
            print(f"{arm:<30}{'(no result)':<22}")
            continue
        accs = [r['test_acc'] for r in rows]
        majs = [r['majority'] for r in rows]
        m, c = ci95(accs)
        mm, mc = ci95(majs)
        above = sum(1 for r in rows if r['above_baseline'])
        summary[arm] = {'per_seed': rows, 'mean': m, 'ci95': c,
                        'majority_mean': mm, 'majority_ci95': mc,
                        'n_seeds': len(rows), 'seeds_above_baseline': above,
                        'all_seeds_above': above == len(rows)}
        print(f"{arm:<30}{f'{m:.4f} +/- {c:.4f}':<22}"
              f"{f'{mm:.4f}':<14}{above}/{len(rows)}")
        per_seed = ', '.join(f"{r['test_acc']:.4f}" for r in rows)
        print(f"{'':<30}per seed: {per_seed}")

    # paired comparisons against every other arm
    print("\nPAIRED PER-SEED DIFFERENCES (row - column)")
    print("-" * 78)
    paired_results = {}
    for arm in ARMS:
        if arm not in arms:
            continue
        for other in ARMS:
            if other == arm or other not in arms:
                continue
            p = paired(arms[arm], arms[other])
            if p is None:
                continue
            key = f'{arm} - {other}'
            paired_results[key] = p
            print(f"  {key:<58} {p['mean']:+.4f} +/- {p['ci95']:.4f}  "
                  f"({p['wins']}W/{p['losses']}L/{p['ties']}T)  "
                  f"-> {p['verdict']}")

    # the headline comparison the reviewer asked for
    print("\nHEADLINE: does the INTEGRATION beat the best single system?")
    print("-" * 78)
    headline = {}
    if 'bidirectional' in arms:
        for solo in ('als_alone', 'icarus_alone'):
            if solo in arms:
                p = paired(arms[solo], arms['bidirectional'])
                if p:
                    headline[f'bidirectional - {solo}'] = p
                    print(f"  bidirectional - {solo:<22} "
                          f"{p['mean']:+.4f} +/- {p['ci95']:.4f}  "
                          f"({p['wins']}W/{p['losses']}L/{p['ties']}T)  "
                          f"-> {p['verdict']}")
    if 'bidirectional_consolidation' in arms and 'bidirectional' in arms:
        p = paired(arms['bidirectional'], arms['bidirectional_consolidation'])
        if p:
            headline['consolidation - bidirectional'] = p
            print(f"  consolidation - bidirectional    "
                  f"{p['mean']:+.4f} +/- {p['ci95']:.4f}  "
                  f"({p['wins']}W/{p['losses']}L/{p['ties']}T)  "
                  f"-> {p['verdict']}")

    out_path = os.path.join(RESULTS_DIR, 'ablation_als_icarus_merged.json')
    with open(out_path, 'w') as f:
        json.dump({'arms': summary, 'paired': paired_results,
                   'headline': headline}, f, indent=2)
    print(f"\n  Saved: {out_path}")
    print("=" * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())
