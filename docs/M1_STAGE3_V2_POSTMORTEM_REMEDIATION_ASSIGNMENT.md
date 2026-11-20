# SiR M1 Stage 3 v2 — Post-Mortem and Remediation Assignment

**Basis:** `docs/M1_STAGE3_V2_EXECUTION_AUDIT.md`, `audit/v2_audit_results.json`,
`audit/v2_execution_manifest.json`, raw ledger `results/m1_stage3_v2/execution/attempts.jsonl`
(all read-only; the execution remains immutable). Verdict stands: **v2 partially successful
scientifically, M1 NOT QUALIFIED** (A PASS, D PASS, B FAIL 4/5, C FAIL 0/5, E and E2E NOT
EVALUATED). Maturity remains **Level 1 — Experimental Integration; Level 2 not achieved.**

## 1. 93-unit accounting — reconciled

| Disposition | Count | Units |
|---|---|---|
| COMPLETED | 57 | all acq-rep (8), t1t2 (5), shuffled/memory/observation controls (15), chain (5), perturbation (4), planning-disabled (5), random-policy (5), learning-disabled (5), impossible (5) |
| FAILED | 6 | obstacle-seed200..204 (5), perturbation-seed200 (1) |
| EXCLUDED-intended, torn | **1** | **`resume-twin-seed200`** — the "missing" 93rd unit: begun, resume child rc=2 `recovery_not_established`, verdict EXCLUDED emitted via an invalid `attempt_end` (the crash signature) |
| NOT RUN (never begun) | 29 | resume-twin-seed201..204 (4), restart-from-scratch (5), e2e (5), e2e-als-only (5), e2e-icarus-only (5), e2e-stateless (5) |
| **Total** | **93** | 57 + 6 + 1 + 29 = 93 ✓ (verified programmatically against PLAN) |

## 2. R1 — Runner ledger remediation (implementation failure; blocks any future run)

**Root cause (exact):** `run_task_unit_v2` resume-twin branch returns `("EXCLUDED", out)`
(`src/m1/stage3_matrix_v2.py`), but `EXCLUDED ∉ ATTEMPT_END_STATUSES`
(`src/m1/attempt_ledger.py`); exclusion must be an `attempt_excluded` event. The containment path
in `_execute_locked_v2` then called `ledger.append(end)` unguarded; `AttemptLedger.append` fsyncs
**before** `_validate()`, so the invalid record persisted and the raised `CorruptAttemptHistory`
killed the process (RUN_RC=1). The ledger is now permanently fail-closed (load refuses → rc 5).

**Remediation spec for the Hybrid agent:**
1. Never return `EXCLUDED` as an attempt-end status; emit `attempt_excluded` with reason and keep
   the attempt's end as a valid terminal status per schema.
2. Make persistence crash-safe: validate the record **before** fsync, or on validation failure
   truncate the just-written line; on `load()`, treat an invalid tail as quarantine-and-refuse
   (never silently accept or silently drop).
3. Wrap the containment-path `ledger.append(end)` so a ledger rejection cannot kill the runner
   mid-matrix; classify it as an infrastructure fault with a clean abort path.
4. Tests: resume-twin EXCLUDED path emits valid events; ledger still fail-closed on tamper
   (all existing tamper classes); no invalid status can reach disk; full suite + remediation
   tests green.
5. **Any runner change alters the runner SHA256 → requires new independent review and a new human
   authorization bound to the new hash.** The crashed execution cannot and must not be resumed.

## 3. R2 — B and C failure investigation (scientific; executed as frozen, controls discriminating)

**C — obstacle (0/5, replans ∉ [1,3]):** obstacles **were injected and recorded** in 5/5 units
(`n_obstacle_injections=1`, `obstacle_cell=[3,4]` every seed) — so this is NOT an injection
implementation failure. Yet `replans=0, plan_changed=false` in 5/5 while `objective_complete=true`
and no repeated successful actions. Open question for investigation: did the injected cell actually
lie on the agent's planned route (i.e., was a replan genuinely required), and why did the
coordinator's planner not register one? Inspect `maybe_inject_obstacle` placement vs. the planned
path and the replan trigger in the coordinator.
**B — perturbation (4/5):** perturbation injected in 5/5 (`n_perturbations=1`); 4/5 changed the later
action (verdict ok); `perturbation-seed200` failed with `objective_complete=false,
reported_failure=true` — inspect whether the perturbation reached the intended intermediate for
seed 200.
**Preserve the frozen verdict either way** — these are results, not artefacts to fix away.

## 4. R3 — E/E2E recovery plan (NOT EVALUATED; missing = failed, no imputation)

- `resume-twin-seed200`'s child returned rc=2 `recovery_established:false` — consistent with the
  reviewed F6 limitation (no mid-episode neural-sim recovery; claim boundary is coordinator/env
  continuity only). The EXCLUDED disposition was scientifically correct; only its emission was
  invalid (R1).
- A defensible E test needs the twin/restart mechanics to work at coordinator/env level first;
  otherwise E's resume criterion is untestable by design and the claim boundary must say so.

## 5. Smallest scientifically defensible next experiment (v3 proposal — NOT a blind 93-unit rerun)

Scope = the 29 unexecuted units (resume-twin ×5, restart-from-scratch ×5, e2e ×5, three comparison
arms ×5) **plus** re-verification of C (obstacle replan) and B (perturbation) after the R1/R2
findings, under: fixed runner (R1) → new preregistered protocol v3 (frozen criteria unchanged in
kind, denominators per WP7: 5 seeds/condition, 8 acquisitions only if A/D paths are touched) →
new independent review → new human authorization bound to the new runner + protocol hashes.
A/D need not be re-run if the R1 fix provably doesn't touch their code paths (prove by diff +
tests); if it does, include their controls. Existing execution, frozen v2, v1 and audit
artefacts stay immutable.

## 6. Standing restrictions

Existing execution/ledger/frozen packages are immutable; no resume under the old authorization;
no code changes in this assignment — R1–R3 are assignments for separately reviewed, separately
authorized work. Stop after documentation.
