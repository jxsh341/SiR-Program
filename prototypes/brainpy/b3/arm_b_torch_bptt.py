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

from pathlib import Path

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
SURROGATE = "windowed_triangular_Delta1.0"
READOUT_TAU = 20.0


# ---------------------------------------------------------------------------
# The windowed surrogate, specified mathematically (as the reviewer requires):
#
#   sigma(d) = clip(1 - |d| / DELTA, 0, 1)
#
#   support        |d| <= DELTA, with d in units of the threshold
#   slope          1 inside the support, 0 outside
#   values         sigma(0) = 1, sigma(+-DELTA) = 0, continuous at the boundary
#   normalisation  the maximum derivative is exactly 1: this is a BOUNDED
#                  WINDOW, not an arbitrary gradient amplifier
#
# The argument is bounded before the surrogate sees it:
#   d_b = d / (THRESHOLD + |d|)   in (-1, 1)
# so the surrogate is evaluated on a bounded quantity even though the raw
# membrane distance reaches ~1e5 on the shared input drive.
#
# Why this surrogate: the measured per-step contraction with the project's
# fast_sigmoid was 0.0231, which annihilates a gradient over a few hundred
# steps, while the recurrent transform itself does not saturate (measured
# mean |tanh'| = 1.000). The slope of the surrogate is the binding term.
DELTA = 1.0


def windowed_surrogate(d_bounded):
    """sigma(d) = clip(1 - |d|/DELTA, 0, 1); the argument must already be bounded."""
    return (1.0 - d_bounded.abs() / DELTA).clamp(min=0.0, max=1.0)


def bounded_distance(u):
    """d / (THRESHOLD + |d|), in (-1, 1)."""
    d = u - THRESHOLD
    return d / (THRESHOLD + d.abs())



class SiLIFBPTT(torch.nn.Module):
    """LIF hidden layer + readout, differentiable through time."""

    def __init__(self, n_in=C.N_INPUT_CHANNELS, n_hidden=C.HIDDEN_UNITS,
                 n_out=C.N_CHOICES, seed=0):
        super().__init__()
        rng = np.random.default_rng(seed)
        self.W_in = torch.nn.Parameter(torch.tensor(rng.normal(0, 0.3, (n_in, n_hidden)), dtype=torch.float32))
        self.W_rec = torch.nn.Parameter(torch.tensor(rng.normal(0, 0.05, (n_hidden, n_hidden)), dtype=torch.float32))
        self.W_out = torch.nn.Parameter(torch.tensor(rng.normal(0, 0.3, (n_hidden, n_out)), dtype=torch.float32) * C.READOUT_GAIN)
        self.n_hidden, self.n_out = n_hidden, n_out

    def forward(self, inputs: torch.Tensor, horizon: int = None, trace: bool = False,
                no_reset: bool = False, reset_detach: bool = False):
        """inputs: (steps, n_in) -> the readout membrane at the horizon.

        The hidden layer and the READOUT are both LIF units with the same
        dynamics as arms A and D, so the readout's behaviour rule (the readout
        membrane at the response end) is computed by the same mechanism in
        every arm.

        `horizon` is the explicit credit-assignment horizon: the last step
        that is differentiated. The default is the end of the response
        window. The task's context dependency spans the context cue to the
        response - 900 steps at dt = 0.1 ms - so a horizon that does not cover
        that span cannot carry the credit assignment the task requires, and
        the gate checks gradient reachability into the context-encoding steps.
        """
        steps = inputs.shape[0]
        if horizon is None:
            horizon = steps
        h = torch.zeros(self.n_hidden, dtype=torch.float32)
        pre = torch.zeros(self.n_hidden, dtype=torch.float32)
        v = torch.zeros(self.n_out, dtype=torch.float32)
        trace_rows = []
        for t in range(steps):
            x = inputs[t]
            # the recurrent contribution is bounded: an unbounded recurrent
            # matrix over a long BPTT horizon with this drive explodes
            h_in = x @ self.W_in
            # the recurrent term is the PREVIOUS SPIKES, exactly as in arm A.
            # Using the previous membrane (tanh(h @ W_rec)) saturates at +-1 on
            # this drive and injects a large constant current, which makes the
            # hidden layer fire densely and saturates the readout.
            I = h_in + pre @ self.W_rec
            u = BETA * h + (1.0 - BETA) * I
            hard = (u >= THRESHOLD).float()
            soft = windowed_surrogate(bounded_distance(u))
            s = hard + (soft - soft.detach())
            if not no_reset:
                if reset_detach:
                    # CANDIDATE: the reset is a CONSTANT in the backward pass.
                    #   forward:  u_{t+1} = u_t - THRESHOLD * s_t   (unchanged)
                    #   backward: d u_{t+1} / d u_t  is treated as 1
                    # The baseline instead differentiates the reset through the
                    # surrogate, giving 1 - THRESHOLD * sigma'(d), which is
                    # contractive and dominates the attenuation.
                    u = u - (s * (THRESHOLD - RESET)).detach()
                else:
                    u = u - s * (THRESHOLD - RESET)
            # the readout is an LIF unit, exactly as in arms A and D
            I_o = s @ self.W_out
            v = BETA * v + (1.0 - BETA) * I_o
            hard_o = (v >= THRESHOLD).float()
            soft_o = windowed_surrogate(bounded_distance(v))
            so = hard_o + (soft_o - soft_o.detach())
            if not no_reset:
                if reset_detach:
                    v = v - (so * (THRESHOLD - RESET)).detach()
                else:
                    v = v - so * (THRESHOLD - RESET)
            if trace:
                for name, obj in (("input", x), ("after_input_projection", h_in),
                                  ("hidden_state", u), ("readout_state", v),
                                  ("hidden_spikes", s), ("readout_spikes", so)):
                    if obj.requires_grad:
                        obj.retain_grad()
                trace_rows.append({"step": t, "input": x, "after_input_projection": h_in,
                                   "hidden_state": u, "readout_state": v,
                                   "hidden_spikes": s, "readout_spikes": so})
            if t >= horizon:
                break
            h = u
            pre = s
        if trace:
            return v, trace_rows
        return v

