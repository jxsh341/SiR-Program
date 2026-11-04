"""
Build the legacy-vs-held-out comparison table for the report.

Reads:
  - prototypes/results/stage7c_cognitive_benchmark_hierarchical.json   (legacy synthetic)
  - prototypes/results/stage9_real_connectome_all4.json                 (legacy real)
  - prototypes/results/stage13a_synthetic_proper_splits.json            (new synthetic)
  - prototypes/results/stage13b_real_connectome_proper_splits.json      (new real)

Emits a markdown comparison so the report shows, per capacity:
  legacy best-epoch score  vs  new held-out test score (mean +/- 95% CI)
plus the per-seed spread, which is where the reasoning result turns out to be
bimodal.

Run:  python -u prototypes/build_legacy_vs_holdout_table.py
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


def fmt(agg):
    return f"{agg['mean']:.4f} ± {agg['ci95_halfwidth']:.4f}"


def spread(values):
    v = np.asarray(values, dtype=float)
    return f"[{v.min():.3f}, {v.max():.3f}]"


def verdict_for(agg):
    """Verdict bands based on the 95% CI, not just the point estimate."""
    mean = agg['mean']
    half = agg['ci95_halfwidth']
    lower = mean - half
    upper = mean + half
    if lower > 0.55:
        return '✅ holds up'
    if lower > 0.50:
        return '⚠️ marginal (CI excludes chance, barely)'
    if mean > 0.50:
        return '⚠️ above chance, CI touches chance'
    if upper <= 0.50:
        return '❌ at/below chance'
    return '❌ at/below chance'


def synthetic_table():
    legacy = load('stage7c_cognitive_benchmark_hierarchical.json')
    new = load('stage13a_synthetic_proper_splits.json')
    if not new:
        return None
    s = new['summary']
    rows = []

    rows.append(('Memory', legacy['memory']['best_acc'], legacy['memory']['final_acc'],
                 s['memory'], 'memory'))
    rows.append(('Perception', legacy['perception']['best_acc'], legacy['perception']['final_acc'],
                 s['perception'], 'perception'))
    rows.append(('Reasoning (delay 5)', legacy['reasoning']['best_acc'], legacy['reasoning']['final_acc'],
                 s['reasoning'], 'reasoning'))
    # adaptation: legacy scored the mean of phase_A_best and phase_B_best
    adapt_legacy_best = (legacy['adaptation']['phase_A_best'] + legacy['adaptation']['phase_B_best']) / 2
    adapt_legacy_final = legacy['adaptation']['phase_A_retention_after_B']
    rows.append(('Adaptation phase A', adapt_legacy_best, legacy['adaptation']['phase_A_test'],
                 s['adaptation_phase_A'], 'adaptation_phase_A'))
    rows.append(('Adaptation phase B', adapt_legacy_best, legacy['adaptation']['phase_B_test'],
                 s['adaptation_phase_B'], 'adaptation_phase_B'))
    rows.append(('Adaptation retention', adapt_legacy_best, adapt_legacy_final,
                 s['adaptation_retention'], 'adaptation_retention'))

    lines = []
    lines.append('| Capacity | Legacy best-epoch | Legacy final | **Held-out test (95% CI)** | Per-seed range | Verdict |')
    lines.append('|---|---|---|---|---|---|')
    for label, lb, lf, agg, key in rows:
        vals = agg['values']
        held = fmt(agg)
        rng = spread(vals)
        lines.append(f"| {label} | {lb:.4f} | {lf:.4f} | **{held}** | {rng} | {verdict_for(agg)} |")
    return '\n'.join(lines), new


def real_table():
    legacy = load('stage9_real_connectome_all4.json')
    new = load('stage13b_real_connectome_proper_splits.json')
    if not new:
        return None
    s = new['summary']
    rows = [
        ('Memory', legacy['memory']['best_acc'], legacy['memory']['final_acc'],
         s['memory'], 'memory'),
        ('Perception', legacy['perception']['best_acc'], legacy['perception']['final_acc'],
         s['perception'], 'perception'),
        ('Reasoning (delay 5)', legacy['reasoning_delay5']['best_acc'],
         legacy['reasoning_delay5']['final_acc'], s['reasoning'], 'reasoning'),
        ('Adaptation phase A', legacy['adaptation']['phase_A_best'],
         legacy['adaptation']['phase_A_test'], s['adaptation_phase_A'], 'adaptation_phase_A'),
        ('Adaptation phase B', legacy['adaptation']['phase_B_best'],
         legacy['adaptation']['phase_B_test'], s['adaptation_phase_B'], 'adaptation_phase_B'),
        ('Adaptation retention', legacy['adaptation']['phase_A_best'],
         legacy['adaptation']['phase_A_retention_after_B'], s['adaptation_retention'],
         'adaptation_retention'),
    ]

    lines = []
    lines.append('| Capacity | Legacy best-epoch | Legacy final | **Held-out test (95% CI)** | Per-seed range | Verdict |')
    lines.append('|---|---|---|---|---|---|')
    for label, lb, lf, agg, key in rows:
        vals = agg['values']
        held = fmt(agg)
        rng = spread(vals)
        if agg['mean'] > 0.5 and agg['ci95_halfwidth'] < (agg['mean'] - 0.5):
            verdict = '✅ holds up'
        elif agg['mean'] > 0.5:
            verdict = '⚠️ above chance, CI touches chance'
        else:
            verdict = '❌ at/below chance'
        lines.append(f"| {label} | {lb:.4f} | {lf:.4f} | **{held}** | {rng} | {verdict} |")
    return '\n'.join(lines), new


def reasoning_detail(new, label):
    """Per-seed reasoning values — the bimodality is the story."""
    print(f"\n--- {label}: reasoning per-seed held-out ---")
    for ps in new['per_seed']:
        r = ps['reasoning']
        v = r['held_out_acc'] if 'held_out_acc' in r else r['delay5']['held_out_acc']
        print(f"    seed {ps['seed']}: held-out={v:.4f}  (selected epoch {r.get('selected_epoch', r.get('delay5',{}).get('selected_epoch'))})")


def main():
    print("=" * 78)
    print("LEGACY (best-epoch on eval split)  vs  STAGE 13 (held-out test)")
    print("=" * 78)

    syn = synthetic_table()
    if syn:
        tbl, new = syn
        print("\n### Synthetic graphs (Stage 7-C re-run, 30 nodes)\n")
        print(tbl)
        reasoning_detail(new, 'Synthetic')

    real = real_table()
    if real:
        tbl, new = real
        print("\n### Real human connectome (Stage 9 re-run, 78 regions)\n")
        print(tbl)
        reasoning_detail(new, 'Real')
    else:
        print("\n### Real human connectome: results not available yet")

    # Save the markdown so the report can quote it directly.
    out = []
    if syn:
        out.append("### Synthetic graphs (Stage 7-C re-run, 30 nodes)\n")
        out.append(syn[0])
    if real:
        out.append("\n### Real human connectome (Stage 9 re-run, 78 regions)\n")
        out.append(real[0])
    path = os.path.join(RESULTS, 'stage13_legacy_vs_holdout.md')
    with open(path, 'w') as f:
        f.write('\n'.join(out) + '\n')
    print(f"\nSaved table to {path}")


if __name__ == '__main__':
    main()
