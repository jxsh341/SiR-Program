"""Arm D - STDP-family local plasticity on BrainPy (skeleton).

D is an STDP-family comparator, NOT an implementation of Icarus. The
differences are recorded: pairwise spike-triggered updates with decaying
pre/post traces, applied on the event, with no separate eligibility state -
against arm A's explicit exponential eligibility trace applied at the end of
the step.

Runs in the ISOLATED BrainPy venv (.venvs/brainpy-recon).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm_common import check_information, report
import contract as C

DT = C.DT_MS
TAU_MS = 20.0
THRESHOLD = 1.0
ETA_PLUS = 1e-4
ETA_MINUS = 1e-4
TRACE_DECAY = 0.9


def build_network(n_hidden=C.HIDDEN_UNITS, n_out=C.N_CHOICES, seed=0):
    import jax
    import jax.numpy as jnp
    import brainpy as bp
    import brainstate as bst
    import brainunit as u
    from precision_guard import guard_precision

    precision = guard_precision("float64")
    bst.environ.set(dt=DT * u.ms)
    rng = np.random.default_rng(seed)
    W_in = jnp.asarray(rng.normal(0, 0.3, (C.N_INPUT_CHANNELS, n_hidden)))
    W_out = jnp.asarray(rng.normal(0, 0.3, (n_hidden, n_out)) * C.READOUT_GAIN)

    class Net(bst.nn.Module):
        def __init__(self):
            super().__init__()
            self.W_in = W_in
            self.W_out = W_out
            self.hidden = bp.state.LIF(n_hidden, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                       V_reset=0.0 * u.mV, V_th=THRESHOLD * u.mV,
                                       R=1.0 * u.mV / u.mA)
            self.readout = bp.state.LIF(n_out, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                        V_reset=0.0 * u.mV, V_th=THRESHOLD * u.mV,
                                        R=1.0 * u.mV / u.mA)
            self.pre_trace = bst.ShortTermState(jnp.zeros(n_hidden))
            self.post_trace = bst.ShortTermState(jnp.zeros(n_hidden))
            self.W_rec = jnp.asarray(rng.normal(0, 0.05, (n_hidden, n_hidden)))
            self.dW = jnp.zeros((n_hidden, n_hidden))

        def update(self, x):
            # the current must carry a unit: the LIF's R is in mV/mA
            I = (x @ self.W_in) * (1.0 * u.mA)
            s = self.hidden(I)
            # STDP-family: pairwise update with decaying pre/post traces
            pre = self.pre_trace.value
            self.dW = self.dW + ETA_PLUS * jnp.outer(s, pre) - ETA_MINUS * jnp.outer(pre, self.post_trace.value)
            self.pre_trace.value = TRACE_DECAY * pre + s
            self.post_trace.value = TRACE_DECAY * self.post_trace.value + s
            o = self.readout((s @ self.W_out) * (1.0 * u.mA))
            return o

    return Net, precision


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="D")
    ap.add_argument("--condition", default="native", choices=list(C.INFORMATION_CONDITIONS))
    ap.add_argument("--split", default="train")
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    t0 = time.perf_counter()
    Net, precision = build_network(seed=args.seed)
    import jax
    import jax.numpy as jnp
    import brainstate as bst

    records = []
    for trial in C.build_split(args.split, "normal", args.limit):
        observed = check_information(args.arm, args.condition, trial)
        net = Net()
        net.init_all_states()
        x = jnp.asarray(observed["inputs"] * C.INPUT_GAIN, dtype=jnp.float64)
        out = bst.transform.for_loop(lambda e: net(e), x)
        counts = jnp.asarray(getattr(out, "magnitude", out)).sum(axis=0)
        v_raw = net.readout.V.value if hasattr(net.readout.V, "value") else net.readout.V
        readout_v = jnp.asarray(getattr(v_raw, "magnitude", v_raw))
        choice = int(jnp.argmax(readout_v))
        reward = observed.get("reward")
        records.append({"seed": trial.seed, "target": trial.target,
                        "choice": choice, "correct": choice == trial.target,
                        "readout_counts": [float(v) for v in counts],
                        "readout_membrane": [float(v) for v in readout_v],
                        "reward_seen": reward, "label_seen": observed.get("label")})
    extra = {
        "trainable_parameters": int(Net().dW.size) if False else int(C.HIDDEN_UNITS ** 2),
        "total_parameters": int(C.HIDDEN_UNITS ** 2),
        "learning_rule": "STDP-family (pairwise, decaying traces, no eligibility state)",
        "eta_plus": ETA_PLUS, "eta_minus": ETA_MINUS, "trace_decay": TRACE_DECAY,
        "precision": precision,
        "wall_seconds": time.perf_counter() - t0,
        "status": "SKELETON",
    }
    out = report(args.arm, args.condition, records, extra)
    print(json.dumps({k: out[k] for k in ("arm", "information_condition", "n_trials",
                                          "wall_seconds", "status")}))
    print(json.dumps(out["records"][:2]))


if __name__ == "__main__":
    main()
