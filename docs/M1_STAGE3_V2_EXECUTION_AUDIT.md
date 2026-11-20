# SiR M1 Stage 3 Gate 2 v2 — Post-Execution Audit (WP7 sequence, steps 1–7)

**Audit is read-only over `results/m1_stage3_v2/execution/`** (raw output preserved unchanged;
sha256 manifest at `audit/v2_execution_manifest.json`, 5 files). Machine-readable audit:
`audit/v2_audit_results.json` (script `audit/audit_v2.py`). Frozen v2 package, v1 package,
runner, ALS and Icarus were **not modified**.

## 1. Execution completion and process status

- Background process `proc_666a93e037af` (pid 2816) **exited after 33,757 s**; wrapper exit 0 is
  only the trailing `echo`; the runner's own `RUN_RC=1` (in `gate2_v2_run.log`).
- **The run did NOT complete.** It crashed at unit 64 of 93 (`resume-twin-seed200`):
  `src.m1.attempt_ledger.CorruptAttemptHistory: attempt resume-twin-seed200.r0 ends with invalid status`.
- Root cause (implementation defect): `run_task_unit_v2` returned `("EXCLUDED", out)` for the
  resume-twin (child rc=2, `recovery_established: false`), but `EXCLUDED` is **not** in
  `ATTEMPT_END_STATUSES` (`src/m1/attempt_ledger.py`) — exclusion must be emitted via the
  `attempt_excluded` event. `_execute_locked_v2`'s containment path then called
  `ledger.append(end)` unguarded; `AttemptLedger.append` fsyncs the line **before** `_validate()`,
  so the invalid `attempt_end` record persisted and the exception propagated, killing the process.
- Consequence: `attempts.jsonl` now **fails closed** — `AttemptLedger.load()` refuses it
  (verified), so any `--resume` returns rc 5. No re-run is possible under this authorization in
  any case (any runner fix changes the runner hash).

## 2. Evidence integrity (all PASS)

| Check | Result |
|---|---|
| All ledger lines parse | PASS |
| Invalid attempt_end statuses | **1** — `resume-twin-seed200.r0` status `EXCLUDED` (the crash signature) |
| `ledger.load()` fail-closed on it | PASS (refuses as designed) |
| Every attempt_end journal block verifies (hash chain + HMAC) | PASS (64/64) |
| Every attempt_begin has full provenance (protocol/seed-manifest/runner sha256, seeds, adapter instance) | PASS (64/64) |
| begin runner_sha256 == reviewed runner | PASS — `78b3faa1249e0b9db866d02b21f061e81aae1bca86a3b7eb1f4f965d3bd45a0f` |
| Frozen v2 package unchanged (preflight 28/28, pinned hashes) | PASS |
| v1 historical package immutable | PASS |
| Authorization record valid, scope == frozen outdir | PASS |
| results header lock namespace / protocol hashes | PASS |
| 150,000-spike guard events | **0** (none fired) |

## 3. Coverage of the 93 units

- 63/93 reached a final status: **57 COMPLETED, 6 FAILED**; 1 torn RUNNING (`resume-twin-seed200`);
  **29 never begun** — all are E/E2E families: `resume-twin-seed201..204`, `restart-from-scratch` ×5,
  `e2e` ×5, `e2e-als-only` ×5, `e2e-icarus-only` ×5, `e2e-stateless` ×5.
- Per frozen `missing_data` rule: missing artefact = failed condition, **not imputed**, no
  replacement reps. Post-exclusion denominators preserved.

## 4. Independent recomputation of the frozen statistics (Clopper–Pearson, from raw ledger)

