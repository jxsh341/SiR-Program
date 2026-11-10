"""Arm B: the remedy validated against a gradient profile across horizons.

For each horizon (the number of steps over which the gradient is propagated)
this measures
  - the per-group gradient norm (input / recurrent / readout)
  - the per-step gradient reaching the INPUTS, aggregated by the task's
    windows, which is the explicit evidence that the gradient reaches the
    CONTEXT-ENCODING portion of the sequence and not merely the readout.

Runs in the PROJECT environment (torch).
"""
from __future__ import annotations

import json
import os
import sys

import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))

import contract as C
from arm_b_torch_bptt import SiLIFBPTT

HORIZONS = (100, 300, 500, 700, 900, 1000)
WINDOWS = {"context": C.CONTEXT_WINDOW, "delay": C.DELAY_WINDOW,
           "stimulus": C.STIMULUS_WINDOW, "response": C.RESPONSE_WINDOW}


def main():
    torch.manual_seed(0)
    model = SiLIFBPTT(seed=0)
    trial = C.make_trial(0)
    target = torch.tensor([trial.target], dtype=torch.long)
    rows = []
    for H in HORIZONS:
        x = torch.tensor(trial.inputs * C.INPUT_GAIN, dtype=torch.float32,
                         requires_grad=True)
        model.zero_grad(set_to_none=True)
        readout = model(x, horizon=H)
        scale = readout.detach().abs().max() + 1e-6
        loss = F.cross_entropy((readout / scale).unsqueeze(0), target)
        loss.backward()
        groups = {}
        for name, p in (("input", model.W_in), ("recurrent", model.W_rec), ("readout", model.W_out)):
            g = p.grad
            groups[name] = float(torch.sqrt((g ** 2).sum())) if g is not None else float("nan")
        finite = all(bool(torch.isfinite(p.grad).all()) for p in model.parameters() if p.grad is not None)
        # the per-window input gradient: does the learning signal reach the
        # context-encoding steps?
        per_window = {}
        if x.grad is not None:
            gn = x.grad.abs().mean(dim=1)
            for wname, (a, b) in WINDOWS.items():
                seg = gn[a:min(b, H)]
                per_window[wname] = float(seg.mean()) if seg.numel() else 0.0
        rows.append({"horizon": H, "loss": float(loss), "groups": groups,
                     "finite": finite, "input_grad_by_window": per_window})
        print(f"H={H:5d} loss={float(loss):.4e} in={groups['input']:.3e} rec={groups['recurrent']:.3e} "
              f"out={groups['readout']:.3e} finite={finite} windows=" +
              " ".join(f"{k}={v:.3e}" for k, v in per_window.items()))

    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "results",
                        "b3_B_horizon_profile.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"arm": "B", "rows": rows, "surrogate": "windowed_triangular_Delta1.0",
                   "dt_ms": C.DT_MS,
                   "context_dependency_steps": C.RESPONSE_WINDOW[1] - C.CONTEXT_WINDOW[0]}, fh, indent=1)


if __name__ == "__main__":
    main()
