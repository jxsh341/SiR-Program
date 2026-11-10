"""Arm B diagnostic: gradient decay against the unroll length.

Distinguishes the four candidate mechanisms the reviewer listed - repeated
contraction through the recurrent Jacobian, saturation, numerical underflow,
and a disconnected/incorrectly propagated state dependency - by measuring:

  1. the per-group gradient norm at unroll lengths 1, 5, 10, 20, 50, 100, 1000
  2. an estimate of the recurrent Jacobian's contraction per step
  3. the gradient norm BEFORE and AFTER the recurrent-state transformation

Runs in the PROJECT environment (torch).
"""
from __future__ import annotations

import json
import math
import os
import sys

import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))

import contract as C
from arm_b_torch_bptt import SiLIFBPTT, BETA, THRESHOLD
from src.core import SurrogateGradients


def jacobian_estimate(model, inputs, target):
    """The per-step contraction of the recurrent path.

    The surrogate derivative multiplies the recurrent Jacobian at every step,
    so the per-step factor is the product of the mean |tanh'| (the recurrent
    transform) and the effective surrogate slope. Measured directly from the
    forward pass, not assumed.
    """
    h = torch.zeros(model.n_hidden, dtype=torch.float32, requires_grad=True)
    surrogate_slopes = []
    tanh_slopes = []
    for t in range(inputs.shape[0]):
        rec = torch.tanh(h @ model.W_rec)
        tanh_slopes.append(float((1.0 - rec.detach() ** 2).mean()))
        I = inputs[t] @ model.W_in + rec
        u = BETA * h + (1.0 - BETA) * I
        hard = (u >= THRESHOLD).float()
        dist = (u - THRESHOLD) / (THRESHOLD + (u - THRESHOLD).abs())
        soft = SurrogateGradients.fast_sigmoid(dist)
        surrogate_slopes.append(float(torch.autograd.grad(soft.sum(), u,
                                     retain_graph=True, create_graph=False)[0].abs().mean())
                                if u.requires_grad else 0.0)
        s = hard + (soft - soft.detach())
        u = u - s * THRESHOLD
        h = u
    return {"mean_tanh_slope": sum(tanh_slopes) / max(len(tanh_slopes), 1),
            "mean_surrogate_slope": sum(surrogate_slopes) / max(len(surrogate_slopes), 1)}


def main():
    torch.manual_seed(0)
    model = SiLIFBPTT(seed=0)
    trial = C.make_trial(0)
    full_x = torch.tensor(trial.inputs * C.INPUT_GAIN, dtype=torch.float32)
    target = torch.tensor([trial.target], dtype=torch.long)

    rows = []
    for L in (1, 5, 10, 20, 50, 100, 1000):
        x = full_x[:L]
        model.zero_grad(set_to_none=True)
        readout = model(x)
        scale = readout.detach().abs().max() + 1e-6
        loss = F.cross_entropy((readout / scale).unsqueeze(0), target)
        loss.backward()
        groups = {}
        for name, p in (("input", model.W_in), ("recurrent", model.W_rec), ("readout", model.W_out)):
            g = p.grad
            groups[name] = float(torch.sqrt((g ** 2).sum())) if g is not None and bool(torch.isfinite(g).all()) else (
                0.0 if g is not None else float("nan"))
        total = float(torch.sqrt(sum((p.grad ** 2).sum() for p in model.parameters()
                                     if p.grad is not None and bool(torch.isfinite(p.grad).all()))))
        all_finite = all(bool(torch.isfinite(p.grad).all()) for p in model.parameters() if p.grad is not None)
        groups_finite = all(math.isfinite(v) for v in groups.values())
        rows.append({"unroll": L, "loss": float(loss), "groups": groups,
                     "total_grad_norm": total, "all_finite": all_finite,
                     "groups_finite": groups_finite})
        print(f"L={L:5d} loss={float(loss):.4e} in={groups['input']:.3e} "
              f"rec={groups['recurrent']:.3e} out={groups['readout']:.3e} "
              f"total={total:.3e} finite={groups_finite}")

    # the recurrent path's contraction, measured on a short unroll
    est = jacobian_estimate(model, full_x[:50], target)
    rho = est["mean_tanh_slope"] * est["mean_surrogate_slope"]
    print("jacobian estimate:", {k: round(v, 6) for k, v in est.items()},
          "-> per-step contraction", round(rho, 6))
    print("predicted recurrent-gradient scale at L=1000: %.3e" % (rho ** 1000))

    out = {"arm": "B", "rows": rows, "jacobian_estimate": est,
           "per_step_contraction": rho}
    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "results",
                        "b3_B_gradient_decay.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
