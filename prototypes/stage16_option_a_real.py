"""Stage 16 / E0: the REAL ALS and the REAL Project Icarus on a task that
requires the Icarus's computation.

THE TASK, AND WHY IT IS NOT AN ECHO
-----------------------------------
Three world states, equally likely:

    state        sugar   bitter   MN9_L (measured)   label
    sugar_only     1       0      75-90 Hz          FIRES
    bitter_only    0       1       0 Hz              silent
    both           1       1      25-35 Hz          silent

The label is "the feeding circuit fires", and it is computed by the
connectome: MN9_L's own documented threshold (MN9_FIRE_HZ = 41.5 Hz)
separates the three states with margin on BOTH sides, measured across the
substrate's Poisson noise. This is a real conjunction with inhibition -
the bitter GRN suppresses the sugar-driven feeding response - not a
transcription of the input. (The ALS is not told the threshold; it must
LEARN to read the Icarus's readout count.)

WHAT EACH SYSTEM SEES
---------------------
- The ALS sees a NOISY bitter flag and per-node noise. It cannot see
  sugar, so its own representation CANNOT determine the label: the best it
  can do is predict "silent" and land on the majority-class baseline.
  That is not a weakness of the ALS - it is the point: the two systems
  have COMPLEMENTARY representation.
- The Icarus sees the true sugar and bitter populations and computes the
  conjunction through the connectome.

THE ARMS
--------
    als_only          the reserved channel is zeros
    hybrid            the Icarus's real response
    hybrid_shuffled   another sample's response   <- the decisive control
    hybrid_random     scale-matched noise

`hybrid_shuffled` is what makes the result mean anything: without it, a
gain could be an artefact of the extra input dimension rather than of the
information the Icarus supplies.

THE PROTOCOL
-------------
Stratified train/validation/test, checkpoint selected on validation, test
evaluated once, repeated over seeds and restarts, paired per-seed
differences with a 95% CI, and EVERY result compared against the
MAJORITY-CLASS rate of the exact test split - never 0.5. On this task the
majority class is 2/3, not 1/2.

Phases:
    --phase task    build the task and precompute the Icarus's responses
    --phase run     run one arm over the seeds
    --phase merge   merge the arms and compute the paired statistics
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
import torch.nn.functional as Fnn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from src.core import GraphData  # noqa: E402
from src.integration.als_real import load_real_als  # noqa: E402
from src.integration.icarus_real import load_real_icarus  # noqa: E402

RESULTS = ROOT / "prototypes/results"

# --- task geometry --------------------------------------------------------
N_NODES = 4                    # cue, sugar, bitter, readout
N_FEATURES = 8                 # the ALS's own feature width
RESERVED = N_FEATURES - 1      # the column the Icarus's response occupies
TASK_FRAC = 0.25               # the ALS's noisy bitter flag

STATES = ("sugar_only", "bitter_only", "both")
STATE_STIMULUS = {
    "sugar_only": ("sugar",),
    "bitter_only": ("bitter",),
    "both": ("sugar", "bitter"),
}
STATE_LABEL = {"sugar_only": 1, "bitter_only": 0, "both": 0}

# The graph mirrors Icarus's own organisation: the cue and the two
# modalities project onto the motor readout.
EDGES = torch.tensor([[0, 1, 2, 1, 2], [1, 2, 3, 3, 3]], dtype=torch.long)


# ---------------------------------------------------------------------------
# Task
# ---------------------------------------------------------------------------

def make_task(n_samples: int, seed: int) -> Dict[str, Any]:
    """The ALS's view of the world, and the ground truth."""
    rng = np.random.default_rng(seed)
    states = [STATES[i] for i in rng.integers(0, len(STATES), size=n_samples)]
    labels = np.array([STATE_LABEL[s] for s in states], dtype=int)

    # The ALS sees a NOISY bitter flag (it cannot see sugar) plus noise.
    feats = rng.normal(0.0, 1.0, size=(n_samples, N_NODES, N_FEATURES))
    bitter_seen = rng.random(n_samples) < 0.5
    flip = rng.random(n_samples) < TASK_FRAC
    bitter_seen = np.where(flip, ~bitter_seen, bitter_seen)
    feats[:, 0, 0] = bitter_seen.astype(float)     # the cue node carries it
    feats[:, :, RESERVED] = 0.0                    # the reserved column

    return {
        'n_samples': n_samples,
        'seed': seed,
        'states': states,
        'labels': labels.tolist(),
        'features': feats.astype(float).tolist(),
        'n_nodes': N_NODES,
        'n_features': N_FEATURES,
        'reserved_column': RESERVED,
    }


