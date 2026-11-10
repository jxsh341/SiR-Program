"""Arm B: the recurrent Jacobian and the LIF reset path, in the now-valid regime.

The reviewer's next investigation, in four parts:

  1. gradient transmission through the RECURRENT DYNAMICS INDEPENDENTLY OF
     THE READOUT - a loss defined on the hidden state alone, so the readout's
     LIF cannot contribute to the attenuation
  2. how much the LIF RESET contributes to the loss of membrane sensitivity -
     the same measurement with the reset removed from the dynamics (a
     DIAGNOSTIC ABLATION; the arm itself is unchanged)
  3. whether the CONTEXT REPRESENTATION SURVIVES IN THE FORWARD STATE even
     where its gradient has disappeared - perturb the context cue and measure
     the effect on the hidden state at the response end, separately from the
     effect on the readout
  4. only then is a modification to the BPTT implementation worth evaluating

The surrogate slope is NOT changed.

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


def temporal_profile(loss_fn, net, inputs, target):
    x = torch.tensor(inputs, dtype=torch.float32, requires_grad=True)
    net.zero_grad(set_to_none=True)
    loss = loss_fn(net, x, target)
    loss.backward()
    g = x.grad
    prof = {}
    for d in (0, 100, 300, 400, 600, 899):
        step = min(max(HORIZON - 1 - d, 0), HORIZON - 1)
        prof[d] = float(g[step].abs().mean())
    ctx = float(g[:C.CONTEXT_WINDOW[1]].abs().mean())
    return prof, ctx, float(loss)


def main():
    torch.manual_seed(0)
    net = SiLIFBPTT(seed=0)
    trial = C.make_trial(0)
    raw = trial.inputs * C.INPUT_GAIN
    target = torch.tensor([trial.target], dtype=torch.long)
    results = {}

    def readout_loss(model, x, target):
        out = model(x, horizon=HORIZON)
        scale = out.detach().abs().max() + 1e-6
        return F.cross_entropy((out / scale).unsqueeze(0), target.unsqueeze(0))

    def hidden_loss(model, x, target):
        """A loss on the HIDDEN STATE alone: the readout cannot contribute."""
        out, rows = model(x, horizon=HORIZON, trace=True)
        h = rows[-1]["hidden_state"]
        target_h = torch.zeros_like(h)
        target_h[0] = 1.0
        return F.mse_loss(h, target_h)

    for reset_label, no_reset in (("with_reset", False), ("no_reset_ablation", True)):
        for loss_label, loss_fn in (("readout_loss", readout_loss),
                                    ("hidden_state_loss", hidden_loss)):
            def wrapped(model, x, target, _fn=loss_fn, _nr=no_reset):
                if _fn is hidden_loss:
                    out, rows = model(x, horizon=HORIZON, trace=True, no_reset=_nr)
                    h = rows[-1]["hidden_state"]
                    tgt = torch.zeros_like(h); tgt[0] = 1.0
                    return F.mse_loss(h, tgt)
                out = model(x, horizon=HORIZON, no_reset=_nr)
                scale = out.detach().abs().max() + 1e-6
                return F.cross_entropy((out / scale).unsqueeze(0), target.unsqueeze(0))
            try:
                prof, ctx, loss = temporal_profile(wrapped, net, raw, target)
            except Exception as exc:
                # without the reset the readout membrane diverges, so the
                # readout loss is undefined in that ablation
                results[f"{loss_label}/{reset_label}"] = {"error": f"{type(exc).__name__}: {str(exc)[:120]}"}
                print(f"{loss_label}/{reset_label:22s} UNDEFINED ({type(exc).__name__})")
                continue
            key = f"{loss_label}/{reset_label}"
            results[key] = {"temporal_profile": prof, "context_window_grad": ctx,
                            "loss": loss}
            print(f"{key:34s} ctx={ctx:.3e} " +
                  " ".join(f"d{d}={v:.3e}" for d, v in sorted(prof.items())))

    # ---------- 3: forward context retention, independent of the gradient
    def final_states(inputs_arr, no_reset=False):
        with torch.no_grad():
            out, rows = net(torch.tensor(inputs_arr, dtype=torch.float32),
                            horizon=HORIZON, trace=True, no_reset=no_reset)
        return out.numpy(), rows[-1]["hidden_state"].numpy(), rows[-1]["readout_state"].numpy()

    base_out, base_h, base_v = final_states(raw)
    rng = np.random.default_rng(0)
    ctx_dh, ctx_dv = [], []
    for i in rng.choice(range(*C.CONTEXT_WINDOW), size=10, replace=False):
        pert = raw.copy()
        pert[i, :] += 50.0
        o, h, v = final_states(pert)
        ctx_dh.append(float(np.abs(h - base_h).max()))
        ctx_dv.append(float(np.abs(v - base_v).max()))
    stim_dh, stim_dv = [], []
    for i in rng.choice(range(*C.STIMULUS_WINDOW), size=10, replace=False):
        pert = raw.copy()
        pert[i, :] += 50.0
        o, h, v = final_states(pert)
        stim_dh.append(float(np.abs(h - base_h).max()))
        stim_dv.append(float(np.abs(v - base_v).max()))

    forward = {
        "context_perturbation": {"hidden_state_change": float(np.mean(ctx_dh)),
                                 "readout_state_change": float(np.mean(ctx_dv))},
        "stimulus_perturbation": {"hidden_state_change": float(np.mean(stim_dh)),
                                  "readout_state_change": float(np.mean(stim_dv))},
    }
    results["forward_context_retention"] = forward
    print("forward retention (context perturbation):",
          {k: f"{v:.3e}" for k, v in forward["context_perturbation"].items()})
    print("forward retention (stimulus perturbation):",
          {k: f"{v:.3e}" for k, v in forward["stimulus_perturbation"].items()})

    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "results",
                        "b3_B_jacobian_reset.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1)


if __name__ == "__main__":
    main()
