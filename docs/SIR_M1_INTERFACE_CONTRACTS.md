# SIR M1 — Interface Contracts (WP3)

**Status:** specification. Builds on the existing, tested adapter protocols in
`src/integration/protocols.py` (`ALSFrame`, `IcarusFrame`, `SharedSignal`,
`TimingContract`, `CorrespondenceContract`, `ALSSubstrate`, `IcarusSubstrate`) and the
verified register rows A1–A7 / I1–I13. M1 adds coordinator-level contracts on top; it does
not change the subsystem-facing Protocols.

Conventions for every contract below: versioned `schema` field on every message; every
request carries `episode_id`, `step`, `request_id`; every response carries
`status: ok|error`, `error: {code, message, retryable}`; timeouts are explicit; all
messages are logged to the execution journal with provenance (sender, schema version,
timestamp in logical steps).

---

## CTR-ENV-1 — Environment ↔ Coordinator

- `observe() -> Observation` (schema `obs.v1`): full ground-truth-readable observation;
  the evaluator independently reads env state.
- `act(action: Action) -> ActionResult`: Action = `{op, params}` from the constrained
  action space; result includes success/failure and the new observation. Env transitions
  are deterministic given (state, action, seed).
- `reset(seed) -> EnvState`; `state_hash() -> str` for replay verification.
- Errors: illegal action → `error{code: ILLEGAL_ACTION}` and **no state change**.

## CTR-COORD-ALS-1 — Coordinator ↔ ALS

Uses the demonstrated adapter: `als_step(graph, state) -> (ALSFrame, state)` (register
A1, A2, A4, A7 PASS). Additions required for M1 (requests, not assumptions):

- `als_inspect(state) -> StateSummary` and `als_restore(state)` — WP1-demonstrated
  inspection/restoration, exposed read-only for evaluation probes.
- `als_save(state) -> state_blob` / `als_load(blob) -> state` across executions —
  **WP1 lists cross-execution persistence as unresolved**; required for M1 continuity
  → REQ-ALS-2 (see requirements doc).
- The interim E0 route (Icarus response delivered via a reserved node-feature column,
  register A3 BYPASSED) is acceptable for M1 phase 1; the documented external activity
  port remains REQ-ALS-1 for E1/E3 and M1 phase 2.

## CTR-COORD-ICA-1 — Coordinator ↔ Icarus

Uses the demonstrated API v1.0.0 (`SCHEMA_VERSION = 1`, register I9):

- `icarus_step(drive, state) -> (IcarusFrame, state)` (I1 PASS in production adapter).
- `present_cue(cue) -> RetrievalResult{associations, confidence}` — cue-triggered
  retrieval (WP2 demonstrated).
- `arm_learning()/disarm_learning()` (I7 PASS) and `checkpoint() -> snapshot_id` /
  `from_snapshot(id)` (I9 PASS) for learned-state persistence.
- `erase(association_id, amount)` — selective/graded erasure (WP2 demonstrated).
- Outstanding for finer M1 timing: REQ-ICA-1 (stateful stepping — noted as REQUESTED in
  the register but exercised in the production adapter), REQ-ICA-2 (per-neuron drive),
  REQ-ICA-3 (per-timestep spikes). M1 phase 1 uses population-rate drive only.

## CTR-PERSIST-1 — Coordinator ↔ Persistence layer

- `put_checkpoint(CognitiveState, journal_head, env_hash, icarus_snapshot_id, als_blob, rng) -> checkpoint_id` (atomic, versioned).
- `get_checkpoint(checkpoint_id) -> Checkpoint` with schema validation on load.
- `append_journal(entry) -> hash`; `read_journal(from_hash) -> [entries]`.
- Deterministic replay: given seed + checkpoint, the whole episode must be reproducible
  (`env.state_hash()` equality checked by the evaluator).

## CTR-EVAL-1 — Evaluation ↔ Learning (self-regulation)

Before any learned state is treated as retained knowledge, the coordinator runs a
**probe**: re-present the cue through CTR-COORD-ICA-1 and measure the behavioural
response change vs the pre-learning probe. An update that produces no measurable change
is recorded as `learning_not_verified` — never as successful adaptation. This is the
operational answer to the reviewer's requirement that the coordinator distinguish
retained knowledge from transient activity and not depend on unqualified B3 learning.

## Direct ALS↔Icarus?

**No direct channel in M1.** All exchange is coordinator-mediated `SharedSignal`s. Rationale:
(WP3 §6) a shared API does not imply shared representation or learning semantics; the
demonstrated E4 bidirectional route is research, not an M1 dependency. Revisit as open
decision OD-3 after E4.
