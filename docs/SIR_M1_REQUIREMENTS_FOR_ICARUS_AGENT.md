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
| REQ-ICA-1 | Stateful stepping API adopted **in the Icarus repo** (the proven reference lives at Hybrid's `requirements/reference/lif_stateful.py` but is NOT adopted — WP2 Inv 7 caveat) | REQUESTED (register I1) | coordinator stepping with carried state (CTR-COORD-ICA-1); needed for E2 and M1 temporal stages |
| REQ-ICA-2 | Per-neuron drive channel | REQUESTED (register) | differentiated drive; M1 phase 1 uses population rates only (OD-9), so this is phase-2/E2 |
| REQ-ICA-3 | Per-timestep spike output | REQUESTED (register) | fine-grained inter-system timing; phase-2 |
| REQ-ICA-4 | Segmented-vs-continuous equivalence test (WP2 §E.1): N short calls with carried `init_v_mV`/spike carryover vs one long call over the same total simulated time — a **test**, not a redesign (`simulate_lif` is per-call stateless by design) | NEW — **UNTESTED** at `7657c5e`; a correctness risk for any coordinator that steps the substrate in chunks | OD-1; required before any mid-simulation resume claim |
| REQ-ICA-5 | Adopt `fly/api.py` v1.0.0 (schema v1) as the coordinator-facing surface; keep weight-hash + trial_index in every `Observation` (already done at `7657c5e`) | DEMONSTRATED at repo level (10 contract tests, hash-verified cross-process load + tamper detection); Hybrid adoption verified in the register | CTR-COORD-ICA-1; this is the M1 integration surface |
| REQ-ICA-6 | Preregistered new-capability experiments (WP2 §E.3): (a) delayed-match-to-sample retrieval on the existing closure; (b) two-hop dependency chain (cue → intermediate → readout), control = scrambled intermediate mapping | NEW — multi-step/compositional reasoning ABSENT; no battery exists. These are experiments, not code changes | decides whether Icarus can ever own multi-step computation; M1 keeps that coordinator-owned meanwhile |
| REQ-ICA-7 | Full-simulation-state checkpoint (membrane + refractory + RNG + time) **only if** the M1 spec requires mid-simulation resume | CONDITIONAL — full sim state ABSENT by design (`lif.py:141` reinitializes `v` each call); only weights/trial-level resume exists | OD-1; trial-level resume suffices for M1 as specified |
| REQ-ICA-8 | Learnability-regime characterization across the 15 candidate circuit types (WP2 §E.5): what predicts acquisition AND erasability — the held-out accessibility predictor failed (P1 NEGATIVE-ACQUISITION, 4/6) | NEW — the open scientific question of the substrate | criteria A/D must run inside the characterized regime (OD-10) |
| REQ-ICA-9 | Stable external contracts `present_cue(cue) -> {associations, confidence}` and `erase(id, amount)` at the API level | NEW — the behaviour is DEMONSTRATED (P2 8/8, P3 16/16, P4b 4/4, oracle-clean L6a/A3 44/44); the versioned contract is not yet exposed | CTR-COORD-ICA-1 |

## Explicit non-requirements

M1 does **not** ask Icarus for: reversal learning (NEGATIVE — coincidence waste, traced
spike-level; do not design M1 tasks that require reversal from Icarus), transfer beyond
the characterized regime (P1 NEGATIVE-ACQUISITION), multi-step/compositional reasoning,
goals, planning, reward-driven action selection, an episodic memory store, or
mid-simulation process continuity (full sim state ABSENT by design; see REQ-ICA-4/7).
Those are research items (WP2 §E–F), not patches. Icarus's M1 role is exactly its
demonstrated role: the adaptive spiking association-and-memory-editing substrate inside a
coordinator-owned loop, interfaced via `fly/api.py`.
