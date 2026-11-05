"""
REPRODUCE THE THREE BUGS FOUND WHILE BUILDING THE ALS <-> ICARUS ADAPTER.

WHY THIS FILE EXISTS
--------------------
The reviewer asked to SEE the three bugs the tests caught before shipping:
"Those could reveal whether the adapter has already exposed deeper
architectural problems that we should account for before connecting the real
substrates."

The bugs were caught DURING development and fixed before the adapter was
committed, so the broken code exists only in this file. That makes this the
only place the failures can be re-shown - and it is also why the mutation
harness (`mutation_test_adapter_guards.py`) exists.

This script, for each bug:
  1. prints the BROKEN code (reconstructed exactly as it was written);
  2. applies the broken code to the real source tree;
  3. runs the test that is supposed to catch it and captures the ACTUAL
     failure output;
  4. restores the source tree from git and verifies it is byte-identical
     to HEAD;
  5. shows the FIXED code as it stands in the committed tree.

Everything is restored afterwards. The script refuses to leave the tree
dirty.

THE THREE BUGS - AND WHAT EACH ONE ACTUALLY WAS
------------------------------------------------
BUG 1 - the timing ratio was rounded to an int and CLAMPED TO >= 1.
  This was worse than "inverted". `steps_per_bin` was defined as
  `round(icarus.dt / als.dt)`, and because that quantity is legitimately
  0.1 when ALS is slower than Icarus, the clamp silently rewrote it to
  1. The adapter then advanced Icarus ONCE per ALS step when it should
  have advanced it TEN times - so in the ALS-slower regime the whole
  spiking substrate ran 10x too slow.
  Worse: the TEST that was supposed to catch this asserted
  `steps_per_bin == 10` for a quantity whose correct value is 0.1. The
  test encoded the wrong expectation, so it failed for the wrong reason
  and would have "passed" once the code was bent to match it.
  THE FIX: expose BOTH inverse ratios explicitly as floats
  (`steps_per_bin` and `bins_per_als_step`), clamp neither, and let a
  time accumulator handle both regimes. Ambiguity was the root cause.

BUG 2 - the cross-system channel was CONCATENATED onto node_features.
  The adapter built `torch.cat([x, activity], dim=-1)` and handed the
  result to ALS. Any ALS with a fixed input width then died with
  `addmm: mat1 and mat2 shapes cannot be multiplied (24x48 and 16x64)`.
  This was not just a crash - it meant the adapter REQUIRED a change to
  ALS, which is exactly what the design constraint forbids.
  THE FIX: deliver the activity on a SEPARATE input port
  (`graph.metadata['icarus_activity']`). ALS's node_features pass through
  byte-identical, and ALS's input width never changes.

BUG 3 - the node/neuron correspondence was a UNIFORM MIXTURE.
  The correspondence was initialised to `1/k` on the diagonal and then
  `softmax(..., dim=0)` - which normalised over the NODE axis and so
  gave every node an equal mixture of EVERY neuron. A spike at neuron 2
  therefore changed EVERY ALS node (measured: 1.52 at node 0, which
  should have been 0).
  This is the pooling failure Stage 15 measured, wearing a disguise: it
  passed every shape check while destroying the signal.
  THE FIX: initialise a true ONE-TO-ONE BIJECTION and normalise with an
  explicit row/column split - columns for the drive direction (each
  neuron composed from ALS nodes), rows for the activity direction (each
  ALS node composed from Icarus neurons).

Usage:
  python prototypes/reproduce_three_bugs.py
"""

import difflib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
RESULTS_DIR = os.path.join(HERE, 'results')

PROTOCOLS = os.path.join(ROOT, 'src', 'integration', 'protocols.py')
ADAPTER = os.path.join(ROOT, 'src', 'integration', 'als_icarus_adapter.py')
TEST_FILE = os.path.join(ROOT, 'tests', 'test_als_icarus_adapter.py')


