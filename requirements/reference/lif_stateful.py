"""REFERENCE IMPLEMENTATION for REQ-ICA-1 — stateful, bin-wise LIF stepping.

PROPOSED LOCATION: `fly/dynamics/lif_stateful.py` (an ADDITIVE module in
the Project Icarus repository; `fly/dynamics/lif.py` is not modified).

This file is the Hybrid Integration Prototype's proposal. It is NOT applied
to the Icarus repository. The Icarus development agent owns that decision;
this module exists so the decision can be made against something that is
already TESTED rather than against prose.

WHAT IT DOES
------------
`simulate_lif` runs a WHOLE TRIAL and keeps its state inside one call. The
integration needs to drive the substrate at its partner's clock rate, which
means the state must survive a call boundary.

This module provides the state explicitly:

    LIFState  -> v, g, last_spike, the delayed-kick ring buffer, the
                 kick ring's target lists, the step index, and the RNG
                 state.

    step_lif(connectivity, node_ids, params, state, ...) -> (spikes, state)

`simulate_lif_stateful` is the SAME trial expressed as a loop over
`step_lif`, provided so the equivalence can be PROVED rather than asserted.

THE EQUIVALENCE IS THE POINT
-----------------------------
`step_lif` is a single-timestep transcription of the original's inner loop,
including the ORDER of every operation and the ORDER in which the Poisson
streams are drawn. `simulate_lif_stateful` must therefore reproduce
`simulate_lif` EXACTLY: the same spike times, the same final membrane
potentials, bit for bit. That equivalence is the test
`prototypes/verify_req_ica_1.py` runs against the real repository.

The original's semantics, preserved exactly:
  - the exact coupled linear update (Brian2 `method='linear'` equivalent),
    not naive Euler;
  - the event order: refractory mask -> coupled update -> threshold check
    -> synaptic kick delivery -> Poisson kicks -> reset + delayed-kick
    scheduling;
  - a kick landing on a refractory target is DROPPED;
  - a Poisson event drawn in a step where the neuron already spiked is
    destroyed by the reset;
  - refractory is DISABLED for Poisson targets;
  - the delayed-kick ring buffer's length is `delay_steps + 1`;
  - the Poisson draw order is slot 1, then slot 2, then slot 3.

WHAT IT DOES NOT CHANGE
-----------------------
Nothing in `fly/dynamics/lif.py`. `fly/api.py` gains ONE optional
constructor path; the existing `FlySubstrate` behaviour is untouched, and
`simulate_lif` remains the function every frozen harness imports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import sparse

from fly.dynamics.lif import LIFParams, _check_ids


@dataclass
class LIFState:
    """The substrate's complete dynamical state, carried across calls.

    Every field here is state the ORIGINAL `simulate_lif` keeps internal to
    one call. Exposing them is the whole point of REQ-ICA-1: without `g`,
    the refractory history and the pending-kick ring buffer, a bin
    boundary silently RESETS the substrate, and the memory horizon cannot
    cross it.

    The RNG state is included for the same reason: the substrate's
    stochasticity is part of its state, and a bin boundary that reset it
    would make the trajectory depend on the bin size.
    """

    v: np.ndarray                    # membrane potential [n]
    g: np.ndarray                    # synaptic conductance [n]
    last_spike: np.ndarray           # refractory history [n]
    ring: np.ndarray                 # pending kicks [ring_len, n]
    ring_targets: List[np.ndarray]   # pending-kick targets, per ring slot
    step_index: int = 0
    rng_state: Optional[Dict[str, Any]] = None

    def copy(self) -> "LIFState":
        return LIFState(
            v=self.v.copy(), g=self.g.copy(), last_spike=self.last_spike.copy(),
            ring=self.ring.copy(),
            ring_targets=[t.copy() for t in self.ring_targets],
            step_index=self.step_index,
            rng_state=(None if self.rng_state is None
                       else _copy_rng_state(self.rng_state)),
        )


def _copy_rng_state(state: Dict[str, Any]) -> Dict[str, Any]:
    import copy
    return copy.deepcopy(state)


def initial_state(node_ids: List[int], params: LIFParams,
                  init_v_mV: Optional[float] = None) -> LIFState:
    """A fresh state, matching `simulate_lif`'s initial conditions."""
    n = len(node_ids)
    delay_steps = int(round(params.t_delay_ms / params.dt_ms))
    ring_len = delay_steps + 1
    v = np.full(n, params.v0_mV if init_v_mV is None else float(init_v_mV))
    return LIFState(
        v=v,
        g=np.zeros(n),
        last_spike=np.full(n, -np.inf),
        ring=np.zeros((ring_len, n)),
        ring_targets=[np.empty(0, dtype=int) for _ in range(ring_len)],
        step_index=0,
        rng_state=None,
    )


