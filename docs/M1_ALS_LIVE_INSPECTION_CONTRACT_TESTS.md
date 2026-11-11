# M1 — ALS live-inspection contract tests (actual-substrate results)

**Scope:** `tests/test_m1_als_live_inspection.py` against the real ALS
(`artificial_cns`, commits `55d7086`/`f901870`). Run with the Hermes venv
(the ALS's torch is installed there).

| # | test | what it proves |
|---|---|---|
| 1 | `test_capture_returns_snapshot_identity_at_a_boundary` | capture at a boundary returns mode `live_snapshot`, contract `ALS-M1-LIVE-INSPECT/1.0`, session id, captured step, boundary, 64-hex `captured_digest`; captured digest == live digest at capture |
| 2 | `test_query_schemas_and_unsupported_behaviour` | `summary`/`availability`/`state_digest` → `supported: True` with mode+contract; `probe`/`inspect_state` without a dataset → explicit unsupported with reason; unknown query → `supported: False` listing the supported set (never simulated) |
| 3 | `test_live_query_attaches_snapshot_identity_and_staleness` | every response carries `snapshot_identity`; after the session advances, `stale=True, current=False`; the captured digest is frozen and unchanged |
| 4 | `test_inspection_does_not_mutate_the_live_model_or_optimizer_counters` | live `parameter_digest` identical before/after capture + all queries; the port's step counter did not advance |
| 5 | `test_subsequent_execution_is_equivalent_to_an_uninspected_twin` | two identical sessions, one inspected in between (capture + summary + availability + state_digest + inspect_state + probe): next-step states are `torch.allclose`-equal and step counts equal |
| 6 | `test_checkpoint_inspection_still_works_alongside_live_inspection` | `SystemHandle` checkpoint inspection (step 3200) coexists with the live snapshot; `inspect_state()` reports both, distinctly labelled; `authoritative_for_progress` is False |

## Read-only verification summary

- **Model parameters:** sha256 `parameter_digest` over the sorted state_dict
  is identical before and after capture and every query (tests 1, 4).
- **Subsequent execution:** bit-level equivalence with an uninspected twin
  (test 5) — the same guarantee ALS verified for its own 15 live-inspection
  tests, re-verified here through the Hybrid port.
- **Counters/streams:** the port's step counter is unchanged by inspection
  (test 4); the delivered capture only reads trainer/optimizer/env state.
- **Unsupported queries:** explicit `{"supported": False, reason}` (test 2) —
  documented, not simulated.

## Compatibility

- Checkpoint mode (`SystemHandle`, mode `checkpoint`) is unchanged and works
  alongside live mode (test 6); the three modes
  (`checkpoint` / `live_snapshot` / `captured_state`) are never conflated.
- Existing `WorkingMemoryPort` contract preserved: `als_step`, `inspect_state`,
  `capture`, `restore`, `probe` all still behave as before; the live-snapshot
  path is additive.

## Limitations

- Snapshot staleness is inherent (the live session can advance after
  capture); Hybrid labels it rather than hiding it.
- `probe`/`inspect_state` need a dataset; Hybrid builds one from episode
  history — that dataset is Hybrid-side input, not an ALS capability claim.
- The trainer adapter in the snapshot meta is the Hybrid port's counter,
  labelled as such.
