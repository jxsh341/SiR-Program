# v3 Journal Schema and Consistency Contract (C1 — formal, testable)

**Status:** engineering contract for the v3 package. Not a frozen protocol element until the v3
preregistration is frozen under authorization.

## 1. Journal entry schema (every entry, all actors)

Required fields on every entry: `seq: int` (0-based, contiguous), `actor: str`, `kind: str`,
`payload: dict`, `prev_hash: str` (64-hex, GENESIS for seq 0), `hash: str` (64-hex chain).
Verified by `ExecutionJournal.verify_chain()` and `verify_journal_block`.

Required `kind`s per cognitive-loop stage (coordinator actor unless noted):

| kind | actor | required payload fields |
|---|---|---|
| `perception` | coordinator | `observation` (full observation dict) |
| `state_belief` / beliefs | coordinator | `step`, `current_goal`, beliefs |
| `retrieval` / `icarus_retrieval` | coordinator/icarus | association id, readout_hz, retrieved, classification, env_state_hash |
| `plan` | coordinator | `plan_id`, `revision`, `steps` (action list), `plan_hash` |
| `action_selected` | coordinator | `action`, `reason` (which goal/dependency drove it) |
| `action_result` | environment | `op`, `error_code`, `details` |
| `evaluation` | coordinator | `match`, `error_code`, `message`, `consecutive_failures`; on mismatch also `assumption_failed` |
| `replan` | coordinator | `prev_plan_hash`, `new_plan_hash`, `trigger` (e.g. BLOCKED cell) |
| `obstacle_injected` | environment | `at`, **`route`** (injection-time planned route — C2) |
| `perturbation` | environment | `perturbation`, `plan_before`, `plan_after` |
| `stop_and_report` | coordinator | `reason` (e.g. GOAL_UNREACHABLE:...) |

## 2. Persistence rule (C1)

Every attempt's outcome carries `journal_entries` (the complete ordered entries) and the runner
persists them as the attempt's `subsystem_journal` block (hash-chained, verified on load).
Implemented for all task families in the v3-candidate runner; tested by
`tests/test_m1_stage3_v3_instrumentation.py`.

## 3. Consistency invariants (machine-verifiable, recorded per attempt in `consistency_checks`)

- `journal_chain_valid` — chain verifies.
- `plan_entries_cover_replans` — #`plan` entries ≥ max(1, replans).
- `obstacle_injection_recorded` — every injection has a journal entry with `route`.
- `plan_at_injection_recorded` — the plan active at injection is captured
  (`plan_at_injection`, `plan_after_injection`).
- v3 preregistration additionally requires: `replan` entries carry before/after plan hashes;
  `plan_changed` is computed for ALL families (not only perturbation).

## 4. Historical limit (C3, preserved)

v2 persisted no step-level trajectories; H-C2b vs H-C2c remain indistinguishable from v2
evidence. This limitation is recorded permanently in the v2 audit and is not repaired
retroactively.
