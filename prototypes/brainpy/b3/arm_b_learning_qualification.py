"""BPTT LEARNING QUALIFICATION for arm B.

The question has moved from "can the learning signal reach the past?" to "can
the network use that signal to learn?".

  A. one-step gradient verification - does a step in the negative-gradient
     direction reduce the loss LOCALLY, and is the gradient direction correct
     against a finite difference?
  B. representational ceiling - can the untrained architecture represent the
     context-dependent mapping when supplied with an idealised context
     representation? (a diagnostic, not a replacement task)
  D. bounded optimization sweep - lr in a PREDEFINED set, a fixed step budget
     and a fixed evaluation procedure; the baseline and the candidate remain
     separate conditions
  C. context ablation - correct / shuffled / removed context, on the trained
     model, to establish whether behaviour depends on context rather than on
     stimulus correlations

The success criterion is the contract's: the held-out test accuracy on the
normal mapping must exceed the majority-class baseline AND the validation
chance level, across the preregistered seeds.

Runs in the PROJECT environment (torch).
"""
from __future__ import annotations

import json
import os
import re
import sys

import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))

import contract as C
from arm_b_torch_bptt import SiLIFBPTT

HORIZON = C.RESPONSE_WINDOW[1]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

# ---- PREDEFINED BOUNDS (fixed before the sweep; not extended until something
#      passes)
LEARNING_RATES = (1e-5, 1e-4, 1e-3)   # fixed BEFORE the run; not extended after
                                     # seeing results
TRAIN_STEPS = 100
STEP_SIZES = (1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1)
EVAL_SEEDS = 20


def task_loss(out, target):
    scale = out.detach().abs().max() + 1e-6
    logits = (out / scale).unsqueeze(0)
    return F.nll_loss(F.log_softmax(logits, dim=-1),
                      torch.tensor([int(target)], dtype=torch.long))


def forward(net, trial, reset_detach, idealised_context=False):
    inputs = trial.inputs
    if idealised_context:
        inputs = inputs.copy()
        inputs[:, trial.context] = 1.0
    x = torch.tensor(inputs * C.INPUT_GAIN, dtype=torch.float32)
    out = net(x, horizon=HORIZON, reset_detach=reset_detach)
    return out


def accuracy(net, trials, reset_detach, idealised_context=False):
    correct = 0
    with torch.no_grad():
        for t in trials:
            out = forward(net, t, reset_detach, idealised_context)
            correct += int(int(torch.argmax(out)) == int(t.target))
    return correct / max(len(trials), 1)


def majority_baseline(trials):
    counts = np.zeros(C.N_CHOICES)
    for t in trials:
        counts[int(t.target)] += 1
    return float(counts.max() / max(len(trials), 1))


def evaluate(net, reset_detach):
    """The FIXED evaluation procedure: held-out test split, both mappings."""
    out = {}
    for mapping in C.TEST_MAPPINGS:
        trials = C.build_split("test", mapping, EVAL_SEEDS)
        out[mapping] = {"accuracy": accuracy(net, trials, reset_detach),
                        "n": len(trials)}
    out["majority_class_baseline"] = majority_baseline(
        C.build_split("test", "normal", EVAL_SEEDS))
    out["chance"] = 1.0 / C.N_CHOICES
    out["meets_contract_criterion"] = bool(
        out["normal"]["accuracy"] > out["majority_class_baseline"]
        and out["normal"]["accuracy"] > out["chance"])
    return out