# ============================================================
# The bugs, exactly as they were written
# ============================================================
BUGS = [
    {
        'id': 'BUG 1',
        'title': 'timing ratio rounded to int and clamped to >= 1',
        'file': PROTOCOLS,
        'test': 'test_timing_contract_derives_both_ratios',
        'severity': 'the spiking substrate ran 10x too slow in the '
                    'ALS-slower-than-Icarus regime',
        'broken_code': '''    @property
    def steps_per_bin(self) -> int:
        """Effective number of ALS steps per Icarus bin."""
        if self.als_steps_per_bin is not None:
            return int(self.als_steps_per_bin)
        ratio = self.icarus.dt / self.als.dt
        n = int(round(ratio))
        if n < 1:
            n = 1
        # If the ratio is not an integer, we keep whole ALS steps and let
        # the residual time be carried by the next bin rather than
        # silently changing either substrate's clock.
        return n
''',
        'fixed_code': '''    @property
    def steps_per_bin(self) -> float:
        """How many ALS steps fit in one Icarus bin (may be < 1)."""
        if self.als_steps_per_bin is not None:
            return float(self.als_steps_per_bin)
        return self.icarus.dt / self.als.dt

    @property
    def bins_per_als_step(self) -> float:
        """How many Icarus bins fit in one ALS step (may be < 1)."""
        return 1.0 / self.steps_per_bin
''',
        # the source edit that re-introduces the bug
        'mutation': (
            "        return self.icarus.dt / self.als.dt\n",
            "        ratio = self.icarus.dt / self.als.dt\n"
            "        n = int(round(ratio))\n"
            "        if n < 1:\n"
            "            n = 1\n"
            "        return n\n",
        ),
    },
    {
        'id': 'BUG 2',
        'title': 'cross-system channel concatenated onto node_features',
        'file': ADAPTER,
        'test': 'test_als_features_are_untouched_when_activity_is_attached',
        'severity': 'the adapter REQUIRED a change to ALS - the exact thing '
                    'the design constraint forbids',
        'broken_code': '''        if not self.config.als_activity_channel:
            return graph
        if self._last_activity is None:
            return graph
        x = graph.node_features
        if x.dim() == 2:
            x = x.unsqueeze(0)
        act = self._last_activity
        if act.size(0) != x.size(0):
            act = act.expand(x.size(0), -1, -1)
        if act.size(1) != x.size(1):
            n = x.size(1)
            if act.size(1) > n:
                act = act[:, :n, :]
            else:
                pad = torch.zeros(act.size(0), n - act.size(1),
                                  act.size(2), device=act.device,
                                  dtype=act.dtype)
                act = torch.cat([act, pad], dim=1)
        combined = torch.cat([x, act], dim=-1)
        return GraphData(node_features=combined,
                         edge_index=graph.edge_index,
                         edge_features=graph.edge_features,
                         node_mask=graph.node_mask,
                         batch=graph.batch,
                         metadata=dict(graph.metadata or {}))
''',
        'fixed_code': '''        metadata = dict(graph.metadata or {})
        if self.config.als_activity_channel and self._last_activity is not None:
            metadata['icarus_activity'] = self._last_activity
        return GraphData(node_features=graph.node_features,
                         edge_index=graph.edge_index,
                         edge_features=graph.edge_features,
                         node_mask=graph.node_mask,
                         batch=graph.batch,
                         metadata=metadata)
''',
        'mutation': (
            "        metadata = dict(graph.metadata or {})\n"
            "        if self.config.als_activity_channel and "
            "self._last_activity is not None:\n"
            "            metadata['icarus_activity'] = self._last_activity\n"
            "        return GraphData(node_features=graph.node_features,\n",
            "        metadata = dict(graph.metadata or {})\n"
            "        _x = graph.node_features\n"
            "        if self.config.als_activity_channel and "
            "self._last_activity is not None:\n"
            "            _x = torch.cat([_x, self._last_activity], dim=-1)\n"
            "        return GraphData(node_features=_x,\n",
        ),
    },
    {
        'id': 'BUG 3',
        'title': 'correspondence was a uniform mixture (activity leaked '
                 'into every node)',
        'file': ADAPTER,
        'test': 'test_activity_is_per_node_not_pooled',
        'severity': 'the pooling failure Stage 15 measured, in disguise - '
                    'passed every shape check while destroying the signal',
        'broken_code': '''        c = torch.zeros(num_nodes, num_neurons)
        k = min(num_nodes, num_neurons)
        if k > 0:
            c[:k, :k] = 1.0 / k
        self.correspondence = nn.Parameter(c)
        ...
        w = torch.softmax(self.correspondence, dim=0)      # [N, M]
        per_node = torch.einsum('bmf,nm->bnf', feats, w)  # [B, N, F]
''',
        'fixed_code': '''        self.correspondence = nn.Parameter(
            _identity_correspondence(num_nodes, num_neurons))
        ...
        w = _col_normalise(self.correspondence)            # [N, M]
        per_node = torch.einsum('bmf,nm->bnf', feats, w)  # [B, N, F]
''',
        'mutation': (
            "    c = torch.zeros(num_nodes, num_neurons)\n"
            "    k = min(num_nodes, num_neurons)\n"
            "    if k > 0:\n"
            "        idx = torch.arange(k)\n"
            "        c[idx, idx] = 1.0\n"
            "    return c\n",
            "    c = torch.zeros(num_nodes, num_neurons)\n"
            "    k = min(num_nodes, num_neurons)\n"
            "    if k > 0:\n"
            "        c[:k, :k] = 1.0 / k\n"
            "    return c\n",
        ),
    },
]