def precompute_icarus(task: Dict[str, Any], seed: int,
                      trial_ms: float = 200.0) -> Dict[str, Any]:
    """One real Icarus trial per sample.

    The response is cached: it depends on the world state and the
    substrate's Poisson stream, not on the ALS's weights, so the training
    loop does not pay for it repeatedly.
    """
    ic = load_real_icarus(run="run-007", trial_duration_ms=trial_ms, seed=seed)
    n = task['n_samples']
    responses = np.zeros((n, N_NODES), dtype=float)
    mn9_hz = np.zeros(n, dtype=float)
    per_node_names = ("cue", "sugar", "bitter", "readout")

    t0 = time.time()
    for i, state in enumerate(task['states']):
        drive = torch.zeros(1, ic.num_neurons)
        for pop in STATE_STIMULUS[state]:
            cols = [ic.neuron_index[b] for b in ic.populations[pop]]
            if cols:
                drive[0, cols] = 4.0            # 4 * 250 Hz = 1000 Hz
        frame, _ = ic.icarus_step(drive, trial_seed=seed * 100003 + i)
        for j, name in enumerate(per_node_names[:3]):
            cols = [ic.neuron_index[b] for b in ic.populations[name]]
            if cols:
                responses[i, j] = float(frame.spikes[0, cols].sum().item())
        mn9 = ic.neuron_index[ic.readout_neuron]
        responses[i, 3] = float(frame.spikes[0, mn9].item())
        mn9_hz[i] = responses[i, 3] / (trial_ms / 1000.0)

    return {
        'responses': responses.tolist(),
        'mn9_hz': mn9_hz.tolist(),
        'per_node_names': list(per_node_names),
        'trial_ms': trial_ms,
        'seconds': round(time.time() - t0, 2),
        'note': ('One real trial per sample. The cached response depends on '
                 'the world state and the substrate\'s Poisson stream, not '
                 'on the ALS\'s weights.'),
    }


# ---------------------------------------------------------------------------
# Protocol helpers (the same discipline the ablation harness uses)
# ---------------------------------------------------------------------------

def stratified_split(labels, train_frac=0.6, val_frac=0.2, seed=42):
    labels = np.asarray(labels)
    rng = np.random.RandomState(seed)
    tr, va, te = [], [], []
    for cls in np.unique(labels):
        idx = np.where(labels == cls)[0]
        rng.shuffle(idx)
        n = len(idx)
        n_tr = int(train_frac * n)
        n_va = int(val_frac * n)
        tr.extend(idx[:n_tr])
        va.extend(idx[n_tr:n_tr + n_va])
        te.extend(idx[n_tr + n_va:])
    return (np.array(sorted(tr)), np.array(sorted(va)), np.array(sorted(te)))


def majority_baseline(labels, idx):
    sub = np.asarray(labels)[idx]
    counts = np.bincount(sub, minlength=2)
    return float(counts.max() / counts.sum()), counts.tolist()


def ci95(values):
    from scipy.stats import t as student_t
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float(v.mean()), 0.0
    sd = float(v.std(ddof=1))
    return float(v.mean()), float(student_t.ppf(0.975, len(v) - 1) * sd / np.sqrt(len(v)))


# ---------------------------------------------------------------------------
# The arms
# ---------------------------------------------------------------------------

def build_channel(arm: str, task: Dict[str, Any], responses: np.ndarray,
                  seed: int) -> np.ndarray:
    """The reserved column's content for each arm."""
    n = task['n_samples']
    if arm == 'als_only':
        return np.zeros((n, 1), dtype=float)
    if arm == 'hybrid':
        return responses[:, 3:4].copy()            # the motor readout
    if arm == 'hybrid_shuffled':
        rng = np.random.default_rng(seed + 7717)
        perm = rng.permutation(n)
        return responses[perm, 3:4].copy()
    if arm == 'hybrid_random':
        rng = np.random.default_rng(seed + 3313)
        scale = float(responses[:, 3].std()) if responses[:, 3].std() > 0 else 1.0
        return rng.normal(0.0, scale, size=(n, 1))
    raise ValueError(f"unknown arm {arm!r}")


