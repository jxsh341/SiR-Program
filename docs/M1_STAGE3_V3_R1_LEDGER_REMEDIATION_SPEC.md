# R1 — Runner Ledger Remediation Specification (SiR M1 Stage 3, pre-v3)

**Status:** specification only. **No source changes are made or authorized by this document.**
Implementation requires: this spec → independent review → code change → new runner SHA256 → new
independent review of the changed runner → new human authorization bound to the new hash.

**Boundary (explicit):** fixing the runner does **not** change any scientific result. B and C
failures are independent of this defect (see R2) and require their own investigation/evidence.

## 1. Defect statement (verified against the crashed run)

| Ref | Location | Role in failure |
|---|---|---|
| D1 | `src/m1/stage3_matrix_v2.py:849` | resume-twin branch returns `("EXCLUDED", out)` |
| D2 | `src/m1/stage3_matrix_v2.py:1167` | resume path builds an `attempt_end`-shaped dict with `status: "EXCLUDED"` |
| D3 | `src/m1/stage3_matrix_v2.py:1220` | containment path calls `ledger.append(end)` **unguarded** |
| D4 | `src/m1/attempt_ledger.py:51` | `ATTEMPT_END_STATUSES = (COMPLETED, GUARD_FIRED, FAILED, INTERRUPTED)` — `EXCLUDED` is not a valid attempt-end status (exclusion must be an `attempt_excluded` event) |
| D5 | `src/m1/attempt_ledger.py:140–153` | `append()` does `os.write` + `os.fsync` (line 147) **before** `_validate()` (line 153) → the invalid record is persisted durably |
| D6 | `src/m1/attempt_ledger.py:203` | `_validate()` raises `CorruptAttemptHistory` on the invalid status; uncaught at D3 → process died (RUN_RC=1) at unit 64/93 |
| D7 | ledger `load()` | now refuses the file (fail-closed, rc 5) because of the persisted invalid tail — the crashed execution is permanently non-resumable |

Observed trigger: `resume-twin-seed200` resume child rc=2, `recovery_established:false` → runner
chose EXCLUDED (scientifically correct disposition) but emitted it through an invalid channel.

## 2. Remediation requirements

- **S1 — Status routing.** Define and enforce a single mapping from unit-runner return statuses to
  ledger events: `COMPLETED/GUARD_FIRED/FAILED/INTERRUPTED` → `attempt_end`; `EXCLUDED` →
  `attempt_excluded` (with reason, attempt_id, unit_id, provenance) **plus** a schema-valid
  terminal `attempt_end` for the attempt. No code path may construct an `attempt_end` whose
  status is outside `ATTEMPT_END_STATUSES`.
- **S2 — Crash-safe persistence.** Validate the serialized event **before** it becomes durable, or
  on validation failure truncate the just-written line (file is append-only, so truncation of a
  failed tail is well-defined). On `load()`, an invalid tail is quarantined (copied aside,
  never rewritten in place) and load refuses — fail-closed behavior is **preserved**, never
  weakened.
- **S3 — Containment-path guard.** Any ledger rejection inside the exception/containment path must
  abort the matrix cleanly with a distinct infrastructure-fault exit code; it must not kill the
  process mid-append and must not leave a unit half-recorded.
- **S4 — Invariant tests (must all pass):** (a) schema fuzz over every status any unit runner can
  return, asserting a valid event mapping; (b) resume-twin EXCLUDED path emits
  `attempt_excluded` + valid `attempt_end` and the matrix continues; (c) crash injection between
  write and validate leaves a loadable or cleanly quarantined ledger; (d) all Gate 2 tamper
  classes still detected (5 ledger classes, 9 journal classes) — fail-closed unchanged;
  (e) 3-process contention still rcs [6,0,6]; (f) preflight extended with a status-schema
  conformance check; (g) full existing suite + remediation tests green; no experimental
  execution in any test.
- **S5 — Governance.** Runner change ⇒ new SHA256 ⇒ new independent review (same 10 objectives as
  the Gate 2 v2 final review) ⇒ new authorization record binding runner/protocol/seed-manifest
  hashes. Frozen v2 package, v1 package, the crashed `execution/`, and all audit artefacts remain
  byte-immutable. The crashed run is never resumed.
- **S6 — Non-goals.** No changes to acceptance criteria, statistics, guard (150,000 spikes
  absolute), seed manifests, or experiment drivers. No re-execution of any v2 unit under any
  authorization.

## 3. Review acceptance criteria

Reviewer can verify: every D-ref is addressed; S1–S4 demonstrably hold via tests (not prose);
S5 hash/governance chain is explicit; no file outside the runner/ledger/tests is touched;
`sha256` of all freeze-pinned files unchanged after remediation.