def _weights(connectivity: sparse.csr_matrix, params: LIFParams,
             silenced: Optional[np.ndarray]) -> sparse.csr_matrix:
    """Outgoing edge weights in mV: synapse count * w_syn."""
    w = connectivity.tocsr(copy=True).astype(float) * params.w_syn_mV
    if silenced is not None and silenced.any():
        w[silenced.nonzero()[0], :] = 0.0
    return w


def step_lif(connectivity: sparse.csr_matrix,
             node_ids: List[int],
             params: LIFParams,
             state: LIFState,
             dt_ms: Optional[float] = None,
             stimulated: Optional[List[int]] = None,
             stimulated2: Optional[List[int]] = None,
             r_poisson2_Hz: Optional[float] = None,
             stimulated3: Optional[List[int]] = None,
             r_poisson3_Hz: Optional[float] = None,
             stim2_start_ms: Optional[float] = None,
             silenced: Optional[List[int]] = None,
             drive: Optional[np.ndarray] = None,
             ) -> Tuple[np.ndarray, LIFState]:
    """Advance the substrate by ONE timestep.

    Returns `(spikes, new_state)` where `spikes` is a boolean array of
    shape `[n]` - the neurons that fired this step.

    `drive` is an OPTIONAL per-neuron additive drive on the membrane
    potential, in mV. It is the hook for REQ-ICA-2 (a per-neuron input
    channel); it is `None` in the equivalence check, where the substrate
    must behave EXACTLY as `simulate_lif` does.
    """
    n = len(node_ids)
    dt = params.dt_ms if dt_ms is None else float(dt_ms)
    delay_steps = int(round(params.t_delay_ms / dt))
    ring_len = delay_steps + 1

    if state.ring.shape[0] != ring_len:
        raise ValueError(
            f"state ring length {state.ring.shape[0]} does not match the "
            f"delay ring length {ring_len}; the state's dt does not match "
            f"the parameters'")

    index_of = {node_id: i for i, node_id in enumerate(node_ids)}
    stim_set = np.array([index_of[v] for v in (stimulated or []) if v in index_of],
                        dtype=int)
    stim2_set = np.array([index_of[v] for v in (stimulated2 or []) if v in index_of],
                          dtype=int)
    stim3_set = np.array([index_of[v] for v in (stimulated3 or []) if v in index_of],
                          dtype=int)

    silenced_mask = np.zeros(n, dtype=bool)
    for v in (silenced or []):
        if v in index_of:
            silenced_mask[index_of[v]] = True

    weights = _weights(connectivity, params, silenced_mask)
    weights_csr = weights.tocsr()

    # --- exact coupled linear step (Brian2 method='linear' equivalent) ---
    e_m = np.exp(-dt / params.tau_mbr_ms)
    e_s = np.exp(-dt / params.tau_syn_ms)
    denom = params.tau_mbr_ms - params.tau_syn_ms
    if abs(denom) < 1e-12:
        c_gain = dt / params.tau_mbr_ms * np.exp(-dt / (2 * params.tau_mbr_ms))
    else:
        c_gain = params.tau_syn_ms / denom

    v = state.v
    g = state.g
    last_spike = state.last_spike
    ring = state.ring
    ring_targets = state.ring_targets

    slot = state.step_index % ring_len
    t = state.step_index * dt

    # --- refractory mask (Poisson targets have rfc = 0) ---
    refractory_steps = int(round(params.t_refractory_ms / dt))
    if refractory_steps:
        frozen = (t - last_spike) < (params.t_refractory_ms - 1e-9)
        stim_refractory = np.zeros(n, dtype=bool)
        if stim_set.size:
            stim_refractory[stim_set] = True
        if stim2_set.size:
            stim_refractory[stim2_set] = True
        if stim3_set.size:
            stim_refractory[stim3_set] = True
        frozen &= ~stim_refractory
    else:
        frozen = np.zeros(n, dtype=bool)

    # --- coupled update ---
    g_next = g * e_s
    u = v - params.v0_mV
    u_next = e_m * u + c_gain * (e_m - e_s) * g
    g = np.where(frozen, g, g_next)
    v = params.v0_mV + np.where(frozen, u, u_next)

    # --- threshold check, BEFORE this step's kicks ---
    can_spike = (v > params.v_thresh_mV) & ~frozen
    spiking = np.flatnonzero(can_spike)

    # --- synaptic kick delivery ---
    if ring_targets[slot].size:
        idx = ring_targets[slot]
        live = idx[~frozen[idx]]
        if live.size:
            np.add.at(g, live, ring[slot][live])
        ring[slot] = 0.0
        ring_targets[slot] = np.empty(0, dtype=int)

    # --- Poisson kicks, in the ORIGINAL's draw order: 1, then 2, then 3 ---
    rng = np.random.default_rng(0)
    if state.rng_state is not None:
        rng.bit_generator.state = _copy_rng_state(state.rng_state)
    poisson_p = params.r_poisson_Hz * dt / 1000.0
    poisson2_p = (r_poisson2_Hz or 0.0) * dt / 1000.0
    poisson3_p = (r_poisson3_Hz or 0.0) * dt / 1000.0
    poisson_kick = params.w_syn_mV * params.f_poisson
    if stim_set.size:
        fires = rng.random(stim_set.size) < poisson_p
        if fires.any():
            v[stim_set[fires]] += poisson_kick
    if stim2_set.size:
        if stim2_start_ms is None or t >= stim2_start_ms:
            fires2 = rng.random(stim2_set.size) < poisson2_p
        else:
            fires2 = rng.random(stim2_set.size) < 0.0
        if fires2.any():
            v[stim2_set[fires2]] += poisson_kick
    if stim3_set.size:
        fires3 = rng.random(stim3_set.size) < poisson3_p
        if fires3.any():
            v[stim3_set[fires3]] += poisson_kick

    # --- OPTIONAL per-neuron drive (REQ-ICA-2 hook) ---
    if drive is not None:
        d = np.asarray(drive, dtype=float).reshape(-1)
        if d.shape[0] != n:
            raise ValueError(f"drive must have {n} entries, got {d.shape[0]}")
        v = v + d

    # --- reset + schedule delayed kicks ---
    spikes = np.zeros(n, dtype=bool)
    if spiking.size:
        spikes[spiking] = True
        v[spiking] = params.v_reset_mV
        g[spiking] = 0.0
        last_spike[spiking] = t
        for i in spiking:
            row = weights_csr.getrow(i)
            targets = row.nonzero()[1]
            if targets.size:
                slot_next = (state.step_index + delay_steps) % ring_len
                np.add.at(ring[slot_next], targets, row.toarray().ravel()[targets])
                existing = ring_targets[slot_next]
                ring_targets[slot_next] = np.union1d(existing, targets)

    new_state = LIFState(
        v=v, g=g, last_spike=last_spike, ring=ring, ring_targets=ring_targets,
        step_index=state.step_index + 1,
        rng_state=_copy_rng_state(rng.bit_generator.state),
    )
    return spikes, new_state