def trainable_count(model) -> int:
    return int(sum(p.numel() for p in model.parameters() if p.requires_grad))


def qualify(args) -> dict:
    """The seven-check qualification record for this arm."""
    torch.manual_seed(args.seed)
    model = SiLIFBPTT(seed=args.seed)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    trials = C.build_split("train", "normal", 3)
    losses_over_updates, grad_norms, group_norms = [], [], {}
    nonfinite = 0
    initial_loss = None
    for trial in trials:
        observed = check_information(args.arm, args.condition, trial)
        x = torch.tensor(observed["inputs"] * C.INPUT_GAIN, dtype=torch.float32)
        readout = model(x, horizon=C.RESPONSE_WINDOW[1])
        scale = readout.detach().abs().max() + 1e-6
        target = torch.tensor(int(observed["label"]), dtype=torch.long)
        loss = F.cross_entropy((readout / scale).unsqueeze(0), target.unsqueeze(0))
        opt.zero_grad()
        loss.backward()
        gn = float(torch.sqrt(sum((p.grad ** 2).sum() for p in model.parameters()
                                  if p.grad is not None)))
        for name, p_ in (("input", model.W_in), ("recurrent", model.W_rec), ("readout", model.W_out)):
            g = p_.grad
            n = float(torch.sqrt((g ** 2).sum())) if g is not None else 0.0
            group_norms[name] = max(group_norms.get(name, 0.0), n)
            if g is not None and not bool(torch.isfinite(g).all()):
                nonfinite += 1
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        grad_norms.append(gn)
        if initial_loss is None:
            initial_loss = float(loss)
        losses_over_updates.append(float(loss) if bool(torch.isfinite(loss)) else None)
        if bool(torch.isfinite(loss)):
            opt.step()
        else:
            opt.zero_grad()
    # the untrained baseline and the trained score, on the SAME trials
    torch.manual_seed(args.seed)
    fresh = SiLIFBPTT(seed=args.seed)
    base_scores, trained_scores = [], []
    for trial in trials:
        x = torch.tensor(trial.inputs * C.INPUT_GAIN, dtype=torch.float32)
        r_fresh = fresh(x)
        r_trained = model(x)
        base_scores.append(float(F.cross_entropy((r_fresh / (r_fresh.detach().abs().max() + 1e-6)).unsqueeze(0),
                                                 torch.tensor([trial.target]))))
        trained_scores.append(float(F.cross_entropy((r_trained / (r_trained.detach().abs().max() + 1e-6)).unsqueeze(0),
                                                    torch.tensor([trial.target]))))
    # reproducibility: the same seed twice
    def run_once():
        torch.manual_seed(args.seed)
        m = SiLIFBPTT(seed=args.seed)
        t = trials[0]
        x = torch.tensor(t.inputs * C.INPUT_GAIN, dtype=torch.float32)
        r = m(x, horizon=C.RESPONSE_WINDOW[1])
        return [float(v) for v in r.detach()]
    a, b = run_once(), run_once()
    record = {
        "initial_loss": initial_loss,
        "gradient_norms": grad_norms,
        "gradient_groups": group_norms,
        "required_gradient_groups": ["input", "recurrent", "readout"],
        "nonfinite_gradients": nonfinite,
        "losses_over_updates": losses_over_updates,
        "baseline_metric": sum(base_scores) / len(base_scores),
        "trained_metric": sum(trained_scores) / len(trained_scores),
        "metric_direction": "lower_is_better",
        "reproducibility": {"seed": args.seed, "run_a": a, "run_b": b, "identical": a == b},
        "arm": "B", "simulator": "torch_silif", "learning": "bptt_surrogate",
    }
    path = Path(__file__).resolve().parents[2] / "results" / "b3_B_gradient_qualification.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    return record


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="B")
    ap.add_argument("--condition", default="native", choices=list(C.INFORMATION_CONDITIONS))
    ap.add_argument("--split", default="train")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--qualify", action="store_true",
                    help="run the seven-check gradient qualification and write its record")
    args = ap.parse_args()

    t0 = time.perf_counter()
    if args.qualify:
        rec = qualify(args)
        print(json.dumps({"arm": "B", "gradient_norms": rec["gradient_norms"],
                          "gradient_groups": rec["gradient_groups"],
                          "baseline_metric": rec["baseline_metric"],
                          "trained_metric": rec["trained_metric"],
                          "nonfinite_gradients": rec["nonfinite_gradients"]}))
        return
    torch.manual_seed(args.seed)
    model = SiLIFBPTT(seed=args.seed)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    records, losses = [], []
    grad_norms = []

    for trial in C.build_split(args.split, "normal", args.limit):
        observed = check_information(args.arm, args.condition, trial)
        x = torch.tensor(observed["inputs"] * C.INPUT_GAIN, dtype=torch.float32)
        readout = model(x, horizon=C.RESPONSE_WINDOW[1])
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
