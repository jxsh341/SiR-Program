# R2 Investigation Findings — B/C classification and the E feasibility gate (read-only code analysis)

**Method:** source inspection only (`coordinator.py`, `environment.py`, `scenario.py`,
`planner.py`, `stage3_matrix_v2.py`, `stage3_resume_v2.py`) + the immutable v2 summary
fields. **No experiment was run; v2 conclusions are unchanged** (B FAIL 4/5, C FAIL 0/5,
M1 NOT QUALIFIED).

## C — obstacle/replanning: what the code actually does

1. `environment.inject_obstacle` (`environment.py:344-358`) turns the cell into a WALL but
   `known_grid()` deliberately **hides** it ("the agent discovers the blockage by hitting it"),
   so the planner cannot proactively avoid it.
2. The only replan trigger is execution-time: `_move` into the cell returns `BLOCKED`
   (`environment.py:281`) → coordinator reveals it (`reveal_blocked`), sets
   `replans += 1`, clears the plan (`coordinator.py:485-495`) → next `_next_action` replans.
   `_plan_stale` (`coordinator.py:420-436`) considers only goal changes / missing resource —
   **not** obstacles. So detection is exclusively via BLOCKED.
3. `scenario.maybe_inject_obstacle` places the cell on the planner route **computed at injection
   time** from the agent's current position and current knowledge.
4. v2 observed for all 5 obstacle units: `n_obstacle_injections=1`, `obstacle_cell=[3,4]`,
   `replans=0`, `plan_changed=false`, `objective_complete=true`. Additionally, v2's
   `plan_changed` is only captured in the **perturbation** branch of `_run_episode` — for
   obstacle units it is structurally always `false` (an accounting gap).

**Classification:** given (1)-(3), if the executed plan had contained `[3,4]`, the run must have
produced `BLOCKED → replans ≥ 1`. The observed `replans=0` with completion therefore implies
the **executed plan did not contain the injected cell** — i.e. divergence between the
injection-time route and the executed plan (the H-C1 residual), compounded by the v2
`plan_changed` accounting gap (H-C2c-flavored instrumentation failure). Whether the coordinator
would have replanned had the cell been on the executed path (H-C2b) **cannot be settled from v2
summaries** — v2 persisted no step-level trajectories (C3 stands). Frozen v2 FAIL is preserved;
this analysis explains the mechanism, it does not excuse the result.

## B — perturbation

Perturbation (`lose_key`) is journalled and `plan_changed` is measured pre/post perturbation
(`_run_episode` perturb branch); 4/5 seeds changed the later action; `perturbation-seed200`
failed the endpoint (`objective_complete=false`, `reported_failure=true`, 3 errors). Consistent
with a genuine single-seed response failure; B remains FAIL (coordinator-attributed, OD-4a).

## E — feasibility gate finding (why the resume-twin child returned rc=2)

`stage3_resume_v2` sets `recovery_established = env_matches and wm_restored and am_restored`
and exits 2 otherwise, returning sub-flags (`env_matches_checkpoint`, `restore_error`, ...).
The v2 runner stored only `{rc, stderr, recovery_established}`, discarding the sub-flags — an
observability gap (fixed in v3 instrumentation: the full child record is now stored).
Under the reviewed F6 limitation (no mid-episode neural-sim recovery), `am_restored`/env-hash
match for a real-Icarus checkpoint is expected to fail by design. **Gate outcome for v3:** run
the feasibility check first with full sub-flag recording; if recovery cannot be established for
real-substrate twins, resume-twin units are validly EXCLUDED with reason and E's resume criterion
is re-scoped in the v3 preregistration to coordinator/environment continuity only (never forced
to pass).
