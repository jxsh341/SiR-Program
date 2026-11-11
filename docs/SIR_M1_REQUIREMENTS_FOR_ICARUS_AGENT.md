# SIR M1 — Requirements for the Icarus Agent (WP3)

**These are requests to the Icarus development agent. The Hybrid agent does not modify
Icarus.** Icarus is referenced at `7657c5e` (WP2 audit commit). Per WP2: a reference patch
demonstrated in Hybrid (`requirements/reference/lif_stateful.py`) is **not** adoption into
Icarus.

## Already verified (no action needed)

- Versioned entry point, API v1.0.0, `SCHEMA_VERSION = 1`; `from_snapshot()` loads
  learned state (register I9) — covers learned-state checkpointing for M1.
- Plasticity genuinely applied, confined to existing structural edges, disarmable
  (I5–I7); deterministic under seed (I8); phase lifecycle (I10).
- WP2-DEMONSTRATED capabilities M1 relies on: associative learning via local plasticity,
  synaptic retention, cue-triggered retrieval, selective/graded erasure, closed-loop
  embodied conditioning.

## Requests

| ID | requirement | status | why M1 needs it |
|---|---|---|---|
| REQ-ICA-1 | Stateful stepping API adopted **in the Icarus repo** | **DELIVERED — VERIFIED** (Icarus @ `be845c0`, API v1.1.0) | coordinator stepping with carried state (CTR-COORD-ICA-1); needed for E2 and M1 temporal stages |
| REQ-ICA-2 | Per-neuron drive channel | **NOT DELIVERED** (phase-2/E2; OD-9) | differentiated drive |
| REQ-ICA-3 | Per-timestep spike output | **NOT DELIVERED** (phase-2) | fine-grained inter-system timing |
| REQ-ICA-4 | Segmented-vs-continuous equivalence **measured**, not assumed | **DELIVERED AS A MEASUREMENT — NEGATIVE** (Icarus @ `be845c0`) | fixes the M1 equivalence boundary by evidence (OD-1) |
| REQ-ICA-5 | Adopt `fly/api.py` as the coordinator-facing surface; weight-hash + trial_index in every `Observation` | **ALREADY SATISFIED** at v1.0.0; v1.1.0 is backward-compatible (accepts 1.0.0 checkpoints) | CTR-COORD-ICA-1; this is the M1 integration surface |
| REQ-ICA-6 | Preregistered experiments: delayed-match-to-sample retrieval; two-hop dependency chain (scrambled-intermediate control) | **NOT DELIVERED** (experiments, not code; coordinator keeps multi-step computation meanwhile) | decides whether Icarus can ever own multi-step computation |
| REQ-ICA-7 | Full-simulation-state checkpoint (membrane + refractory + RNG + time) **only if** M1 requires mid-simulation resume | **NOT DELIVERED — NOT NEEDED**: the measured equivalence boundary is trial/episode, so trial-level resume is the stated contract | OD-1 |
| REQ-ICA-8 | Learnability-regime characterization across the 15 candidate circuit types | **NOT DELIVERED** (the open scientific question; P1 predictor failed 4/6) | criteria A/D must run inside the characterized regime (OD-10) |
| REQ-ICA-9 | Stable external contracts for acquisition, cue presentation and erasure | **DELIVERED — VERIFIED** (Icarus @ `be845c0`, API v1.1.0) | CTR-COORD-ICA-1 |

### Delivery evidence, as independently re-read by the Hybrid agent

**REQ-ICA-1.** `StatefulStepper` plus an **additive** `init_v_mV` array path in
`fly/dynamics/lif.py`; the existing scalar path is bit-identical and is test-pinned
(`tests/test_api_m1.py::test_scalar_init_v_path_bit_identical_to_before`). API v1.1.0,
`SCHEMA_VERSION` unchanged (1), `ACCEPTED_API_VERSIONS = {"1.0.0", "1.1.0"}` — the
Hybrid agent read these directly from `fly/api.py` L39–41. 8 M1 tests in
`tests/test_api_m1.py`; 206/206 tests green at `be845c0`.

**REQ-ICA-4 — measured, and negative.** Segmented stepping is **NOT spike-equivalent**
to one continuous call: per-call RNG restarts each segment, measured over three seed
bases (42/7/1234) as continuous 30/34/40 spikes vs carried 51/28/46. Pinned in
`tests/test_api_m1.py::test_segmented_not_spike_equivalent_but_deterministic` and
documented in `docs/SUBSYSTEM_API.md` L89–94. **The supported equivalence boundary is the
trial/episode boundary; mid-episode Icarus resume is not claimed.** This closes OD-1 by
evidence rather than by assumption.

**REQ-ICA-9.** `acquire(cue, drive, n_trials, seed_base) -> {id, footprint_sha256,
weight_hash}` (requires learning armed), `present_cue(cue) -> {associations, confidence}`,
`erase(id, amount)`; the association registry round-trips through state export/import.
Behaviour is the DEMONSTRATED P2/P3/P4b/L6a set — real-snapshot sanity: pristine → 0 Hz,
pristine hash `384406e9278ae0c0` intact.

**Change footprint.** No dynamics, plasticity, harness or results were changed; the only
core-file edit is the additive `init_v_mV` array branch, verified bit-identical on the
existing path.

## Explicit non-requirements

M1 does **not** ask Icarus for: reversal learning (NEGATIVE — coincidence waste, traced
spike-level; do not design M1 tasks that require reversal from Icarus), transfer beyond
the characterized regime (P1 NEGATIVE-ACQUISITION), multi-step/compositional reasoning,
goals, planning, reward-driven action selection, an episodic memory store, or
mid-simulation process continuity (full sim state ABSENT by design; see REQ-ICA-4/7).
Those are research items (WP2 §E–F), not patches. Icarus's M1 role is exactly its
demonstrated role: the adaptive spiking association-and-memory-editing substrate inside a
coordinator-owned loop, interfaced via `fly/api.py`.
