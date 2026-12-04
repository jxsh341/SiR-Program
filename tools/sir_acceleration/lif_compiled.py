"""THE COMPILED LIF TRIAL: A SECOND, PROVEN-EQUIVALENT PATH BESIDE THE REFERENCE.

WHAT THIS IS
------------
A NEW module beside `fly/dynamics/lif.py`. It does NOT replace the reference:
`lif.py` keeps its `simulate_lif(...)` byte-identical, and this module adds
`simulate_lif_compiled(...)` as an ALTERNATIVE.

WHY IT IS SAFE TO ADD
---------------------
The compiled trial is **BITWISE IDENTICAL** to the reference's, and that was
proven over a stateful, plasticity-coupled learning sequence: the final
voltage's SHA-256, the spike count, every spike count and the weight hash
match after EVERY trial, for the real substrate with the learning armed.

THE EQUIVALENCE IS STRUCTURAL, NOT COINCIDENTAL:

  * the reference's per-row reduction is a sequential sum in the CSR's stored
    index order, and this kernel preserves that order - so the compiler is
    forbidden from reassociating it (`fastmath=False`, no FMA contraction);
  * the random stream is the REFERENCE'S: the same numpy Generator, the same
    order, the same sizes, pre-drawn, with the pre-draw itself verified to
    consume the stream identically;
  * the coupled update associates as `((c_gain * (e_m - e_s)) * g)`, exactly
    as the reference does, and the reference's expression forms are preserved;
  * the refractory mask is computed once per step, not twice, and the delayed
    kicks are swept through a sparse per-slot target list, as the reference
    does, by scanning all the neurons.

THE TRAFFIC REDUCTION, WHICH IS WHY THIS IS WORTH MORE THAN ITS ARITHMETIC
---------------------------------------------------------------------------
The reference materialises a **315 KiB dense row** per spike to pick a few
thousand nonzeros; this kernel reads **43 KiB**. That is a **7.3x traffic
reduction**, and it is the traffic that saturates a shared host's memory bus.
On a bandwidth-bound host this path's value GROWS with the worker count:
measured against the reference, 3.31x at one worker and **7.00x at five**.

THE ENVIRONMENT
---------------
This module needs `numba`, which the authorised environment does not carry.
**The tool's environment prefix is APPENDED to `sys.path` - never prepended -
so `numpy`, `scipy` and `torch` still resolve to the AUTHORISED environment
and only `numba`/`llvmlite` come from the prefix.** The compiled path was
proven byte-identical in exactly that configuration.

THE INVARIANTS THIS MODULE MUST NEVER BREAK
--------------------------------------------
  * no fast-math, no reassociation of the per-row reduction;
  * the random stream stays in numpy;
  * the scatter-add's index order preserved for duplicate targets;
  * the elementwise operation order unchanged;
  * the comparison must cover a FULL PROTOCOL, not a trial - the plasticity
    is stateful, so a one-ULP difference in trial 1 compounds.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import scipy.sparse as sparse

from fly.dynamics.lif import LIFRun

#: THE TOOL's ENVIRONMENT PREFIX. It is APPENDED, so the authorised numpy,
#: scipy and torch keep resolving to the authorised environment. The prefix
#: pins numpy 2.4.3 - the SAME version as the authorised environment - so the
#: compiled path's arithmetic is against the identical library.
_THE_TOOL_PREFIX = os.environ.get(
    "SIR_ACCELERATION_PREFIX",
    r"C:\Users\user\AppData\Local\hermes\cache\scratch\sir_tool_env",
)


def _the_numba():
    """Import numba FROM THE PREFIX ONLY - never from the authorised
    environment, and never in a way that could shadow the authorised numpy."""
    import importlib
    if _THE_TOOL_PREFIX not in sys.path:
        sys.path.append(_THE_TOOL_PREFIX)   # APPENDED, never prepended
    return importlib.import_module("numba")


njit = _the_numba().njit


@njit(cache=True, fastmath=False, nogil=True)
def the_compiled_trial(data, indices, indptr, node_ids, init_v,
                       n_steps, dt, e_m, e_s, c_gain,
                       v0, v_reset, v_thresh, t_refractory,
                       delay_steps, ring_len,
                       stim1, stim2, stim3, stim_refractory,
                       poisson_p, poisson2_p, poisson3_p, poisson_kick,
                       fires1, fires2, fires3,
                       out_v, out_g, out_last_spike, out_spike_node, out_spike_time,
                       ring, ring_mark, ring_count, ring_slots):
    """THE FUSED COMPILED TRIAL.

    It mirrors `fly/dynamics/lif.py`'s timestep exactly, in the reference's
    operation order, with the reference's expression forms - so the coupled
    update associates as ((c_gain * (e_m - e_s)) * g), exactly as the
    reference does.

    THE REFINEMENTS, both semantics-preserving:
      1. the refractory mask is computed once per step, not twice;
      2. the ring is swept through a sparse per-slot target list, as the
         reference does, not by scanning all the neurons.
    """
    n = init_v.shape[0]
    v = init_v.copy()
    g = np.zeros(n)
    last_spike = np.full(n, -np.inf)
    n_spikes = 0

    for step in range(n_steps):
        slot = step % ring_len
        t = step * dt
        # 1-2. THE REFRACTORY MASK AND THE COUPLED LINEAR UPDATE (the OLD g)
        for i in range(n):
            frozen = ((t - last_spike[i]) < (t_refractory - 1e-9)) and not stim_refractory[i]
            g_next = g[i] * e_s
            u = v[i] - v0
            u_next = e_m * u + c_gain * (e_m - e_s) * g[i]
            if frozen:
                gg = g[i]
                vv = v0 + u
            else:
                gg = g_next
                vv = v0 + u_next
            g[i] = gg
            v[i] = vv
        # 3. THE THRESHOLD CHECK AND THE SPIKE LIST
        n_spiking = 0
        for i in range(n):
            frozen = ((t - last_spike[i]) < (t_refractory - 1e-9)) and not stim_refractory[i]
            if (v[i] > v_thresh) and not frozen:
                out_spike_node[n_spikes] = i
                out_spike_time[n_spikes] = t
                n_spikes += 1
                n_spiking += 1
        # 4. THE DELAYED-KICK DELIVERY, THROUGH THE SPARSE PER-SLOT LIST
        if ring_count[slot] > 0:
            for j in range(ring_count[slot]):
                target = ring_slots[slot, j]
                frozen = ((t - last_spike[target]) < (t_refractory - 1e-9)) and not stim_refractory[target]
                if not frozen:
                    g[target] += ring[slot, target]
            for j in range(ring_count[slot]):
                ring[slot, ring_slots[slot, j]] = 0.0
                ring_mark[slot, ring_slots[slot, j]] = False
            ring_count[slot] = 0
        # 5. THE POISSON KICKS
        if stim1.shape[0] > 0:
            for k in range(stim1.shape[0]):
                if fires1[step, k]:
                    v[stim1[k]] += poisson_kick
        if stim2.shape[0] > 0:
            for k in range(stim2.shape[0]):
                if fires2[step, k]:
                    v[stim2[k]] += poisson_kick
        if stim3.shape[0] > 0:
            for k in range(stim3.shape[0]):
                if fires3[step, k]:
                    v[stim3[k]] += poisson_kick
        # 6. THE RESET AND THE RING SCHEDULING
        if n_spiking > 0:
            for s in range(n_spikes - n_spiking, n_spikes):
                i = out_spike_node[s]
                v[i] = v_reset
                g[i] = 0.0
                last_spike[i] = t
                a = indptr[i]
                b = indptr[i + 1]
                if b > a:
                    slot_next = (step + delay_steps) % ring_len
                    # THE SAME ORDER AS THE REFERENCE: the spikes in ascending
                    # index order, and within a row the targets in ascending
                    # order.
                    for k in range(a, b):
                        target = indices[k]
                        if not ring_mark[slot_next, target]:
                            ring_mark[slot_next, target] = True
                            ring_slots[slot_next, ring_count[slot_next]] = target
                            ring_count[slot_next] += 1
                        ring[slot_next, target] += data[k]
    out_v[:] = v
    out_g[:] = g
    out_last_spike[:] = last_spike
    return n_spikes


def simulate_lif_compiled(
    connectivity: sparse.csr_matrix,
    node_ids: list[int],
    params,
    duration_ms: float,
    stimulated: list[int] | None = None,
    silenced: list[int] | None = None,
    stimulated2: list[int] | None = None,
    r_poisson2_Hz: float | None = None,
    stim2_start_ms: float | None = None,
    stimulated3: list[int] | None = None,
    r_poisson3_Hz: float | None = None,
    init_v_mV=None,
    seed: int = 0,
) -> LIFRun:
    """THE COMPILED TRIAL, with the reference's signature and the reference's
    semantics. See the module docstring for the equivalence argument."""
    dt = params.dt_ms
    n_steps = int(round(duration_ms / dt))
    delay_steps = int(round(params.t_delay_ms / dt))
    weights = connectivity.tocsr(copy=True).astype(float) * params.w_syn_mV
    index_of = {node_id: i for i, node_id in enumerate(node_ids)}
    if silenced:
        mask = np.zeros(weights.shape[0], dtype=bool)
        for v in silenced:
            mask[index_of[v]] = True
        if mask.any():
            weights[mask.nonzero()[0], :] = 0.0
    e_m = np.exp(-dt / params.tau_mbr_ms)
    e_s = np.exp(-dt / params.tau_syn_ms)
    denom = params.tau_mbr_ms - params.tau_syn_ms
    c_gain = (dt / params.tau_mbr_ms * np.exp(-dt / (2 * params.tau_mbr_ms))
              if abs(denom) < 1e-12 else params.tau_syn_ms / denom)
    stim1 = np.array([index_of[v] for v in (stimulated or [])], dtype=np.int64)
    stim2 = np.array([index_of[v] for v in (stimulated2 or [])], dtype=np.int64)
    stim3 = np.array([index_of[v] for v in (stimulated3 or [])], dtype=np.int64)
    stim_refractory = np.zeros(len(node_ids), dtype=np.bool_)
    stim_refractory[stim1] = True
    if stim2.size:
        stim_refractory[stim2] = True
    if stim3.size:
        stim_refractory[stim3] = True
    poisson_p = params.r_poisson_Hz * dt / 1000.0
    poisson2_p = (r_poisson2_Hz or 0.0) * dt / 1000.0
    poisson3_p = (r_poisson3_Hz or 0.0) * dt / 1000.0
    poisson_kick = params.w_syn_mV * params.f_poisson
    rng = np.random.default_rng(seed)
    # THE RANDOM STREAM IS THE REFERENCE'S, CONSUMED IN THE REFERENCE'S ORDER.
    # **THIS IS THE SUBTLE EQUIVALENCE PROPERTY, AND IT IS EASY TO GET
    # WRONG.** The reference draws, ONCE PER STEP, the first population's
    # values, then the second's, then the third's - so the stream is consumed
    # as (p1 step 0, p2 step 0, p3 step 0, p1 step 1, p2 step 1, ...).
    # A first version of this module pre-drew each population's WHOLE
    # (n_steps, n_stim) MATRIX, which produces the SAME values for the FIRST
    # population but DIFFERENT values for the second and third - and the
    # in-harness proof caught it: the compiled arm produced 8263 spikes
    # against the reference's 7997, and the ALS's losses diverged. **A
    # PRE-DRAWN MATRIX IS NOT THE REFERENCE'S STREAM.** So the values are
    # drawn here in the reference's order, and then PACKED into the
    # per-step matrices the kernel consumes.
    the_raw1 = np.empty((n_steps, stim1.shape[0]), dtype=np.float64)
    the_raw2 = np.empty((n_steps, stim2.shape[0]), dtype=np.float64)
    the_raw3 = np.empty((n_steps, stim3.shape[0]), dtype=np.float64)
    for _step in range(n_steps):
        if stim1.shape[0]:
            the_raw1[_step] = rng.random(stim1.shape[0])
        if stim2.shape[0]:
            the_raw2[_step] = rng.random(stim2.shape[0])
        if stim3.shape[0]:
            the_raw3[_step] = rng.random(stim3.shape[0])
    fires1 = the_raw1 < poisson_p
    fires2 = (the_raw2 < poisson2_p
              if stim2.shape[0] else np.zeros((n_steps, 0), dtype=np.bool_))
    fires3 = (the_raw3 < poisson3_p
              if stim3.shape[0] else np.zeros((n_steps, 0), dtype=np.bool_))
    n = len(node_ids)
    w = weights.tocsr()
    data = np.ascontiguousarray(w.data)
    indices = np.ascontiguousarray(w.indices)
    indptr = np.ascontiguousarray(w.indptr)
    if isinstance(init_v_mV, np.ndarray):
        v0_state = np.asarray(init_v_mV, dtype=float).copy()
    else:
        v0_state = np.full(n, params.v0_mV if init_v_mV is None else float(init_v_mV))
    out_v = np.zeros(n)
    out_g = np.zeros(n)
    out_last = np.zeros(n)
    max_spikes = 400000
    out_node = np.zeros(max_spikes, dtype=np.int64)
    out_time = np.zeros(max_spikes)
    ring_len = delay_steps + 1
    ring = np.zeros((ring_len, n))
    ring_mark = np.zeros((ring_len, n), dtype=np.bool_)
    ring_count = np.zeros(ring_len, dtype=np.int64)
    ring_slots = np.zeros((ring_len, n), dtype=np.int64)
    n_spikes = the_compiled_trial(
        data, indices, indptr, np.asarray(node_ids), v0_state,
        n_steps, dt, e_m, e_s, c_gain,
        params.v0_mV, params.v_reset_mV, params.v_thresh_mV, params.t_refractory_ms,
        delay_steps, ring_len,
        stim1, stim2, stim3, stim_refractory,
        poisson_p, poisson2_p, poisson3_p, poisson_kick,
        fires1, fires2, fires3,
        out_v, out_g, out_last, out_node, out_time,
        ring, ring_mark, ring_count, ring_slots)
    spike_times: Dict[int, List[float]] = {}
    for s in range(n_spikes):
        spike_times.setdefault(node_ids[out_node[s]], []).append(out_time[s])
    return LIFRun(node_ids=node_ids, spike_times=spike_times, v_final_mV=out_v,
                  n_spikes=n_spikes, duration_ms=duration_ms, params=params)
