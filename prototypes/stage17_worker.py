"""E1 worker — runs INSIDE the sandbox, against the PATCHED ALS and the
stateful Icarus.

Invoked as: worker.py <phase> <results_dir> <icarus_root> [phase args]

It uses the ALS's OWN `GraphData` (with the new `activity_features` port)
and the ALS's OWN `build_model` (with `gnn.activity_dim`), so the
documented interfaces are exercised exactly as the ALS's authors define
them - not through the prototype's adapter, which would test the adapter
rather than the port.

Phases:
    task    recompute the 120 Icarus responses through the BIN-WISE route
            and compare them against E0's cached whole-trial responses
    run     run one arm through the documented ALS activity port
    merge   merge the arms and compare E1 against E0
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
import torch.nn.functional as Fnn

RESULTS = Path(sys.argv[2])
ICARUS_ROOT = Path(sys.argv[3])

# --- the task geometry, identical to E0 ---
N_NODES = 4
N_FEATURES = 8
ACTIVITY_DIM = 1
EDGES = [[0, 1, 2, 1, 2], [1, 2, 3, 3, 3]]
RATE_HZ = 1000.0     # the rate E0's quantiser actually delivered
STIM = {"sugar_only": {"sugar": True, "bitter": False},
        "bitter_only": {"sugar": False, "bitter": True},
        "both": {"sugar": True, "bitter": True}}


# ---------------------------------------------------------------------------
# protocol helpers - identical to stage16's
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
# Phase: task - the Icarus route
# ---------------------------------------------------------------------------

def phase_task(limit: int = 0) -> Dict[str, Any]:
    from scipy import sparse
    from fly.dynamics.lif import LIFParams
    from fly.dynamics.lif_stateful import initial_state, step_lif

    task = json.loads((RESULTS / "e0_task.json").read_text(encoding="utf-8"))
    states = task["states"]
    n = len(states)

    snap = (ICARUS_ROOT.parent.parent.parent / "data/processed/neuprint_snapshots/run-007")
    if not snap.exists():
        snap = Path(r"C:\Users\user\fly-cognition\data/processed/neuprint_snapshots/run-007")
    M = sparse.load_npz(str(snap / "connectivity_matrix_signed.npz")).tocsr()
    ids = np.load(str(snap / "connectivity_nodes.npy")).tolist()
    params = LIFParams()
    TRIAL_MS = float(task["icarus"]["trial_ms"])
    dt = params.dt_ms
    n_steps = int(round(TRIAL_MS / dt))
    BIN_MS = 50.0
    steps_per_bin = int(round(BIN_MS / dt))

    grn = json.loads((snap.parent / "wp6c_grn_seeds.json").read_text(encoding="utf-8"))
    pops = {"cue": [15957, 16327],
            "sugar": [r["bodyId"] for r in grn["sugar_R"]],
            "bitter": [r["bodyId"] for r in grn["bitter_R"]]}
    idx_of = {b: i for i, b in enumerate(ids)}
    pops = {k: [b for b in v if b in idx_of] for k, v in pops.items()}
    mn9_idx = idx_of.get(10331)
    pop_cols = {k: [idx_of[b] for b in v] for k, v in pops.items()}

    # The ORIGINAL sample index of every sample. The trial seed is
    # derived from it, so a subset MUST carry the original index - using
    # the position in a truncated list silently re-seeds the samples and
    # compares different trials. (This was caught by a subset check whose
    # only matching samples were exactly those whose original index
    # happened to equal their position.)
    orig_index = list(range(len(states)))
    if limit:
        by_state: Dict[str, List[int]] = {}
        for i, st_name in enumerate(states):
            by_state.setdefault(st_name, []).append(i)
        picked: List[int] = []
        k = 0
        while len(picked) < limit:
            added = False
            for st_name in ("sugar_only", "bitter_only", "both"):
                if k < len(by_state.get(st_name, [])) and len(picked) < limit:
                    picked.append(by_state[st_name][k]); added = True
            if not added:
                break
            k += 1
        states = [states[i] for i in picked]
        orig_index = picked
        n = len(states)

    responses = np.zeros((n, 4), dtype=float)
    mn9_hz = np.zeros(n, dtype=float)
    t0 = time.time()
    for i, state_name in enumerate(states):
        st = initial_state(ids, params)
        rng = np.random.default_rng(42 * 100003 + orig_index[i])
        st.rng_state = copy.deepcopy(rng.bit_generator.state)
        want = STIM[state_name]
        # THE SLOT MAPPING IS PART OF THE PROTOCOL. E0 drove the sugar
        # population through slot 2 (stimulated2 / r_poisson2_Hz) and the
        # bitter population through slot 3 (stimulated3 /
        # r_poisson3_Hz), with cue on slot 1. Using slot 1 for sugar is a
        # DIFFERENT stimulation and produces a different response - which
        # is exactly what the first comparison caught.
        stim1 = None
        stim2 = pops["sugar"] if want["sugar"] else None
        stim3 = pops["bitter"] if want["bitter"] else None
        # THE RATE MUST MATCH E0's DELIVERED RATE, not the default.
        # E0 drove the populations at drive 4.0, which
        # PopulationRateQuantiser maps to 4.0 * 250 Hz/drive = 1000 Hz
        # (clamped at max_hz=1000). Using params.r_poisson_Hz (150) is a
        # SIX-TIME-WEAKER stimulation and a different experiment.
        r2 = RATE_HZ if stim2 else None
        r3 = RATE_HZ if stim3 else None
        tot = {"cue": 0, "sugar": 0, "bitter": 0}
        mn9_spikes = 0
        n_bins = 0
        for step in range(n_steps):
            sp, st = step_lif(M, ids, params, st,
                              stimulated=stim1, stimulated2=stim2,
                              r_poisson2_Hz=r2,
                              stimulated3=stim3, r_poisson3_Hz=r3)
            if sp.any():
                for name in tot:
                    if pop_cols[name]:
                        tot[name] += int(sp[pop_cols[name]].sum())
                if mn9_idx is not None:
                    mn9_spikes += int(sp[mn9_idx])
            if (step + 1) % steps_per_bin == 0:
                n_bins += 1
        responses[i, 0] = tot["cue"]
        responses[i, 1] = tot["sugar"]
        responses[i, 2] = tot["bitter"]
        responses[i, 3] = mn9_spikes
        mn9_hz[i] = mn9_spikes / (TRIAL_MS / 1000.0)

    cached_all = np.asarray(task["icarus"]["responses"], dtype=float)
    # Compare against the ORIGINAL sample indices. With a subset, the
    # responses are for `orig_index`, not for the first n rows - and the
    # trial seed is derived from the original index too.
    cached = cached_all[orig_index]
    same = bool(np.array_equal(cached, responses))
    out = {
        'route': 'stateful, bin-wise (lif_stateful.step_lif)',
        'bin_ms': BIN_MS, 'steps_per_bin': steps_per_bin,
        'n_steps_per_trial': n_steps, 'n_samples': int(n),
        'seconds': round(time.time() - t0, 2),
        'responses_identical_to_e0_whole_trial_route': same,
        'max_abs_difference': float(np.max(np.abs(cached - responses))),
        'limit': limit,
        'orig_index': orig_index,
        'note': ('The whole-trial route and the bin-wise route must be the '
                 'SAME substrate. All 120 responses are recomputed through '
                 "the stateful route and compared with E0's cached ones."),
        'responses': responses.tolist(),
        'mn9_hz': mn9_hz.tolist(),
    }
    (RESULTS / "e1_icarus_bins.json").write_text(json.dumps(out, indent=1),
                                                 encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
# Phase: run - the ALS route
# ---------------------------------------------------------------------------

def build_channel(arm: str, task, responses: np.ndarray, seed: int) -> np.ndarray:
    n = task["n_samples"]
    if arm == "als_only":
        return np.zeros((n, ACTIVITY_DIM), dtype=float)
    if arm == "hybrid":
        return responses[:, 3:4].copy()
    if arm == "hybrid_shuffled":
        rng = np.random.default_rng(seed + 7717)
        return responses[rng.permutation(n), 3:4].copy()
    if arm == "hybrid_random":
        rng = np.random.default_rng(seed + 3313)
        scale = float(responses[:, 3].std()) or 1.0
        return rng.normal(0.0, scale, size=(n, ACTIVITY_DIM))
    raise ValueError(f"unknown arm {arm!r}")


def run_arm(arm: str, task, responses: np.ndarray, seed: int,
            epochs: int, restarts: int, train_batch: int = 8) -> Dict[str, Any]:
    from artificial_system.data.schema import GraphData
    from artificial_system.models.gnn_ssm import build_model

    y = np.asarray(task["labels"])
    feats = np.asarray(task["features"], dtype=np.float32)
    # E0's task features include a RESERVED COLUMN (index 7) that held the
    # Icarus's response. Through the DOCUMENTED route that column is
    # EMPTY and the response arrives through `activity_features`.
    task_dims = feats[:, :, :N_FEATURES - 1]
    channel = build_channel(arm, task, responses, seed).astype(np.float32)

    tr, va, te = stratified_split(y, seed=seed)
    maj, counts = majority_baseline(y, te)

    def graph(idx, with_activity: bool):
        """A disjoint-union batched graph through the ALS's OWN GraphData."""
        b = len(idx)
        nf = np.concatenate([task_dims[idx], np.zeros((b, N_NODES, 1),
                                                      dtype=np.float32)], axis=2)
        nf = nf.reshape(b * N_NODES, N_FEATURES)
        offs = np.arange(b)[:, None] * N_NODES
        e = np.asarray(EDGES)
        src = (e[0][None, :] + offs).reshape(-1)
        dst = (e[1][None, :] + offs).reshape(-1)
        edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
        batch = torch.tensor(np.repeat(np.arange(b), N_NODES), dtype=torch.long)
        act = None
        if with_activity:
            a = np.zeros((b, N_NODES, ACTIVITY_DIM), dtype=np.float32)
            a[:, :, 0] = channel[idx]
            act = torch.tensor(a.reshape(b * N_NODES, ACTIVITY_DIM))
        g = GraphData(node_features=torch.tensor(nf), edge_index=edge_index,
                      batch=batch, num_graphs=b)
        g.activity_features = act
        return g

    def evaluate(idx, model):
        correct = 0
        with torch.no_grad():
            for s in range(0, len(idx), 16):
                chunk = list(idx[s:s + 16])
                _, state, _ = model.step(graph(chunk, False), None)
                logits, state, _ = model.step(graph(chunk, True), state)
                pred = logits.argmax(-1).tolist()
                for k, j in enumerate(chunk):
                    correct += int(pred[k] == int(y[j]))
        return correct / max(len(idx), 1)

    outcomes = []
    best = None
    for restart in range(max(1, restarts)):
        torch.manual_seed(seed * 1000 + restart)
        cfg = {"gnn": {"hidden_dim": 32, "layers": 2,
                       "activity_dim": ACTIVITY_DIM},
               "ssm": {"state_dim": 32, "output_dim": 32},
               "readout": {"pooling": "mean"}}
        model = build_model(cfg, node_feature_dim=N_FEATURES, num_actions=2)
        opt = torch.optim.Adam(model.parameters(), lr=3e-3)
        best_val, best_state = -1.0, None
        for ep in range(epochs):
            model.train()
            order = list(tr)
            for s in range(0, len(order), train_batch):
                chunk = order[s:s + train_batch]
                _, state, _ = model.step(graph(chunk, False), None)
                logits, state, _ = model.step(graph(chunk, True), state)
                loss = Fnn.cross_entropy(
                    logits, torch.as_tensor(y[chunk], dtype=torch.long))
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
            val = evaluate(va, model)
            if val > best_val:
                best_val = val
                best_state = {k: v.detach().clone()
                              for k, v in model.state_dict().items()}
        if best_state is not None:
            model.load_state_dict(best_state)
        outcome = {"train_acc": evaluate(tr, model), "val_acc": best_val,
                   "test_acc": evaluate(te, model)}
        outcomes.append(outcome)
        if best is None or best_val > best["val_acc"]:
            best = outcome

    return {
        "arm": arm, "seed": seed,
        "test_acc": best["test_acc"], "val_acc": best["val_acc"],
        "train_acc": best["train_acc"],
        "majority": maj, "test_class_counts": counts,
        "above_baseline": bool(best["test_acc"] - maj > 0),
        "train_above_baseline": bool(best["train_acc"] - maj > 0),
        "restarts": outcomes,
        "restarts_above_baseline": int(sum(1 for o in outcomes
                                           if o["test_acc"] - maj > 0)),
        "n_train": int(len(tr)), "n_val": int(len(va)), "n_test": int(len(te)),
    }


