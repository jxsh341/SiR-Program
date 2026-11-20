# Independent Implementation Review — R1 (actual code, not the report)

**Scope:** read-only examination of the implemented R1 against
`docs/M1_STAGE3_V3_R1_IMPLEMENTATION_PLAN.md` and the plan review's conditions C-T1–C-T3.
**No source, evidence, or authorization files were modified by this review.** Hashes recomputed
independently; tests re-run independently.

**Hash verification (recomputed by reviewer):**
- `src/m1/stage3_matrix_v2.py` = `332298dd8a220d160e0ae288d9da8c6c6eac71d533102c3fa505a2fb8bd9093a` ✓
  (matches the implementation report; old `78b3faa1…` remains recorded in the v2 manifest note,
  `authorization/gate2_v2_authorization_2026-11-13.json` — verified still bound to the old hash —
  and every v2 ledger begin's provenance).
- `src/m1/attempt_ledger.py` = `65c8c9d5fa16d2ddf80729f380feb53c374bd42d16c4ae79073666c7b4c25fe2`.

## Verdicts (seven, as required)

1. **Transactional append — PASS.** Read of `attempt_ledger.py` `append()`: candidate history is
   fully validated (`_validate_events(candidate)`) **before** the file is opened for append;
   durable write is `_write_all` (C-T1 loop) + `fsync`; any failure during write rolls back with
   `ftruncate(offset)` + `fsync` (rollback durable) and re-raises; `self._events` is updated only
   after the durable write. A corrupt pre-existing ledger raises inside `load()` before any write
   (fail-closed preserved). Tests: short-write rollback and validation-failure-no-durable-record
   both assert file bytes unchanged and reloadable — pass.
2. **Torn tail / quarantine / fail-closed load — PASS.** `load()` raises on missing trailing
   newline (C-T2), invalid JSON, non-object lines, and `_validate_events` failure; each path calls
   `_quarantine()` (verbatim `shutil.copyfile` to `attempts.jsonl.corrupt-<ts>` + directory
   `fsync`) then re-raises — never repairs, never rewrites. Tests: torn-tail quarantine (verbatim
   copy verified byte-for-byte), invalid-JSON quarantine, journal-hash tamper detection — all pass.
3. **Exclusion ordering under crash — PASS.** Runner lines 1235–1244 + 1261–1271: EXCLUDED from a
   unit runner becomes a schema-valid `attempt_end` (`FAILED`, `disposition:"EXCLUDED"`) emitted
   **first**, then `attempt_excluded` (same schema as the pre-existing max-attempts path at 1197).
   Schema confirmed: `attempt_excluded` requires a begin, not an end (`attempt_ledger.py:218-229`),
   so the sequence is valid; `unit_status` gives EXCLUDED precedence once both exist, and the
   crash-between test (C-T3) proves the partial state reads FAILED — the conservative direction.
4. **Exception containment / rc 7 — PASS.** All five ledger append sites in the execution loop
   (1197, 1217, 1224, 1261, 1267) go through `_append_guarded`; a `CorruptAttemptHistory` becomes
   `_InfraFault`, reported to `infrastructure_faults.jsonl` (fsynced) **and** stderr
   (`[INFRA_FAULT rc=7]`), and `execute_v2` returns 7. rc 7 verified distinct from 0/2/3/4/5/6/130.
   Additional safety property verified in `run_matrix_v2`: the runner hash is computed at runtime
   and bound into `verify_authorization` **before** lock or substrate import, so the new runner
   (332298dd…) cannot execute v2 under the old authorization (which still pins 78b3faa1…) —
   rc 3 `authorization_failed`, nothing acquired.
5. **Test adequacy — PASS.** Reviewer re-ran: new integrity file 12/12 pass (exit 0); stage-3 suites
   **49 passed, 2 skipped** (51 collected; skips are opt-in real-Icarus); full suite **245 passed,
   5 skipped** (250 collected, exit 0). (Correction to the implementation report, which said
   "51 passed": the accurate figures are 49 passed + 2 skipped of 51 — corrected there.) No test
   triggers acquisition or the spike guard. Coverage maps to every condition: C-T1 (short-write
   rollback), C-T2 (torn tail + quarantine), C-T3 (crash between end/excluded), tamper regression,
   static status-literal lint, infra-fault guard.
6. **A/D path isolation / replay equivalence — PASS.** All R1 touchpoints in the runner are at lines
   ≥1095 (helpers 1095–1121, rc 7 at 1145–1146, appends/routing 1197–1271). The A/D-relevant
   functions — `run_acquisition_rep_v2` (457), `_run_episode` (526), `_t1_acquire_task` (593),
   `_pre_pick_retrieval` (650), `run_task_unit_v2` (677), `run_unit_v2` (942), `classify_units`
   (956) — contain zero R1 markers and are unmodified. Mixed-ledger replay test (acquisition +
   task + exclusion) passes with all journal blocks verifying. Note: `src/m1/real_icarus.py` shows
   a working-tree diff vs index from the earlier committed WP6 remediation (ec136e1, `blank_trials`);
   it was **not** touched by R1 — R1 modified only the three authorized files.
7. **Evidence preservation — PASS.** Recomputed: frozen v2 manifest pinned files
   (preregistration, seed_manifest, validation_report, scripts/stage3_prereg_v2.py) — 0 mismatches;
   v1 manifest pinned files — 0 mismatches; crashed v2 `execution/` — byte-identical to
   `audit/v2_execution_manifest.json` (5/5 files); gate2 v2 authorization record unchanged and
   still binds runner 78b3faa1….

## Overall verdict: **PASS — R1 is independently validated.**

All plan-review conditions C-T1–C-T3 and both advisories are discharged in code and proven by
tests. **This PASS does not authorize v3**: next stages remain v3 preparation → independent
review of the v3 package → separate human authorization → execution. Halt rule unchanged:
no validated R1, no v3 — R1 is now validated, but v3 is still not authorized. Stage 3 v2 remains
permanently closed; M1 remains NOT QUALIFIED; SiR remains Level 1 — Experimental Integration.
