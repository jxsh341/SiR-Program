"""Arm B: the narrowly scoped reset-gradient investigation.

The reviewer's requirements, in order:

  1. the exact mathematical derivative assigned to the spike/reset operation
  2. whether it preserves useful gradients across repeated firing and reset
     events
  3. whether the forward LIF behaviour remains unchanged
  4. whether gradients remain finite and stable across the full 900-step
     sequence
  5. whether context-window gradients become meaningfully larger without
     creating unstable or misleading gradient paths

Tested first in a SMALL RECURRENT MODEL, then in the complete task. The
current surrogate is RETAINED AS THE BASELINE, not replaced.

THE CANDIDATE (mathematically specified)

  forward (both modes, bit-identical):
      u_{t+1} = beta*u_t + (1-beta)*I_t - THRESHOLD * s_t
      s_t     = 1[u_t >= THRESHOLD] + (sigma(d_b) - stopgrad(sigma(d_b)))
      d_b     = (u_t - THRESHOLD) / (THRESHOLD + |u_t - THRESHOLD|)

  baseline backward:  d u_{t+1} / d u_t = 1 - THRESHOLD * sigma'(d_b)
  candidate backward: d u_{t+1} / d u_t = 1        (the reset is a CONSTANT)

  The spike's surrogate is NOT abandoned: the spike still enters the loss
  through the readout drive s_t @ W_out, where its surrogate derivative
  applies. What changes is that the membrane's dependence on the input
  current no longer passes through the spike gate - the path that the
  no-reset ablation showed to survive.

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


def measure(net, inputs, target, reset_detach, hidden_only=False):
    x = torch.tensor(inputs, dtype=torch.float32, requires_grad=True)
    net.zero_grad(set_to_none=True)
    out, rows = net(x, horizon=HORIZON, trace=True, reset_detach=reset_detach)
    if hidden_only:
        h = rows[-1]["hidden_state"]
        tgt = torch.zeros_like(h); tgt[0] = 1.0
        loss = F.mse_loss(h, tgt)
    else:
        scale = out.detach().abs().max() + 1e-6
        logits = (out / scale).unsqueeze(0)
        loss = F.nll_loss(F.log_softmax(logits, dim=-1),
                          torch.tensor([int(target)], dtype=torch.long))
    loss.backward()
    g = x.grad
    finite = all(bool(torch.isfinite(p.grad).all()) for p in net.parameters() if p.grad is not None)
    n = g.shape[0]
    distances = [d for d in (0, 10, 50, 100, 300, 400, 600, 899) if d < n]
    prof = {d: float(g[min(max(n - 1 - d, 0), n - 1)].abs().mean()) for d in distances}
    ctx = float(g[:min(C.CONTEXT_WINDOW[1], n)].abs().mean())
    groups = {}
    for name, p in (("input", net.W_in), ("recurrent", net.W_rec), ("readout", net.W_out)):
        groups[name] = float(torch.sqrt((p.grad ** 2).sum())) if p.grad is not None else float("nan")
    return {"loss": float(loss), "context_grad": ctx, "profile": prof,
            "groups": groups, "finite": finite}


def forward_signature(net, inputs, reset_detach):
    """The forward behaviour that must remain bit-identical."""
    with torch.no_grad():
        out, rows = net(torch.tensor(inputs, dtype=torch.float32),
                        horizon=HORIZON, trace=True, reset_detach=reset_detach)
    spikes = torch.cat([r["hidden_spikes"].reshape(-1) for r in rows])
    return {"readout_membrane": [float(v) for v in out],
            "hidden_spike_sum": float(spikes.sum()),
            "hidden_spike_hash": float((spikes * torch.arange(1, spikes.numel() + 1)).sum()),
            "readout_state_hash": float(sum(float((r["readout_state"] *
                    torch.arange(1, r["readout_state"].numel() + 1)).sum()) for r in rows))}


def main():
    results = {}
    torch.manual_seed(0)
    trial = C.make_trial(0)
    raw = trial.inputs * C.INPUT_GAIN
    target = int(trial.target)

    # ---------------- 1: the small recurrent model first
    small = SiLIFBPTT(n_in=C.N_INPUT_CHANNELS, n_hidden=8, n_out=C.N_CHOICES, seed=0)
    small_inputs = raw[:200] * 1.0
    small_target = target
    sm = {}
    for label, detach in (("baseline", False), ("candidate", True)):
        m = measure(small, small_inputs, small_target, detach)
        sm[label] = m
        print(f"small/{label:9s} ctx={m['context_grad']:.3e} finite={m['finite']} " +
              " ".join(f"d{d}={v:.2e}" for d, v in sorted(m['profile'].items())))
    a = forward_signature(small, small_inputs, False)
    b = forward_signature(small, small_inputs, True)
    sm["forward_identical"] = (a == b)
    print("small: forward identical between baseline and candidate:", a == b)
    results["small_recurrent_model"] = sm

    # ---------------- 2: the complete task
    net = SiLIFBPTT(seed=0)
    full = {}
    for label, detach in (("baseline", False), ("candidate", True)):
        m = measure(net, raw, target, detach)
        mh = measure(net, raw, target, detach, hidden_only=True)
        full[label] = {"readout_loss": m, "hidden_loss": mh}
        print(f"full/{label:9s} readout: ctx={m['context_grad']:.3e} finite={m['finite']} " +
              " ".join(f"d{d}={v:.2e}" for d, v in sorted(m['profile'].items())))
        print(f"full/{label:9s} hidden : ctx={mh['context_grad']:.3e} finite={mh['finite']} " +
              " ".join(f"d{d}={v:.2e}" for d, v in sorted(mh['profile'].items())))
    a = forward_signature(net, raw, False)
    b = forward_signature(net, raw, True)
    full["forward_identical"] = (a == b)
    print("full: forward identical between baseline and candidate:", a == b)
    results["full_task"] = full

    # ---------------- 5: is the candidate gradient MISLEADING? a short training run
    def train(detach, steps=60, lr=1e-5):
        torch.manual_seed(0)
        n = SiLIFBPTT(seed=0)
        opt = torch.optim.Adam(n.parameters(), lr=lr)
        losses = []
        for t in range(steps):
            tr = C.make_trial(t % 50)
            x = torch.tensor(tr.inputs * C.INPUT_GAIN, dtype=torch.float32)
            out = n(x, horizon=HORIZON, reset_detach=detach)
            scale = out.detach().abs().max() + 1e-6
            logits = (out / scale).unsqueeze(0)
            loss = F.nll_loss(F.log_softmax(logits, dim=-1),
                              torch.tensor([int(tr.target)], dtype=torch.long))
            opt.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(n.parameters(), 1.0)
            opt.step()
            losses.append(float(loss))
        return losses
    runs = {}
    for lr in (1e-5, 1e-4):
        for label, detach in (("baseline", False), ("candidate", True)):
            losses = train(detach, steps=60, lr=lr)
            key = f"{label}_lr{lr}"
            runs[key] = {"first": losses[0], "last": losses[-1],
                         "mean_first10": float(np.mean(losses[:10])),
                         "mean_last10": float(np.mean(losses[-10:])),
                         "losses_head_tail": losses[:3] + losses[-3:]}
            print(f"training {key:20s} first={losses[0]:.4f} last={losses[-1]:.4f} "
                  f"mean_first10={np.mean(losses[:10]):.4f} mean_last10={np.mean(losses[-10:]):.4f} "
                  f"improved={np.mean(losses[-10:]) < np.mean(losses[:10])}")
    results["training_run"] = runs

    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "results",
                        "b3_B_reset_gradient.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1)


if __name__ == "__main__":
    main()
