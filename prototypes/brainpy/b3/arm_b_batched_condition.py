"""B3 configuration: BATCHED gradient updates for arm B.

A distinct configuration with its own identity, its own frozen protocol and
its own result record - NOT an extension of the previous sweep's bounds, and
NOT combined with any other change (no class balancing, no longer budget).

The only difference from the previous configuration is that each optimiser
update accumulates the gradient over BATCH_SIZE trials instead of one. The
gradient is the mean over the batch, so the update is the standard batched
gradient update, computed by accumulation.

  identity      b3_B_config_batched
  protocol      BATCH_SIZE = 8, LEARNING_RATES = (1e-5, 1e-4, 1e-3),
                TRAIN_STEPS = 100, EVAL_SEEDS = 20, both mappings
  conditions    baseline and candidate, kept separate
  evaluation    the same fixed evaluation procedure and the same contract
                success criterion as before
  record        prototypes/results/b3_B_config_batched.json

Runs in the PROJECT environment (torch).
"""
from __future__ import annotations

import json
import os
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

BATCH_SIZE = 8
LEARNING_RATES = (1e-5, 1e-4, 1e-3)
TRAIN_STEPS = 100
EVAL_SEEDS = 20


def task_loss(out, target):
    scale = out.detach().abs().max() + 1e-6
    logits = (out / scale).unsqueeze(0)
    return F.nll_loss(F.log_softmax(logits, dim=-1),
                      torch.tensor([int(target)], dtype=torch.long))


def forward(net, trial, reset_detach):
    x = torch.tensor(trial.inputs * C.INPUT_GAIN, dtype=torch.float32)
    return net(x, horizon=HORIZON, reset_detach=reset_detach)


def accuracy(net, trials, reset_detach):
    correct = 0
    with torch.no_grad():
        for t in trials:
            correct += int(int(torch.argmax(forward(net, t, reset_detach))) == int(t.target))
    return correct / max(len(trials), 1)


def evaluate(net, reset_detach):
    out = {}
    for mapping in C.TEST_MAPPINGS:
        trials = C.build_split("test", mapping, EVAL_SEEDS)
        out[mapping] = {"accuracy": accuracy(net, trials, reset_detach), "n": len(trials)}
    counts = np.zeros(C.N_CHOICES)
    for t in C.build_split("test", "normal", EVAL_SEEDS):
        counts[int(t.target)] += 1
    out["majority_class_baseline"] = float(counts.max() / EVAL_SEEDS)
    out["chance"] = 1.0 / C.N_CHOICES
    out["meets_contract_criterion"] = bool(
        out["normal"]["accuracy"] > out["majority_class_baseline"]
        and out["normal"]["accuracy"] > out["chance"])
    return out


def train_batched(net, reset_detach, lr, steps=TRAIN_STEPS):
    """The ONLY change: the gradient is accumulated over BATCH_SIZE trials."""
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    train_trials = C.build_split("train", "normal", 40)
    history = []
    for step in range(steps):
        batch = [train_trials[(step * BATCH_SIZE + k) % len(train_trials)]
                 for k in range(BATCH_SIZE)]
        opt.zero_grad()
        for t in batch:
            loss = task_loss(forward(net, t, reset_detach), t.target) / BATCH_SIZE
            loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        history.append(float(loss) * BATCH_SIZE)
    return history


def main():
    results = {"configuration": "b3_B_config_batched",
               "batch_size": BATCH_SIZE, "learning_rates": list(LEARNING_RATES),
               "train_steps": TRAIN_STEPS, "eval_seeds": EVAL_SEEDS,
               "conditions": {}}
    for label, detach in (("baseline", False), ("candidate", True)):
        for lr in LEARNING_RATES:
            torch.manual_seed(0)
            net = SiLIFBPTT(seed=0)
            untrained = evaluate(net, detach)
            hist = train_batched(net, detach, lr)
            trained = evaluate(net, detach)
            key = f"{label}_lr{lr}"
            results["conditions"][key] = {
                "untrained": untrained, "trained": trained,
                "loss_first20": float(np.mean(hist[:20])),
                "loss_last20": float(np.mean(hist[-20:])),
                "train_loss_decreased": float(np.mean(hist[-20:])) < float(np.mean(hist[:20])),
                "meets_criterion": trained["meets_contract_criterion"]}
            print(f"[{key}] train {np.mean(hist[:20]):.4f} -> {np.mean(hist[-20:]):.4f} | "
                  f"test {untrained['normal']['accuracy']:.3f} -> {trained['normal']['accuracy']:.3f} | "
                  f"majority={trained['majority_class_baseline']:.3f} "
                  f"criterion={trained['meets_contract_criterion']}", flush=True)
            path = os.path.join(ROOT, "prototypes", "results", "b3_B_config_batched.json")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(results, fh, indent=1)


if __name__ == "__main__":
    main()
