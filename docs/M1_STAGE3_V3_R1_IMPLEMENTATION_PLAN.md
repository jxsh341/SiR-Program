# R1 — Ledger Remediation Implementation Plan (documentation-first; NOT an implementation authorization)

**Boundary:** this document is a plan. Approving it does **not** authorize source changes.
Sequence is fixed: plan review → **explicit human authorization for source modification** →
implementation → tests green → new runner SHA256 → new independent review of the changed runner →
new authorization record → only then v3 package freeze. **Halt rule (absolute): if R1 cannot be
remediated and validated, there is no v3 execution.**

## 1. Exact modification targets

| File | Function / lines | Change |
|---|---|---|
| `src/m1/stage3_matrix_v2.py` | `run_task_unit_v2` resume-twin branch, `:849` (`return "EXCLUDED", out`) | Route EXCLUDED through the exclusion event, never as an attempt-end status (see §2) |
| `src/m1/stage3_matrix_v2.py` | `_execute_locked_v2` — write sites `:1166` (valid `attempt_excluded` pattern — reuse it), `:1186` (begin), `:1193` (normal end), `:1215-1220` (containment-path end build + `ledger.append(end)`) | Add a single status-routing helper and guard every append (see §2, §5) |
| `src/m1/attempt_ledger.py` | `AttemptLedger.append` `:140-153` | Transactional write: validate before durable write; rollback failed tail (§3) |
| `src/m1/attempt_ledger.py` | `AttemptLedger.load` `:119` | Quarantine-and-refuse on invalid tail; never auto-repair, never rewrite in place (§4) |
| `src/m1/attempt_ledger.py` | `_validate` `:157`, `journal_block` `:59`, `verify_journal_block` `:71`, `unit_status` `:276` | **No semantic change** — fail-closed rules preserved exactly |
| `tests/test_m1_stage3_v3_ledger_integrity.py` (new) | — | Full new test matrix (§6) |

**Explicitly untouched:** `src/m1/stage3_matrix.py` (v1 runner — immutable), frozen v2 package
(`results/m1_stage3_v2/` incl. the crashed `execution/`), `scenario.py`, `coordinator.py`,
`planner.py`, adapters, preregistration/seed manifest/manifests, ALS and Icarus repos, all docs.

## 2. Before/after — invalid status routing

| | Before (crashed v2) | After (v3 runner) |
|---|---|---|
| resume-twin exclusion | `run_task_unit_v2` returns `("EXCLUDED", out)` at `:849` → `end["status"]="EXCLUDED"` at `:1215` → `ledger.append(end)` at `:1220` → `_validate` `:203` raises `CorruptAttemptHistory` → uncaught → process dies, RUN_RC=1, invalid record already fsynced (`:147` before `:153`) | `:849` returns a disposition object; `_execute_locked_v2` emits (a) `attempt_end` with a **schema-valid** status (`FAILED`, outcome carries `reason="excluded: recovery_not_established"`) and (b) `attempt_excluded` (same schema as the valid `:1166` event: attempt_id, unit_id, status, attempt_index, reason, journal). `unit_status` returns `EXCLUDED` via the exclusion event. Matrix continues. |
| valid statuses (COMPLETED/GUARD_FIRED/FAILED/INTERRUPTED) | `attempt_end` as today | **Byte-identical event format and handling** — A/D and all other units unaffected |
| unknown status from any unit runner | uncaught crash | static lint + runtime schema fuzz: any status literal outside `ATTEMPT_END_STATUSES ∪ {EXCLUDED→attempt_excluded}` is a build-time failure |

## 3. Transactional ledger-write design

`append(event)` becomes: serialize → **schema-validate the serialized event** (event kind, status
membership, journal block verify via `verify_journal_block`) → `os.open(O_APPEND)`, record
`offset = os.lseek(fd, 0, SEEK_END)`, single `os.write(line)`, `os.fsync` → in-memory
`_events.append` + `_validate()`. If validation fails after the write: `os.ftruncate(fd, offset)`,
`fsync`, raise `CorruptAttemptHistory` — the invalid line never survives on disk. Append-only is
preserved (no rewrite of prior bytes); the file remains a pure append log with a well-defined
failed-tail rollback window (the just-written line only).

## 4. Crash recovery and failed-tail handling

