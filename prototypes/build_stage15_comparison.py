"""
Build the Stage 15 comparison: modular vs unified on the IDENTIFIABLE
benchmark.

Reads the per-arm result files (which may be split across parts), and
produces:

  1. Per-task held-out results for each arm, with the split's own
     majority-class baseline.
  2. The PAIRED per-seed difference with a 95% CI for every task where
     BOTH arms are identifiable. The paired difference is the correct
     statistic - the difference of two point estimates is not.
  3. The STRUCTURAL comparison: which tasks each arm can represent at all.
     An arm that is gated out has no accuracy, and that is a result, not a
     missing datum.

The difference from Stage 13-D: there, 19 of 30 cells equalled the
majority-class baseline for BOTH architectures, so the comparison was
between two identical trivial predictors. Here, every reported cell is a
task the gate has PROVEN the architecture can represent.
"""

import os
import sys
import json

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, 'results')


def load_merged(names):
    """Merge the arm result files, keying by task|arm and merging per-seed
    lists (a task may have been run across several seed-range parts)."""
    merged = {}
    for name in names:
        path = os.path.join(RESULTS, name)
        if not os.path.exists(path):
            print(f"  (missing: {name})")
            continue
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        for key, entry in data.get('arms', {}).items():
            if key not in merged:
                merged[key] = dict(entry)
                merged[key]['per_seed'] = list(entry.get('per_seed', []))
            else:
                merged[key]['per_seed'].extend(entry.get('per_seed', []))
                if merged[key].get('status') == 'UNIDENTIFIABLE':
                    continue
                merged[key]['status'] = entry.get('status', merged[key]['status'])
    # de-duplicate by seed (a re-run may repeat a seed)
    for key, entry in merged.items():
        seen = {}
        for s in entry.get('per_seed', []):
            seen[s['seed']] = s
        entry['per_seed'] = [seen[k] for k in sorted(seen)]
        if entry.get('status') == 'OK' and entry['per_seed']:
            accs = [s['held_out_acc'] for s in entry['per_seed']]
            majs = [s['majority'] for s in entry['per_seed']]
            from scipy.stats import t as student_t
            def ci(v):
                v = np.asarray(v, dtype=float)
                n = len(v)
                if n < 2:
                    return float(v.mean()), 0.0
                sd = float(v.std(ddof=1))
                return (float(v.mean()),
                        float(student_t.ppf(0.975, n - 1) * sd / np.sqrt(n)))
            m, c = ci(accs)
            mm, mc = ci(majs)
            entry['heldout_mean'], entry['heldout_ci95'] = m, c
            entry['majority_mean'], entry['majority_ci95'] = mm, mc
            entry['n_seeds'] = len(entry['per_seed'])
            entry['above_baseline'] = bool(m - c > mm)
            entry['verdict'] = ('ABOVE baseline' if m - c > mm
                                else 'indistinguishable from baseline')
    return merged


def paired(a_entry, b_entry):
    """Paired per-seed difference b - a with a 95% CI."""
    from scipy.stats import t as student_t
    a = {s['seed']: s for s in a_entry.get('per_seed', [])}
    b = {s['seed']: s for s in b_entry.get('per_seed', [])}
    common = sorted(set(a) & set(b))
    if not common:
        return None
    diffs = [b[s]['held_out_acc'] - a[s]['held_out_acc'] for s in common]
    n = len(diffs)
    m = float(np.mean(diffs))
    if n < 2:
        ci = 0.0
    else:
        sd = float(np.std(diffs, ddof=1))
        ci = float(student_t.ppf(0.975, n - 1) * sd / np.sqrt(n))
    wins = sum(1 for d in diffs if d > 1e-9)
    losses = sum(1 for d in diffs if d < -1e-9)
    ties = n - wins - losses
    return {'seeds': common, 'diffs': diffs, 'mean': m, 'ci95': ci,
            'wins': wins, 'losses': losses, 'ties': ties, 'n': n,
            'excludes_zero': bool(abs(m) - ci > 0),
            'verdict': ('SIGNIFICANT' if abs(m) - ci > 0
                        else 'not significant (CI spans zero)')}


