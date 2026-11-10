"""Effective-precision guard for every BrainPy experiment.

Measured deviation: importing `brainstate` RESETS `jax_enable_x64` to False,
so a run that requests float64 silently executes in float32. The requested
precision is therefore NOT evidence of the effective precision.

This guard is imported AFTER every framework import and called immediately
before execution. It:
  - re-applies the requested precision if the framework reset it,
  - asserts that the effective precision is the requested one,
  - returns a record of the effective state for the run's provenance identity.

Usage:
    from precision_guard import guard_precision
    precision = guard_precision("float64")   # raises if it cannot be honoured
"""

from __future__ import annotations

import warnings
from typing import Any, Dict


def guard_precision(requested: str = "float64") -> Dict[str, Any]:
    """Assert the effective JAX precision and return a provenance record."""
    import jax
    import jax.numpy as jnp

    want_x64 = requested == "float64"
    if want_x64 and not jax.config.jax_enable_x64:
        # the framework may have reset it on import - re-apply and verify
        jax.config.update("jax_enable_x64", True)
    effective_x64 = bool(jax.config.jax_enable_x64)
    if want_x64 and not effective_x64:
        raise AssertionError(
            f"requested {requested} but the effective precision is float32: "
            f"jax_enable_x64={jax.config.jax_enable_x64}")
    probe = jnp.asarray([1.0], dtype=jnp.float64 if want_x64 else jnp.float32)
    effective_dtype = str(probe.dtype)
    expected_dtype = "float64" if want_x64 else "float32"
    if effective_dtype != expected_dtype:
        raise AssertionError(
            f"requested {requested} but the effective array dtype is {effective_dtype}")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        jnp.asarray([1.0], dtype=jnp.float64)
        truncations = [str(w.message)[:160] for w in caught
                       if "truncated" in str(w.message).lower()]
    return {
        # three distinct facts, deliberately not collapsed into one:
        #   requested            - what the experiment asked for
        #   effective_framework  - what the framework actually permits
        #   observed_output_dtype- what the produced arrays actually are
        "requested_precision": requested,
        "effective_framework_precision": "float64" if effective_x64 else "float32",
        "observed_output_dtype": effective_dtype,
        "requested": requested,
        "effective_dtype": effective_dtype,
        "jax_enable_x64": effective_x64,
        "float64_truncation_warnings": truncations,
        "backend": jax.default_backend(),
        "devices": [str(d) for d in jax.devices()],
    }
