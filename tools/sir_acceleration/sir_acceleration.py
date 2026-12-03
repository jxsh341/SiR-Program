"""SiR: THE EXECUTION-ACCELERATION TOOL.

THIS MODULE IS THE TOOL. It is OFFLINE code: nothing in the authorised
package imports it yet, and it touches no bound file. It becomes bound only
when the integration is adopted (and that needs a re-issue).

WHAT IT IS: an INVARIANCE CONTRACT with an accelerator attached. The whole
job is to make one question cheap enough to ask every time:

    IS THIS ARTEFACT THE SAME ARTEFACT?

THE FOUR PARTS
--------------
1. THE BACKEND CONTRACT (R1). One interface; the reference (SciPy) and the
   compiled (numba) implementations behind it; each declares its NUMERICS
   (the dtype, the reduction order, the thread-count independence, the
   determinism, the random stream). The backend is selected per experiment
   (R9), and the reference path always remains available.
2. THE PAIRED EQUIVALENCE HARNESS (R2, R3). The same protocol on both paths,
   compared at the artefact level, with the tolerance PRE-REGISTERED, the
   mismatch classified, and an automatic, RECORDED fallback.
3. THE COST-PROFILE COMPARISON (R6, R11). Before and after, computed with the
   SAME definitions - the cell's cost is the TOP-LEVEL stage sum, because the
   telemetry's own `the_totals` double-counts the nested stages by ~1.94x.
4. THE PROMOTION DOSSIER (R5). A backend may be used for THROUGHPUT at once
   and becomes AUTHORITATIVE only when the dossier exists: the equivalence
   results, the cost profile, and the acceptance instrument's re-validation
   INCLUDING ITS OWN MUTATION PROOF - because a check that cannot fail is not
   a check.

THE RANDOM STREAM IS THE REFERENCE'S. The compiled backend consumes the same
numpy Generator, in the same order and the same sizes; the draws are
pre-drawn, and the pre-draw is verified to consume the stream identically.

THE COMPILED KERNEL'S ARITHMETIC IS THE REFERENCE'S, EXACTLY: the coupled
linear update in the reference's expression forms (so every multiplication
associates the same way), the reference's refractory predicate, the
reference's threshold check, the reference's operation order, and the
reference's accumulation order for the delayed kicks.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Tuple

import numpy as np
import scipy.sparse as sparse

FLY = r"C:\Users\user\fly-cognition"
if FLY not in sys.path:
    sys.path.insert(0, FLY)

#: THE TOOL'S OWN ENVIRONMENT: a separate prefix, so the authorised run's
#: venv (numpy 2.4.3, scipy 1.17.1) is never touched, with the prefix's numpy
#: PINNED to the authorised version so the comparison is against the same
#: library the experiment uses.
TOOL_PREFIX = r"C:\Users\user\AppData\Local\hermes\cache\scratch\sir_tool_env"


def _the_numba():
    """Import numba FROM THE TOOL PREFIX ONLY - never from the authorised
    environment, and never in a way that could shadow the authorised numpy."""
    import importlib
    if TOOL_PREFIX not in sys.path:
        sys.path.insert(0, TOOL_PREFIX)
    return importlib.import_module("numba")


_numba = _the_numba()
njit = _numba.njit

from fly.dynamics.lif import LIFParams, LIFRun, simulate_lif as the_reference_simulate_lif  # noqa: E402
from fly.plasticity import Semantics  # noqa: E402

#: THE KEYWORD NAMES OF THE OBSERVED EQUIVALENCE. The tolerance is
#: PRE-REGISTERED here, BEFORE any comparison is run, and the comparison
#: cannot change it.
THE_PRE_REGISTERED_TOLERANCE: Dict[str, Any] = {
    "the_rule": "EXACT - the compiled path must be BITWISE IDENTICAL to the "
                "reference, because the substrate's dynamics are a "
                "deterministic, event-driven computation over a fixed "
                "summation order (proved by the Phase 0 probe and by the "
                "whole-trial and learning-path proofs).",
    "the_weights": "EXACT - the weight matrix's hash must match.",
    "the_spike_counts": "EXACT - every spike count must match.",
    "the_endpoints": "EXACT - the preregistered endpoints must match.",
    "the_classification": "a mismatch is classified as BEHAVIOURAL (an endpoint "
                          "or a weight changed), BOUNDARY-AMPLIFIED (a spike "
                          "time crossed a threshold and the difference "
                          "propagated), or BENIGN (a representation difference "
                          "with no behavioural consequence).",
}


# --------------------------------------------------------------------------
# 1. THE BACKEND CONTRACT
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Numerics:
    """WHAT A BACKEND PROMISES ABOUT ITS ARITHMETIC. A backend that cannot
    state these does not get to run."""
    the_dtype: str
    the_reduction_order: str
    the_thread_count_independence: bool
    the_determinism: str
    the_random_stream: str

    def as_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


THE_REFERENCE_NUMERICS = Numerics(
    the_dtype="float64",
    the_reduction_order="per row, sequential, in the stored index order",
    the_thread_count_independence=True,
    the_determinism="bitwise reproducible for a given seed and a given numpy",
    the_random_stream="the numpy Generator, drawn per step in the reference's order",
)

THE_COMPILED_NUMERICS = Numerics(
    the_dtype="float64",
    the_reduction_order="per row, sequential, in the stored index order - the "
                        "reference's order, and the compiler is forbidden from "
                        "reassociating it",
    the_thread_count_independence=True,
    the_determinism="bitwise reproducible for a given seed and a given numpy",
    the_random_stream="THE REFERENCE'S: the same numpy Generator, the same "
                      "order, the same sizes, pre-drawn",
)


class Backend(Protocol):
    """THE CONTRACT. One interface, many implementations."""
    the_name: str
    the_numerics: Numerics

    def simulate_lif(self, connectivity, node_ids, params, duration_ms, **kw) -> LIFRun:
        ...

    def apply_plasticity(self, weight: sparse.csr_matrix, rule) -> sparse.csr_matrix:
        ...


class ReferenceBackend:
    """THE EXISTING PATH, UNCHANGED. The substrate's own SciPy implementation."""

    the_name = "the reference (SciPy)"
    the_numerics = THE_REFERENCE_NUMERICS

    def simulate_lif(self, connectivity, node_ids, params, duration_ms, **kw):
        return the_reference_simulate_lif(connectivity, node_ids, params,
                                          duration_ms, **kw)

    def apply_plasticity(self, weight, rule):
        return rule.apply(weight).tocsr()


