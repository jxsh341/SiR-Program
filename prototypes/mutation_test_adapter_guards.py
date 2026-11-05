"""
Mutation-test the three bugs found while building the ALS <-> Icarus
adapter.

WHY THIS EXISTS
---------------
A passing test proves nothing unless the guard it represents is LIVE: a
test that passes both with and without the fix is not guarding anything.
This script re-introduces each of the three bugs into the source, runs the
specific test that is supposed to catch it, and asserts the test FAILS.

Then it restores the tree and asserts the clean tree passes.

The three bugs:
  1. INVERTED TIMING RATIO - `steps_per_bin` returned the inverse of what
     its name says, silently producing a 10x error in the wrong direction.
  2. CONCATENATED ACTIVITY CHANNEL - the cross-system channel was
     concatenated onto node_features, which breaks a receiver with a
     fixed input width (i.e. it would have required modifying ALS).
  3. UNIFORM CORRESPONDENCE - the node/neuron correspondence was
     softmax-normalised into a uniform mixture, so every neuron's
     activity leaked into every node. The same pooling failure in
     disguise: it passes a shape check while destroying the signal.

Usage:
  python prototypes/mutation_test_adapter_guards.py
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable

PROTOCOLS = os.path.join(ROOT, 'src', 'integration', 'protocols.py')
ADAPTER = os.path.join(ROOT, 'src', 'integration', 'als_icarus_adapter.py')
TEST_FILE = os.path.join(ROOT, 'tests', 'test_als_icarus_adapter.py')
STRESS_FILE = os.path.join(ROOT, 'tests', 'test_integration_stress.py')


# ============================================================
# Each mutation: (name, file, old_text, new_text, test_to_run)
# ============================================================
# NOTE ON A CLAIM THAT WAS CORRECTED
# ------------------------------------
# An earlier version of this harness included a "BUG 4 - float-unsafe bin
# counting" mutation, on the premise that 0.01/0.001 is 9.999999999999998
# and that a naive int() truncation therefore advanced Icarus NINE times
# per 10 ms ALS step. THAT PREMISE WAS WRONG: 0.01/0.001 is exactly 10.0
# in IEEE double, and because the consumed time is subtracted from the
# accumulator at every boundary, accumulated drift does not occur -
# measured 0 drift over 10,000 steps with plain truncation.
#
# The mutation's guard was therefore DEAD: removing the epsilon check did
# not make any test fail. That is the mutation harness doing its job -
# it refused to certify a guard that guards nothing. The entry was
# removed and the epsilon check retained as DEFENSIVE HARDENING, with the
# code comment corrected to say what it actually does.

MUTATIONS = [
    {
        'name': 'BUG 1 - inverted timing ratio',
        'file': PROTOCOLS,
        'old': "        return self.icarus.dt / self.als.dt\n",
        'new': "        return self.als.dt / self.icarus.dt\n",
        'test': 'test_timing_contract_derives_both_ratios',
    },
    {
        'name': 'BUG 2 - activity concatenated onto node_features',
        'file': ADAPTER,
        'old': "        return GraphData(node_features=graph.node_features,\n"
               "                         edge_index=graph.edge_index,\n",
        'new': "        _x = graph.node_features\n"
               "        if self.config.als_activity_channel and "
               "self._last_activity is not None:\n"
               "            _x = torch.cat([_x, self._last_activity], dim=-1)\n"
               "        return GraphData(node_features=_x,\n"
               "                         edge_index=graph.edge_index,\n",
        'test': 'test_als_features_are_untouched_when_activity_is_attached',
    },
    {
        'name': 'BUG 3 - uniform correspondence (activity leaks)',
        'file': ADAPTER,
        'old': "    c = torch.zeros(num_nodes, num_neurons)\n"
               "    k = min(num_nodes, num_neurons)\n"
               "    if k > 0:\n"
               "        idx = torch.arange(k)\n"
               "        c[idx, idx] = 1.0\n",
        'new': "    c = torch.zeros(num_nodes, num_neurons)\n"
               "    k = min(num_nodes, num_neurons)\n"
               "    if k > 0:\n"
               "        c[:k, :k] = 1.0 / k\n",
        'test': 'test_activity_is_per_node_not_pooled',
    },
    {
        'name': 'BUG 5 - unbounded reverse channel (loop diverges to NaN)',
        'file': ADAPTER,
        'old': "            nn.Linear(out_dim, out_dim),\n"
               "            nn.Tanh(),          # BOUNDED - see below\n",
        'new': "            nn.Linear(out_dim, out_dim),\n",
        'test': 'test_reverse_channel_is_bounded',
        'test_file': STRESS_FILE,
    },
]


def run_pytest(test_name, test_file=None):
    """Run one test; return (passed: bool, output: str)."""
    env = dict(os.environ)
    env['OMP_NUM_THREADS'] = '1'
    path = test_file or TEST_FILE
    proc = subprocess.run(
        [PY, '-m', 'pytest', f'{path}::{test_name}',
         '-q', '--no-header', '-p', 'no:warnings'],
        cwd=ROOT, capture_output=True, text=True, env=env, timeout=300)
    out = proc.stdout + proc.stderr
    passed = proc.returncode == 0
    return passed, out


def git(*args):
    return subprocess.run(['git', '-C', ROOT] + list(args),
                          capture_output=True, text=True, timeout=120)


def restore():
    """Restore every mutated file from git (the tree is committed)."""
    git('checkout', '--', os.path.relpath(PROTOCOLS, ROOT),
        os.path.relpath(ADAPTER, ROOT))


def main():
    print("=" * 78)
    print("MUTATION TEST: are the adapter's bug guards actually LIVE?")
    print("=" * 78)

    # baseline: the clean tree must pass every targeted test
    print("\nBASELINE (clean tree) - every targeted test must PASS")
    baseline_ok = True
    for m in MUTATIONS:
        passed, out = run_pytest(m['test'], m.get('test_file'))
        status = 'PASS' if passed else 'FAIL'
        print(f"  {status}  {m['test']}")
        if not passed:
            baseline_ok = False
            print(out[-1500:])
    if not baseline_ok:
        print("\n  BASELINE FAILED - the clean tree does not pass its own "
              "tests, so mutation testing is meaningless.")
        return 1

    print("\nMUTATIONS - each targeted test must FAIL (guard is live)")
    all_live = True
    results = []
    for m in MUTATIONS:
        restore()
        with open(m['file'], encoding='utf-8') as f:
            source = f.read()
        if m['old'] not in source:
            print(f"  SKIP  {m['name']} - mutation anchor not found "
                  f"(the code has changed; update this script)")
            all_live = False
            results.append((m['name'], None))
            continue
        mutated = source.replace(m['old'], m['new'], 1)
        with open(m['file'], 'w', encoding='utf-8') as f:
            f.write(mutated)

        passed, out = run_pytest(m['test'], m.get('test_file'))
        guard_live = not passed
        print(f"  {'LIVE' if guard_live else 'DEAD'}  {m['name']}")
        print(f"          target test: {m['test']} -> "
              f"{'PASSED (BAD - guard is dead)' if passed else 'FAILED (good)'}")
        if not guard_live:
            all_live = False
            print(out[-1200:])
        results.append((m['name'], guard_live))

    # restore and confirm the tree is clean and passing again
    restore()
    print("\nRESTORED - re-running every targeted test on the clean tree")
    restored_ok = True
    for m in MUTATIONS:
        passed, out = run_pytest(m['test'], m.get('test_file'))
        print(f"  {'PASS' if passed else 'FAIL'}  {m['test']}")
        if not passed:
            restored_ok = False
            print(out[-1200:])

    status = git('status', '--porcelain')
    # The only acceptable dirt is UNTRACKED files this script itself
    # created. Any MODIFIED tracked file means a mutation was not
    # restored, which is the failure we actually care about.
    tracked_dirty = [line for line in status.stdout.splitlines()
                     if line and not line.startswith('??')]
    tree_clean = len(tracked_dirty) == 0
    if not tree_clean:
        print(f"  WARNING: tracked files still modified: {tracked_dirty}")

    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    for name, live in results:
        if live is None:
            print(f"  ??  {name} - mutation not applicable")
        else:
            print(f"  {'GUARD LIVE' if live else 'GUARD DEAD'}  {name}")
    print(f"\n  baseline passed : {baseline_ok}")
    print(f"  all guards live : {all_live}")
    print(f"  restored passing: {restored_ok}")
    print(f"  tree clean      : {tree_clean}")
    print("=" * 78)

    ok = baseline_ok and all_live and restored_ok and tree_clean
    print(f"\n  {'ALL GUARDS ARE LIVE' if ok else 'PROBLEM - see above'}")
    print("=" * 78)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