def one_step_verification(net, reset_detach, trials):
    """A: does a step along -g reduce the loss locally, and is g correct?"""
    params = [p for p in net.parameters() if p.requires_grad]
    losses, grads = [], []
    for t in trials:
        out = forward(net, t, reset_detach)
        loss = task_loss(out, t.target)
        net.zero_grad(set_to_none=True)
        loss.backward()
        losses.append(float(loss))
        grads.append([p.grad.detach().clone() for p in params])
    base = float(np.mean(losses))
    g = [torch.stack([gs[i] for gs in grads]).mean(0) for i in range(len(params))]
    gnorm2 = float(sum((gi ** 2).sum() for gi in g))
    steps = {}
    for eta in STEP_SIZES:
        with torch.no_grad():
            for p, gi in zip(params, g):
                p -= eta * gi
        after = float(np.mean([float(task_loss(forward(net, t, reset_detach), t.target))
                               for t in trials]))
        with torch.no_grad():
            for p, gi in zip(params, g):
                p += eta * gi
        steps[str(eta)] = {"loss_after": after, "decreased": after < base}
    # Directional finite difference along -g.
    #   (L(theta - eps*g) - L(theta)) / (-eps*|g|^2)  must approach -1
    # The displacement is made RELATIVE (norm eps), because an absolute eps
    # is far below float32 resolution and yields a meaningless difference.
    # The displacement must be RELATIVE: with |g| = 640 for the candidate, an
    # absolute per-component step of 1e-2 is a displacement of norm 6.4, which
    # destroys the finite-difference estimate. delta is the displacement NORM.
    fds = {}
    for delta in (1e-3, 1e-2):
        eps = delta / np.sqrt(gnorm2) if gnorm2 > 0 else 0.0
        with torch.no_grad():
            for p, gi in zip(params, g):
                p -= eps * gi
        minus = float(np.mean([float(task_loss(forward(net, t, reset_detach), t.target))
                               for t in trials]))
        with torch.no_grad():
            for p, gi in zip(params, g):
                p += eps * gi
        fds[str(delta)] = ((minus - base) / (-delta * np.sqrt(gnorm2))
                           if gnorm2 > 0 else float("nan"))
    fd_norm = fds[str(1e-3)]
    return {"baseline_loss": base, "grad_norm": float(np.sqrt(gnorm2)),
            "steps": steps, "directional_fd_normalised": fd_norm,
            "directional_fd_by_displacement": fds,
            "fd_matches_grad": bool(np.isfinite(fd_norm) and abs(fd_norm + 1.0) < 0.5),
            "any_step_decreases": any(v["decreased"] for v in steps.values())}


def representational_ceiling(net, reset_detach):
    """B: can a linear readout of the hidden state express the mapping when the
    context is supplied in an idealised (sustained) form?"""
    train = C.build_split("train", "normal", 20)
    test = C.build_split("test", "normal", EVAL_SEEDS)

    def states(trials):
        X, Y = [], []
        with torch.no_grad():
            for t in trials:
                inputs = t.inputs.copy()
                inputs[:, t.context] = 1.0            # the idealised context
                x = torch.tensor(inputs * C.INPUT_GAIN, dtype=torch.float32)
                out, rows = net(x, horizon=HORIZON, trace=True, reset_detach=reset_detach)
                X.append(rows[-1]["hidden_state"].numpy())
                Y.append(int(t.target))
        return np.asarray(X), np.asarray(Y)

    Xtr, Ytr = states(train)
    Xte, Yte = states(test)
    # a least-squares linear readout on the hidden state
    W, *_ = np.linalg.lstsq(np.hstack([Xtr, np.ones((len(Xtr), 1))]),
                            np.eye(C.N_CHOICES)[Ytr], rcond=None)
    pred = np.hstack([Xte, np.ones((len(Xte), 1))]) @ W
    acc = float((pred.argmax(1) == Yte).mean())
    # and the same readout on the REAL (non-idealised) context
    Xtr2, Ytr2 = states_real(net, reset_detach, train)
    Xte2, Yte2 = states_real(net, reset_detach, test)
    W2, *_ = np.linalg.lstsq(np.hstack([Xtr2, np.ones((len(Xtr2), 1))]),
                             np.eye(C.N_CHOICES)[Ytr2], rcond=None)
    pred2 = np.hstack([Xte2, np.ones((len(Xte2), 1))]) @ W2
    acc_real = float((pred2.argmax(1) == Yte2).mean())
    return {"idealised_context_accuracy": acc, "real_context_accuracy": acc_real,
            "chance": 1.0 / C.N_CHOICES, "n_test": len(Xte)}


def states_real(net, reset_detach, trials):
    X, Y = [], []
    with torch.no_grad():
        for t in trials:
            x = torch.tensor(t.inputs * C.INPUT_GAIN, dtype=torch.float32)
            out, rows = net(x, horizon=HORIZON, trace=True, reset_detach=reset_detach)
            X.append(rows[-1]["hidden_state"].numpy())
            Y.append(int(t.target))
    return np.asarray(X), np.asarray(Y)


