# Independent Verification — R2 Amendment 1

**Scope:** verify `docs/M1_STAGE3_V3_R2_BC_FAILURE_INVESTIGATION.md` (Amendment 1) against the
source and the immutable v2 execution. **This review bundles nothing else: no R1 implementation, no
source modification, no experiment, no freeze, no authorization.**

## Check 1 — Is H-C1 correctly excluded by the actual scenario construction? **VERIFIED**

`src/m1/scenario.py:18-33`: `maybe_inject_obstacle` computes
`route = coord.planner.path(coord.env.known_grid(), coord.env.agent, coord.env.resource_pos, True, ())`
and injects `route_obstacle_cell(route)`. `planner.route_obstacle_cell` (`planner.py:31-44`)
**iterates `route` and returns a route member** — the injected cell is on the planner's route by
construction, injected mid-episode once `door_open` is true. Static recomputation on seeded
environments confirms the property (`obstacle_cell ∈ route` whenever a cell is picked).
Clarification (C2): "the route" is the planner's route **at injection time**, from the agent's
current position with its current knowledge — which can differ from the earlier executed plan's
route. That divergence is precisely the residual case Amendment 1 keeps open (H-C1 residual:
cell on the injection-time route, avoided by the executed path with no recorded replan). The
observed `obstacle_cell=[3,4]` in 5/5 is consistent with a shared env layout across the obstacle
units (`unit_id` embeds `env_seed`; allocations in the seed manifest). H-C1 as "off-route
placement" is correctly excluded.

## Check 2 — Are H-C2a/b/c distinguishable with the proposed read-only methods? **VERIFIED, with a stated limit**

The discriminators exist and are code-inspectable:
- **Replan trigger:** only `result.error_code == "BLOCKED"` increments `state.replans`, clears
  `current_plan`, and appends a `replanned` unresolved-problem (`coordinator.py:485-495`);
  re-planning in `_next_action` fires when the plan is missing/empty or `_plan_stale`
  (`coordinator.py:340-353`, `420+`); `plan_changed` is computed as pre/post plan action-list
  inequality (`experiment.py:263`).
- **Detection path:** whether an obstacle cell reaches `observation.known_blocked` /
  `env.reveal_blocked` and whether `_plan_stale` treats it as invalidation is directly inspectable
  → separates H-C2a (signal never generated) from H-C2b (signal generated, no replan trigger).
- **Recording:** `evaluation.py:48` derives `replans` as (#journal `plan` entries − 1) while
  `stage3_matrix_v2.py:579` reports `state.replans` — a journal-vs-state discrepancy is the
  H-C2c test. **Limit (made explicit as C3):** v2 does not persist the coordinator journal
  (in-memory; `subsystem_journal` was `None` on task units), so v2 summaries alone cannot
  separate H-C2b from H-C2c — exactly why Amendment 1 §3 restricts the executed-path evidence to
  persisted summaries and defers hypothesis separation to code-path inspection + the v3
  full-journal requirement. The amendment does not overclaim; it is consistent.

## Check 3 — Does the methodology avoid recovering executed trajectories from missing logs? **VERIFIED**

Amendment 1 §3(2) states explicitly that v2 persists no step-level trajectories and that the
executed path is reconstructable only from summary fields (`steps`, `replans`, `plan_changed`,
`obstacle_cell`, `objective_complete`, `repeated_successful_actions`, `state_hash`,
`journal_hash`), with H-C2a/b/c resolved by code-path inspection + summary correlation, "not by
trace replay". No v2 trace-level claim is made anywhere in the amendment. Consistent with the
persisted artefacts (verified: attempt journal blocks contain only runner `attempt_start`/
`attempt_end` events).

## Check 4 — Are the v3 observability requirements precise enough to be testable? **PARTIAL → condition C1**

Amendment 1 §4 correctly lists *what* must be persisted (perception; state belief per step;
action-selection rationale; failed-assumption recognition; plan changes with before/after plans;
whether the action corrected the situation). As prose it is a requirement, not yet a test. It
becomes testable only when formalized in the v3 preregistration as: required journal entry
`kind`s with required fields (e.g. `perception`, `state_belief`, `action_selected{action, reason}`,
`evaluation{error_code, assumption_failed}`, `plan{plan_id, revision, plan_hash}` /
`replan{prev_plan_hash, new_plan_hash}`), plus invariants: `verify_journal_block` passes on the
persisted per-attempt coordinator journal; `subsystem_journal` non-null on every task attempt;
`replans == (#plan entries − 1)` and `plan_changed == (pre != post)` consistency checks.

## Verdict: **PASS WITH CONDITIONS**

- **C1:** formalize the §4 observability list into the testable journal schema + invariants above,
  inside the v3 preregistration (not retrofitted to v2).
- **C2:** clarify that "planned route" in §2 means the planner's route at injection time from the
  current position/knowledge (the residual executed-vs-injection divergence stays in scope).
- **C3:** state explicitly in R2 that v2 persisted summaries cannot separate H-C2b from H-C2c; the
  v3 full-journal persistence requirement is what makes them separable.

With C1–C3 recorded, R2 Amendment 1 is verified: H-C1 exclusion is sound, the H-C2a/b/c
decomposition is distinguishable by the proposed read-only methods, the methodology claims only
what v2 actually persisted, and the observability requirements are the right content pending
formalization. Frozen v2 verdicts (B FAIL, C FAIL) and the M1 NOT QUALIFIED outcome are unchanged.
Position: R1 READY (spec), R2 PASS WITH CONDITIONS (this verification), R3 APPROVED AS DESIGN.
No implementation, source change, freeze, execution or authorization is granted by this review.