def phase_run(arm: str, seed_start: int, seeds: int, epochs: int,
              restarts: int) -> Dict[str, Any]:
    task = json.loads((RESULTS / "e0_task.json").read_text(encoding="utf-8"))
    bins_path = RESULTS / "e1_icarus_bins.json"
    responses = np.asarray(
        (json.loads(bins_path.read_text(encoding="utf-8"))["responses"]
         if bins_path.exists()
         else task["icarus"]["responses"]), dtype=float)
    out = []
    for seed in range(seed_start, seed_start + seeds):
        r = run_arm(arm, task, responses, seed, epochs, restarts)
        out.append(r)
        print(f"  {arm} seed {seed}: test {r['test_acc']:.4f} "
              f"(maj {r['majority']:.4f}) val {r['val_acc']:.4f} "
              f"train {r['train_acc']:.4f}", flush=True)
    (RESULTS / f"e1_{arm}.json").write_text(
        json.dumps({"arm": arm, "runs": out}, indent=1), encoding="utf-8")
    return {"arm": arm, "runs": out}


# ---------------------------------------------------------------------------
# Phase: merge
# ---------------------------------------------------------------------------

def phase_merge() -> Dict[str, Any]:
    arms = ("als_only", "hybrid", "hybrid_shuffled", "hybrid_random")
    loaded = {}
    for a in arms:
        p = RESULTS / f"e1_{a}.json"
        if p.exists():
            loaded[a] = json.loads(p.read_text(encoding="utf-8"))["runs"]

    summary = {}
    for a, runs in loaded.items():
        accs = [r["test_acc"] for r in runs]
        m, c = ci95(accs)
        summary[a] = {
            "held_out_mean": m, "held_out_ci95": c,
            "train_mean": float(np.mean([r["train_acc"] for r in runs])),
            "majority_mean": float(np.mean([r["majority"] for r in runs])),
            "n_seeds": len(runs),
            "seeds_above_baseline": int(sum(1 for r in runs if r["above_baseline"])),
            "per_seed": {r["seed"]: r["test_acc"] for r in runs},
        }

    paired = {}
    if loaded:
        common = set.intersection(*[{r["seed"] for r in runs}
                                     for runs in loaded.values()])
        for a in arms:
            if a not in loaded:
                continue
            for b in arms:
                if b not in loaded or a == b:
                    continue
                diffs = []
                for s in sorted(common):
                    x = next(r["test_acc"] for r in loaded[a] if r["seed"] == s)
                    yv = next(r["test_acc"] for r in loaded[b] if r["seed"] == s)
                    diffs.append(x - yv)
                m, c = ci95(diffs)
                excludes = bool(abs(m) - c > 0)
                paired[f"{a} - {b}"] = {
                    "mean": m, "ci95": c, "n": len(diffs),
                    "wins": int(sum(1 for d in diffs if d > 0)),
                    "losses": int(sum(1 for d in diffs if d < 0)),
                    "ties": int(sum(1 for d in diffs if d == 0)),
                    "excludes_zero": excludes,
                    "verdict": ("SIGNIFICANT" if excludes
                                else "not significant (CI spans zero)"),
                    "diffs": diffs,
                }

    # ---- the comparison with E0 ----
    e0 = {}
    p0 = RESULTS / "e0_merged.json"
    if p0.exists():
        e0 = json.loads(p0.read_text(encoding="utf-8"))
    comparison = {}
    for a in arms:
        if a in summary and a in e0.get("summary", {}):
            comparison[a] = {
                "e0_held_out": e0["summary"][a]["held_out_mean"],
                "e1_held_out": summary[a]["held_out_mean"],
                "difference": summary[a]["held_out_mean"]
                - e0["summary"][a]["held_out_mean"],
                "e0_seeds_above": e0["summary"][a]["seeds_above_baseline"],
                "e1_seeds_above": summary[a]["seeds_above_baseline"],
            }
    headline = {}
    for k in ("hybrid - als_only", "hybrid - hybrid_shuffled",
              "hybrid - hybrid_random"):
        if k in paired and k in e0.get("paired", {}):
            headline[k] = {
                "e0_mean": e0["paired"][k]["mean"],
                "e0_ci95": e0["paired"][k]["ci95"],
                "e0_verdict": e0["paired"][k].get("verdict"),
                "e1_mean": paired[k]["mean"], "e1_ci95": paired[k]["ci95"],
                "e1_verdict": paired[k]["verdict"],
                "same_sign": bool((e0["paired"][k]["mean"] > 0)
                                  == (paired[k]["mean"] > 0)),
                "same_significance": bool(e0["paired"][k]["excludes_zero"]
                                          == paired[k]["excludes_zero"]),
            }

    out = {"summary": summary, "paired": paired,
           "comparison_with_e0": comparison,
           "headline_comparison": headline,
           "route": ("the Icarus driven in bins with the state carried "
                     "(REQ-ICA-1) and the activity delivered through the "
                     "ALS's documented activity_features port (REQ-ALS-1)"),
           "conclusion_holds": bool(
               headline and all(v["same_sign"] and v["same_significance"]
                                for v in headline.values()))}
    return out


