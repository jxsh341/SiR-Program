"""Arm A - Icarus-style local plasticity on our SiLIF substrate (TORCH).

SIMULATOR IDENTITY (explicit, because the factorial depends on it): torch
simulates the NEURONS as well as the learning rule in this arm. The
NumPy/SciPy LIF is the FIDELITY REFERENCE, not an experimental arm: arm
A's dynamics are checked against it in the same run.

The local rule is the project's own, taken from
src/strategies/silif_integration.py:compute_local_plasticity:

    dA     ~ post_spikes @ pre_activity^T          (Hebbian outer product)
    e     <- 0.9 * e + 0.1 * dA                    (exponential eligibility)
    A     <- A + plasticity_lr * e

This is a SKELETON: it runs the task, reports the contract checks, the
information channel, the parameter counts and the cost, on a small number of
trials. It is not yet a full training loop.

Runs in the PROJECT environment (torch).
"""
from __future__ import annotations

import argparse
import json
import math
import time

import numpy as np
import torch

from arm_common import check_information, report
import contract as C

DT = C.DT_MS
TAU = 20.0
THRESHOLD = 1.0
RESET = 0.0
BETA = math.exp(-DT / TAU)
ELIG_DECAY = 0.9
PLASTICITY_LR = 1e-4


class SiLIFNetwork:
    """LIF hidden layer with a recurrent matrix A and two readout units."""

    def __init__(self, n_in=C.N_INPUT_CHANNELS, n_hidden=C.HIDDEN_UNITS,
                 n_out=C.N_CHOICES, seed=0):
        rng = np.random.default_rng(seed)
        self.W_in = torch.tensor(rng.normal(0, 0.3, (n_in, n_hidden)), dtype=torch.float32)
        self.W_rec = torch.tensor(rng.normal(0, 0.05, (n_hidden, n_hidden)), dtype=torch.float32)
        self.W_out = torch.tensor(rng.normal(0, 0.3, (n_hidden, n_out)) * C.READOUT_GAIN,
                                  dtype=torch.float32)
        self.n_hidden, self.n_out = n_hidden, n_out

    @property
    def trainable_parameters(self) -> int:
        return int(self.W_in.numel() + self.W_rec.numel() + self.W_out.numel())

    def run_trial(self, inputs: np.ndarray, trace: bool = False):
        """Return (readout counts, pre/post traces, eligibility state)."""
        h = torch.zeros(self.n_hidden)
        o = torch.zeros(self.n_out)
        pre = torch.zeros(self.n_hidden)
        post = torch.zeros(self.n_hidden)
        elig = torch.zeros(self.n_hidden, self.n_hidden)
        counts = torch.zeros(self.n_out)
        trace_rows = []
        r0, r1 = C.RESPONSE_WINDOW
        for t in range(inputs.shape[0]):
            x = torch.tensor(inputs[t] * C.INPUT_GAIN, dtype=torch.float32)
            I_in = x @ self.W_in
            I_rec = pre @ self.W_rec
            u = BETA * h + (1.0 - BETA) * (I_in + I_rec)
            s = (u >= THRESHOLD).float()
            u = u - s * (THRESHOLD - RESET)
            # Icarus-style local plasticity: Hebbian outer product with an
            # exponential eligibility trace
            dA = torch.outer(s, pre)
            elig = ELIG_DECAY * elig + (1.0 - ELIG_DECAY) * dA
            o = BETA * o + (1.0 - BETA) * (s @ self.W_out)
            so = (o >= THRESHOLD).float()
            o = o - so * (THRESHOLD - RESET)
            if trace:
                trace_rows.append({"step": t, "hidden_spikes": s.detach().clone(),
                                   "hidden_membrane": u.detach().clone(),
                                   "readout_spikes": so.detach().clone(),
                                   "readout_membrane": o.detach().clone()})
            pre = 0.9 * pre + s
            h = u
            if r0 <= t < r1:
                counts += so
        if trace:
            return counts, elig, o.clone(), trace_rows
        return counts, elig, o.clone()

    def apply_local_update(self, elig):
        with torch.no_grad():
            self.W_rec += PLASTICITY_LR * elig
        return float(PLASTICITY_LR)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="A")
    ap.add_argument("--condition", default="native", choices=list(C.INFORMATION_CONDITIONS))
    ap.add_argument("--split", default="train")
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    t0 = time.perf_counter()
    net = SiLIFNetwork(seed=args.seed)
    records = []
    for trial in C.build_split(args.split, "normal", args.limit):
        observed = check_information(args.arm, args.condition, trial)
        counts, elig, readout_v = net.run_trial(observed["inputs"])
        # the native-local arm has no reward; the matched arm modulates the
        # eligibility by the single scalar reward it was given
        reward = observed.get("reward")
        applied = net.apply_local_update(elig if reward is None else elig * float(reward))
        # behaviour: the readout membrane at the end of the response window
        choice = int(torch.argmax(readout_v))
        records.append({"seed": trial.seed, "target": trial.target,
                        "choice": choice, "correct": choice == trial.target,
                        "readout_counts": [float(x) for x in counts],
                        "readout_membrane": [float(x) for x in readout_v],
                        "reward_seen": reward, "label_seen": observed.get("label")})
    extra = {
        "trainable_parameters": net.trainable_parameters,
        "total_parameters": net.trainable_parameters,
        "learning_rule": "Icarus-style local plasticity (Hebbian + eligibility trace)",
        "eligibility_decay": ELIG_DECAY, "plasticity_lr": PLASTICITY_LR,
        "wall_seconds": time.perf_counter() - t0,
        "status": "SKELETON",
    }
    out = report(args.arm, args.condition, records, extra)
    print(json.dumps({k: out[k] for k in ("arm", "information_condition", "n_trials",
                                          "trainable_parameters", "wall_seconds", "status")}))
    print(json.dumps(out["records"][:2]))


if __name__ == "__main__":
    main()
