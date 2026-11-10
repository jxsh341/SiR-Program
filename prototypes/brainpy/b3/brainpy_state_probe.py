"""Arm C, second probe: how a ParameterState's tensor is actually reached,
and which grad_states form the transform accepts."""
from __future__ import annotations
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))

def main():
    import jax, jax.numpy as jnp
    import brainstate as bst
    from precision_guard import guard_precision
    guard_precision("float64")
    x = jnp.asarray(np.random.default_rng(0).normal(0, 1, (1, 4)))

    layer = bst.nn.Linear(4, 8)
    layer.init_all_states()
    w = layer.weight
    print("ParamState methods:", [a for a in dir(w) if not a.startswith("_")])
    print("type(w.value):", type(w.value).__name__, "keys:", list(w.value.keys()) if hasattr(w.value, "keys") else None)
    for path in ("value['weight']", "to_array()", "read_value()", "get_value()"):
        try:
            obj = w
            if path == "value['weight']":
                obj = w.value["weight"]
            else:
                obj = getattr(w, path[:-2])()
            print(f"  {path}: type={type(obj).__name__} shape={getattr(obj,'shape',None)}")
        except Exception as exc:
            print(f"  {path}: {type(exc).__name__}: {str(exc)[:80]}")

    # the gradient, with three candidate grad_states forms
    def loss_fn():
        return jnp.sum(layer(x) ** 2)
    for tag, states in (("layer.weight", w),
                        ("layer.states(ParamState)", layer.states(bst.ParamState)),
                        ("[layer.weight]", [w])):
        try:
            grads, loss = bst.transform.grad(loss_fn, grad_states=states, return_value=True)()
            leaves = jax.tree_util.tree_leaves(grads)
            norms = [float(jnp.linalg.norm(jnp.asarray(l))) for l in leaves]
            print(f"grad_states={tag}: OK loss={float(loss):.6f} norms={norms}")
        except Exception as exc:
            print(f"grad_states={tag}: FAILED {type(exc).__name__}: {str(exc)[:120]}")

    # a ShortTermState carry: how is its tensor reached?
    carry = bst.ShortTermState(jnp.zeros(8))
    print("ShortTermState methods:", [a for a in dir(carry) if not a.startswith("_")][:25])
    try:
        print("  carry.value type:", type(carry.value).__name__,
              "keys:", list(carry.value.keys()) if hasattr(carry.value, "keys") else None)
    except Exception as exc:
        print("  carry.value raised:", type(exc).__name__, exc)

if __name__ == "__main__":
    main()