def main():
    files = sys.argv[1:] or ['stage15_modular_p1.json',
                             'stage15_modular_p2.json',
                             'stage15_unified.json']
    print("=" * 78)
    print("STAGE 15: MODULAR vs UNIFIED ON THE IDENTIFIABLE BENCHMARK")
    print("=" * 78)
    merged = load_merged(files)

    tasks = []
    for key in merged:
        t = key.split('|')[0]
        if t not in tasks:
            tasks.append(t)
    tasks.sort()

    print("\nPER-TASK HELD-OUT RESULTS (5 seeds, 95% CI)")
    print("-" * 78)
    print(f"{'task':<22}{'arm':<12}{'held-out':<22}{'majority':<22}{'verdict'}")
    for task in tasks:
        for arm in ('modular', 'unified'):
            e = merged.get(f'{task}|{arm}')
            if e is None:
                continue
            if e.get('status') != 'OK':
                reason = ''
                g = e.get('gate', {})
                reason = g.get('structural_verdict', e.get('status', ''))
                print(f"{task:<22}{arm:<12}{'-- no accuracy --':<22}"
                      f"{'--':<22}{reason}")
                continue
            print(f"{task:<22}{arm:<12}"
                  f"{e['heldout_mean']:.4f} +/- {e['heldout_ci95']:.4f}".ljust(22 + 12)
                  + f"{e['majority_mean']:.4f} +/- {e['majority_ci95']:.4f}".ljust(22)
                  + e['verdict'])

    print("\nPAIRED PER-SEED DIFFERENCE (unified - modular)")
    print("-" * 78)
    paired_results = {}
    for task in tasks:
        m = merged.get(f'{task}|modular')
        u = merged.get(f'{task}|unified')
        if not m or not u:
            continue
        if m.get('status') != 'OK' or u.get('status') != 'OK':
            m_ok = m.get('status') == 'OK' if m else False
            u_ok = u.get('status') == 'OK' if u else False
            reason = []
            if m and not m_ok:
                reason.append('modular: ' + m.get('gate', {}).get(
                    'structural_verdict', 'n/a'))
            if u and not u_ok:
                reason.append('unified: ' + u.get('gate', {}).get(
                    'structural_verdict', 'n/a'))
            print(f"  {task:<22} NO PAIRED COMPARISON - one arm is "
                  f"structurally excluded")
            for r in reason:
                print(f"      {r}")
            paired_results[task] = {'status': 'NOT COMPARABLE',
                                    'reasons': reason}
            continue
        p = paired(m, u)
        paired_results[task] = p
        print(f"  {task:<22} {p['mean']:+.4f} +/- {p['ci95']:.4f}  "
              f"(n={p['n']} seeds, {p['wins']}W / {p['losses']}L / "
              f"{p['ties']}T)  -> {p['verdict']}")
        for s, d in zip(p['seeds'], p['diffs']):
            print(f"        seed {s}: {d:+.4f}")

    # Structural coverage
    print("\nSTRUCTURAL COVERAGE (tasks each arm can represent at all)")
    print("-" * 78)
    coverage = {}
    for arm in ('modular', 'unified'):
        ok = [t for t in tasks
              if merged.get(f'{t}|{arm}', {}).get('status') == 'OK']
        no = [t for t in tasks
              if merged.get(f'{t}|{arm}', {}).get('status') == 'UNIDENTIFIABLE']
        coverage[arm] = {'identifiable': ok, 'excluded': no}
        print(f"  {arm:<12} identifiable: {ok}")
        print(f"  {'':<12} excluded:     {no}")

    out = {'files': files, 'tasks': tasks, 'results': merged,
           'paired': paired_results, 'coverage': coverage}
    out_path = os.path.join(RESULTS, 'stage15_modular_vs_unified_summary.json')
    with open(out_path, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"\n  Saved: {out_path}")
    print("=" * 78)


if __name__ == '__main__':
    main()
