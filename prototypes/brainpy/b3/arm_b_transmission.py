"""Arm B: context-to-response gradient transmission.

The next milestone, as specified: locate WHERE the context gradient is
attenuated, rather than measuring general gradient health. Three measurements:

  1. layer-wise gradient transmission - gradients at the context input, after
     the input projection, through the recurrent state, and at the readout
  2. the temporal Jacobian profile - gradient magnitude as a function of
     distance from the response, not just at a few total unroll lengths
  3. context-state sensitivity - perturb the context window while holding the
     later inputs fixed, and measure the effect on the response membrane

The surrogate is NOT changed here: its maximum slope stays at 1, so the
attenuation is attributable to the recurrent path rather than to the
surrogate.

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

STAGES = ("input", "after_input_projection", "hidden_state", "readout_state")
WINDOWS = {"context": C.CONTEXT_WINDOW, "delay": C.DELAY_WINDOW,
           "stimulus": C.STIMULUS_WINDOW, "response": C.RESPONSE_WINDOW}


def per_window_profile(rows, stage, horizon):
    """mean |grad| of a traced stage, per task window"""
    out = {}
    for wname, (a, b) in WINDOWS.items():
        vals = []
        for r in rows:
            if r["step"] >= min(b, horizon):
                continue
            g = r[stage].grad
            if g is None:
                continue
            vals.append(float(g.abs().mean()))
        out[wname] = sum(vals) / len(vals) if vals else 0.0
    return out


def main():
    torch.manual_seed(0)
    model = SiLIFBPTT(seed=0)
    trial = C.make_trial(0)
    horizon = C.RESPONSE_WINDOW[1]
    target = torch.tensor([trial.target], dtype=torch.long)

    # ---------- 1 and 2: layer-wise transmission and the temporal profile
    x = torch.tensor(trial.inputs * C.INPUT_GAIN, dtype=torch.float32, requires_grad=True)
    model.zero_grad(set_to_none=True)
    readout, rows = model(x, horizon=horizon, trace=True)
    scale = readout.detach().abs().max() + 1e-6
    loss = F.cross_entropy((readout / scale).unsqueeze(0), target)
    loss.backward()

    transmission = {}
    for stage in STAGES:
        prof = per_window_profile(rows, stage, horizon)
        transmission[stage] = prof
        print(f"stage {stage:24s} " + " ".join(f"{k}={v:.3e}" for k, v in prof.items()))

    # the temporal Jacobian profile: |dL/dx| against distance from the response
    temporal = []
    g = x.grad
    for step in range(horizon):
        distance = horizon - 1 - step
        temporal.append({"distance": distance, "step": step,
                         "grad": float(g[step].abs().mean())})
    temporal.sort(key=lambda r: r["distance"])
    sampled = [r for r in temporal if r["distance"] in
               (0, 10, 50, 100, 200, 300, 400, 600, 800, 899)]
    print("temporal profile (distance from response -> |dL/dx|):")
    for r in sampled:
        print(f"   d={r['distance']:4d}  {r['grad']:.3e}")

    # ---------- 3: context-state sensitivity
    def response_membrane(inp):
        """The end-of-horizon readout membrane AND the accumulated readout
        drive over the response window.

        The end-of-horizon membrane alone is degenerate here: the readout
        spikes almost every step, so its membrane is repeatedly reset and its
        final value can be input-independent. The accumulated drive over the
        response window is the input-dependent quantity the behaviour depends
        on, so both are measured."""
        with torch.no_grad():
            out, rows = model(torch.tensor(inp, dtype=torch.float32),
                              horizon=horizon, trace=True)
            drive = torch.zeros(model.n_out)
            for r in rows:
                if C.RESPONSE_WINDOW[0] <= r["step"] < C.RESPONSE_WINDOW[1]:
                    drive = drive + r["readout_state"]
        return out.detach().numpy(), drive.detach().numpy()

    base = trial.inputs * C.INPUT_GAIN
    base_resp, base_drive = response_membrane(base)
    eps = 1.0
    rng = torch.Generator().manual_seed(0)

    def sensitivity(window, n=20):
        a, b = window
        idx = torch.randperm(b - a, generator=rng)[:n] + a
        vals = []
        for i in idx.tolist():
            pert = base.copy()
            pert[i, :] = pert[i, :] + eps
            resp, drive = response_membrane(pert)
            vals.append(max(float(abs(resp - base_resp).max()),
                            float(abs(drive - base_drive).max())))
        return {"n": len(vals), "mean_abs_response_change": sum(vals) / len(vals),
                "max_abs_response_change": max(vals),
                "base_drive_norm": float(abs(base_drive).max())}

    sens = {w: sensitivity(WINDOWS[w]) for w in ("context", "stimulus", "response")}
    print("context-state sensitivity (|change in response membrane| per perturbed step):")
    for w, v in sens.items():
        print(f"   {w:9s} mean={v['mean_abs_response_change']:.3e} max={v['max_abs_response_change']:.3e}")

    out = {"arm": "B", "surrogate": "windowed_triangular_Delta1.0",
           "horizon": horizon, "loss": float(loss),
           "layerwise_transmission": transmission,
           "temporal_profile": sampled,
           "context_sensitivity": sens}
    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "results",
                        "b3_B_transmission.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
