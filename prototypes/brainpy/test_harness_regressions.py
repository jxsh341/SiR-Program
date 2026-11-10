"""PERMANENT regression suite for the BrainPy harness.

These tests exist because two real bugs once invalidated a B2b run:

  1. the drive amplitude was applied TWICE in the BrainPy path (amp^2), which
     produced a radically different simulation (19,916 spikes against the
     reference's 270);
  2. scipy.sparse.block_diag keeps EXPLICIT ZEROS for dense blocks, so a
     benchmark labelled sparse was secretly storing 6,084 entries instead of
     360 - a sparse data structure is not necessarily a sparse computation.

A third safeguard is covered here as well: the precision guard must FAIL
CLOSED when the requested precision cannot be honoured, and must record the
requested, effective-framework and observed-output precisions separately.

Run with the isolated BrainPy venv:
  .venvs/brainpy-recon/Scripts/python.exe -m pytest \
      prototypes/brainpy/test_harness_regressions.py -v
"""

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import brainpy_b2b_crossover as C  # noqa: E402
from precision_guard import guard_precision  # noqa: E402


def test_sparse_blocks_store_no_explicit_zeros():
    """A 'sparse' benchmark must actually store only real edges."""
    W, _ = C.build_sparse(780)
    expected = 360 * 10          # 10 blocks x 360 real connectome edges
    assert W.nnz == expected, f"stored {W.nnz} entries, expected {expected}"
    assert int((W.data == 0).sum()) == 0, "explicit zeros are stored"
    assert W.shape == (780, 780)


def test_drive_amplitude_is_applied_exactly_once():
    """The BrainPy path must not scale the drive twice."""
    import json
    import subprocess
    scale = 78
    tag = "f64"
    env = {"JAX_ENABLE_X64": "1", "PATH": __import__("os").environ.get("PATH", "")}
    import os
    env = dict(os.environ)
    env["JAX_ENABLE_X64"] = "1"
    cmd = [sys.executable, str(HERE / "brainpy_b2b_crossover.py"),
           "--engine", "brainpy", "--x64", "1", "--scale", str(scale)]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-500:]
    eng = json.loads((C.RESULTS / f"brainpy_b2b_brainpy_{tag}_{scale}.json").read_text())
    ref = json.loads((C.RESULTS / f"brainpy_b2b_numpy_{scale}.json").read_text())
    assert eng["total_spikes"] == ref["total_spikes"], (
        f"spike totals differ: {eng['total_spikes']} vs {ref['total_spikes']} "
        f"- the drive amplitude is probably applied more than once")


def test_precision_guard_fails_closed():
    """A requested float64 run that cannot honour it must raise, not proceed."""
    import jax
    original_update = jax.config.update
    original_flag = jax.config.jax_enable_x64
    try:
        jax.config.update("jax_enable_x64", False)
        jax.config.update = lambda *a, **k: None      # the re-apply cannot work
        with pytest.raises(AssertionError):
            guard_precision("float64")
    finally:
        jax.config.update = original_update
        jax.config.update("jax_enable_x64", original_flag)


def test_precision_record_separates_the_three_precisions():
    rec = guard_precision("float64")
    assert rec["requested_precision"] == "float64"
    assert rec["effective_framework_precision"] in ("float32", "float64")
    assert rec["observed_output_dtype"] in ("float32", "float64")
    assert rec["observed_output_dtype"] == rec["effective_framework_precision"]