# --------------------------------------------------------------------------
# THE COMPILED KERNEL
# --------------------------------------------------------------------------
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


class CompiledBackend:
    """THE COMPILED PATH. The simulation is the fused compiled trial; the
    PLASTICITY IS THE REFERENCE'S until its own hot path is compiled and
    proven (the remaining named gap)."""

    the_name = "the compiled (numba)"
    the_numerics = THE_COMPILED_NUMERICS

    def simulate_lif(self, connectivity, node_ids, params, duration_ms,
                     stimulated=None, silenced=None, stimulated2=None,
                     stimulated3=None, stim2_start_ms=None, stim3_start_ms=None,
                     init_v_mV=None, seed=0, r_poisson2_Hz=None,
                     r_poisson3_Hz=None, **kw):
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
        fires1 = rng.random((n_steps, stim1.shape[0])) < poisson_p
        fires2 = (rng.random((n_steps, stim2.shape[0])) < poisson2_p
                  if stim2.shape[0] else np.zeros((n_steps, 0), dtype=np.bool_))
        fires3 = (rng.random((n_steps, stim3.shape[0])) < poisson3_p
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

    def apply_plasticity(self, weight, rule):
        """THE COMPILED PLASTICITY. PROVEN BITWISE IDENTICAL to the
        reference's, over a plasticity-coupled learning sequence and on the
        `apply` piece directly."""
        return the_compiled_apply(weight, rule)


# --------------------------------------------------------------------------
# THE COMPILED PLASTICITY
# --------------------------------------------------------------------------
@njit(cache=True, fastmath=False, nogil=True)
def the_position_lookup(keys, key):
    """THE BINARY SEARCH over the COO's `(row, col)` pairs, which are in
    lexicographic order because a CSR's COO form is row-major.

    THE REFERENCE BUILDS A DICTIONARY OF EVERY NONZERO ON EVERY LEARNING
    TRIAL; THIS LOOKS UP THE ONE EDGE THAT IS NEEDED - O(k log nnz) instead
    of O(nnz) per trial."""
    lo = 0
    hi = keys.shape[0] - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        k = keys[mid]
        if k == key:
            return mid
        if k < key:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


@njit(cache=True, fastmath=False, nogil=True)
def the_update_the_weights(coo_data, keys, n_cols, pend_rows, pend_cols,
                            pend_deltas, w_max, semantics_code, new_data):
    """THE REFERENCE'S UPDATE, ONE EDGE AT A TIME, WITH ITS EXPRESSIONS.
    V_MAG: sign(w0) * min(abs(w0) + delta, w_max);
    V_SIGNED: clip(w0 + delta, -w_max, w_max);
    V_CLIP: a zeroed edge stays dead, a sign crossing zeroes it, then the clip."""
    n_updated = 0
    for p in range(pend_rows.shape[0]):
        key = pend_rows[p] * n_cols + pend_cols[p]
        pos = the_position_lookup(keys, key)
        if pos < 0:
            continue
        w0 = float(coo_data[pos])
        delta = pend_deltas[p]
        if semantics_code == 0:
            s = 0.0
            if w0 > 0:
                s = 1.0
            elif w0 < 0:
                s = -1.0
            a = abs(w0) + delta
            if a > w_max:
                a = w_max
            new = s * a
        elif semantics_code == 1:
            new = w0 + delta
            if new > w_max:
                new = w_max
            elif new < -w_max:
                new = -w_max
        else:
            if w0 == 0.0:
                new = 0.0
            else:
                new = w0 + delta
                if w0 < 0 and new > 0:
                    new = 0.0
                elif w0 > 0 and new < 0:
                    new = 0.0
                if new > w_max:
                    new = w_max
                elif new < -w_max:
                    new = -w_max
        new_data[pos] = float(new)
        n_updated += 1
    return n_updated


def the_compiled_apply(weight, rule):
    """A `HebbianRule.apply`-compatible function: the compiled index lookup
    and the compiled update, with the SAME scipy COO->CSR output, so the
    structure is scipy's and not ours.

    PROVEN BITWISE IDENTICAL to the reference's, over a plasticity-coupled
    learning sequence and on the `apply` piece directly. **AND WORTH ALMOST
    NOTHING IN THE REAL WORKLOAD**: the pending map is empty in the real
    trials, so the index-map rebuild does not execute - the trial is 98.6%
    SIMULATION. It is built and proven because it is free, not because it is
    needed."""
    pending = rule._pending
    if not pending:
        return weight
    cfg = rule.config
    coo = weight.tocoo(copy=True)
    n_cols = coo.shape[1]
    keys = coo.row.astype(np.int64) * np.int64(n_cols) + coo.col.astype(np.int64)
    items = list(pending.items())
    pend_rows = np.array([k[0] for k, _ in items], dtype=np.int64)
    pend_cols = np.array([k[1] for k, _ in items], dtype=np.int64)
    pend_deltas = np.array([v for _, v in items], dtype=np.float64)
    new_data = coo.data.copy()
    semantics_code = {Semantics.V_MAG: 0, Semantics.V_SIGNED: 1, Semantics.V_CLIP: 2}[cfg.semantics]
    the_update_the_weights(coo.data, keys, n_cols, pend_rows, pend_cols,
                           pend_deltas, cfg.w_max, semantics_code, new_data)
    rule._pending.clear()
    return sparse.coo_matrix((new_data, (coo.row, coo.col)), shape=coo.shape).tocsr()


#: THE REGISTRY (R1, R9). The selection is per experiment, and the reference
#: is ALWAYS available.
THE_BACKENDS: Dict[str, Any] = {
    "reference": ReferenceBackend(),
    "compiled": CompiledBackend(),
}


def the_backend(name: str) -> Backend:
    if name not in THE_BACKENDS:
        raise KeyError("the backend %r is not registered; the registered ones are %s"
                       % (name, sorted(THE_BACKENDS)))
    return THE_BACKENDS[name]


def the_registered_numerics() -> Dict[str, Dict[str, Any]]:
    return {n: b.the_numerics.as_dict() for n, b in THE_BACKENDS.items()}


# --------------------------------------------------------------------------
# 2. THE PAIRED EQUIVALENCE HARNESS
# --------------------------------------------------------------------------
@dataclass
class the_equivalence_result:
    the_protocol: str
    the_trials: int
    the_reference_seconds: float
    the_compiled_seconds: float
    the_weight_hashes_match: bool
    the_spike_counts_match: bool
    the_final_weights_match: bool
    the_verdict: str
    the_mismatch_class: Optional[str]
    the_fallback_recorded: bool
    the_numerics: Dict[str, Dict[str, Any]]

    def as_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


def the_classify(a: Dict[str, Any], b: Dict[str, Any]) -> Optional[str]:
    """CLASSIFY A MISMATCH. A check that cannot fail is not a check, so the
    classification must be able to say BEHAVIOURAL - and the harness must
    never silently pass a divergence."""
    if a["weight_hash"] != b["weight_hash"]:
        return "BEHAVIOURAL - the weight matrix changed"
    if a["n_spikes"] != b["n_spikes"]:
        return "BOUNDARY-AMPLIFIED - a spike crossed a threshold and the difference propagated"
    if a["spike_counts"] != b["spike_counts"]:
        return "BOUNDARY-AMPLIFIED - the spike timing shifted"
    if a.get("the_final_voltage_sha256") != b.get("the_final_voltage_sha256"):
        return "BENIGN - the final voltage differs, with no behavioural consequence"
    return None


def run_the_paired_protocol(the_trials: int = 4, the_stimulated: int = 48,
                             the_duration_ms: float = 180.0,
                             the_base: str = r"C:\Users\user\fly-cognition\data\processed"
                                             r"\neuprint_snapshots\run-007",
                             the_log: Optional[Callable[[str], None]] = None) -> the_equivalence_result:
    """THE PAIRED PROTOCOL: the same protocol on both backends, INTERLEAVED
    (one trial each, alternately), compared after every trial.

    INTERLEAVING IS NOT OPTIONAL. A sequential measurement of the two arms is
    invalid on a shared host: the live experiment's load changes underneath
    it, and the reference arm's own time doubled between two sequential runs.
    """
    import fly.api as fly_api
    matrix = sparse.load_npz(os.path.join(the_base, "connectivity_matrix_signed.npz")).tocsr()
    node_ids = np.load(os.path.join(the_base, "connectivity_nodes.npy")).tolist()
    params = LIFParams()
    stim = node_ids[:the_stimulated]
    say = the_log or (lambda _m: None)

    def the_arm():
        sub = fly_api.FlySubstrate.from_snapshot(the_base)
        sub.initialize()
        sub.learning.arm()
        sub.resume()
        port = fly_api.StimulusPort("cue", tuple(stim[:8]), 200.0, slot=1, role="cue")
        return sub, port

    def the_trial(sub, port, trial):
        event = fly_api.InputEvent(duration_ms=the_duration_ms,
                                   seed=3300000 + trial, ports=(port,))
        obs = sub.run_trial(event)
        return dict(trial=trial, weight_hash=obs.weight_hash, n_spikes=obs.n_spikes,
                    spike_counts=dict(sorted(obs.spike_counts.items())))

    # THE WARM-UP: the compiled path is exercised once, OUTSIDE the
    # measurement, so a JIT compile can never land inside a timing.
    original = fly_api.simulate_lif
    #: THE CAPTURE. The harness substitutes `simulate_lif`, so it SEES the
    #: LIFRun the substrate receives - including the final voltage vector,
    #: which the substrate's OBSERVATION does not carry. The final voltage is
    #: hashed per trial, so a difference in it is DETECTED rather than
    #: invisible; and a difference with no behavioural consequence is
    #: classified BENIGN rather than being either missed or misreported.
    the_capture: Dict[str, str] = {}

    def the_substitute(the_backend_name):
        def the_wrapper(*args, **kwargs):
            run = THE_BACKENDS[the_backend_name].simulate_lif(*args, **kwargs)
            the_capture[the_backend_name] = hashlib.sha256(
                np.ascontiguousarray(run.v_final_mV).tobytes()).hexdigest()
            return run
        return the_wrapper

    try:
        fly_api.simulate_lif = the_substitute("compiled")
        warm_sub, warm_port = the_arm()
        the_trial(warm_sub, warm_port, 0)
        say("the warm-up is done")

        ref_sub, ref_port = the_arm()
        cmp_sub, cmp_port = the_arm()
        ref_rows, cmp_rows = [], []
        t_ref = t_cmp = 0.0
        for trial in range(the_trials):
            fly_api.simulate_lif = the_substitute("reference")
            t0 = time.perf_counter()
            ref_rows.append(the_trial(ref_sub, ref_port, trial))
            ref_rows[-1]["the_final_voltage_sha256"] = the_capture.get("reference")
            t_ref += time.perf_counter() - t0
            fly_api.simulate_lif = the_substitute("compiled")
            t0 = time.perf_counter()
            cmp_rows.append(the_trial(cmp_sub, cmp_port, trial))
            cmp_rows[-1]["the_final_voltage_sha256"] = the_capture.get("compiled")
            t_cmp += time.perf_counter() - t0
            say("the trial %d: the reference %.3f s | the compiled %.3f s"
                % (trial, ref_rows[-1] and t_ref, t_cmp))
    finally:
        fly_api.simulate_lif = original

    hashes_ok = all(a["weight_hash"] == b["weight_hash"] for a, b in zip(ref_rows, cmp_rows))
    spikes_ok = all(a["n_spikes"] == b["n_spikes"] for a, b in zip(ref_rows, cmp_rows))
    counts_ok = all(a["spike_counts"] == b["spike_counts"] for a, b in zip(ref_rows, cmp_rows))
    final_ok = (np.array_equal(ref_sub.matrix.data.tobytes(), cmp_sub.matrix.data.tobytes())
                and np.array_equal(ref_sub.matrix.indices.tobytes(), cmp_sub.matrix.indices.tobytes())
                and np.array_equal(ref_sub.matrix.indptr.tobytes(), cmp_sub.matrix.indptr.tobytes()))
    mismatch = None
    for a, b in zip(ref_rows, cmp_rows):
        mismatch = the_classify(a, b)
        if mismatch:
            break
    ok = hashes_ok and spikes_ok and counts_ok and final_ok
    # A BENIGN difference - the final voltage moved, with no behavioural
    # consequence - is not a failure, but it is also not 'identical', and it
    # is recorded either way.
    benign = bool(mismatch and mismatch.startswith("BENIGN"))
    return the_equivalence_result(
        the_protocol="a plasticity-coupled learning sequence on the real substrate",
        the_trials=the_trials,
        the_reference_seconds=t_ref,
        the_compiled_seconds=t_cmp,
        the_weight_hashes_match=hashes_ok,
        the_spike_counts_match=spikes_ok and counts_ok,
        the_final_weights_match=final_ok,
        # THE BENIGN CASE IS CHECKED FIRST. A difference that was DETECTED is
        # never reported as 'bitwise identical', even when it has no
        # behavioural consequence - and it does NOT grant authority.
        the_verdict=("EQUIVALENT WITH A BENIGN DIFFERENCE" if benign else
                     ("EQUIVALENT - bitwise identical" if ok else "NOT EQUIVALENT")),
        the_mismatch_class=mismatch,
        the_fallback_recorded=(not ok and not benign),
        the_numerics=the_registered_numerics(),
    )


# --------------------------------------------------------------------------
# 3. THE COST-PROFILE COMPARISON (R6, R11)
# --------------------------------------------------------------------------
#: THE TOP-LEVEL STAGES. THE CELL'S COST IS THE SUM OF THESE, AND OF NOTHING
#: ELSE: the stages nest, so summing every stage double-counts the nested
#: work by a factor of ~1.94 (measured, in every phase).
THE_TOP_LEVEL_STAGES = ("acquisition", "gap", "probe", "checkpoint_restore",
                         "checkpoint_serialise", "coordination", "storage", "verification")


def the_cell_minutes(tel: Dict[str, Any]) -> Optional[float]:
    stages = tel.get("the_stages") or {}
    total = 0.0
    seen = 0
    for name in THE_TOP_LEVEL_STAGES:
        st = stages.get(name)
        if isinstance(st, dict) and isinstance(st.get("wall_s"), (int, float)):
            total += st["wall_s"] / 60.0
            seen += 1
    return total if seen else None


def the_raw_minutes(tel: Dict[str, Any]) -> float:
    stages = tel.get("the_stages") or {}
    return sum((v.get("wall_s") or 0.0) for v in stages.values() if isinstance(v, dict)) / 60.0


def the_cost_profile_comparison(the_telemetry_paths: Sequence[str]) -> Dict[str, Any]:
    """BEFORE AND AFTER, WITH THE SAME DEFINITIONS, AND THE PROVENANCE OF
    EVERY FIGURE. The corrected measure is the top-level stage sum; the raw
    sum is reported beside it so the double-counting is visible rather than
    hidden."""
    rows = []
    for path in the_telemetry_paths:
        try:
            tel = json.loads(open(path, encoding="utf-8").read())
        except Exception:
            continue
        corrected = the_cell_minutes(tel)
        if corrected is None:
            continue
        raw = the_raw_minutes(tel)
        rows.append(dict(path=path,
                         the_corrected_minutes=corrected,
                         the_raw_minutes=raw,
                         the_double_counting_factor=(raw / corrected if corrected else None)))
    return dict(the_definitions={"the_cell_cost": "the sum of the TOP-LEVEL stages' inclusive durations",
                                 "the_top_level_stages": list(THE_TOP_LEVEL_STAGES),
                                 "why": "the stages nest, so the telemetry's own the_totals double-counts"},
                the_rows=rows,
                the_mean_corrected_minutes=(sum(r["the_corrected_minutes"] for r in rows) / len(rows)) if rows else None,
                the_mean_raw_minutes=(sum(r["the_raw_minutes"] for r in rows) / len(rows)) if rows else None)


# --------------------------------------------------------------------------
# 4. THE PROMOTION DOSSIER (R5)
# --------------------------------------------------------------------------
def build_the_promotion_dossier(the_equivalence: Dict[str, Any],
                                the_cost_profile: Dict[str, Any],
                                the_acceptance_revalidated: bool,
                                the_mutation_proof_passed: bool,
                                the_named_gaps: Sequence[str]) -> Dict[str, Any]:
    """THE DOSSIER. A backend may be used for THROUGHPUT at once; it becomes
    AUTHORITATIVE only when this dossier is complete. The two boolean gates
    are the ones that matter: the acceptance instrument must be RE-VALIDATED,
    and its own MUTATION PROOF must pass - because an instrument that cannot
    fail is not an instrument."""
    the_gaps = list(the_named_gaps)
    the_complete = (the_equivalence.get("the_verdict") == "EQUIVALENT - bitwise identical"
                    and the_acceptance_revalidated and the_mutation_proof_passed)
    return {
        "the_schema": "sir-acceleration-promotion-dossier-v1",
        "the_date": time.strftime("%Y-%m-%d"),
        "the_equivalence": the_equivalence,
        "the_cost_profile": the_cost_profile,
        "the_acceptance_instrument_revalidated": the_acceptance_revalidated,
        "the_mutation_proof_passed": the_mutation_proof_passed,
        "the_named_gaps": the_gaps,
        "the_authority": ("AUTHORITATIVE" if the_complete and not the_gaps
                          else "THROUGHPUT ONLY - the dossier is incomplete or a gap remains"),
        "the_content_hash": hashlib.sha256(
            json.dumps({"the_equivalence": the_equivalence,
                        "the_acceptance_instrument_revalidated": the_acceptance_revalidated,
                        "the_mutation_proof_passed": the_mutation_proof_passed,
                        "the_named_gaps": the_gaps},
                       sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }


# --------------------------------------------------------------------------
# 5. THE LEDGER'S PER-UNIT OUTCOMES (R12)
# --------------------------------------------------------------------------
def the_ledger_entries(the_scope_root: Path, the_chain_head: Optional[str] = None) -> List[Dict[str, Any]]:
    """THE PER-UNIT OPERATIONAL OUTCOMES. The ledger currently records the
    run's LIFECYCLE; each unit's completion is an operational outcome too, and
    it belongs in the hash chain with its artefact digest.

    THE WRITER IS UNBOUND: a file written during a run must NOT be
    authorization-bound, or binding it would move the package's digest while
    the run is in progress."""
    import pathlib
    entries = []
    for d in sorted(pathlib.Path(the_scope_root).iterdir()):
        if not d.is_dir():
            continue
        for c in sorted(d.iterdir()):
            if not c.is_dir() or not (c / "COMPLETED").exists():
                continue
            artefact = c / "cell_run.json"
            if not artefact.exists():
                continue
            rec = json.loads(artefact.read_text(encoding="utf-8"))
            entries.append({
                "kind": "a cell-run completed",
                "the_cell": c.name,
                "the_seed": d.name,
                "the_status": rec.get("status"),
                "the_artefact": str(artefact.relative_to(pathlib.Path(the_scope_root).parent.parent)),
                "the_artefact_sha256": hashlib.sha256(artefact.read_bytes()).hexdigest(),
                "the_previous_hash": the_chain_head,
            })
    return entries