`load()`: parse lines; if the tail is unparseable (torn write) or fails `_validate()` (invalid
status etc.), copy the file verbatim to `attempts.jsonl.corrupt-<timestamp>` (quarantine, never
deleted, never rewritten in place) and raise `CorruptAttemptHistory` → runner exits rc 5
(fail-closed, as today). The crashed **v2** ledger is permanently closed under this rule — it is
never resumed or repaired. For v3 ledgers the same rule applies; a quarantined ledger is evidence,
not a recoverable run.

## 5. Exception containment and infrastructure faults

Every `ledger.append` in `_execute_locked_v2` (`:1166, :1186, :1193, :1220`) is wrapped: a
`CorruptAttemptHistory` from the ledger is an **infrastructure fault** — write a fault record to a
runner-side fault log (separate file, not the ledger), stop the matrix cleanly with a distinct exit
code (e.g. 7 `LEDGER_FAULT`), and never leave a unit half-recorded (a begin without end stays
`RUNNING`, which the existing PARTIAL_RUN_DETECTED path `:1151-1154` already handles on restart).
Unit-level exceptions keep the existing containment at `:1205-1220`; the new guard ensures ledger
errors cannot escape that path.

## 6. Regression and adversarial test matrix

Existing suites must stay green: `test_m1_stage3_v2_remediation.py` (12), `test_m1_stage3_runner_safety.py` (7), `test_m1_stage3_runner_recovery.py` (6), `test_m1_stage3_remediation.py` (14), plus the full repo suite. New `tests/test_m1_stage3_v3_ledger_integrity.py`:
1. Static lint: every status literal in the runner maps to a valid event (AST/regex scan).
2. Runtime schema fuzz over all unit-runner return statuses.
3. Resume-twin EXCLUDED path emits valid `attempt_end` + `attempt_excluded`; matrix continues; `unit_status == EXCLUDED`.
4. Crash injection: kill between write/fsync/validate → ledger loads cleanly or quarantines; never contains an invalid status line (scan file after each test).
5. Transactional rollback: forced validation failure leaves a loadable ledger identical to pre-append bytes.
6. Tamper regression: all Gate 2 adversarial classes (ledger + journal, per `docs/M1_STAGE3_GATE2_REMEDIATION_VERIFICATION.json`) still detected; fail-closed unchanged.
7. Contention: 3 barrier-synchronized processes → rcs `[6, 0, 6]`.
8. Quarantine-on-load: invalid tail → quarantine copy created, load refuses, original bytes untouched.
9. Mixed-ledger replay: synthetic ledger with acquisition + task units → derived views byte-identical to pre-change implementation (protects A/D view computation).
10. No-execution guarantee: no test triggers acquisition or the 150,000-spike guard.

## 7. Change-impact analysis — can A/D paths be affected?

- **Shared with A/D:** `run_unit_v2` dispatch (`:942`), the `_execute_locked_v2` append sites, and
  `AttemptLedger.append`. A/D outcomes are produced by `run_acquisition_rep_v2` (`:457`),
  `_t1_acquire_task` (`:593`), `_pre_pick_retrieval` (`:650`), `run_task_unit_v2` (`:677`),
  `classify_units` (`:956`) — **these must not be modified**.
- **Impact rule:** the status-routing change only alters the EXCLUDED path (A/D emit
  COMPLETED/FAILED/GUARD_FIRED — byte-identical). The transactional-write change touches the
  shared append path, so A/D protection comes from: (a) diff review proving no change to
  acquisition/outcome/classify functions; (b) tests 5, 9 (rollback + replay invariance); (c) the
  full-suite green run. **If the final diff touches any of `:457, :593, :650, :677, :956` or the
  outcome/journal computation, v3 must re-run the A/D controls at frozen denominators (8
  acquisitions, 5 seeds)** — this condition goes into the v3 preregistration.

## 8. Implementation authorization checklist (separate gate)

1. This plan reviewed and approved (done via independent review).
2. **Explicit human authorization for source modification**, bound to the exact file list in §1
   (runner, ledger, new test file) — no other files.
3. Implementation on a new branch; commit recorded.
4. All tests in §6 green; full suite green; no acquisition in tests.
5. New runner SHA256 computed and recorded.
6. New independent review of the changed runner (same 10 objectives as the Gate 2 v2 final
   review) → verdict recorded.
7. New authorization record binding runner/protocol/seed-manifest hashes and the v3 outdir.
8. Only then: v3 preregistration package frozen. **If any of 3–7 fails, v3 halts.**
