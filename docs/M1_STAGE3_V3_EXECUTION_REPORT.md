# M1-STAGE3-V3 — Execution Report

**Protocol:** M1-STAGE3-V3 v3.0.0
**Preregistration SHA256:** `9397d80cbeb0bfadd1a69b661fc7bea1639bbd081a60867bfeb23d44d0d320e6`
**Seed manifest SHA256:** `125c5234421d480d426c52996b227057daa2d18f155ff53df2e0b619ec5870f6`
**Runner SHA256:** `6e96f0ee1144c37e5c092a5653125c7d386c6e719bc3fda2f4f48d14dce3d5f2`
**Coordinator SHA256:** `0b848c28a088b45bf69b13d588116a2d32908bc912a2f28f7addf78bfe842311`
**Frozen package:** 81 pinned files, **0 mismatches**
**Authorization:** `authorization/v3_execution_authorization_2026-11-14.json` — verified, `ok: true`
**Execution:** exit code **0**, stage `executed`

## 1. Verdict

> ## M1 NOT QUALIFIED

| criterion | verdict | basis |
|---|---|---|
| **A** — integrated memory | **NOT EVALUATED** | no per-seed endpoint evidence exists: the e2e arm never reached its endpoints |
| **B** — multi-step reasoning | **NOT EVALUATED** | same |
| **C** — goal-directed planning | **NOT EVALUATED** | same |
| **D** — adaptive learning | **NOT EVALUATED** | same |
| **E** — continuity | **FAIL** | 0/5 resume twins recovered; all 5 EXCLUDED (`recovery_not_established`) |
| **E2E** — unified cognitive loop | **FAIL** | primary arm 0/5 ok; the arm terminated before endpoints were measured (defect D1) |

SiR remains at **Level 1 — Experimental Integration**.

## 2. Execution window and process status

| item | value |
|---|---|
| start | 2026-11-14T12:48:08+02:00 (first launch) |
| interruptions | two infrastructure kills (SIGTERM) of the background process, not scientific failures |
| resume | `--resume` re-attempted the single interrupted unit with a fresh adapter and a new attempt id (`restart-from-scratch-seed202.r1`, `resumes_attempt_id: ...r0`) |
| end | 2026-11-14T20:29 (SAST) |
| process exit status | **0** (`stage: executed`, `rc: 0`) |
| units | **30 of 30 final**, no unit left open |

**Status counts:** COMPLETED 15 · GUARD_FIRED 10 · EXCLUDED 5.

## 3. All 30 unit dispositions

| family | unit | status | note |
|---|---|---|---|
| resume-twin | seed200 | EXCLUDED | `recovery_not_established` (frozen E-gate) |
| resume-twin | seed201 | EXCLUDED | `recovery_not_established` |
| resume-twin | seed202 | EXCLUDED | `recovery_not_established` |
| resume-twin | seed203 | EXCLUDED | `recovery_not_established` |
| resume-twin | seed204 | EXCLUDED | `recovery_not_established` |
| restart-from-scratch | seed200 | COMPLETED | `control_ok` |
| restart-from-scratch | seed201 | COMPLETED | `control_ok` |
| restart-from-scratch | seed202 | COMPLETED | `control_ok` (after resume attempt `.r1`) |
| restart-from-scratch | seed203 | COMPLETED | `control_ok` |
| restart-from-scratch | seed204 | COMPLETED | `control_ok` |
| e2e | seed200 | GUARD_FIRED | `LifecycleError: initialize() from running` (D1) |
| e2e | seed201 | GUARD_FIRED | D1 |
| e2e | seed202 | GUARD_FIRED | D1 |
| e2e | seed203 | GUARD_FIRED | D1 |
| e2e | seed204 | GUARD_FIRED | D1 |
| e2e-als-only | seed200–204 | COMPLETED (5/5) | `ok` — comparison arm correctly does not complete |
| e2e-icarus-only | seed200 | GUARD_FIRED | D1 |
| e2e-icarus-only | seed201 | GUARD_FIRED | D1 |
| e2e-icarus-only | seed202 | GUARD_FIRED | D1 |
| e2e-icarus-only | seed203 | GUARD_FIRED | D1 |
| e2e-icarus-only | seed204 | GUARD_FIRED | D1 |
| e2e-stateless | seed200–204 | COMPLETED (5/5) | `ok` — comparison arm correctly does not complete |

**Every failure and exclusion:**
- 5 EXCLUDED — `recovery_not_established` (the frozen E recovery gate; an unrecoverable twin
  remains EXCLUDED and cannot count as a PASS).
- 10 GUARD_FIRED — every unit that restores a checkpoint exported from a running substrate;
  root cause is defect **D1** (§6). The `GUARD_FIRED` label is a *classification artefact* of
  the frozen taxonomy mapping any `LifecycleError` to `GUARD_FIRED`; the absolute 150,000-spike
  guard was **never** triggered and no spike-count breach occurred.

