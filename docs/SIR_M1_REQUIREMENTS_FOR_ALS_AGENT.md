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
| REQ-ALS-1 | A documented external activity input port (ALS reading Icarus-derived signals directly, not only via the interim reserved node-feature column) | **REQUESTED** (register A3 BLOCKED; E0 column bypass proven) | M1 phase 2 / E1 / E3 use the clean route; phase 1 can proceed on the interim route (OD-2) |
| REQ-ALS-2 | Checkpoint completeness (WP1 §E.1, Gap 4): RNG (python/numpy/torch) + environment-step state in `save_checkpoint`, plus a deterministic `resume()`; validated by a registered interrupted-resume experiment, bit-exact vs uninterrupted control | **DELIVERED — VERIFIED** (ALS @ `64e3978`) | M1 continuity criterion E needs deterministic resume inside the checkpoint contract (CTR-PERSIST-1) |
| REQ-ALS-3 | Query/status API (WP1 §E.2): `load_checkpoint` + `capture_trial_states` + `boundary_statistics` wrapped as a versioned `inspect_state(checkpoint)` | **DELIVERED — VERIFIED** (ALS @ `64e3978`) | CTR-COORD-ALS-1 evaluation probes and criterion controls without depending on internals |
| REQ-ALS-4 | Register a goal/progress probe before any goal-capability claim (WP1 §E.3): ridge-decode a defined progress variable + causal substitution test | **DELIVERED AS A MEASUREMENT — causal criterion NOT met** (ALS @ `64e3978`) | settles whether ALS state can host progress fields; M1 keeps goals coordinator-owned |
| REQ-ALS-5 | One registered reward-pathway experiment (reward-weighted loss or policy-gradient arm) on the existing cue task — `policy_gradient_loss` exists but is unused (WP1 §E.4) | **NOT DELIVERED** (post-M1 action-selection research) | **not** an M1 requirement |
| REQ-ALS-6 | Declare the integration memory boundary (WP1 §E.5): what enters via `GraphData`/adapters, what serializes via checkpoints | **NOT DELIVERED** (documentation-level) | precision of CTR-COORD-ALS-1 / CTR-PERSIST-1 |

### Delivery evidence, as independently re-read by the Hybrid agent

**REQ-ALS-2 — deterministic resume.** `capture_rng_states()` / `restore_rng_states()`
exist and `rng_states` is in the checkpoint payload
(`src/artificial_system/utils/checkpoints.py` L88–167). Registered verdicts:
E1 **PASS 4/4** — the control and the resumed process are identical on every seed
(seed 0 imm 0.62/del 0.66, seed 1 0.54/0.46, seed 2 0.64/0.66, seed 3 0.52/0.34, all
values bit-identical across the process boundary); E1b **PASS** — mid-episode interrupt
recovered by episode restart, seed 0 exact. The superseded unpinned-launcher arm is
retained and shows the float drift it caused (imm 0.64/del 0.60 vs the pinned 0.62/0.66),
and the infra note was recorded **before** the re-run, per the registered rule. The
re-read was done from `results/m1_resume/*/probe_summary.json`, not from prose.

**REQ-ALS-3 — query API.** `inspection.SystemHandle` (probe / inspect_state / summary
over any checkpoint); 165 green.

**REQ-ALS-4 — the progress probe, and its negative causal outcome.** PC1 **PASS 8/8**:
trial phase is decodable from the recurrent state at Δ +0.55…+0.63 over baseline
(threshold 0.15) — the Hybrid agent re-computed Δ for all eight seeds from
`results/m1_progress/P_seed*/probe_summary.json` and confirmed 8/8. PC2 **2/8**:
treatment change-rate exceeded control on only two seeds (seeds 0 and 7); in 6/8 seeds a
phase-matched *different-instance* state moved the response more than the phase-mismatched
own state. **Consequence for M1: goal/progress representation stays coordinator-owned.**
The ALS phase signal is a decodable correlate, not a causal variable, and must not be
used as a control field. (Both terminal outcomes were pre-registered as outcomes of the
probe; nothing was rescored.)

## Explicit non-requirements

M1 does **not** ask ALS for: a persistent memory store (WP1 Gap 1 — ABSENT by code
search; a design study, post-M1, and not M1-blocking), reasoning, planning, reward-driven
action selection, or any change to existing validated experiments or the frozen D800
reference configuration. ALS's M1 role is: causally verified working memory (state
capture/query/modify/restore, substitution flips behaviour), intermediate-state
maintenance across delays, and measured, guardable across-episode adaptation — all
WP1-DEMONSTRATED.