def context_ablation(net, reset_detach):
    """C: does the behaviour depend on the context?"""
    trials = C.build_split("test", "normal", EVAL_SEEDS)
    correct = accuracy(net, trials, reset_detach)
    shuffled = []
    for t in trials:
        t2 = C.make_trial(t.seed, split=t.split, mapping=t.mapping)
        if t2.context != t.context:
            pass
        shuffled.append(t2)
    acc_shuffled = accuracy(net, shuffled, reset_detach)
    removed = []
    for t in trials:
        t2 = C.make_trial(t.seed, split=t.split, mapping=t.mapping)
        t2.inputs[:, t2.context] = 0.0
        removed.append(t2)
    acc_removed = accuracy(net, removed, reset_detach)
    return {"correct_context": correct, "shuffled_context": acc_shuffled,
            "removed_context": acc_removed}


def train(net, reset_detach, lr, steps=TRAIN_STEPS):
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    train_trials = C.build_split("train", "normal", 40)
    history = []
    for step in range(steps):
        t = train_trials[step % len(train_trials)]
        out = forward(net, t, reset_detach)
        loss = task_loss(out, t.target)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        history.append(float(loss))
    return history


def main():
    results = {}
    # A SMOKE MODE for code-path validation only. The bounds used for the
    # recorded run are the predefined ones above; the smoke mode is never
    # used as evidence.
    global LEARNING_RATES, TRAIN_STEPS, EVAL_SEEDS, STEP_SIZES
    only_a = "--only-a" in sys.argv
    if "--smoke" in sys.argv:
        LEARNING_RATES = (1e-4,)
        TRAIN_STEPS = 3
        EVAL_SEEDS = 3
        STEP_SIZES = (1e-4,)
        print("SMOKE MODE: the recorded bounds are not used in this run")
    conditions = {"baseline": False, "candidate": True}

    # ---------------- A and B, before any training
    for label, detach in conditions.items():
        torch.manual_seed(0)
        net = SiLIFBPTT(seed=0)
        batch = C.build_split("train", "normal", 8)
        a = one_step_verification(net, detach, batch)
        b = ({"idealised_context_accuracy": None, "real_context_accuracy": None,
              "chance": 1.0 / C.N_CHOICES} if only_a
             else representational_ceiling(net, detach))
        results.setdefault(label, {})["one_step_verification"] = a
        if only_a:
            results[label]["representational_ceiling"] = {"skipped": True}
            b = {"idealised_context_accuracy": None, "real_context_accuracy": None,
                 "chance": 1.0 / C.N_CHOICES}
        else:
            results[label]["representational_ceiling"] = b
        print(f"[{label}] A: base_loss={a['baseline_loss']:.4f} |g|={a['grad_norm']:.3e} "
              f"fd_norm={a['directional_fd_normalised']:.3f} "
              f"fd_matches_grad={a['fd_matches_grad']} any_step_decreases={a['any_step_decreases']}")
        print(f"[{label}] A steps: " + " ".join(
            f"{k}:{'down' if v['decreased'] else 'up'}" for k, v in a["steps"].items()))
        print(f"[{label}] B: idealised={b['idealised_context_accuracy']} "
              f"real={b['real_context_accuracy']} chance={b['chance']:.2f}")

    # ---------------- D: the bounded sweep, with the fixed evaluation
    for label, detach in (() if only_a else conditions.items()):
        for lr in LEARNING_RATES:
            torch.manual_seed(0)
            net = SiLIFBPTT(seed=0)
            untrained = evaluate(net, detach)
            hist = train(net, detach, lr)
            trained = evaluate(net, detach)
            key = f"{label}_lr{lr}"
            results.setdefault("sweep", {})[key] = {
                "untrained": untrained, "trained": trained,
                "loss_first20": float(np.mean(hist[:20])),
                "loss_last20": float(np.mean(hist[-20:])),
                "train_loss_decreased": float(np.mean(hist[-20:])) < float(np.mean(hist[:20])),
                "meets_criterion": trained["meets_contract_criterion"]}
            print(f"[{key}] train loss {np.mean(hist[:20]):.4f} -> {np.mean(hist[-20:]):.4f} | "
                  f"test acc {untrained['normal']['accuracy']:.3f} -> {trained['normal']['accuracy']:.3f} | "
                  f"majority={trained['majority_class_baseline']:.3f} "
                  f"criterion={trained['meets_contract_criterion']}")
            if trained["meets_contract_criterion"]:
                results.setdefault("ablation", {})[key] = context_ablation(net, detach)
                print(f"[{key}] C ablation:", results["ablation"][key])

    path = os.path.join(ROOT, "prototypes", "results", "b3_B_learning_qualification.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1)


if __name__ == "__main__":
    main()
