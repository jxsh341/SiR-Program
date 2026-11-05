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

# THE MECHANISM CONTROLS.
#
# The headline claim is CAUSAL: the benefit comes from the SPIKING
# SUBSTRATE'S ACCUMULATED TRACE supplying a memory horizon that ALS's
# decaying continuous state lacks. Two controls test that claim by
# REMOVING the trace while leaving everything else identical:
#
#   reverse_only_lowleak  the Icarus's leak is 0.85, so its trace dies over
#                         delay 30 (measured trace norm 0.025 at delay 30,
#                         vs 3.48 at leak 0.995)
#   reverse_only_notrace  the Icarus reports no trace at all, so the
#                         activity channel carries only the recent drive
#
# If the claim is right, BOTH controls must lose the benefit. If either
# keeps it, the claim is wrong and something else is doing the work.
CONTROLS = ['reverse_only_lowleak', 'reverse_only_notrace',
            'als_alone_longmemory']

# Each arm may be sharded across processes (same protocol, disjoint seed
# ranges). load_all() deduplicates by seed.
FILES = ['ablation_solo_a.json', 'ablation_solo_b.json',
         'ablation_forward_a.json', 'ablation_forward_b.json',
         'ablation_reverse_a.json', 'ablation_reverse_b.json',
         'ablation_bidirectional_a.json', 'ablation_bidirectional_b.json',
         'ablation_consol_a.json', 'ablation_consol_b.json',
         'ablation_lowleak_a.json', 'ablation_lowleak_b.json',
         'ablation_notrace_a.json', 'ablation_notrace_b.json',
         'ablation_longmem_a.json', 'ablation_longmem_b.json']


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
    # An arm may be sharded across processes (same protocol, disjoint seed
    # ranges). Deduplicate by seed, keeping the first occurrence, and sort
    # so the pairing is deterministic.
    for arm, rows in arms.items():
        seen = {}
        for r in rows:
            seen.setdefault(r['seed'], r)
        arms[arm] = [seen[k] for k in sorted(seen)]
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
    print("\nPER-ARM HELD-OUT (95% CI, vs each split's majority-class "
          "baseline)")
    print("-" * 78)
    print(f"{'arm':<30}{'held-out':<22}{'train':<22}{'majority':<12}"
          f"{'above':<8}{'restarts'}")
    for arm in ARMS + CONTROLS:
        rows = arms.get(arm)
        if not rows:
            print(f"{arm:<30}{'(no result)':<22}")
            continue
        accs = [r['test_acc'] for r in rows]
        tr_accs = [r.get('train_acc', float('nan')) for r in rows]
        majs = [r['majority'] for r in rows]
        m, c = ci95(accs)
        tm, tc = ci95(tr_accs)
        mm, mc = ci95(majs)
        above = sum(1 for r in rows if r['above_baseline'])
        train_above = sum(1 for r in rows if r.get('train_above_baseline'))
        n_restarts = sum(r.get('restarts', 1) for r in rows)
        n_rbeat = sum(r.get('restarts_beating_baseline', 0) for r in rows)
        summary[arm] = {'per_seed': rows, 'mean': m, 'ci95': c,
                        'train_mean': tm, 'train_ci95': tc,
                        'majority_mean': mm, 'majority_ci95': mc,
                        'n_seeds': len(rows), 'seeds_above_baseline': above,
                        'seeds_train_above_baseline': train_above,
                        'all_seeds_above': above == len(rows),
                        'restarts_total': n_restarts,
                        'restarts_beating_baseline': n_rbeat,
                        'is_control': arm in CONTROLS}
        print(f"{arm:<30}{f'{m:.4f} +/- {c:.4f}':<22}"
              f"{f'{tm:.4f} +/- {tc:.4f}':<22}{f'{mm:.4f}':<12}"
              f"{f'{above}/{len(rows)}':<8}{f'{n_rbeat}/{n_restarts}'}")

    # paired comparisons against every other arm
    print("\nPAIRED PER-SEED DIFFERENCES (column - row)")
    print("-" * 78)
    paired_results = {}
    for arm in ARMS + CONTROLS:
        if arm not in arms:
            continue
        for other in ARMS + CONTROLS:
            if other == arm or other not in arms:
                continue
            p = paired(arms[arm], arms[other])
            if p is None:
                continue
            key = f'{other} - {arm}'
            paired_results[key] = p
            print(f"  {key:<58} {p['mean']:+.4f} +/- {p['ci95']:.4f}  "
                  f"({p['wins']}W/{p['losses']}L/{p['ties']}T)  "
                  f"-> {p['verdict']}")

    # the headline comparison the reviewer asked for
    print("\nHEADLINE 1: does the INTEGRATION beat the best single system?")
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
        p = paired(arms['bidirectional'],
                   arms['bidirectional_consolidation'])
        if p:
            headline['consolidation - bidirectional'] = p
            print(f"  consolidation - bidirectional    "
                  f"{p['mean']:+.4f} +/- {p['ci95']:.4f}  "
                  f"({p['wins']}W/{p['losses']}L/{p['ties']}T)  "
                  f"-> {p['verdict']}")

    print("\nHEADLINE 2: the MECHANISM CONTROLS")
    print("-" * 78)
    print("  The claim: the benefit comes from the spiking substrate's")
    print("  ACCUMULATED TRACE supplying the memory horizon. Removing the")
    print("  trace must remove the benefit. If a control keeps it, the")
    print("  claim is wrong and something else is doing the work.")
    mechanism = {}
    if 'reverse_only' in arms:
        rev_mean, _ = ci95([r['test_acc'] for r in arms['reverse_only']])
        for ctrl in CONTROLS:
            if ctrl not in arms:
                continue
            p = paired(arms[ctrl], arms['reverse_only'])
            if p:
                mechanism[f'reverse_only - {ctrl}'] = p
                ctrl_mean, _ = ci95([r['test_acc'] for r in arms[ctrl]])
                print(f"  reverse_only - {ctrl:<26} "
                      f"{p['mean']:+.4f} +/- {p['ci95']:.4f}  "
                      f"({p['wins']}W/{p['losses']}L/{p['ties']}T)  "
                      f"-> {p['verdict']}")
                print(f"      mean held-out: reverse_only {rev_mean:.4f}  vs  "
                      f"{ctrl} {ctrl_mean:.4f}   (drop of "
                      f"{rev_mean - ctrl_mean:+.4f})")

    out_path = os.path.join(RESULTS_DIR, 'ablation_als_icarus_merged.json')
    with open(out_path, 'w') as f:
        json.dump({'arms': summary, 'paired': paired_results,
                   'headline': headline, 'mechanism_controls': mechanism},
                  f, indent=2)
    print(f"\n  Saved: {out_path}")
    print("=" * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())