## 4. Hash, provenance and journal verification

| check | result |
|---|---|
| 81 pinned files | **0 mismatches** |
| preregistration hash vs authorization | **match** |
| seed manifest hash vs authorization | **match** |
| runner hash vs authorization | **match** |
| coordinator hash vs authorization | **match** |
| execution authorization record | verified, `ok: true` |
| **journal chains** | **30 of 30 attempt journal blocks verified, 0 failures** |
| ledger events | 66 |
| output confinement | `results/m1_stage3_v3/execution/` only |
| V1 / V2 evidence | untouched |

## 5. Criterion-level results

### E — continuity: **FAIL**
- resume twins: **0/5 recovered**; all 5 EXCLUDED with `recovery_not_established`.
- restart-from-scratch negative control: **5/5 `control_ok`** — the episode genuinely could not
  recover without a checkpoint, so the control is discriminating.
- The control behaves correctly, but with no twin recovering, continuity is **not established**.
  This is consistent with the R2 findings on the F6 limitation and is recorded as observed.

### E2E — unified cognitive loop: **FAIL**
- primary arm (`e2e`): **0/5** units ok; every unit terminated before endpoints were measured.
- comparison arms: `e2e-als-only` 5/5 ok, `e2e-stateless` 5/5 ok, `e2e-icarus-only` 0/5 (D1).
- The preregistered acceptance requires the full system to beat ALS-only, Icarus-only and
  stateless on the composite in ≥4/5 seeds. With the primary arm never producing endpoints,
  that comparison cannot be made, and the criterion is FAIL — it is **not** an inconclusive
  tie, because the preregistered acceptance is an absolute requirement.

### A / B / C / D — **NOT EVALUATED**
The V3 scope measures A–D *inside* the e2e integrated run. Because every e2e unit terminated
before endpoints were measured, **no per-seed endpoint evidence exists** for any of the four
criteria. They are reported NOT EVALUATED rather than FAIL: the criterion was not measured, so
no verdict — positive or negative — is supported. (FAIL would assert a measured shortfall that
the evidence does not contain; PASS would assert a success that was never observed.)

## 6. Defect D1 — e2e checkpoint/restore (`initialize() from running`)

Full analysis with code citations: **`docs/M1_STAGE3_V3_DEFECT_D1_E2E_RESTORE.md`**.

**Root cause (our adapter, not Icarus):** `src/m1/real_icarus.py:248-256` calls
`substrate.initialize()` unconditionally after `FlySubstrate.import_state(...)`. The exported
checkpoint records the substrate phase (`RUNNING`), `import_state` restores it verbatim
(`fly/api.py:563`), and `initialize()` requires `phase == CREATED` (`fly/api.py:266-268`), so
it raises. The library's own path guards the call — `sub.initialize() if sub.phase ==
Phase.CREATED else None` (`fly/api.py:516-517`).

**Why the split is clean:** `restore_from=ckpt` is the only code path that restores a
checkpoint exported from a running substrate. All 10 units that take it failed; all 15 that do
not, completed. The substrate, the safety guard, and the protocol design are exonerated.

**Not repaired during execution:** `src/m1/real_icarus.py` is hash-pinned inside the frozen
81-file package, and the authorization forbids modifying frozen artifacts during execution.
Editing it mid-run would have meant the remaining units executed against a different artifact
than the authorized one. The run continued unchanged and the failures are recorded as they
occurred.

## 7. Required next steps (in order)

1. **Source-modification authorization** for a surgical fix to `real_icarus.py::restore()`
   (phase-guarded `initialize()`), plus a **classification** correction so a lifecycle error
   is not reported as a safety-guard event (`classify_exception` currently maps every
   `LifecycleError` to `GUARD_FIRED`; it should be restricted to the actual guard message
   `stability guard fired`).
2. **Re-freeze** with new hashes for the changed pinned files.
3. **Independent review** of the fix and the re-frozen package.
4. **Fresh execution authorization** binding the new hashes.
5. **Re-run only the 10 affected units.** The 20 completed/excluded units must NOT be re-run:
   the ledger forbids duplicate acquisition, and re-running them would discard valid evidence.

## 8. Evidence pointers

| item | location |
|---|---|
| attempt ledger (immutable) | `results/m1_stage3_v3/execution/attempts.jsonl` |
| derived unit views | `results/m1_stage3_v3/execution/units.json` |
| execution results | `results/m1_stage3_v3/execution/stage3_results_v2.json` |
| plan (30 units) | `results/m1_stage3_v3/execution/PLAN.json` |
| recomputed verdict | `results/m1_stage3_v3/v3_verdict_analysis.json` |
| verdict derivation script | `scripts/stage3_v3_verdict_analysis.py` |
| defect analysis | `docs/M1_STAGE3_V3_DEFECT_D1_E2E_RESTORE.md` |
| authorization record | `authorization/v3_execution_authorization_2026-11-14.json` |
| frozen manifest | `results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json` |
