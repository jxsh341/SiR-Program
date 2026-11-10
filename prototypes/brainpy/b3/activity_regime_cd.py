"""Activity-regime records for arms C and D (the BrainPy venv).

The six quantities, measured from the MEMBRANE traces rather than by
instrumenting the arms: in BrainPy 2.8.2 a LIF registers only V as a state,
and a spike is always followed by the reset, so

  * a spike at step t is detected as V(t-1) >= V_th
  * a reset at step t is detected as V(t) < V(t-1)

which is sufficient for the firing-rate distribution, the reset fraction and
the membrane-potential distribution.

The remaining three - the response-end membrane across conditions, and the
sensitivity of the response to the context and to the stimulus - are measured
directly.

The records are written into the same file the gate reads:
prototypes/results/b3_activity_regime.json (arms A and B are written by the
project-environment script; this one adds C and D).

Runs in the ISOLATED BrainPy venv.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import contract as C

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RESULTS = os.path.join(ROOT, "prototypes", "results")
HORIZON = C.RESPONSE_WINDOW[1]


def percentile_block(values):
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return {}
    return {"mean": float(v.mean()), "sd": float(v.std()), "min": float(v.min()),
            "p25": float(np.percentile(v, 25)), "median": float(np.percentile(v, 50)),
            "p75": float(np.percentile(v, 75)), "max": float(v.max())}


def run_trial(net, trial):
    """Step the arm and record the membrane traces."""
    import jax.numpy as jnp
    x = jnp.asarray(trial.inputs * C.INPUT_GAIN, dtype=jnp.float64)
    net.init_all_states()
    hidden_v, readout_v = [], []
    for t in range(trial.inputs.shape[0]):
        net.update(x[t])
        hv = net.hidden.V.value
        rv = net.readout.V.value
        # the membranes are PER-UNIT vectors, so the full vectors are kept
        hidden_v.append(np.asarray(getattr(hv, "magnitude", hv), dtype=float))
        readout_v.append(np.asarray(getattr(rv, "magnitude", rv), dtype=float))
    return np.asarray(hidden_v), np.asarray(readout_v)


def measure(net, trials):
    """The six quantities, from the membrane traces."""
    import jax.numpy as jnp
    # V_th is a PER-UNIT vector, so the spike test broadcasts
    thr = np.asarray(getattr(net.hidden.V_th, "magnitude", net.hidden.V_th))
    rates, resets, memb = [], [], []
    rr, rr_reset, rr_memb = [], [], []
    resp_end = []
    for t in trials:
        hv, rv = run_trial(net, t)
        spikes = (hv[:-1] >= thr).astype(float)
        hidden_reset = (np.diff(hv, axis=0) < 0).any(axis=1).astype(float)
        r_spikes = (rv[:-1] >= thr).astype(float)
        r_reset = (np.diff(rv, axis=0) < 0).any(axis=1).astype(float)
        rates.append(float(spikes.mean())); resets.append(float(hidden_reset.mean()))
        memb.append(float(np.abs(hv).mean()))
        rr.append(float(r_spikes.mean())); rr_reset.append(float(r_reset.mean()))
        rr_memb.append(float(np.abs(rv).mean()))
        resp_end.append(float(np.abs(rv[C.RESPONSE_WINDOW[0]:C.RESPONSE_WINDOW[1]]).max()))
    return {"hidden_firing_rate": percentile_block(rates),
            "readout_firing_rate": percentile_block(rr),
            "hidden_reset_fraction": percentile_block(resets),
            "readout_reset_fraction": percentile_block(rr_reset),
            "hidden_membrane_abs": percentile_block(memb),
            "readout_membrane_abs": percentile_block(rr_memb),
            "response_end_membrane": percentile_block(resp_end)}


def sensitivity(net, trials, window):
    base = [float(np.abs(run_trial(net, t)[1][C.RESPONSE_WINDOW[0]:C.RESPONSE_WINDOW[1]]).max())
            for t in trials]
    rng = np.random.default_rng(0)
    a, b = window
    vals = []
    for t in trials:
        idx = rng.choice(range(a, b), size=min(5, b - a), replace=False)
        pert = C.make_trial(t.seed, split=t.split, mapping=t.mapping)
        arr = pert.inputs.copy()
        for i in idx:
            arr[i, :] += 1.0
        pert.inputs = arr
        v = float(np.abs(run_trial(net, pert)[1][C.RESPONSE_WINDOW[0]:C.RESPONSE_WINDOW[1]]).max())
        vals.append(abs(v - base[0]))
    return float(np.mean(vals))


def main():
    trials = C.build_split("train", "normal", 1)  # one trial per arm: the record is per-step statistics, not per-trial
    out = {}

    # ---------------- arm D
    from arm_d_brainpy_stdp import build_network
    NetD, _ = build_network(seed=0)
    net_d = NetD()
    rec = measure(net_d, trials)
    rec["context_sensitivity"] = sensitivity(net_d, trials, C.CONTEXT_WINDOW)
    rec["stimulus_sensitivity"] = sensitivity(net_d, trials, C.STIMULUS_WINDOW)
    rec["readout_saturated"] = bool(rec["readout_reset_fraction"]["mean"] > 0.9)
    rec["readout_input_insensitive"] = bool(rec["context_sensitivity"] == 0.0
                                            and rec["stimulus_sensitivity"] == 0.0)
    rec["non_degenerate_readout"] = bool(not rec["readout_saturated"]
                                         and not rec["readout_input_insensitive"])
    out["D"] = rec
    print("arm D:", {k: (round(v["mean"], 4) if isinstance(v, dict) else v)
                      for k, v in rec.items() if k in
                      ("hidden_firing_rate", "readout_firing_rate", "readout_reset_fraction",
                       "context_sensitivity", "stimulus_sensitivity", "non_degenerate_readout")})

    # ---------------- arm C
    from arm_c_brainpy_bptt import build
    NetC, _ = build(seed=0)
    net_c = NetC()
    rec = measure(net_c, trials)
    rec["context_sensitivity"] = sensitivity(net_c, trials, C.CONTEXT_WINDOW)
    rec["stimulus_sensitivity"] = sensitivity(net_c, trials, C.STIMULUS_WINDOW)
    rec["readout_saturated"] = bool(rec["readout_reset_fraction"]["mean"] > 0.9)
    rec["readout_input_insensitive"] = bool(rec["context_sensitivity"] == 0.0
                                            and rec["stimulus_sensitivity"] == 0.0)
    rec["non_degenerate_readout"] = bool(not rec["readout_saturated"]
                                         and not rec["readout_input_insensitive"])
    out["C"] = rec
    print("arm C:", {k: (round(v["mean"], 4) if isinstance(v, dict) else v)
                      for k, v in rec.items() if k in
                      ("hidden_firing_rate", "readout_firing_rate", "readout_reset_fraction",
                       "context_sensitivity", "stimulus_sensitivity", "non_degenerate_readout")})

    path = os.path.join(RESULTS, "b3_activity_regime.json")
    existing = json.loads(open(path, encoding="utf-8").read()) if os.path.exists(path) else {}
    existing.update(out)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(existing, fh, indent=1)
    print("records written:", sorted(existing.keys()))


if __name__ == "__main__":
    main()
