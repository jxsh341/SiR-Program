"""MINIMAL BrainPy/brainstate gradient reproducer.

Exactly what the reviewer asked for, before touching the full 1,000-step
network: one trainable input projection, one recurrent parameter, one
trainable readout, a short unrolled sequence and a scalar loss - then the
gradients are verified against the module's actual ParameterState variables,
including a finite-difference check.

The API that works (from brainstate/transform/_grad_grad.py and the package's
own tests):

    grads, loss = brainstate.transform.grad(
        loss_fn,                       # takes NO positional arguments
        grad_states=[state_a, ...],    # the State variables to differentiate
        return_value=True)()           # the transform is called with no args

Runs in the ISOLATED BrainPy venv.
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

N_IN, N_HID, N_OUT = 4, 8, 2
N_STEPS = 20
TAU_MS = 20.0
THRESHOLD = 1.0


class WindowedSpkFun:
    """The SHARED surrogate specification, identical to arm B's."""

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


def main() -> None:
    import jax
    import jax.numpy as jnp
    import brainpy as bp
    import brainstate as bst
    import braintools
    import brainunit as u
    from precision_guard import guard_precision

    precision = guard_precision("float64")
    bst.environ.set(dt=1.0 * u.ms)
    rng = np.random.default_rng(0)
    W_in = jnp.asarray(rng.normal(0, 0.3, (N_IN, N_HID)))
    W_rec = jnp.asarray(rng.normal(0, 0.05, (N_HID, N_HID)))
    W_out = jnp.asarray(rng.normal(0, 0.3, (N_HID, N_OUT)))
    X = jnp.asarray(rng.normal(0, 1.0, (N_STEPS, N_IN)) * 5.0)

    class Net(bst.nn.Module):
        def __init__(self):
            super().__init__()
            self.in_layer = bst.nn.Linear(N_IN, N_HID, w_init=braintools.init.Constant(0.0), b_init=None)
            self.rec_layer = bst.nn.Linear(N_HID, N_HID, w_init=braintools.init.Constant(0.0), b_init=None)
            self.out_layer = bst.nn.Linear(N_HID, N_OUT, w_init=braintools.init.Constant(0.0), b_init=None)
            # the Linear layers initialise their own weights; the seeded values
            # are assigned AFTER init_all_states, because assigning to an
            # uninitialised State leaves 'weight' in a state-tree shape and the
            # next Linear call then tries to index it with the string 'weight'
            self.hidden = bp.state.LIF(N_HID, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                       V_reset=0.0 * u.mV, V_th=THRESHOLD * u.mV,
                                       R=1.0 * u.mV / u.mA,
                                       spk_fun=WindowedSpkFun())
            self.readout = bp.state.LIF(N_OUT, tau=TAU_MS * u.ms, V_rest=0.0 * u.mV,
                                        V_reset=0.0 * u.mV, V_th=THRESHOLD * u.mV,
                                        R=1.0 * u.mV / u.mA,
                                        spk_fun=WindowedSpkFun())
            self.s_prev = bst.ShortTermState(jnp.zeros(N_HID))

        def update(self, x):
            # the recurrent carry must reach the Linear as a TENSOR: reading a
            # ShortTermState can yield a nested state structure, and the Linear
            # then tries to index it with the string 'weight'
            carry = self.s_prev.value
            if not hasattr(carry, "shape"):
                carry = jnp.asarray(carry)
            rec = self.rec_layer(carry)
            I = (self.in_layer(x) + rec) * (1.0 * u.mA)
            s = self.hidden(I)
            self.s_prev.value = s
            o = self.readout(self.out_layer(s) * (1.0 * u.mA))
            return o

    net = Net()
    net.init_all_states()
    # A ParamState's .value is a DICT keyed by {'weight', 'bias'}: assigning a
    # tensor to it replaces the dict, and the Linear's forward then indexes
    # the state tree with the string 'weight' - the exact error seen. The
    # correct assignment writes the dict ENTRY, leaving brainstate's state
    # semantics intact.
    net.in_layer.weight.value["weight"] = W_in
    net.rec_layer.weight.value["weight"] = W_rec
    net.out_layer.weight.value["weight"] = W_out

    def loss_fn():
        bst.transform.for_loop(lambda x: net(x), X)
        v = net.readout.V.value
        v = jnp.asarray(getattr(v, "magnitude", v))
        return jnp.sum(v ** 2) + jnp.mean(net.out_layer.weight.value['weight'] ** 2)

    states = [net.in_layer.weight, net.rec_layer.weight, net.out_layer.weight]
    grads, loss = bst.transform.grad(loss_fn, grad_states=states, return_value=True)()

    print("loss:", float(loss))
    names = ["input", "recurrent", "readout"]
    norms = {}
    for name, g in zip(names, grads):
        # each ParamState's gradient is a dict keyed like its value
        if hasattr(g, "keys"):
            g = g["weight"]
        g = jnp.asarray(getattr(g, "magnitude", g))
        n = float(jnp.linalg.norm(g))
        finite = bool(jnp.all(jnp.isfinite(g)))
        norms[name] = n
        print(f"grad[{name}]: norm={n:.6g} finite={finite} shape={g.shape}")

    # ---- finite-difference verification against the actual ParameterState ----
    def loss_with(weight_value):
        net.out_layer.weight.value["weight"] = weight_value
        net.init_all_states()
        bst.transform.for_loop(lambda x: net(x), X)
        v = net.readout.V.value
        v = jnp.asarray(getattr(v, "magnitude", v))
        return float(jnp.sum(v ** 2) + jnp.mean(net.out_layer.weight.value['weight'] ** 2))

    idx = (0, 0)
    base_w = net.out_layer.weight.value['weight']
    eps = 1e-5
    plus = base_w.at[idx].add(eps)
    minus = base_w.at[idx].add(-eps)
    fd = (loss_with(plus) - loss_with(minus)) / (2 * eps)
    net.out_layer.weight.value["weight"] = base_w
    net.init_all_states()
    grads2, _ = bst.transform.grad(loss_fn, grad_states=states, return_value=True)()
    g2 = grads2[2]
    if hasattr(g2, "keys"):
        g2 = g2["weight"]
    analytic = float(jnp.asarray(getattr(g2, "magnitude", g2))[idx])
    rel = abs(fd - analytic) / max(abs(fd), abs(analytic), 1e-12)
    print(f"finite difference: fd={fd:.6g} analytic={analytic:.6g} rel_err={rel:.3g}")
    ok = all(n > 0 for n in norms.values()) and rel < 1e-3
    print("MINIMAL GRADIENT REPRODUCER:", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
