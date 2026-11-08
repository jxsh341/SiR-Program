"""E2 ARMS WORKER — runs INSIDE the sandbox, against the PATCHED ALS.

Invoked as:  e2_arms_worker.py <phase> <results_dir> <als_root> [args]

The task (E2-B, "visible history") and what each arm sees:

  step 1       the ALS's own features carry **v1** (a marker on the node
               for that population). The substrate was stimulated with
               v1 and has been running its gap since.
  steps 2..13  the ALS's own features are zero.
  step 14      the ALS's own features carry **v2**, and the DOCUMENTED
               activity port carries the substrate's final-step response.

**Label:** `v1 == v2`.

The ALS's own memory of v1 is attenuated across the gap (measured:
~0.013 of its step-0 influence at 12 blank steps) but is not zero - so
`als_only` is NOT vacuously blind, and the stateful-vs-stateless
comparison isolates what the substrate's retained state adds ON TOP of
that attenuation.

ARMS
----
  als_only                 the activity channel is zeros.
  hybrid_stateful          the substrate's state CARRIED across the gap.
  hybrid_stateless         the substrate's state RESET at the read - the
                           reviewer's mandatory control. Identical
                           information flow; the only difference is
                           whether the state survived.
  hybrid_shuffled_history  the stateful response of a DIFFERENT sequence.
  hybrid_random            scale-matched noise.

PER-CLASS REPORTING (the review's requirement 5)
------------------------------------------------
Aggregate accuracy can hide a failure of the transient sugar pathway
behind the self-sustaining bitter population. Every arm therefore
reports, separately: accuracy on sequences whose HISTORY was sugar, on
those whose history was bitter, on "same" labels and on "different"
labels, and the advantage of stateful over stateless within each.

The split is SEQUENCE-LEVEL: whole sequences move together.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
import torch.nn.functional as Fnn

RESULTS = Path(sys.argv[2])
ALS_ROOT = Path(sys.argv[3])
# The task file can be overridden so variant A can reuse the SAME substrate
# run under a different reading of it, without recomputing the substrate.
TASK_FILE = os.environ.get("E2_TASK_FILE", "e2_task.json")
OUT_PREFIX = os.environ.get("E2_OUT_PREFIX", "e2")

N_NODES = 2            # the ALS's nodes: sugar, bitter
N_FEATURES = 6
ACTIVITY_DIM = 2       # the documented port: per-population counts
SEQ_STEPS = 14         # 1 (v1) + 12 (gap) + 1 (v2)


def stratified_split(keys, labels, train_frac=0.6, val_frac=0.2, seed=42):
    """A SEQUENCE-LEVEL stratified split: whole sequences move together."""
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


VARIANT = "B"   # overridden by --variant


def _gap_residual(task):
    """The substrate's residual at the READ step - the step where the
    substrate is NOT being driven, so the retained state is not swamped
    by a concurrent stimulus. This is E2-A's channel.

    Two formats:
      E2   - "gap_residuals": one read per sequence.
      E2-R - "reads": a residual read at EACH delay point along the same
             gap, keyed by the delay in ms. `delay_point_ms` selects
             which one the arm sees, so the delay curve and the
             delay-transfer test come from ONE substrate run.
    """
    sub = task["substrate"]
    if "reads" in sub:
        delay = str(task.get("delay_point_ms", 600))
        rows = sub["reads"]
        return np.array([[r[delay]["sugar"], r[delay]["bitter"]]
                         for r in rows], dtype=float)
    return np.array([[g["sugar"], g["bitter"]]
                     for g in sub["gap_residuals"]], dtype=float)


def _drive_response(task, which):
    """The substrate's response to the v2 drive (E2-B's channel)."""
    return np.asarray(task["substrate"][which], dtype=float)[:, :2]


def build_channel(arm, task, seed):
    """The documented activity port's contents, per sequence, [n, 2].

    Variant B (as run): the channel is the substrate's response to the
    v2 DRIVE. The retained state is largely swamped by that drive.

    Variant A (hidden history): the channel is the substrate's residual
    at an UNSTIMULATED read step, so the retained state is unmasked. The
    ALS never sees v1 at all, so the substrate is the ONLY route to it.
    """
    n = task["n_sequences"]
    variant = task.get("variant", VARIANT)
    if variant == "A":
        stateful = _gap_residual(task)
        stateless = np.zeros((n, ACTIVITY_DIM), dtype=float)   # a reset substrate
    else:
        stateful = _drive_response(task, "responses_stateful")
        stateless = _drive_response(task, "responses_stateless")
    if arm == "als_only":
        return np.zeros((n, ACTIVITY_DIM), dtype=float)
    if arm == "hybrid_stateful":
        return stateful.copy()
    if arm == "hybrid_stateless":
        return stateless.copy()
    if arm == "hybrid_shuffled_history":
        rng = np.random.default_rng(seed + 7717)
        return stateful[rng.permutation(n)]
    if arm == "hybrid_random":
        rng = np.random.default_rng(seed + 3313)
        return rng.normal(0.0, stateful.std(axis=0) + 1e-9, size=(n, ACTIVITY_DIM))
    raise ValueError(f"unknown arm {arm!r}")


def run_arm(arm, task, seed, epochs, restarts, batch_size=8,
             return_model=False):
    from artificial_system.data.schema import GraphData
    from artificial_system.models.gnn_ssm import build_model

    labels = np.asarray(task["labels"])
    seqs = task["sequences"]
    variant = task.get("variant", VARIANT)
    n = task["n_sequences"]
    channel = build_channel(arm, task, seed).astype(np.float32)
    # z-score the channel with TRAIN statistics, so the arms are comparable
    # and no test information leaks into the scaling.
    tr0, va0, te0 = stratified_split(list(range(n)), labels, seed=seed)
    mu = channel[tr0].mean(axis=0)
    sd = channel[tr0].std(axis=0) + 1e-9
    channel = (channel - mu) / sd

    tr, va, te = stratified_split(list(range(n)), labels, seed=seed)
    maj, counts = majority_baseline(labels, te)
    POP = {"sugar": 0, "bitter": 1}

    def features(seq_idx, step):
        """[B, N_NODES, N_FEATURES]: the v1 marker at step 0, v2 at the last."""
        B = len(seq_idx)
        f = np.zeros((B, N_NODES, N_FEATURES), dtype=np.float32)
        if step == 0 and variant == "B":
            # variant B only: the ALS also sees the history. In variant A
            # the history is HIDDEN, so the substrate is the only route.
            for k, si in enumerate(seq_idx):
                f[k, POP[seqs[si]["v1"]], 0] = 1.0
        elif step == SEQ_STEPS - 1:
            for k, si in enumerate(seq_idx):
                f[k, POP[seqs[si]["v2"]], 0] = 1.0
        return f

    def graph(seq_idx, step, with_activity):
        B = len(seq_idx)
        nf = torch.tensor(features(seq_idx, step))
        offs = np.arange(B)[:, None] * N_NODES
        e = np.array([[0], [1]])
        src = (e[0][None, :] + offs).reshape(-1)
        dst = (e[1][None, :] + offs).reshape(-1)
        edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
        batch = torch.tensor(np.repeat(np.arange(B), N_NODES), dtype=torch.long)
        g = GraphData(node_features=nf.reshape(B * N_NODES, N_FEATURES),
                      edge_index=edge_index, batch=batch, num_graphs=B)
        if with_activity:
            act = np.zeros((B, N_NODES, ACTIVITY_DIM), dtype=np.float32)
            for k, si in enumerate(seq_idx):
                act[k, :, :] = channel[si]
            g.activity_features = torch.tensor(act.reshape(B * N_NODES, ACTIVITY_DIM))
        return g

    def evaluate(idx, model):
        correct = 0
        per = {}
        with torch.no_grad():
            for s in range(0, len(idx), 16):
                chunk = list(idx[s:s + 16])
                state = model.initial_state(len(chunk))
                for step in range(SEQ_STEPS):
                    lg, state, _ = model.step(
                        graph(chunk, step, with_activity=(step == SEQ_STEPS - 1)),
                        state)
                pred = lg.argmax(-1).tolist()
                for k, si in enumerate(chunk):
                    ok = int(pred[k] == int(labels[si]))
                    correct += ok
                    per[si] = (ok, seqs[si]["v1"], int(labels[si]))
        acc = correct / max(len(idx), 1)
        return acc, per

    outcomes, best = [], None
    for restart in range(max(1, restarts)):
        torch.manual_seed(seed * 1000 + restart)
        cfg = {"gnn": {"hidden_dim": 32, "layers": 2, "activity_dim": ACTIVITY_DIM},
               "ssm": {"state_dim": 32, "output_dim": 32},
               "readout": {"pooling": "mean"}}
        model = build_model(cfg, node_feature_dim=N_FEATURES, num_actions=2)
        opt = torch.optim.Adam(model.parameters(), lr=3e-3)
        best_val, best_state = -1.0, None
        for ep in range(epochs):
            model.train()
            order = list(tr)
            for s in range(0, len(order), batch_size):
                chunk = order[s:s + batch_size]
                state = model.initial_state(len(chunk))
                for step in range(SEQ_STEPS):
                    lg, state, _ = model.step(
                        graph(chunk, step, with_activity=(step == SEQ_STEPS - 1)),
                        state)
                loss = Fnn.cross_entropy(
                    lg, torch.as_tensor(labels[chunk], dtype=torch.long))
                opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
            val_acc, _ = evaluate(va, model)
            if val_acc > best_val:
                best_val = val_acc
                best_state = {k: v.detach().clone()
                              for k, v in model.state_dict().items()}
        if best_state is not None:
            model.load_state_dict(best_state)
        test_acc, per = evaluate(te, model)
        train_acc, _ = evaluate(tr, model)
        outcomes.append({"train_acc": train_acc, "val_acc": best_val,
                         "test_acc": test_acc, "per_sequence": per})
        if best is None or best_val > best["val_acc"]:
            best = {"val_acc": best_val, "test_acc": test_acc,
                    "train_acc": train_acc, "per_sequence": per}

    if return_model:
        return model, best

    # ---- PER-CLASS reporting (the review's requirement 5) ----
    per = best["per_sequence"]
    def cls_acc(pred):
        rows = [(si, *per[si]) for si in te if pred(per[si])]
        return (float(np.mean([r[1] for r in rows])) if rows else None), len(rows)
    sugar_hist = [per[si] for si in te if per[si][1] == "sugar"]
    bitter_hist = [per[si] for si in te if per[si][1] == "bitter"]
    same = [per[si] for si in te if per[si][2] == 1]
    diff = [per[si] for si in te if per[si][2] == 0]

    return {
        "arm": arm, "seed": seed,
        "test_acc": best["test_acc"], "val_acc": best["val_acc"],
        "train_acc": best["train_acc"], "majority": maj,
        "test_class_counts": counts,
        "above_baseline": bool(best["test_acc"] - maj > 0),
        "restarts_above_baseline": int(sum(1 for o in outcomes
                                           if o["test_acc"] - maj > 0)),
        "n_train": int(len(tr)), "n_val": int(len(va)), "n_test": int(len(te)),
        "per_class": {
            "history_sugar": {"acc": float(np.mean([x[0] for x in sugar_hist])) if sugar_hist else None,
                              "n": len(sugar_hist)},
            "history_bitter": {"acc": float(np.mean([x[0] for x in bitter_hist])) if bitter_hist else None,
                               "n": len(bitter_hist)},
            "label_same": {"acc": float(np.mean([x[0] for x in same])) if same else None,
                           "n": len(same)},
            "label_different": {"acc": float(np.mean([x[0] for x in diff])) if diff else None,
                                "n": len(diff)},
        },
        "restarts": [{k: v for k, v in o.items() if k != "per_sequence"}
                     for o in outcomes],
    }


def phase_run(arm, seed_start, seeds, epochs, restarts):
    task = json.loads((RESULTS / TASK_FILE).read_text(encoding="utf-8"))
    runs = []
    for seed in range(seed_start, seed_start + seeds):
        r = run_arm(arm, task, seed, epochs, restarts)
        runs.append(r)
        pc = r["per_class"]
        print(f"  {arm} seed {seed}: test {r['test_acc']:.4f} (maj {r['majority']:.4f})"
              f"  hist sugar {pc['history_sugar']['acc']}/{pc['history_sugar']['n']}"
              f"  bitter {pc['history_bitter']['acc']}/{pc['history_bitter']['n']}",
              flush=True)
    (RESULTS / f"{OUT_PREFIX}_{arm}.json").write_text(
        json.dumps({"arm": arm, "runs": runs}, indent=1), encoding="utf-8")
    return {"arm": arm, "runs": runs}


def phase_transfer(source_file, delay, targets):
    from artificial_system.data.schema import GraphData
    from artificial_system.models.gnn_ssm import build_model

    """TRAIN ONCE, EVALUATE ELSEWHERE.

    The review's test 5: "does the learned conjunction transfer to a
    different stimulus configuration WITHOUT retraining the entire
    hybrid?" The model is trained on the source task at one delay and
    then evaluated on the target tasks/deltas, with the weights frozen.
    """
    src = json.loads((RESULTS / source_file).read_text(encoding="utf-8"))
    src["variant"] = "A"
    src["delay_point_ms"] = delay
    seeds = [42, 43, 44, 45, 46]
    # the SOURCE task's normalisation statistics - applied unchanged to
    # every target, so the evaluation is genuinely zero-shot
    src_channel = build_channel("hybrid_stateful", src, 42).astype(np.float32)
    tr, va, te = stratified_split(list(range(src["n_sequences"])),
                                  np.asarray(src["labels"]), seed=42)
    norm = (src_channel[tr].mean(axis=0), src_channel[tr].std(axis=0) + 1e-9)

    src_accs = []
    tgt_accs = {f"{tf}@{td}ms": [] for tf, td in targets}
    tgt_cls = {f"{tf}@{td}ms": [] for tf, td in targets}
    for sd_seed in seeds:
        model, best = run_arm("hybrid_stateful", src, sd_seed, 40, 2,
                              return_model=True)
        src_accs.append(best["test_acc"])
        for tgt_file, tgt_delay in targets:
            tgt = json.loads((RESULTS / tgt_file).read_text(encoding="utf-8"))
            tgt["variant"] = "A"
            tgt["delay_point_ms"] = tgt_delay
            acc, per = _evaluate_with(model, tgt, norm=norm)
            key = f"{tgt_file}@{tgt_delay}ms"
            tgt_accs[key].append(acc)
            tgt_cls[key].append(_per_class(per, tgt))

    from scipy.stats import t as student_t
    def ci(v):
        v = np.asarray(v, dtype=float)
        n = len(v)
        if n < 2:
            return 0.0
        return float(student_t.ppf(0.975, n - 1) * v.std(ddof=1) / math.sqrt(n))
    results = {"source": source_file, "delay_point_ms": delay,
               "seeds": seeds, "n_seeds": len(seeds),
               "source_test_acc_mean": float(np.mean(src_accs)),
               "source_test_acc_ci95": ci(src_accs),
               "source_per_seed": src_accs,
               "zero_shot": True,
               "zero_shot_note": ("the model weights AND the channel "
                                  "normalisation statistics are frozen from "
                                  "the source; no calibration, threshold "
                                  "adjustment or preprocessing is fitted on "
                                  "any target condition"),
               "targets": {}}
    for key, accs in tgt_accs.items():
        cls = {}
        for k in ("history_sugar", "history_bitter", "label_same", "label_different"):
            vals = [c[k]["acc"] for c in tgt_cls[key] if c[k]["acc"] is not None]
            cls[k] = {"mean": float(np.mean(vals)) if vals else None,
                      "ci95": ci(vals), "n": tgt_cls[key][0][k]["n"]}
        results["targets"][key] = {
            "held_out_acc_mean": float(np.mean(accs)),
            "held_out_acc_ci95": ci(accs),
            "per_seed": accs,
            "per_class": cls}
    (RESULTS / "e2r_transfer_result.json").write_text(
        json.dumps(results, indent=1), encoding="utf-8")
    return results


def _evaluate_with(model, task, norm=None):
    from artificial_system.data.schema import GraphData
    from artificial_system.models.gnn_ssm import build_model
    """Evaluate a FROZEN model on a task, with NO retraining.

    ZERO-SHOT, as the review requires: the channel's normalisation
    statistics come from the SOURCE task (the one the model was trained
    on). Nothing about the target condition - no calibration, no
    threshold adjustment, no preprocessing fitted on the target - is
    allowed to influence the evaluation. `norm` is (mu, sd) from the
    source; if it is None the task's own statistics are used, which is
    only appropriate when the task IS the source.
    """
    labels = np.asarray(task["labels"])
    seqs = task["sequences"]
    channel = build_channel("hybrid_stateful", task, 42).astype(np.float32)
    tr, va, te = stratified_split(list(range(task["n_sequences"])), labels, seed=42)
    if norm is None:
        mu = channel[tr].mean(axis=0)
        sd = channel[tr].std(axis=0) + 1e-9
    else:
        mu, sd = norm
    channel = (channel - mu) / sd
    POP = {"sugar": 0, "bitter": 1}
    variant = "A"

    def features(seq_idx, step):
        B = len(seq_idx)
        f = np.zeros((B, N_NODES, N_FEATURES), dtype=np.float32)
        if step == SEQ_STEPS - 1:
            for k, si in enumerate(seq_idx):
                f[k, POP[seqs[si]["v2"]], 0] = 1.0
        return f

    def graph(seq_idx, step, with_activity):
        B = len(seq_idx)
        nf = torch.tensor(features(seq_idx, step))
        offs = np.arange(B)[:, None] * N_NODES
        e = np.array([[0], [1]])
        src = (e[0][None, :] + offs).reshape(-1)
        dst = (e[1][None, :] + offs).reshape(-1)
        edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
        batch = torch.tensor(np.repeat(np.arange(B), N_NODES), dtype=torch.long)
        g = GraphData(node_features=nf.reshape(B * N_NODES, N_FEATURES),
                      edge_index=edge_index, batch=batch, num_graphs=B)
        if with_activity:
            act = np.zeros((B, N_NODES, ACTIVITY_DIM), dtype=np.float32)
            for k, si in enumerate(seq_idx):
                act[k, :, :] = channel[si]
            g.activity_features = torch.tensor(act.reshape(B * N_NODES, ACTIVITY_DIM))
        return g

    correct, per = 0, {}
    with torch.no_grad():
        for s in range(0, len(te), 16):
            chunk = list(te[s:s + 16])
            state = model.initial_state(len(chunk))
            for step in range(SEQ_STEPS):
                lg, state, _ = model.step(
                    graph(chunk, step, with_activity=(step == SEQ_STEPS - 1)),
                    state)
            pred = lg.argmax(-1).tolist()
            for k, si in enumerate(chunk):
                ok = int(pred[k] == int(labels[si]))
                correct += ok
                per[si] = (ok, seqs[si]["v1"], int(labels[si]))
    return correct / max(len(te), 1), per


def _per_class(per, task):
    te = list(per.keys())
    def acc(pred):
        rows = [per[si] for si in te if pred(per[si])]
        return (float(np.mean([r[0] for r in rows])) if rows else None, len(rows))
    out = {}
    for key, p in (("history_sugar", lambda r: r[1] == "sugar"),
                   ("history_bitter", lambda r: r[1] == "bitter"),
                   ("label_same", lambda r: r[2] == 1),
                   ("label_different", lambda r: r[2] == 0)):
        a, n = acc(p)
        out[key] = {"acc": a, "n": n}
    return out


def phase_merge():
    arms = ("als_only", "hybrid_stateful", "hybrid_stateless",
            "hybrid_shuffled_history", "hybrid_random")
    loaded = {}
    for a in arms:
        p = RESULTS / f"e2_{a}.json"
        if p.exists():
            loaded[a] = json.loads(p.read_text(encoding="utf-8"))["runs"]

    summary, per_class = {}, {}
    for a, runs in loaded.items():
        accs = [r["test_acc"] for r in runs]
        m, c = ci95(accs)
        summary[a] = {"held_out_mean": m, "held_out_ci95": c,
                      "train_mean": float(np.mean([r["train_acc"] for r in runs])),
                      "majority_mean": float(np.mean([r["majority"] for r in runs])),
                      "n_seeds": len(runs),
                      "seeds_above_baseline": int(sum(1 for r in runs
                                                      if r["above_baseline"])),
                      "per_seed": {r["seed"]: r["test_acc"] for r in runs}}
        per_class[a] = {}
        for key in ("history_sugar", "history_bitter", "label_same", "label_different"):
            vals = [r["per_class"][key]["acc"] for r in runs
                    if r["per_class"][key]["acc"] is not None]
            m2, c2 = ci95(vals) if vals else (None, None)
            per_class[a][key] = {"mean": m2, "ci95": c2,
                                 "n_per_seed": runs[0]["per_class"][key]["n"]
                                 if runs else 0}

    paired = {}
    if loaded:
        common = set.intersection(*[{r["seed"] for r in runs}
                                    for runs in loaded.values()])
        for a in loaded:
            for b in loaded:
                if a == b:
                    continue
                diffs = []
                for s in sorted(common):
                    x = next(r["test_acc"] for r in loaded[a] if r["seed"] == s)
                    y = next(r["test_acc"] for r in loaded[b] if r["seed"] == s)
                    diffs.append(x - y)
                m, c = ci95(diffs)
                paired[f"{a} - {b}"] = {
                    "mean": m, "ci95": c, "n": len(diffs),
                    "wins": int(sum(1 for d in diffs if d > 0)),
                    "losses": int(sum(1 for d in diffs if d < 0)),
                    "ties": int(sum(1 for d in diffs if d == 0)),
                    "excludes_zero": bool(abs(m) - c > 0),
                    "verdict": ("SIGNIFICANT" if abs(m) - c > 0
                                else "not significant (CI spans zero)")}

    # ---- the per-class advantage of stateful over stateless ----
    by_history = {}
    if "hybrid_stateful" in loaded and "hybrid_stateless" in loaded:
        for key in ("history_sugar", "history_bitter"):
            diffs = []
            for r1 in loaded["hybrid_stateful"]:
                r2 = next((r for r in loaded["hybrid_stateless"]
                           if r["seed"] == r1["seed"]), None)
                if r2 is None:
                    continue
                a1 = r1["per_class"][key]["acc"]
                a2 = r2["per_class"][key]["acc"]
                if a1 is not None and a2 is not None:
                    diffs.append(a1 - a2)
            m, c = ci95(diffs) if diffs else (None, None)
            by_history[key] = {"mean": m, "ci95": c, "n": len(diffs),
                               "excludes_zero": bool(diffs and abs(m) - c > 0)}

    # ---- the identifiability gate ----
    gate = {}
    if loaded:
        # the label must be unrecoverable from the ALS's OWN features alone
        # (which carry only v2 at the final step and v1 attenuated at step 1)
        # and recoverable from the substrate's retained state.
        import numpy as _np
        task = json.loads((RESULTS / TASK_FILE).read_text(encoding="utf-8"))
        labels = _np.asarray(task["labels"])
        v1 = _np.array([1 if s["v1"] == "bitter" else 0 for s in task["sequences"]])
        v2 = _np.array([1 if s["v2"] == "bitter" else 0 for s in task["sequences"]])
        # The gate must use the SAME channel the arms used. In variant A
        # that is the residual at an UNSTIMULATED read step (stateful) and
        # zeros (stateless) - not the drive response, which carries only
        # v2 and would make the gate test the wrong thing.
        if task.get("variant", VARIANT) == "A":
            stateful = _gap_residual(task)
            stateless = _np.zeros((len(labels), ACTIVITY_DIM), dtype=float)
        else:
            stateful = _np.asarray(task["substrate"]["responses_stateful"], dtype=float)[:, :2]
            stateless = _np.asarray(task["substrate"]["responses_stateless"], dtype=float)[:, :2]
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import train_test_split
        tr, va, te = stratified_split(list(range(len(labels))), labels, seed=42)
        # (a) v2 alone - what the ALS sees at the final step
        clf = LogisticRegression(max_iter=2000).fit(v2[tr].reshape(-1, 1), labels[tr])
        gate["label_from_v2_alone"] = float((clf.predict(v2[te].reshape(-1, 1)) == labels[te]).mean())
        # (b) the stateless channel - no retained state
        clf = LogisticRegression(max_iter=2000).fit(stateless[tr], labels[tr])
        gate["label_from_stateless_channel"] = float((clf.predict(stateless[te]) == labels[te]).mean())
        # (c) the stateful channel - the retained state
        clf = LogisticRegression(max_iter=2000).fit(stateful[tr], labels[tr])
        gate["label_from_stateful_channel"] = float((clf.predict(stateful[te]) == labels[te]).mean())
        gate["test_majority"] = majority_baseline(labels, te)[0]
        gate["n_test"] = int(len(te))

    out = {"summary": summary, "paired": paired, "per_class": per_class,
           "stateful_minus_stateless_by_history": by_history,
           "identifiability_gate": gate,
           "protocol": {"n_sequences": (json.loads((RESULTS / "e2_task.json")
                                        .read_text(encoding="utf-8"))["n_sequences"]),
                        "gap_steps": (json.loads((RESULTS / "e2_task.json")
                                       .read_text(encoding="utf-8"))["gap_steps"]),
                        "splits": "sequence-level (whole sequences move together)"}}
    (RESULTS / "e2_merge_result.json").write_text(
        json.dumps(out, indent=1), encoding="utf-8")
    return out


def main():
    phase = sys.argv[1]
    if phase == "run":
        ap = argparse.ArgumentParser()
        ap.add_argument("--arm", required=True)
        ap.add_argument("--seed-start", type=int, default=42)
        ap.add_argument("--seeds", type=int, default=5)
        ap.add_argument("--epochs", type=int, default=40)
        ap.add_argument("--restarts", type=int, default=2)
        a = ap.parse_args(sys.argv[4:])
        out = phase_run(a.arm, a.seed_start, a.seeds, a.epochs, a.restarts)
    elif phase == "merge":
        out = phase_merge()
    elif phase == "transfer":
        ap = argparse.ArgumentParser()
        ap.add_argument("--source", required=True)
        ap.add_argument("--delay", type=int, default=600)
        ap.add_argument("--targets", required=True,
                        help="comma-separated taskfile:delay pairs")
        a = ap.parse_args(sys.argv[4:])
        tgts = []
        for item in a.targets.split(","):
            tf, _, dl = item.partition(":")
            tgts.append((tf, int(dl)))
        out = phase_transfer(a.source, a.delay, tgts)
    else:
        raise SystemExit(f"unknown phase {phase!r}")
    (RESULTS / f"e2_{phase}_result.json").write_text(
        json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps({"phase": phase,
                      "written": str(RESULTS / f"e2_{phase}_result.json")}))


if __name__ == "__main__":
    main()
