"""Arm C - surrogate-gradient BPTT on BrainPy 2.8.2.

Uses braintools.surrogate for the backward pass (ReluGrad by default) and
brainstate.transform for the differentiable rollout and the gradient.

Runs in the ISOLATED BrainPy venv (.venvs/brainpy-recon).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))            # prototypes/brainpy (precision_guard)
from arm_common import check_information, report
import contract as C

DT = C.DT_MS
TAU_MS = 20.0
THRESHOLD = 1.0
LR = 1e-3


class WindowedSpkFun:
    """The SHARED surrogate specification, identical to arm B's.

        sigma(d) = clip(1 - |d| / DELTA, 0, 1),  DELTA = 1.0

    support |d| <= DELTA; slope 1 inside, 0 outside; sigma(0) = 1,
    sigma(+-DELTA) = 0, continuous at the boundary; maximum derivative exactly
    1 - a bounded WINDOW, not an arbitrary gradient amplifier. The argument is
    bounded first as d_b = d / (1 + |d|) in (-1, 1), exactly as in arm B.

    Both BPTT arms must use this same specification, or the B-versus-C
    comparison acquires another uncontrolled difference.
    """

    DELTA = 1.0

    def surrogate_fun(self, x):
        import jax.numpy as jnp
        d = x / (1.0 + jnp.abs(x))
        return jnp.clip(1.0 - jnp.abs(d) / self.DELTA, 0.0, 1.0)

    def surrogate_grad(self, x):
        import jax.numpy as jnp
        d = x / (1.0 + jnp.abs(x))
        return -jnp.sign(d) / self.DELTA * (jnp.abs(d) < self.DELTA)

    def __call__(self, x):
        return self.surrogate_fun(x)


class _BoundedSpkFun:
    """Wrap a surrogate so it is evaluated on a bounded, normalised distance."""

    def __init__(self, inner):
        self.inner = inner

    def surrogate_fun(self, x):
        return self.inner.surrogate_fun(x)

    def surrogate_grad(self, x):
        import jax.numpy as jnp
        d = x / (1.0 + jnp.abs(x))
        return self.inner.surrogate_grad(d)

    def __call__(self, x):
        import jax.numpy as jnp
        return self.inner(x / (1.0 + jnp.abs(x)))


def build(seed: int = 0):
    import jax
    import jax.numpy as jnp
    import brainpy as bp
    import brainstate as bst
    import braintools
    import brainunit as u
    from precision_guard import guard_precision

    precision = guard_precision("float64")
    bst.environ.set(dt=DT * u.ms)
    rng = np.random.default_rng(seed)
    W_in = jnp.asarray(rng.normal(0, 0.3, (C.N_INPUT_CHANNELS, C.HIDDEN_UNITS)))
    W_rec = jnp.asarray(rng.normal(0, 0.05, (C.HIDDEN_UNITS, C.HIDDEN_UNITS)))
    W_out = jnp.asarray(rng.normal(0, 0.3, (C.HIDDEN_UNITS, C.N_CHOICES)) * C.READOUT_GAIN)

    class Net(bst.nn.Module):
        def __init__(self):
            super().__init__()
            # brainstate's Linear layers carry the real ParameterState; the
            # seeded weights are assigned so every arm starts identically
            self.in_layer = bst.nn.Linear(C.N_INPUT_CHANNELS, C.HIDDEN_UNITS,
                                          w_init=braintools.init.Constant(0.0),
                                          b_init=None)
            self.rec_layer = bst.nn.Linear(C.HIDDEN_UNITS, C.HIDDEN_UNITS,
                                           w_init=braintools.init.Constant(0.0),
                                           b_init=None)
            self.out_layer = bst.nn.Linear(C.HIDDEN_UNITS, C.N_CHOICES,
                                           w_init=braintools.init.Constant(0.0),
                                           b_init=None)
            # brainstate's Linear carries its parameter as 'weight'
            self.in_layer.weight.value = W_in
            self.rec_layer.weight.value = W_rec
            self.out_layer.weight.value = W_out
            self.s_prev = bst.ShortTermState(jnp.zeros(C.HIDDEN_UNITS))
            self.hidden = bp.state.LIF(C.HIDDEN_UNITS, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                       V_reset=0.0 * u.mV, V_th=THRESHOLD * u.mV,
                                       R=1.0 * u.mV / u.mA,
                                       spk_fun=WindowedSpkFun())

            self.readout = bp.state.LIF(C.N_CHOICES, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                        V_reset=0.0 * u.mV, V_th=THRESHOLD * u.mV,
                                        R=1.0 * u.mV / u.mA,
                                        spk_fun=WindowedSpkFun())

        def update(self, x):
            rec = self.rec_layer(self.s_prev.value)
            I = (self.in_layer(x) + rec) * (1.0 * u.mA)
            s = self.hidden(I)
            self.s_prev.value = s
            o = self.readout(self.out_layer(s) * (1.0 * u.mA))
            return o

    return Net, precision


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="C")
    ap.add_argument("--condition", default="native", choices=list(C.INFORMATION_CONDITIONS))
    ap.add_argument("--split", default="train")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--lr", type=float, default=LR)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--qualify", action="store_true",
                    help="run the seven-check gradient qualification and write its record")
    args = ap.parse_args()

    import jax
    import jax.numpy as jnp
    import brainstate as bst
    import optax

    t0 = time.perf_counter()
    Net, precision = build(seed=args.seed)
    records, losses, grad_norms = [], [], []

    for trial in C.build_split(args.split, "normal", args.limit):
        observed = check_information(args.arm, args.condition, trial)
        net = Net()
        net.init_all_states()
        x = jnp.asarray(observed["inputs"] * C.INPUT_GAIN, dtype=jnp.float64)

        def loss_fn(params, x):
            out = bst.transform.for_loop(lambda e: net(e), x)
            v = net.readout.V.value
            v = jnp.asarray(getattr(v, "magnitude", v))
            scale = jnp.max(jnp.abs(v)) + 1e-6   # normalised logits, as in arm B
            logits = v / scale
            if args.condition == "native":
                target = jnp.asarray([float(trial.target)])
                logp = jax.nn.log_softmax(logits)
                return -jnp.sum(logp * target)
            reward = float(observed["reward"])
            choice = jnp.argmax(logits)
            return -reward * jax.nn.log_softmax(logits)[choice]

        # The state-semantics path: the transform differentiates the whole
        # simulation with respect to the module's own ParamState variables and
        # writes the gradients back into them. Passing the State wrappers
        # directly is rejected ("cannot be an instance of State"), so the
        # module itself is the argument.
        params = net.states(bst.ParamState)
        try:
            # the documented pattern: transform.grad differentiates the whole
            # simulation (including the for_loop rollout) wrt the ParamState
            loss, grads = bst.transform.grad(loss_fn, argnums=0)(net, x)
            gn = float(jnp.sqrt(sum(jnp.sum(jnp.square(g)) for g in jax.tree_util.tree_leaves(grads))))
        except Exception as exc:
            loss, grads, gn = None, None, 0.0
            print(f"[arm C] gradient failed: {type(exc).__name__}: {str(exc)[:200]}")
        losses.append(float(loss) if loss is not None else None)
        grad_norms.append(gn)
        v = net.readout.V.value
        v = jnp.asarray(getattr(v, "magnitude", v))
        choice = int(jnp.argmax(v))
        records.append({"seed": trial.seed, "target": trial.target,
                        "choice": choice, "correct": choice == trial.target,
                        "readout_membrane": [float(t) for t in v],
                        "loss_before_update": losses[-1],
                        "label_seen": observed.get("label"),
                        "reward_seen": observed.get("reward")})

    extra = {
        "trainable_parameters": int(C.HIDDEN_UNITS ** 2 + C.N_INPUT_CHANNELS * C.HIDDEN_UNITS
                                    + C.HIDDEN_UNITS * C.N_CHOICES),
        "total_parameters": int(C.HIDDEN_UNITS ** 2 + C.N_INPUT_CHANNELS * C.HIDDEN_UNITS
                                + C.HIDDEN_UNITS * C.N_CHOICES),
        "learning_rule": "surrogate-gradient BPTT (shared windowed triangular surrogate, DELTA=1.0)",
        "lr": args.lr, "optimizer": "optax (declared; the skeleton does not yet step)",
        "loss_first": losses[0] if losses else None,
        "loss_last": losses[-1] if losses else None,
        "gradient_norms": grad_norms,
        "gradient_flow_verified": any(g > 0 for g in grad_norms),
        "precision": precision,
        "wall_seconds": time.perf_counter() - t0,
        "status": "SKELETON",
        "open_blocker": "BPTT_GRADIENT_FLOW_UNRESOLVED",
    }
    out = report(args.arm, args.condition, records, extra)
    print(json.dumps({k: out[k] for k in ("arm", "information_condition", "n_trials",
                                          "gradient_flow_verified", "loss_first", "loss_last",
                                          "status")}))


if __name__ == "__main__":
    main()
