# M1 — Stage 2 progress report (2026-11-11)

**Scope:** Hybrid repository only (`C:\Users\user\SIR program`). ALS and Icarus
source repositories untouched (Icarus tree verified clean at `8a757c7`).

## Work completed

**WP A — ALS live inspection (ALS-M1-LIVE-INSPECT/1.0)**
- Inspected the delivered commits (`55d7086`/`f901870`): capture signature,
  boundaries, query dispatch, digest semantics — recorded in
  `docs/M1_ALS_LIVE_INSPECTION_INTEGRATION.md`.
- `real_als.py`: `capture_live_snapshot()`, `live_query()` with per-response
  `snapshot_identity` (mode, contract version, session id, captured step,
  digest, boundary, `current`/`stale`), `inspect_state()` now separates
  checkpoint / live-snapshot / live-state layers, checkpoint save/restore
  carries the snapshot record.
- Coordinator stage 2 captures at every stage-2 boundary, queries the
  supported set + one deliberately unsupported query, stores
  `state.als_inspection` (owner ALS), journals `als_live_inspection`.
- 6 real-substrate contract tests PASS, incl. read-only proof (digest
  invariance) and uninspected-twin equivalence.

**WP B — ICA-M1-1 location mapping**
- `src/m1/location_mapping.py`: deterministic cell→location→cue mapping pinned
  verbatim to `8a757c7` (GNG521/15957+16327, GNG491/14094, GNG557/12595,
  GNG610/128102; innate 0.0 Hz; threshold 41.5 Hz; readout 10331), with
  provenance and collision checks.
- `real_icarus.py`: `acquire_location()`, `retrieve_location()` (real
  `fly/api.py` cue presentation; retrieval judged by frozen threshold +
  association-registered + innate-baseline checks; classification correct /
  wrong-cue / innate / unsupported), `location_of()`, `registered_locations`.
- Coordinator stage 3 resolves the resource cell and journals
  `icarus_retrieval` with cue id, readout, threshold, mapping id/version, env
  hash; `state.icarus_retrieval` (owner Icarus) kept separate from ALS state.
- Real-substrate test (Icarus venv, opt-in): acquire L_A → retrieve ≥41.5 Hz →
  wrong-cue control → 5 blank trials stable → **PASS**. Fast mapping tests PASS.

**WP C — unified cognitive state**
- `cognitive_state.v1` extended with `als_inspection` and `icarus_retrieval`
  fields (defaults keep old checkpoints loadable); ALS working memory and
  Icarus associative memory remain separate contributors, both labelled with
  `owner`.

**WP D — runner audit**
- Fixed: `experiment.py` journal `kind=` collision (had been crashing the
  reference matrix — re-run now ALL PASSED); missing import in `real_icarus.py`;
  dataset dims for live queries. Audit + attribution + control integrity in
  `docs/M1_REAL_SUBSTRATE_QUALIFICATION_AUDIT.md`.

**WP E — qualification preparation**
- `docs/M1_REAL_SUBSTRATE_QUALIFICATION_PLAN.md` updated (Stage 2 §6:
  integration status, authorization gates, disjoint seed base 4_000_000+,
  Clopper–Pearson CIs, config/NumPy fingerprint, seed-disjointness assertion).
- `docs/M1_REAL_SUBSTRATE_QUALIFICATION_STATUS.md`: verdict **B — INTEGRATED
  WITH EXPLICIT LIMITATIONS**.

**WP G — journal/provenance**
- New journal event kinds `als_live_inspection` (contract version, session id,
  captured step, captured digest, boundary, task position, env hash, per-query
  support flags, unsupported example) and `icarus_retrieval` (location id, GRN,
  cue ids, readout, threshold, classification, mapping id/version, env hash).
  Hash chain verified in tests.

## Tests

- New: `tests/test_m1_als_live_inspection.py` (6, real ALS),
  `tests/test_m1_location_mapping.py` (5 fast + 1 real substrate opt-in),
  `tests/test_m1_stage2_integration.py` (4; Icarus side uses a LABELLED mock
  for the fast path — real substrate covered by the opt-in test).
- Full suite `pytest tests/`: PASS (background run, see commit).
- Reference experiment re-run: ALL PASSED → `prototypes/results/m1_experiment.json`.

## External dependencies

- Icarus agent: corrected n=8 protocol (WP F) — not delivered yet; n=1 stays
  exploratory. No Icarus-side changes requested; none needed for integration.
- ALS agent: none — the delivered interface was sufficient as-is.

## Remaining tasks / recommended next actions

1. Commit Stage 2 (this commit).
2. User review of the two authorization gates (full real matrix; n=8).
3. On authorization: run the real-substrate matrix per plan §6 (seeds
   4_000_000+, all D3 controls, per-criterion reporting with CIs).
4. If a replicated-acquisition claim is needed: wait for the Icarus n=8
   corrected protocol, review it, then request execution authorization.

## Commit

Stage 2 commit on top of `9c36cd5` (Stage 1: READY WITH EXPLICIT BLOCKERS).