def _graph(features: np.ndarray, idx: List[int]) -> GraphData:
    """A batched graph: node_features [B, N, F], the prototype's format."""
    return GraphData(node_features=torch.as_tensor(features[idx], dtype=torch.float32),
                     edge_index=EDGES)


def run_arm(arm: str, task: Dict[str, Any], responses: np.ndarray,
            seed: int, epochs: int = 40, restarts: int = 2,
            train_batch: int = 8) -> Dict[str, Any]:
    """One arm, one seed: the held-out protocol, with restarts."""
    y = np.asarray(task['labels'])
    feats = np.asarray(task['features'], dtype=np.float32)
    channel = build_channel(arm, task, responses, seed)
    feats[:, :, RESERVED] = channel.astype(np.float32)

    tr, va, te = stratified_split(y, seed=seed)
    maj, counts = majority_baseline(y, te)

    def evaluate(idx, model):
        correct = 0
        with torch.no_grad():
            for s in range(0, len(idx), 16):
                chunk = list(idx[s:s + 16])
                g0 = _graph(feats, chunk)
                g1 = _graph(feats, chunk)
                _, state = model.als_step(g0)
                model.als_step(g1, state)
                pred = model.last_logits.argmax(-1).tolist()
                for k, j in enumerate(chunk):
                    correct += int(pred[k] == int(y[j]))
        return correct / max(len(idx), 1)

    outcomes = []
    best = None
    for restart in range(max(1, restarts)):
        torch.manual_seed(seed * 1000 + restart)
        model = load_real_als(node_feature_dim=N_FEATURES, hidden_dim=32,
                              layers=2, state_dim=32, num_actions=2, dt=1.0,
                              seed=seed * 1000 + restart)
        opt = torch.optim.Adam(model.parameters(), lr=3e-3)
        best_val, best_state = -1.0, None
        for ep in range(epochs):
            model.model.train()
            order = list(tr)
            for s in range(0, len(order), train_batch):
                chunk = order[s:s + train_batch]
                g0 = _graph(feats, chunk)
                g1 = _graph(feats, chunk)
                _, state = model.als_step(g0)
                model.als_step(g1, state)
                logits = model.last_logits
                loss = Fnn.cross_entropy(logits, torch.as_tensor(y[chunk], dtype=torch.long))
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
            val = evaluate(va, model)
            if val > best_val:
                best_val = val
                best_state = {k: v.detach().clone() for k, v in model.model.state_dict().items()}
        if best_state is not None:
            model.model.load_state_dict(best_state)
        outcome = {'train_acc': evaluate(tr, model), 'val_acc': best_val,
                   'test_acc': evaluate(te, model)}
        outcomes.append(outcome)
        if best is None or best_val > best['val_acc']:
            best = outcome

    return {
        'arm': arm, 'seed': seed,
        'test_acc': best['test_acc'], 'val_acc': best['val_acc'],
        'train_acc': best['train_acc'],
        'majority': maj, 'test_class_counts': counts,
        'above_baseline': bool(best['test_acc'] - maj > 0),
        'train_above_baseline': bool(best['train_acc'] - maj > 0),
        'restarts': outcomes,
        'restarts_above_baseline': int(sum(1 for o in outcomes if o['test_acc'] - maj > 0)),
        'n_train': int(len(tr)), 'n_val': int(len(va)), 'n_test': int(len(te)),
    }


# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('task', 'run', 'merge'), required=True)
    ap.add_argument('--arm', default=None)
    ap.add_argument('--seed-start', type=int, default=42)
    ap.add_argument('--seeds', type=int, default=5)
    ap.add_argument('--samples', type=int, default=120)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--restarts', type=int, default=2)
    args = ap.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    task_path = RESULTS / "e0_task.json"

    if args.phase == 'task':
        task = make_task(args.samples, seed=42)
        print(f"task: {args.samples} samples, labels {np.bincount(task['labels'])}")
        resp = precompute_icarus(task, seed=42)
        print(f"icarus precompute: {resp['seconds']}s")
        task['icarus'] = resp
        task_path.write_text(json.dumps(task), encoding="utf-8")
        hz = np.asarray(resp['mn9_hz'])
        for state in STATES:
            m = [hz[i] for i, s in enumerate(task['states']) if s == state]
            if m:
                print(f"  {state:12s} MN9_L Hz: min {min(m):.1f} max {max(m):.1f} "
                      f"mean {np.mean(m):.1f}")
        print(f"written: {task_path}")
        return

    task = json.loads(task_path.read_text(encoding="utf-8"))
    responses = np.asarray(task['icarus']['responses'], dtype=float)

    if args.phase == 'run':
        arm = args.arm
        out = []
        for seed in range(args.seed_start, args.seed_start + args.seeds):
            r = run_arm(arm, task, responses, seed, epochs=args.epochs,
                        restarts=args.restarts)
            out.append(r)
            print(f"  {arm} seed {seed}: test {r['test_acc']:.4f} "
                  f"(maj {r['majority']:.4f}) val {r['val_acc']:.4f} "
                  f"train {r['train_acc']:.4f}")
        p = RESULTS / f"e0_{arm}.json"
        p.write_text(json.dumps({'arm': arm, 'runs': out}, indent=1), encoding="utf-8")
        print(f"written: {p}")
        return

    # merge
    arms = ('als_only', 'hybrid', 'hybrid_shuffled', 'hybrid_random')
    loaded = {}
    for a in arms:
        p = RESULTS / f"e0_{a}.json"
        if p.exists():
            loaded[a] = json.loads(p.read_text(encoding="utf-8"))['runs']
    if not loaded:
        print("no arm results yet")
        return

    summary = {}
    for a, runs in loaded.items():
        accs = [r['test_acc'] for r in runs]
        m, c = ci95(accs)
        summary[a] = {
            'held_out_mean': m, 'held_out_ci95': c,
            'train_mean': float(np.mean([r['train_acc'] for r in runs])),
            'majority_mean': float(np.mean([r['majority'] for r in runs])),
            'n_seeds': len(runs),
            'seeds_above_baseline': int(sum(1 for r in runs if r['above_baseline'])),
            'per_seed': {r['seed']: r['test_acc'] for r in runs},
            'per_seed_train': {r['seed']: r['train_acc'] for r in runs},
        }

    paired = {}
    common = set.intersection(*[{r['seed'] for r in runs} for runs in loaded.values()])
    # Every ordered pair, so the headline `hybrid - X` is present with the
    # SIGN the reader expects rather than only its reverse.
    for a in arms:
        if a not in loaded:
            continue
        for b in arms:
            if b not in loaded or a == b:
                continue
            diffs = []
            for s in sorted(common):
                x = next(r['test_acc'] for r in loaded[a] if r['seed'] == s)
                yv = next(r['test_acc'] for r in loaded[b] if r['seed'] == s)
                diffs.append(x - yv)
            m, c = ci95(diffs)
            # `abs(m) - c > 0`, NOT `m - c > 0`: a NEGATIVE effect whose CI
            # excludes zero is significant too. The earlier form silently
            # reported a confident negative difference as "not
            # significant".
            excludes = bool(abs(m) - c > 0)
            paired[f"{a} - {b}"] = {
                'mean': m, 'ci95': c, 'n': len(diffs),
                'wins': int(sum(1 for d in diffs if d > 0)),
                'losses': int(sum(1 for d in diffs if d < 0)),
                'ties': int(sum(1 for d in diffs if d == 0)),
                'excludes_zero': excludes,
                'verdict': ('SIGNIFICANT' if excludes
                            else 'not significant (CI spans zero)'),
                'diffs': diffs,
            }

    out = {'summary': summary, 'paired': paired,
           'majority_note': ('The majority-class rate of the exact test split '
                             'is the baseline. On this task it is 2/3, NOT '
                             '0.5.')}
    p = RESULTS / "e0_merged.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    print(f"\nwritten: {p}")


if __name__ == "__main__":
    main()
