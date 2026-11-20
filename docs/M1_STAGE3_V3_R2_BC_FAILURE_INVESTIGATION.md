# R2 — B and C Failure Investigation (read-only; no experiments, no source changes)

**Amendment 1** — incorporates independent-review findings F-3 and F-4
(`docs/M1_STAGE3_V3_R1R2R3_INDEPENDENT_REVIEW.md`): the off-route hypothesis is excluded by
construction, the reconstruction method is corrected to what is actually persisted, and the
observability requirement is made explicit.

**Basis:** frozen v2 execution (`results/m1_stage3_v2/execution/`, immutable) + audit
(`docs/M1_STAGE3_V2_EXECUTION_AUDIT.md`). Frozen verdicts stand: **B FAIL (4/5 < 5/5), C FAIL
(0/5 replans outside [1,3])**. This document classifies causes and defines the investigation;
it does not and cannot convert B/C into passes.

## 1. Evidence extracted from the run

**C — obstacle family (5/5 FAILED):** every unit recorded `n_obstacle_injections=1`,
`obstacle_cell=[3,4]`, `replans=0`, `plan_changed=false`, `repeated_successful_actions=[]`,
`objective_complete=true`, `steps=13`, `n_errors=0`. Obstacles **were injected and recorded** —
not an injection bug.
**B — perturbation family:** `n_perturbations=1` in 5/5; verdict `ok` 4/5;
`perturbation-seed200`: `objective_complete=false`, `reported_failure=true`, `steps=5`,
`n_errors=3` → the required later-action change was not observed.

## 2. Classification and leading hypotheses

**C.** The frozen scenario places the obstacle **on the agent's planned route by construction**:
`src/m1/scenario.py:18-33` computes `route = coord.planner.path(...)` and injects
`route_obstacle_cell(route)` — so the preregistered "on the agent's route" requirement was
realized. Therefore:
- **H-C1 (off-route placement) is excluded by construction**, except for one residual case:
  `route_obstacle_cell` picked a route cell that the *executed* path then avoided without any
  recorded replan (checkable against the statically recomputed route).
- **H-C2 (replanning limitation) is the live hypothesis**, decomposed into three distinct
  architectural failures to be distinguished:
  - **H-C2a — non-detection:** the coordinator never recognized the obstacle as a planning
    invalidation (perception/evaluation gap; the invalidation never reached the planner).
  - **H-C2b — detection without replanning:** the obstacle was detected (evaluation) but the
    coordinator kept executing the original plan (no replan trigger wired on obstruction).
  - **H-C2c — silent replanning:** the plan actually changed but neither `replans` nor
    `plan_changed` was recorded — an observability/accounting failure. Both flags were false in
    5/5 while the objective still completed, so any re-planning that occurred was invisible.
  Discriminators (read-only): coordinator loop call sites (perception → evaluation → plan →
  act), planner `plan`/`path` and any replan path, journal append sites for replan/plan-change
  events, and correlation of the persisted summary fields across all 5 obstacle seeds.
  Per the WP7 deviation rule, any environment deviation is documented with implications; the
  frozen FAIL is not retroactively excused. C is coordinator/planner territory (as is B per OD-4a)
  — neither implicates ALS or Icarus.
**B.** Perturbation was delivered in 5/5; the response criterion failed only for seed 200.
Investigate whether seed 200's perturbation hit the intended intermediate and whether the
later-action comparison window captured the response; if the perturbation missed its target, that
is an environment-placement deviation (document, verdict unchanged); if it hit and the action did
not change, that is a genuine reasoning-response failure.

## 3. Investigation tasks (amended per F-4 — what is actually reconstructable)

1. **Planned route — static recomputation (no execution):** `Planner.path`/`plan` are
   deterministic (no RNG/seed usage in `planner.py`), so for each obstacle seed the planned route
   is recomputable from the seeded environment init alone. Tabulate whether
   `obstacle_cell ∈ planned route` for seeds 200–204 (expected: yes, per `scenario.py`).
2. **Executed path — persisted summaries only.** v2 does NOT persist step-level trajectories:
   attempt journal blocks contain only runner events, `subsystem_journal` was `None` on task
   units, and the coordinator journal is in-memory (`coordinator.py:77`). The executed path is
   reconstructable only from the persisted summary fields (`steps`, `replans`, `plan_changed`,
   `obstacle_cell`, `objective_complete`, `repeated_successful_actions`, `state_hash`,
   `journal_hash`). H-C2a/b/c are therefore resolved by **read-only code-path inspection plus
   summary-field correlation**, not by trace replay.
3. Reconstruct perturbation-seed200: perturbed intermediate, expected vs actual later action.
4. Produce a per-criterion classification using the frozen failure taxonomy (scientific /
   implementation / inconclusive) with file:line and artefact references.
5. Output: an investigation report + inputs to the R3 protocol design.

## 4. Observability requirement (feeds R3 / v3 preregistration)

Evaluating a cognitive system requires its decision trajectory, not just task completion. The v3
package must persist, per attempt, the complete coordinator episode journal capturing: what was
**perceived**; the **state belief** at each step; **why each action was selected**; when a
**failed assumption** was recognized; **when and how the plan changed** (before/after plans);
and whether the resulting action **actually corrected** the situation. This is a provenance
requirement for v3 — it is not retrofittable to the closed v2 execution.

**Restrictions:** no execution, no acquisition, no writes to `execution/`, frozen packages, ALS,
Icarus, or runner. Frozen v2 verdicts (B FAIL, C FAIL) are preserved regardless of outcome.
