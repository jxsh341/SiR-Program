# Independent Technical Review — R1 Implementation Plan

**Document under review:** `docs/M1_STAGE3_V3_R1_IMPLEMENTATION_PLAN.md`. **Read-only review:
no source modified, no tests run against substrates, no experiment, no freeze, no authorization
granted by this document.** All claims verified against `src/m1/stage3_matrix_v2.py`,
`src/m1/attempt_ledger.py`, the immutable v2 execution, and the Gate 2 record.

## Scrutiny points (the four requested details)

1. **Rollback durability — VERIFIED, one advisory.** Plan §3 already specifies
   `os.ftruncate(fd, offset)` + `fsync` after a failed post-write validation — the truncation is
   flushed. Advisory: also fsync the **directory** after `load()` creates the quarantine copy, so
   the quarantine file's directory entry survives power loss.
2. **Partial writes — CONDITION C-T1/C-T2.** Plan says "single `os.write(line)`". A short write
   (e.g. disk-full) could leave a torn line. Conditions: implement a write-all loop (retry until
   the full line is written; on unrecoverable short write, roll back via ftruncate+fsync as
   specified); and `load()` must treat a final line lacking the trailing newline as a torn tail
   → quarantine (plan §4 already covers torn writes; make the newline rule explicit).
3. **Exclusion event consistency — VERIFIED, one condition C-T3.** Schema facts confirmed in
   `attempt_ledger.py:218-229, 276-284`: `attempt_excluded` requires a **begin** (not an end),
   and `unit_status` checks exclusion first. Therefore with the planned ordering
   (`attempt_end` → `attempt_excluded`), a crash between the two records yields unit status
   **FAILED** — the conservative, fail-safe direction (never a silent EXCLUDED, never a pass).
   Condition: add a crash-injection test for exactly this gap asserting FAILED, plus a test that
   exclusion-without-end still yields EXCLUDED and remains loadable.
4. **Infrastructure-fault reporting — VERIFIED, one advisory.** Exit codes in use are
   0/4/5/6/130 (`stage3_matrix_v2.py:1112,1131,1153,1198,1222`) — **rc 7 is free**, so
   `LEDGER_FAULT=7` is unambiguous. Advisory: emit the fault record to the runner-side fault log
   **and** stderr/run log, so rc 7 is explainable even if the ledger is unavailable. The existing
   begin-without-end case is already handled on restart (`:1151-1154` PARTIAL_RUN_DETECTED).

## Verdicts (seven separate, as required)

| Review area | Verdict | Basis |
|---|---|---|
| Status routing | **PASS** | All status literals verified: only `:849` produces EXCLUDED (now routed to `attempt_excluded` + valid end); `:939` FAILED; `classify_exception` → GUARD_FIRED/FAILED; INTERRUPTED valid; replayable via `load()`; static lint is test-matrix item 1 |
| Transactional writes | **PASS WITH CONDITIONS** (C-T1 write-all, C-T2 torn-line rule, C-T3 as above) | validate-before-durable + offset rollback + fsync in plan §3 is correct; no invalid durable records achievable once C-T1/C-T2 land |
| Crash recovery | **PASS** | fail-closed preserved exactly (`_validate` semantics untouched); quarantine-and-refuse, never auto-repair; crashed v2 ledger permanently closed |
| Exception containment | **PASS** | rc 7 free and distinct; fault log separate from ledger; no half-recorded units (restart path exists) |
| Regression coverage | **PASS WITH CONDITIONS** | 39 existing + 10 new tests listed; add the C-T3 crash-between-records test and a short-write test; re-anchor tamper-class list verbatim from `docs/M1_STAGE3_GATE2_REMEDIATION_VERIFICATION.json` |
| A/D impact | **PASS** | untouched-function list verified against code (`:457/:593/:650/:677/:956`); shared ledger path protected by rollback + replay tests; conditional A/D re-run rule is explicit and correct |
| Governance | **PASS** | §8 sequence unambiguous; plan approval ≠ source-change authorization; halt rule absolute; no v3 authorized |

## Overall

**APPROVED AS A PLAN, with conditions C-T1, C-T2, C-T3 (and the two advisories) to be discharged
during implementation and verified in the new test file.** This review authorizes nothing beyond
proceeding to the next gate: explicit human authorization for the specified source modifications,
then implementation, tests, new runner SHA256, independent review of the actual implementation, and
a separate human authorization before any v3 preparation or execution. We are repairing the
experimental infrastructure, not rewriting v2 results: **M1 remains NOT QUALIFIED, v2 evidence
remains immutable, SiR remains Level 1.**
