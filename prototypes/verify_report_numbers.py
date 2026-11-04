"""
Consistency check: every Stage 13 number quoted in the report must match the
stored result JSONs.

The audit's discipline was "verify every reported benchmark number against the
stored result file, not against the prose in the report". This script applies
that to the report's own Stage 13 section.

Run:  python -u prototypes/verify_report_numbers.py
"""

import os
import json
import re
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(PROJECT_ROOT, 'prototypes', 'results')
REPORT = os.path.join(PROJECT_ROOT, 'HYBRID_ARCHITECTURE_REPORT.md')

PASSED, FAILED = [], []


def load(name):
    p = os.path.join(RESULTS, name)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def check(name, cond, detail=''):
    if cond:
        PASSED.append(name)
        print(f"  PASS  {name}")
    else:
        FAILED.append((name, detail))
        print(f"  FAIL  {name}  {detail}")


def fmt(mean, half):
    return f"{mean:.4f} ± {half:.4f}"


def main():
    if not os.path.exists(REPORT):
        print("report not found")
        return 1
    with open(REPORT, encoding='utf-8') as f:
        report = f.read()

    print("=" * 74)
    print("REPORT NUMBER CONSISTENCY CHECK")
    print("=" * 74)

    # ---- Stage 13-A synthetic ----
    a = load('stage13a_synthetic_proper_splits.json')
    if a:
        s = a['summary']
        for cap, key in [('Memory', 'memory'), ('Perception', 'perception'),
                         ('Reasoning', 'reasoning'),
                         ('Adaptation phase A', 'adaptation_phase_A'),
                         ('Adaptation phase B', 'adaptation_phase_B'),
                         ('Adaptation retention', 'adaptation_retention')]:
            agg = s[key]
            token = fmt(agg['mean'], agg['ci95_halfwidth'])
            check(f"13A {cap} = {token} appears in report",
                  token in report, f"not found: {token}")

    # ---- Stage 13-B real ----
    b = load('stage13b_real_connectome_proper_splits.json')
    if b:
        s = b['summary']
        for cap, key in [('Memory', 'memory'), ('Perception', 'perception'),
                         ('Reasoning', 'reasoning'),
                         ('Adaptation phase A', 'adaptation_phase_A'),
                         ('Adaptation phase B', 'adaptation_phase_B'),
                         ('Adaptation retention', 'adaptation_retention')]:
            agg = s[key]
            token = fmt(agg['mean'], agg['ci95_halfwidth'])
            check(f"13B {cap} = {token} appears in report",
                  token in report, f"not found: {token}")

    # ---- Stage 13-C context-gated ----
    c = load('stage13c_context_gated_synthetic_heldout.json')
    if c:
        for topo in ('ring', 'small_world', 'modular'):
            if topo not in c:
                continue
            s = c[topo]['summary']
            for label, key in [('phase A', 'phase_A'), ('phase B', 'phase_B'),
                               ('retention', 'retention')]:
                agg = s[key]
                token = fmt(agg['mean'], agg['ci95_halfwidth'])
                check(f"13C {topo} {label} = {token} appears in report",
                      token in report, f"not found: {token}")

    cr = load('stage13c_context_gated_real_heldout.json')
    if cr:
        s = cr['summary']
        for label, key in [('phase A', 'phase_A'), ('phase B', 'phase_B'),
                           ('retention', 'retention')]:
            agg = s[key]
            token = fmt(agg['mean'], agg['ci95_halfwidth'])
            check(f"13C real {label} = {token} appears in report",
                  token in report, f"not found: {token}")

    # ---- Stage 13-D unified + modular-vs-unified comparison ----
    cmp_path = os.path.join(RESULTS, 'stage13_modular_vs_unified_heldout.json')
    if os.path.exists(cmp_path):
        with open(cmp_path) as f:
            cmp = json.load(f)
        h = cmp['heldout']
        for label, mean, half in [
            ('modular index', h['modular_index_mean'], h['modular_index_ci95']),
            ('unified index', h['unified_index_mean'], h['unified_index_ci95']),
        ]:
            token = fmt(mean, half)
            check(f"13D {label} = {token} appears in report",
                  token in report, f"not found: {token}")
        for label, mean, half in [
            ('paired gap', h['paired_difference_mean'], h['paired_difference_ci95']),
        ]:
            token = fmt(mean, half)
            check(f"13D {label} = {token} appears in report",
                  token in report, f"not found: {token}")

        # The report must NOT still present the legacy gap as if it survived.
        check("report states the legacy modular-over-unified gap is superseded",
              'Superseded by §16' in report or 'does not survive' in report,
              "supersession note missing")
        check("report no longer claims modular beats unified unqualified",
              'Modular integration (Option A) outperforms unified architecture' in report
              and 'Superseded by §16' in report,
              "unqualified claim without a supersession marker")

    # ---- Stage 14 identifiable benchmark ----
    s14_path = os.path.join(RESULTS, 'stage14_identifiable_benchmark.json')
    if os.path.exists(s14_path):
        with open(s14_path) as f:
            s14 = json.load(f)
        for key, ho in s14.get('heldout', {}).items():
            if ho.get('status') != 'OK':
                continue
            token = fmt(ho['heldout_mean'], ho['heldout_ci95'])
            check(f"14 {key} = {token} appears in report",
                  token in report, f"not found: {token}")

    # ---- Identifiability audit: the report must not call a broken task
    #      merely "not demonstrated" without naming the reason ----
    audit_path = os.path.join(RESULTS, 'task_identifiability_audit.json')
    if os.path.exists(audit_path):
        with open(audit_path) as f:
            audit = json.load(f)
        for row in audit['rows']:
            if 'UNIDENTIFIABLE' in row['verdict']:
                task = row['task'].split(' [')[0]
                check(f"report explains why '{task}' is unidentifiable",
                      task.lower() in report.lower() or
                      'provably unsolvable' in report.lower() or
                      'ill-posed' in report.lower(),
                      f"no explanation found for {task}")

    # ---- Stale claims that must NOT be present any more ----
    check("superseded 13-C figure 0.9625 ± 0.1041 removed from report",
          '0.9625 ± 0.1041' not in report,
          "stale with-shuffle figure still present")

    # ---- Claims the report must not make ----
    bad_claims = [
        ('No failures remain', 'overclaim'),
        ('Every cognitive capacity tested has been solved above chance', 'overclaim'),
        ('**No failures remain.**', 'overclaim'),
    ]
    for phrase, kind in bad_claims:
        check(f"report does not claim '{phrase}'", phrase not in report,
              f"still present ({kind})")

    # ---- Required disclosures ----
    required = [
        'Held-out',
        'stratified',
        'validation',
        'exactly once',
        '95% CI',
    ]
    for phrase in required:
        check(f"report discloses '{phrase}'", phrase.lower() in report.lower(),
              "missing disclosure")

    print("=" * 74)
    print(f"PASSED: {len(PASSED)}   FAILED: {len(FAILED)}")
    print("=" * 74)
    for name, detail in FAILED:
        print(f"  FAILED: {name}  {detail}")
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
