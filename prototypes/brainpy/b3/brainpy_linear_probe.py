"""Arm C probe: brainstate's nn.Linear, ALONE.

Exactly the sequence prescribed by the reviewer, before any recurrent
dynamics are reintroduced:

  1. instantiate one nn.Linear outside any traced loop
  2. inspect the types and structure of layer.weight and its underlying state
  3. run a simple forward pass with an ordinary input tensor
  4. differentiate a scalar loss through that layer with the documented
     brainstate state semantics
  5. only then reintroduce the recurrent carry and the traced update

Nothing is extracted to raw values and no state management is bypassed: the
question is whether the layer's parameter resolves to a ParameterState wrapper,
a state tree, or an actual tensor at the point the forward operation expects
it.

Runs in the ISOLATED BrainPy venv.
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def show(tag, layer, x):
    import jax
    import jax.numpy as jnp
    import brainstate as bst
    print(f"--- {tag} ---")
    w = layer.weight
    print("  type(layer.weight):", type(w).__name__)
    try:
        print("  layer.weight.value type:", type(w.value).__name__,
              "shape:", getattr(w.value, "shape", None))
    except Exception as exc:
        print("  layer.weight.value raised:", type(exc).__name__, exc)
    states = layer.states(bst.ParamState)
    print("  ParamState tree keys:", list(states.keys()) if hasattr(states, "keys") else type(states).__name__)
    try:
        y = layer(x)
        print("  forward OK:", type(y).__name__, getattr(y, "shape", None))
        return True
    except Exception as exc:
        print("  forward FAILED:", type(exc).__name__, str(exc)[:160])
        return False


def main() -> None:
    import jax
    import jax.numpy as jnp
    import brainstate as bst
    import braintools
    from precision_guard import guard_precision
    guard_precision("float64")

    x = jnp.asarray(np.random.default_rng(0).normal(0, 1, (1, 4)))

    # (a) the default construction
    layer_a = bst.nn.Linear(4, 8)
    ok_a = show("default Linear", layer_a, x)

    # (b) the construction used in arm C
    layer_b = bst.nn.Linear(4, 8, w_init=braintools.init.Constant(0.0), b_init=None)
    ok_b = show("w_init=Constant(0), b_init=None", layer_b, x)

    # (c) is 'b_init' even a valid argument?
    import inspect
    sig = inspect.signature(bst.nn.Linear.__init__)
    print("--- Linear signature ---")
    print("  ", [p for p in sig.parameters])

    # (d) the gradient through the layer alone, with the documented semantics
    if ok_a:
        layer = bst.nn.Linear(4, 8)
        layer.init_all_states()

        def loss_fn():
            y = layer(x)
            return jnp.sum(y ** 2)

        try:
            grads, loss = bst.transform.grad(loss_fn, grad_states=layer.weight,
                                             return_value=True)()
            g = grads
            if hasattr(g, "value"):
                g = g.value
            print("--- gradient through the Linear alone ---")
            print("  loss:", float(loss), "grad type:", type(grads).__name__,
                  "norm:", float(jnp.linalg.norm(jnp.asarray(g))))
            print("  LINEAR_GRADIENT: PASS")
        except Exception as exc:
            print("--- gradient through the Linear alone ---")
            print("  gradient FAILED:", type(exc).__name__, str(exc)[:200])


if __name__ == "__main__":
    main()
