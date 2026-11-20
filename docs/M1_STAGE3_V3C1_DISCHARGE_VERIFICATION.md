# V3-C1 Discharge Verification — consolidated-review condition closed

**Condition (from `M1_STAGE3_V3_CONSOLIDATED_INDEPENDENT_REVIEW.md`):** the journal contract
must match what the coordinator actually emits — `action_selected` (action + rationale),
`replan` (prev/new plan hashes), `state_belief` (represented state at the decision boundary),
plus `plan_hash` on `plan` entries — as genuine in-loop events, with tests proving emission
point, schema validity, hash correspondence, journal ordering, and unchanged consistency checks.

## Implementation (all in `src/m1/coordinator.py`, scope per `authorization/v3c1_source_modification_2026-11-14.json`)

- `state_belief` — emitted in `step_once` stage 4→5 boundary (after goal selection, before
  planning), carrying step, current_goal, position, inventory, door_open, replans,
  current_plan_id/hash, believed resource_position, beliefs tail.
- `action_selected` — emitted in `_next_action` at selection time (planned path and the
  greedy control path), carrying action, goal, plan_id, plan_hash, reason.
- `plan` entries now carry `plan_hash` = SHA-256 of {plan_id, revision, ordered steps}.
- `replan` — emitted only when a BLOCKED actually invalidated the previous plan
  (`_replan_pending` flag set in `_evaluate`, consumed at the next planning), with
  prev_plan_hash / new_plan_hash / revision / trigger. Goal-change replans deliberately do
  NOT emit `replan` (self-caught during testing: revision-based detection over-counted 3 vs 1;
  fixed with the explicit flag).

## Test evidence (re-run by reviewer after implementation)

- New V3-C1 tests (5) in `tests/test_m1_stage3_v3_instrumentation.py`: schema validity of all
  four kinds; action_selected precedes its action_result with matching op and non-empty reason;
  one state_belief per step with perception → state_belief → action_selected ordering; a genuine
  BLOCKED→replan episode (obstacle injected at the exact pending move target) whose replan
  event hashes match real journalled plans (prev revision < new revision, new entry precedes the
  replan entry); consistency checks all pass with and without obstacle.
- **Targeted: 23/23 passed (exit 0). Full suite: 256 passed, 5 skipped (exit 0).** No test
  engages the spike guard or real substrates.

## Hashes after V3-C1 (recomputed)

- runner `src/m1/stage3_matrix_v2.py` = `a232bff0cca2926e29199f354c7128478d2f667cd99078e6ca885a2e43a74606` (unchanged)
- `src/m1/scenario.py` = `b210eb4f45475d0f40bfd527a7a1c0124cfaef74c26dd8ea201173d30c33b0fc` (unchanged)
- `src/m1/coordinator.py` = `0b848c28a088b45bf69b13d588116a2d32908bc912a2f28f7addf78bfe842311` (new — V3-C1)
- `src/m1/attempt_ledger.py` = `65c8c9d5…` (unchanged since validated R1)
- tests/test_m1_stage3_v3_instrumentation.py = `022d1c6a…`

## Preservation re-verified after the change

- v1 + frozen-v2 manifest pinned files: **0 mismatches** (coordinator.py is not pinned by either
  frozen manifest; the runner remains hash-bound against the old execution authorization).
- Crashed v2 `execution/` byte-identical to `audit/v2_execution_manifest.json`: **True**.

## Status

**V3-C1 DISCHARGED.** The consolidated review's only condition is closed; no material design
change was introduced, so per the agreed working approach no broad re-review is required.
Remaining gates (unchanged): freeze of the complete v3 package, then explicit execution
authorization binding the final runner/coordinator/protocol/seed-manifest hashes. **No freeze and
no execution has occurred.** M1 NOT QUALIFIED; SiR Level 1 — Experimental Integration.