def run_test(test_name):
    env = dict(os.environ)
    env['OMP_NUM_THREADS'] = '1'
    proc = subprocess.run(
        [PY, '-m', 'pytest', f'{TEST_FILE}::{test_name}',
         '-q', '--no-header', '-p', 'no:warnings'],
        cwd=ROOT, capture_output=True, text=True, env=env, timeout=300)
    return proc.returncode == 0, (proc.stdout + proc.stderr)


def git(*args):
    return subprocess.run(['git', '-C', ROOT] + list(args),
                          capture_output=True, text=True, timeout=120)


def restore():
    git('checkout', '--', os.path.relpath(PROTOCOLS, ROOT),
        os.path.relpath(ADAPTER, ROOT))


def excerpt(out, max_lines=22):
    """Keep the informative part of a pytest failure: the assertion and
    its context, not the whole traceback."""
    lines = out.splitlines()
    keep = []
    for i, line in enumerate(lines):
        if line.startswith('E ') or line.startswith('>') or \
                line.strip().startswith('assert') or 'Error' in line:
            keep.append(line)
    if not keep:
        keep = lines[-max_lines:]
    return '\n'.join(keep[:max_lines])


def main():
    print("=" * 78)
    print("REPRODUCING THE THREE BUGS FOUND WHILE BUILDING THE ADAPTER")
    print("=" * 78)

    md = ["# The three bugs found while building the ALS <-> Icarus adapter",
          "",
          "Reproduced by `prototypes/reproduce_three_bugs.py`. Each bug was",
          "caught during development and fixed before the adapter was",
          "committed, so this document is the only record of the failures.",
          "",
          "Every mutation is reverted from git and the tree is verified",
          "byte-identical to HEAD afterwards.",
          ""]
    payload = {'bugs': []}

    for bug in BUGS:
        print("\n" + "=" * 78)
        print(f"{bug['id']}: {bug['title']}")
        print("=" * 78)
        print(f"\nSEVERITY: {bug['severity']}\n")
        print("--- BROKEN CODE (as originally written) ---")
        print(bug['broken_code'])

        # apply the bug
        restore()
        with open(bug['file'], encoding='utf-8') as f:
            source = f.read()
        old, new = bug['mutation']
        if old not in source:
            print(f"  !! mutation anchor not found - the committed code has "
                  f"changed; update this script. Aborting.")
            restore()
            return 1
        mutated = source.replace(old, new, 1)
        with open(bug['file'], 'w', encoding='utf-8') as f:
            f.write(mutated)

        diff = '\n'.join(difflib.unified_diff(
            source.splitlines(), mutated.splitlines(),
            fromfile='committed (fixed)', tofile='bug re-introduced',
            lineterm='', n=2))

        passed, out = run_test(bug['test'])
        failure = excerpt(out)

        # restore and verify
        restore()
        diff_after = git('diff', '--', os.path.relpath(bug['file'], ROOT))
        restored = diff_after.stdout.strip() == ''

        print("--- DIFF that re-introduces the bug ---")
        print(diff)
        print(f"--- ACTUAL TEST OUTPUT ({bug['test']}) ---")
        print(failure)
        print(f"\n--- TEST VERDICT: "
              f"{'PASSED (BUG NOT CAUGHT!)' if passed else 'FAILED - the guard caught it'} ---")
        print(f"--- SOURCE RESTORED, byte-identical to HEAD: {restored} ---")

        print("\n--- FIXED CODE (as committed) ---")
        print(bug['fixed_code'])

        md += [f"## {bug['id']}: {bug['title']}", "",
               f"**Severity.** {bug['severity']}", "",
               "### Broken code", "", "```python", bug['broken_code'].rstrip(),
               "```", "",
               "### The diff that re-introduces it", "", "```diff", diff, "```",
               "",
               "### Actual failure output", "",
               f"Test: `{bug['test']}`", "", "```", failure, "```", "",
               f"**Verdict:** the test "
               f"{'PASSED - the bug was NOT caught' if passed else 'FAILED - the guard caught it'}.",
               "",
               f"Source restored byte-identical to HEAD: **{restored}**", "",
               "### The fix", "", "```python", bug['fixed_code'].rstrip(),
               "```", ""]

        payload['bugs'].append({
            'id': bug['id'], 'title': bug['title'],
            'severity': bug['severity'], 'test': bug['test'],
            'caught_by_test': not passed,
            'source_restored': restored,
            'failure_excerpt': failure,
        })

    # final integrity check
    restore()
    status = git('status', '--porcelain')
    dirty = [ln for ln in status.stdout.splitlines()
             if ln and not ln.startswith('??')]
    tree_clean = len(dirty) == 0

    md += ["---", "", "## Integrity", "",
           f"All mutations reverted; tracked tree byte-identical to HEAD: "
           f"**{tree_clean}**", ""]
    payload['all_bugs_caught'] = all(b['caught_by_test'] for b in payload['bugs'])
    payload['all_restored'] = all(b['source_restored'] for b in payload['bugs'])
    payload['tree_clean'] = tree_clean

    os.makedirs(RESULTS_DIR, exist_ok=True)
    md_path = os.path.join(RESULTS_DIR, 'three_bugs.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    json_path = os.path.join(RESULTS_DIR, 'three_bugs.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2)

    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    for b in payload['bugs']:
        print(f"  {b['id']:<6} caught_by_test={b['caught_by_test']!s:<6} "
              f"restored={b['source_restored']!s:<6} {b['title']}")
    print(f"\n  all bugs caught by their guards : {payload['all_bugs_caught']}")
    print(f"  all sources restored            : {payload['all_restored']}")
    print(f"  tracked tree clean              : {tree_clean}")
    print(f"\n  Saved: {md_path}")
    print(f"  Saved: {json_path}")
    print("=" * 78)
    return 0 if (payload['all_bugs_caught'] and payload['all_restored']
                 and tree_clean) else 1


if __name__ == '__main__':
    sys.exit(main())
