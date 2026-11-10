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
| REQ-ICA-1 | Stateful stepping API in the Icarus repo: `icarus_step(drive, state) -> (frame, state)` adopted from the proven reference implementation | REQUESTED (register I1; proven only at module level in Hybrid, not adopted) | the coordinator must step Icarus with carried state (CTR-COORD-ICA-1); needed for E2 and for M1's temporal stages |
| REQ-ICA-2 | Per-neuron drive channel | REQUESTED | differentiated drive; M1 phase 1 uses population rates only (OD-9), so this is phase-2/E2 |
| REQ-ICA-3 | Per-timestep spike output | REQUESTED | fine-grained inter-system timing; phase-2 |
| REQ-ICA-4 | Evidence that segmented execution equals one continuous run (same total simulated time), and complete simulation-state serialization incl. RNG, eligibility/plasticity state, simulation time | NEW — WP2 Inv 6 marks this PARTIALLY DEMONSTRATED | OD-1: decides whether M1 can ever move beyond action-boundary recovery; also required for trustworthy resume |
| REQ-ICA-5 | Generalisation evidence for cue-triggered retrieval beyond the tested conditioning task (different cue channels, interference probes) | NEW — WP2 lists general-purpose retrieval as partially demonstrated/absent | M1 criterion A uses cue retrieval in a new task (T2); if retrieval is task-bound, criterion A's design must change — this evidence decides |
| REQ-ICA-6 | A documented `present_cue(cue) -> {associations, confidence}` retrieval contract and `erase(id, amount)` erasure contract at the API level | NEW — behaviour demonstrated, stable external contract needed | CTR-COORD-ICA-1 |

## Explicit non-requirements

M1 does **not** ask Icarus for: multi-step reasoning, planning, goals, reward-driven action
selection, episodic memory, or transfer/generalisation of learning (all WP2-ABSENT or
unresolved). Icarus's M1 role is exactly its demonstrated associative-memory and
spiking-computation substrate.
