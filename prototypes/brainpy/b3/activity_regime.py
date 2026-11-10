"""Activity-regime qualification.

A PERMANENT B3 VALIDATION RULE:

    No gradient-transmission result is interpreted as evidence of temporal
    credit assignment unless the arm first demonstrates a non-saturated,
    input-sensitive behavioural readout.

A gradient qualification can pass while the model's behavioural output is
degenerate, so the activity regime is a PREREQUISITE, not a report section.

The six measurements the reviewer specified:
  1. hidden-layer firing-rate distribution
  2. readout firing-rate distribution
  3. fraction of timesteps with a membrane reset (a spike)
  4. membrane-potential distribution
  5. response-end membrane variance across task conditions
  6. sensitivity of the response to the context and to the stimulus

Runs in the PROJECT environment (torch) for arms A and B. Arms C and D use the
same record schema from the BrainPy venv.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))

import contract as C


def percentiles(values):
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return {}
    return {"mean": float(v.mean()), "sd": float(v.std()), "min": float(v.min()),
            "p25": float(np.percentile(v, 25)), "median": float(np.percentile(v, 50)),
            "p75": float(np.percentile(v, 75)), "max": float(v.max())}


def regime_from_trace(trace_rows, n_out, response_membranes, context_sensitivity,
                      stimulus_sensitivity):
    """Build the record from a per-step trace."""
    hidden_rates, readout_rates = [], []
    hidden_reset, readout_reset = [], []
    hidden_membranes, readout_membranes = [], []
    for r in trace_rows:
        hs = r["hidden_spikes"].numpy()
        rs = r["readout_spikes"].numpy()
        hidden_rates.append(float(hs.mean()))
        readout_rates.append(float(rs.mean()))
        hidden_reset.append(float((hs > 0).mean()))
        readout_reset.append(float((rs > 0).mean()))
        hidden_membranes.append(float(r["hidden_membrane"].abs().mean()))
        readout_membranes.append(float(r["readout_membrane"].abs().mean()))
    rec = {
        "hidden_firing_rate": percentiles(hidden_rates),
        "readout_firing_rate": percentiles(readout_rates),
        "hidden_reset_fraction": percentiles(hidden_reset),
        "readout_reset_fraction": percentiles(readout_reset),
        "hidden_membrane_abs": percentiles(hidden_membranes),
        "readout_membrane_abs": percentiles(readout_membranes),
        "response_end_membrane": percentiles([float(np.max(np.abs(np.asarray(m))))
                                              for m in response_membranes]),
        "context_sensitivity": context_sensitivity,
        "stimulus_sensitivity": stimulus_sensitivity,
    }
    # the verdict: a non-saturated, input-sensitive readout
    saturated = (rec["readout_reset_fraction"]["mean"] > 0.9
                 or rec["readout_firing_rate"]["mean"] > 0.9)
    insensitive = (context_sensitivity == 0.0 and stimulus_sensitivity == 0.0)
    rec["readout_saturated"] = bool(saturated)
    rec["readout_input_insensitive"] = bool(insensitive)
    rec["non_degenerate_readout"] = bool(not saturated and not insensitive)
    return rec


def measure_arm(arm, trials, trace_fn, perturb_fn):
    """trace_fn(inputs) -> trace rows; perturb_fn(inputs, window) -> response change"""
    rows, resp_end = [], []
    ctx_sens, stim_sens = [], []
    for trial in trials:
        tr = trace_fn(trial.inputs)
        rows.extend(tr)
        resp_end.append(tr[-1]["readout_membrane"].numpy())
        ctx_sens.append(perturb_fn(trial.inputs, C.CONTEXT_WINDOW))
        stim_sens.append(perturb_fn(trial.inputs, C.STIMULUS_WINDOW))
    return regime_from_trace(rows, C.N_CHOICES, resp_end,
                              float(np.mean(ctx_sens)), float(np.mean(stim_sens)))


def main():
    from arm_a_torch_icarus_local import SiLIFNetwork
    from arm_b_torch_bptt import SiLIFBPTT

    trials = C.build_split("train", "normal", 3)
    out = {}

    # ---------------- arm A
    net_a = SiLIFNetwork(seed=0)

    def trace_a(inputs):
        return net_a.run_trial(inputs, trace=True)[3]

    def perturb_a(inputs, window):
        base = net_a.run_trial(inputs)[2].numpy()   # the readout membrane
        a, b = window
        rng = np.random.default_rng(0)
        vals = []
        for i in rng.choice(range(a, b), size=min(8, b - a), replace=False):
            pert = inputs.copy()
            pert[i, :] += 1.0
            vals.append(float(np.abs(net_a.run_trial(pert)[2].numpy() - base).max()))
        return float(np.mean(vals))

    out["A"] = measure_arm("A", trials, trace_a, perturb_a)

    # ---------------- arm B
    net_b = SiLIFBPTT(seed=0)

    def trace_b(inputs):
        x = torch.tensor(inputs * C.INPUT_GAIN, dtype=torch.float32)
        with torch.no_grad():
            _, rows = net_b(x, horizon=C.RESPONSE_WINDOW[1], trace=True)
        return [{"hidden_spikes": r["hidden_spikes"], "hidden_membrane": r["hidden_state"],
                 "readout_spikes": r["readout_spikes"], "readout_membrane": r["readout_state"]}
                for r in rows]

    def perturb_b(inputs, window):
        base_x = torch.tensor(inputs * C.INPUT_GAIN, dtype=torch.float32)
        with torch.no_grad():
            base = net_b(base_x, horizon=C.RESPONSE_WINDOW[1]).numpy()
        a, b = window
        rng = np.random.default_rng(0)
        vals = []
        for i in rng.choice(range(a, b), size=min(8, b - a), replace=False):
            pert = inputs.copy()
            pert[i, :] += 1.0
            with torch.no_grad():
                r = net_b(torch.tensor(pert * C.INPUT_GAIN, dtype=torch.float32),
                          horizon=C.RESPONSE_WINDOW[1]).numpy()
            vals.append(float(np.abs(r - base).max()))
        return float(np.mean(vals))

    out["B"] = measure_arm("B", trials, trace_b, perturb_b)

    for arm, rec in out.items():
        print(f"=== arm {arm} ===")
        print("  hidden firing rate   :", {k: round(v, 4) for k, v in rec["hidden_firing_rate"].items()})
        print("  readout firing rate  :", {k: round(v, 4) for k, v in rec["readout_firing_rate"].items()})
        print("  readout reset frac   :", round(rec["readout_reset_fraction"]["mean"], 4))
        print("  response-end membrane:", {k: round(v, 4) for k, v in rec["response_end_membrane"].items()})
        print("  context sensitivity  :", rec["context_sensitivity"])
        print("  stimulus sensitivity :", rec["stimulus_sensitivity"])
        print("  NON-DEGENERATE READOUT:", rec["non_degenerate_readout"])

    path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "results", "b3_activity_regime.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