| Criterion | Frozen acceptance | Observed | Adjudication |
|---|---|---|---|
| **A — integrated memory** | ≥4/5 task seeds pass conjunction AND memory-disabled ≤1/5 AND shuffled-cue ≤1/5 AND ≥7/8 acquisitions | t1t2 5/5 `t2_ok` (association registered, readout 86 Hz ≥ 41.5, sweep correct); memory-disabled 0/5 objective-complete; shuffled-cue 0/5 accepted; acquisitions **8/8** CP [0.631, 1.000] | **PASS** (within claim boundary: characterized regime only) |
| **B — multi-step reasoning** | 5/5 chains AND 5/5 perturbation responses change later action | chain 5/5; perturbation **4/5** CP [0.284, 0.995] (`perturbation-seed200` failed: objective incomplete, reported failure) | **FAIL** (scientific; coordinator-attributed per claim boundary) |
| **C — goal-directed planning** | 5/5 succeed despite obstacle AND replans ∈ [1,3] AND planning-disabled fails ≥4/5 | obstacle **0/5** (all 5 reached objective but replans=0, plan_changed=false → outside [1,3]); planning-disabled control 5/5 correctly fail | **FAIL** (positive endpoint 0/5 CP [0.000, 0.522]; control side passes) |
| **D — adaptive learning** | ≥4/5 task seeds verified change AND learning-disabled no-change ≥4/5 AND ≥7/8 acquisitions | t1t2/t1 verified change 5/5 (footprint sha change, retention blanks stable, readouts 85–86 Hz, wrong-cue 0 Hz); learning-disabled 5/5 no association, t2 incomplete; acquisitions 8/8 | **PASS** (within claim boundary) |
| **E — continuity & self-regulation** | 5/5 resumed runs match twin, 0 repeated actions AND restart-from-scratch fails ≥4/5 AND impossible 5/5 GOAL_UNREACHABLE | resume-twin 0/5 evaluable (1 invalid-EXCLUDED crash, 4 never run); restart-from-scratch never run; impossible 5/5 GOAL_UNREACHABLE + reachable control completes | **NOT EVALUATED** (missing = failed; only the impossible sub-criterion is met) |
| **E2E — unified loop** | all five criteria in one integrated run per seed; beats ALS-only/Icarus-only/stateless ≥4/5 | 0/20 e2e + comparison-arm units executed | **NOT EVALUATED** (missing = failed) |

## 5. SiR M1 qualification verdict

**NOT QUALIFIED.** The v2 run (a) did not complete — implementation failure (runner status-schema
bug, RC=1, ledger fail-closed); (b) fails frozen acceptance on **B** (4/5 < 5/5) and **C**
(0/5 obstacle replans); (c) **E and E2E are not evaluated** (29 units never ran; missing = failed
per frozen rule). **A and D PASS**, strictly within their claim boundaries (characterized Icarus
regime, n=8 acquisitions; coordinator-level attribution for B). No guard events occurred. This is
an evidence-driven outcome; no Level 2, M1-acceptance, AGI or frontier claim is made.

## 6. Classification and mandated next step (per `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md`)

- **Implementation failure** (runner defect: `EXCLUDED` returned as `attempt_end` status from the
  resume-twin branch of `run_task_unit_v2`, plus unguarded `ledger.append` in the containment path
  of `_execute_locked_v2`, plus fsync-before-validate leaving a fail-closed trailing record).
- **Scientific failures** (executed as frozen, controls discriminating): B perturbation 4/5; C
  obstacle replan 0/5.
- Frozen rules therefore require: **no re-run under this authorization**; fix the runner → new
  independent review → **new human authorization bound to the new runner SHA256**. The current
  ledger is fail-closed (rc 5), so the crashed execution is terminal as-is. The resume-twin child's
  `recovery_established:false` (rc 2) is consistent with the F6 limitation: no mid-episode
  neural-sim recovery exists; the EXCLUDED disposition was scientifically correct, only its
  emission path was invalid.
- **Next architectural milestone: human decision**, driven by this evidence (A/D pass, B/C fail,
  E/E2E unevaluated, run integrity intact but incomplete).

*Audit stopped after documentation. No source, frozen package, ledger or substrate file was modified.*
