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
A1, A2, A4, A7 PASS). Additions required for M1:

- `inspect_state(checkpoint) -> StateSummary` via the delivered query API
  (`inspection.SystemHandle`: probe / inspect_state / summary over any checkpoint;
  REQ-ALS-3, delivered) — read-only, for evaluation probes.
- Checkpoint completeness with RNG states, giving a deterministic `resume()` —
  **delivered** (REQ-ALS-2; E1 PASS 4/4 bit-identical across a process boundary, E1b
  mid-episode PASS by episode restart). Cross-execution state remains absent in ALS
  itself (WP1 Gap 1: no persistent store); the coordinator's persistence layer provides
  that, and ALS's contribution is the resumable checkpoint blob.
- The interim E0 route (Icarus response delivered via a reserved node-feature column,
  register A3 BYPASSED) is acceptable for M1 phase 1; the documented external activity
  port remains REQ-ALS-1 for E1/E3 and M1 phase 2.
- **ALS's state must not be used as the source of truth for progress.** The registered
  progress probe found phase strongly decodable (PC1 8/8) but not causally used
  (PC2 2/8): phase is a correlate, not a cause. The coordinator's `progress` field is
  authoritative; ALS state may corroborate but never override it.

## CTR-COORD-ICA-1 — Coordinator ↔ Icarus

Uses the demonstrated API **v1.1.0** (`API_VERSION = "1.1.0"`, `SCHEMA_VERSION = 1`
unchanged, `ACCEPTED_API_VERSIONS = {"1.0.0", "1.1.0"}`, Icarus @ `be845c0`):

- `StatefulStepper` — state in → state out, carried across calls (REQ-ICA-1, delivered).
- `icarus_step(drive, state) -> (IcarusFrame, state)` (I1 PASS in production adapter).
- `acquire(cue, drive, n_trials, seed_base) -> {id, footprint_sha256, weight_hash}`
  (requires learning armed), `present_cue(cue) -> {associations, confidence}`,
  `erase(id, amount)` (REQ-ICA-9, delivered) — the association registry round-trips
  through state export/import.
- `arm_learning()/disarm_learning()` (I7 PASS) and `checkpoint() -> snapshot_id` /
  `from_snapshot(id)` (I9 PASS) for learned-state persistence.
- **Equivalence boundary (REQ-ICA-4, measured):** segmented stepping is **not**
  spike-equivalent to one continuous call (per-call RNG restart; continuous 30/34/40 vs
  carried 51/28/46 across three seed bases). The contract therefore permits
  stateful stepping **within** a trial, but any claim of continuity, equivalence or
  resume is valid only at the **trial/episode boundary**. Mid-episode Icarus resume is
  not claimed.
- Outstanding for finer M1 timing: REQ-ICA-2 (per-neuron drive), REQ-ICA-3
  (per-timestep spikes). M1 phase 1 uses population-rate drive only.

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