# ---------------------------------------------------------------------------

def main() -> None:
    phase = sys.argv[1]
    if phase == "task":
        limit = 0
        if "--limit" in sys.argv:
            limit = int(sys.argv[sys.argv.index("--limit") + 1])
        out = phase_task(limit)
    elif phase == "run":
        ap = argparse.ArgumentParser()
        ap.add_argument("--arm", required=True)
        ap.add_argument("--seed-start", type=int, default=42)
        ap.add_argument("--seeds", type=int, default=5)
        ap.add_argument("--epochs", type=int, default=40)
        ap.add_argument("--restarts", type=int, default=2)
        # argv[1]=phase, argv[2]=results, argv[3]=icarus root; the
        # phase's own flags come after those.
        a = ap.parse_args(sys.argv[4:])
        out = phase_run(a.arm, a.seed_start, a.seeds, a.epochs, a.restarts)
    elif phase == "merge":
        out = phase_merge()
    else:
        raise SystemExit(f"unknown phase {phase!r}")
    # The result is written to a FILE, not just printed: the payload can
    # exceed 4000 characters, and a truncated JSON blob on stdout is not
    # parseable. The file is the source of truth.
    (RESULTS / f"e1_{phase}_result.json").write_text(
        json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps({"phase": phase, "written":
                      str(RESULTS / f"e1_{phase}_result.json"),
                      "keys": sorted(out.keys()) if isinstance(out, dict) else None}))


if __name__ == "__main__":
    main()