def simulate_lif_stateful(connectivity: sparse.csr_matrix,
                          node_ids: List[int],
                          params: LIFParams,
                          duration_ms: float,
                          stimulated: Optional[List[int]] = None,
                          silenced: Optional[List[int]] = None,
                          stimulated2: Optional[List[int]] = None,
                          r_poisson2_Hz: Optional[float] = None,
                          stim2_start_ms: Optional[float] = None,
                          stimulated3: Optional[List[int]] = None,
                          r_poisson3_Hz: Optional[float] = None,
                          init_v_mV: Optional[float] = None,
                          seed: int = 0,
                          ) -> Dict[str, Any]:
    """A whole trial, expressed as a loop over `step_lif`.

    Provided so the equivalence with `simulate_lif` can be PROVED. If the
    two agree bit for bit, then `step_lif` is a faithful decomposition of
    the original and the frozen harnesses are unaffected.
    """
    n = len(node_ids)
    dt = params.dt_ms
    n_steps = int(round(duration_ms / dt))
    state = initial_state(node_ids, params, init_v_mV)
    rng = np.random.default_rng(seed)
    state.rng_state = _copy_rng_state(rng.bit_generator.state)

    spike_times: Dict[int, List[float]] = {nid: [] for nid in node_ids}
    for _ in range(n_steps):
        spikes, state = step_lif(
            connectivity, node_ids, params, state,
            stimulated=stimulated, stimulated2=stimulated2,
            r_poisson2_Hz=r_poisson2_Hz, stimulated3=stimulated3,
            r_poisson3_Hz=r_poisson3_Hz, stim2_start_ms=stim2_start_ms,
            silenced=silenced)
        t = (state.step_index - 1) * dt
        for i in np.flatnonzero(spikes):
            spike_times[node_ids[i]].append(t)
    return {
        'node_ids': list(node_ids),
        'spike_times': {k: vals for k, vals in spike_times.items() if vals},
        'v_final_mV': state.v,
        'n_spikes': int(sum(len(v) for v in spike_times.values())),
        'duration_ms': duration_ms,
        'final_state': state,
    }
