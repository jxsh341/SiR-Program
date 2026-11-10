# SIR M1 — Requirements for the ALS Agent (WP3)

**These are requests to the ALS development agent. The Hybrid agent does not modify ALS.**
Statuses follow `INTEGRATION_COMPATIBILITY_REGISTER.md` (a requirement is REQUESTED, never
PASS, until delivered and verified in the ALS repository).

## Already verified (no action needed)

- `als_step(graph, state) -> (ALSFrame, state)` — A1 ADAPTED-PASS
- per-node features `[B,N,F]`, no pooling — A2 PASS
- state carries across calls, differentiable — A4 PASS
- learning untouched by adapter; OwnershipRegistry/UpdateArbiter — A6 PASS
- graph-schema adaptation incl. disjoint-union batching — A7 PASS

## Requests

| ID | requirement | status | why M1 needs it |
|---|---|---|---|
| REQ-ALS-1 | A documented external activity input port (ALS reading Icarus-derived signals directly, not only via the interim reserved node-feature column) | REQUESTED (register A3 BLOCKED; E0 column bypass proven) | M1 phase 2 / E1 / E3 use the clean route; phase 1 can proceed on the interim route (OD-2) |
| REQ-ALS-2 | Checkpoint completeness (WP1 §E.1, Gap 4): add RNG (python/numpy/torch) + environment-step state to `save_checkpoint`, plus a `resume()` that re-enters mid-run deterministically; validated by a registered interrupted-resume experiment, bit-exact vs uninterrupted control (the §8u pure-control pattern) | NEW — current checkpoints omit RNG/env-stream; resume is episode-aligned only (12/12 reproduction @1e-6 at boundaries, `verify_reproducibility.py`) | M1 continuity criterion E needs deterministic resume inside the checkpoint contract (CTR-PERSIST-1) |
| REQ-ALS-3 | Query/status API (WP1 §E.2): wrap `load_checkpoint` + `capture_trial_states` + `boundary_statistics` as a versioned `inspect_state(checkpoint)` | NEW — the machinery exists and is tested; the wrapped external contract is not | CTR-COORD-ALS-1 evaluation probes and criterion controls without depending on internals |
| REQ-ALS-4 | Register a goal/progress probe before any goal-capability claim (WP1 §E.3): ridge-decode a defined progress variable + causal substitution test | NEW — a measurement, not a module; WP1 classifies goal representation ABSENT (code search) | settles whether ALS state can ever host progress fields; M1 keeps goals coordinator-owned unless this probe says otherwise |
| REQ-ALS-5 | One registered reward-pathway experiment (reward-weighted loss or policy-gradient arm) on the existing cue task — `policy_gradient_loss` exists but is unused (WP1 §E.4) | NEW — reward is recorded but never in the loss | post-M1 action-selection research; **not** an M1 requirement |
| REQ-ALS-6 | Declare the integration memory boundary (WP1 §E.5): what enters via `GraphData`/adapters, what serializes via checkpoints | NEW — documentation-level | precision of CTR-COORD-ALS-1 / CTR-PERSIST-1 |

## Explicit non-requirements

M1 does **not** ask ALS for: a persistent memory store (WP1 Gap 1 — ABSENT by code
search; a design study, post-M1, and not M1-blocking), reasoning, planning, reward-driven
action selection, or any change to existing validated experiments or the frozen D800
reference configuration. ALS's M1 role is: causally verified working memory (state
capture/query/modify/restore, substitution flips behaviour), intermediate-state
maintenance across delays, and measured, guardable across-episode adaptation — all
WP1-DEMONSTRATED.
