"""Arm B - surrogate-gradient BPTT on our SiLIF substrate (TORCH).

Torch simulates the neurons as well as the learning rule here, exactly as in
arm A: the simulator axis is {our SiLIF substrate (torch), BrainPy}.

The surrogate gradient is the PROJECT'S OWN (src/core.py: SurrogateGradients),
so arm B and the project's existing hybrid prototype share one gradient
definition.

The straight-through estimator keeps the forward pass exactly spiking while
substituting the project's surrogate derivative on the backward pass.

Runs in the PROJECT environment (torch).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))   # prototypes/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))  # project root

from arm_common import check_information, report
import contract as C
from src.core import SurrogateGradients

DT = C.DT_MS
TAU = 20.0
THRESHOLD = 1.0
RESET = 0.0
BETA = math.exp(-DT / TAU)
SURROGATE = "fast_sigmoid"


class SiLIFBPTT(torch.nn.Module):
    """LIF hidden layer + readout, differentiable through time."""

    def __init__(self, n_in=C.N_INPUT_CHANNELS, n_hidden=C.HIDDEN_UNITS,
                 n_out=C.N_CHOICES, seed=0):
        super().__init__()
        rng = np.random.default_rng(seed)
        self.W_in = torch.nn.Parameter(torch.tensor(rng.normal(0, 0.3, (n_in, n_hidden)), dtype=torch.float32))
        self.W_rec = torch.nn.Parameter(torch.tensor(rng.normal(0, 0.05, (n_hidden, n_hidden)), dtype=torch.float32))
        self.W_out = torch.nn.Parameter(torch.tensor(rng.normal(0, 0.3, (n_hidden, n_out)) * C.READOUT_GAIN, dtype=torch.float32))
        self.n_hidden, self.n_out = n_hidden, n_out

    def forward(self, inputs: torch.Tensor):
        """inputs: (steps, n_in) -> readout membrane at the end of the trial."""
        h = torch.zeros(self.n_hidden, dtype=torch.float32)
        o = torch.zeros(self.n_out, dtype=torch.float32)
        surrogate = SurrogateGradients.fast_sigmoid
        for t in range(inputs.shape[0]):
            x = inputs[t]
            # the recurrent contribution is bounded: an unbounded recurrent
            # matrix over 1000 BPTT steps with this drive explodes (measured:
            # the loss became non-finite after one update)
            I = x @ self.W_in + torch.tanh(h @ self.W_rec)
            u = BETA * h + (1.0 - BETA) * I
            # straight-through: the forward value is the hard spike, the backward
            # gradient is the project's surrogate derivative
            hard = (u >= THRESHOLD).float()
            soft = surrogate(u - THRESHOLD)
            s = hard + (soft - soft.detach())
            u = u - s * (THRESHOLD - RESET)
            o = BETA * o + (1.0 - BETA) * (s @ self.W_out)
            h = u
        return o


def trainable_count(model) -> int:
    return int(sum(p.numel() for p in model.parameters() if p.requires_grad))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="B")
    ap.add_argument("--condition", default="native", choices=list(C.INFORMATION_CONDITIONS))
    ap.add_argument("--split", default="train")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    t0 = time.perf_counter()
    torch.manual_seed(args.seed)
    model = SiLIFBPTT(seed=args.seed)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    records, losses = [], []
    grad_norms = []

    for trial in C.build_split(args.split, "normal", args.limit):
        observed = check_information(args.arm, args.condition, trial)
        x = torch.tensor(observed["inputs"] * C.INPUT_GAIN, dtype=torch.float32)
        readout = model(x)
        # normalised logits: the readout membrane is large (the shared readout
        # gain), and an unnormalised logit saturates the softmax, whose
        # gradient then vanishes (measured: logit 10.7 -> gradient ~0)
        scale = readout.detach().abs().max() + 1e-6
        logits = readout / scale
        if args.condition == "native":
            target = torch.tensor(int(observed["label"]), dtype=torch.long)
            loss = F.cross_entropy(logits.unsqueeze(0), target.unsqueeze(0))
        else:
            # matched information: the label is never seen; the single scalar
            # reward scales the loss of the readout the reward endorses
            reward = float(observed["reward"])
            choice = int(torch.argmax(readout))
            loss = -reward * torch.log_softmax(logits, dim=0)[choice]
        opt.zero_grad()
        loss.backward()
        gn = float(torch.sqrt(sum((p.grad ** 2).sum() for p in model.parameters()
                                  if p.grad is not None)))
        # BPTT over 1000 steps with a large drive can explode: clip, and record
        # what happened rather than letting a NaN propagate silently
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        grad_norms.append(gn)
        finite = bool(torch.isfinite(loss))
        losses.append(float(loss) if finite else None)
        if finite:
            opt.step()
        else:
            opt.zero_grad()
        choice = int(torch.argmax(readout))
        records.append({"seed": trial.seed, "target": trial.target,
                        "choice": choice, "correct": choice == trial.target,
                        "readout_membrane": [float(v) for v in readout],
                        "loss_before_update": float(loss),
                        "label_seen": observed.get("label"),
                        "reward_seen": observed.get("reward")})

    extra = {
        "trainable_parameters": trainable_count(model),
        "total_parameters": trainable_count(model),
        "learning_rule": "surrogate-gradient BPTT (project's SurrogateGradients.fast_sigmoid)",
        "surrogate": SURROGATE, "lr": args.lr, "optimizer": "Adam",
        "nonfinite_losses": sum(1 for x in losses if x is None),
        "loss_first": losses[0] if losses else None,
        "loss_last": losses[-1] if losses else None,
        "gradient_norms": grad_norms,
        "gradient_flow_verified": any(g > 0 for g in grad_norms),
        "wall_seconds": time.perf_counter() - t0,
        "status": "SKELETON",
        "open_blocker": "BPTT_GRADIENT_FLOW_UNRESOLVED",
    }
    out = report(args.arm, args.condition, records, extra)
    print(json.dumps({k: out[k] for k in ("arm", "information_condition", "n_trials",
                                          "trainable_parameters", "gradient_flow_verified",
                                          "loss_first", "loss_last", "status")}))


if __name__ == "__main__":
    main()
