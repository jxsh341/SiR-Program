# M1 Stage 3 Gate 2 V2 — Remediation Report (V2-F1 … V2-F8)

Target of review: `docs/M1_STAGE3_GATE2_V2_INDEPENDENT_REVIEW.md`
Remediated runner: `src/m1/stage3_matrix_v2.py`
Supporting runner-only module: `src/m1/stage3_resume_v2.py`
Tests: `tests/test_m1_stage3_v2_remediation.py`

**Authorization scope honored: runner-only.** No frozen v2 file, no v1 package/evidence,
no ALS or Icarus repository was modified. No authorization record was created. No
acquisition, experimental unit, pilot, or any part of the 93-unit matrix was executed.

## Final hashes (for independent review / future authorization)

| artifact | sha256 |
|---|---|
| `src/m1/stage3_matrix_v2.py` (**runner_sha256**) | `78b3faa1249e0b9db866d02b21f061e81aae1bca86a3b7eb1f4f965d3bd45a0f` |
| `src/m1/stage3_resume_v2.py` (resume worker) | `a3b0b5f6aec2164baf2ac4c4e1ece3d2f6d7550d79f7fbb785bdf7611c38e914` |
| `src/m1/real_icarus.py` (additive `blank_trials` only; not freeze-pinned) | `1bcec356c247899bfa15cd1d4dab54e4d99e27b03da289b7a9591814456908e7` |
| v2 preregistration (unchanged) | `92da560d066611f45c0bd164ba49c6d0baa120e71ce62c94c4ee7d18c098444e` |
| v2 seed manifest (unchanged) | `302cdc3c2ec02c89ae6270d3e7a464c6d7195bbe15e2589f4ad24311b38ac96a` |

## Finding-by-finding fix + test evidence

All tests use injected fake unit-runners and dummy adapter factories; **no substrate is
loaded and no acquisition runs** in any test.

- **V2-F1 — Namespace.** `execute_v2` derives the lock namespace with
  `namespace_id(protocol_id, protocol_sha256, seed_manifest_sha256)` from the actual
  provenance dict, not a hand-built string.
  *Test:* `test_f1_namespace_derived_from_protocol_prereg_seeds` — lock file created
  under the derived namespace; both units ran.
- **V2-F2 — Lock lifecycle.** Replaced context-manager usage with explicit
  `ExecutionLock.acquire()`/`release()`; `release()` is in a `finally` so it fires on
  success, guard, failure, and interruption. Contention refuses with rc 6.
  *Tests:* `test_f2_lock_released_on_all_exit_paths_and_contention_refuses` — held lock
  → rc 6 and zero units run; KeyboardInterrupt → rc 130 and a subsequent acquire
  succeeds (proves release).
- **V2-F3 — Authorization.** `run_matrix_v2` calls `verify_authorization` with its real
  signature (`record, runner_sha256, prereg_sha256, seed_manifest_sha256, manifest,
  protocol_id, protocol_version, expected_scope`) after preflight. Mismatch → rc 3
  `authorization_failed`; absent record → rc 3 `not_authorized`; nothing runs.
  *Test:* `test_f3_authorization_signature_and_mismatch` — good record → 93 units run;
  tampered runner hash → rc 3, zero runs; no record → rc 3.
- **V2-F4 — Attempt ledger.** Ledger loaded and validated (torn/corrupt → fail closed
  rc 5). `attempt_begin` (with seeds, adapter_instance_id, provenance) / `attempt_end`
  (status, outcome, journal) per attempt; append-only. Completed units are skipped on
  restart; an open unit without `--resume` → rc 4; with `--resume` a **new** attempt id
  and fresh adapter are used (never a silent reacquire).
  *Tests:* `test_f4_ledger_events_skip_finished_and_resume`,
  `test_f4_open_unit_requires_resume_then_fresh_attempt` — event sequence verified,
  finished-unit skip, torn-ledger rc 5, rc 4 without resume, new attempt + fresh
  adapter + INTERRUPTED→COMPLETED with resume.
- **V2-F5 — Exception containment.** Failures contained at the unit boundary:
  `LifecycleError`/guard message → `GUARD_FIRED` (precedence 1, preserved);
  `KeyboardInterrupt` → rc 130; other exceptions → `FAILED`; the remaining matrix
  continues. *Tests:* `test_f5_guard_exception_contained_and_matrix_continues`,
  `test_f5_generic_exception_recorded_as_failed_not_abort` — guard unit marked
  GUARD_FIRED while the sibling completes; FAILED does not abort.
- **V2-F6 — Real-substrate resume.** New `src/m1/stage3_resume_v2.py`
  `resume_from_checkpoint_v2` rebuilds env + both adapters from the checkpoint
  (adapters built from checkpoint presence, not from a possibly-None seed), restores,
  and declares `recovery_established` **only** if restore succeeded AND both adapter
  states were present AND the rebuilt env reproduces the checkpointed world hash
  (sha256 of `ground_truth`). Otherwise it fails closed (`recovery_established=False`,
  `restore_error` set) and the runner classifies the unit EXCLUDED — never COMPLETED.
  The reference-adapter path is **not** substituted for real-substrate recovery.
  *Tests:* `test_f6_resume_worker_establishes_recovery_and_matches_twin` (bit-exact
  `final_state_hash` + valid journal chain vs the frozen twin loop),
  `test_f6_incomplete_checkpoint_is_not_recovery`.
- **V2-F7 — Provenance.** Results header carries `protocol_id`, `protocol_version`,
  `protocol_sha256`, `seed_manifest_sha256`, `runner_sha256`, and the lock namespace;
  every `attempt_begin` carries seeds, `adapter_instance_id`, `runner_sha256`.
  *Tests:* `test_f7_results_header_carries_full_provenance`, plus the F4 begin-event
  assertions.
- **V2-F8 — Execution loop.** `_run_episode` reuses the frozen `experiment._run_loop`
  and `scenario.maybe_inject_obstacle` directly (no parallel copy).
  *Test:* `test_f8_episode_loop_equivalent_to_frozen_driver` — identical per-step
  hashes and final `state_hash` vs `make_coordinator("full", …)` + `_run_loop`.

## Verification summary

- `py_compile` on runner, resume worker, and test file: **COMPILE_OK**.
- Relevant suite (`test_m1_stage3_v2_remediation` + runner safety/recovery, v1
  remediation, cross-process resume, location mapping): **35 passed, 2 skipped, exit 0**.
- v2 preflight: **28/28 checks ok** (`ok=True`).
- Frozen v2 hashes: all 4 freeze-pinned files match the manifest (`mismatches: []`);
  preregistration and seed-manifest sha256 unchanged.
- **No experimental execution or acquisition occurred**: `results/m1_stage3_v2/`
  contains only the four frozen files — no `execution/` dir, no `attempts.jsonl`, no
  `units.json`. The only "runs" were tests in pytest `tmp_path` with fake unit-runners.
- **No authorization record was created.** Gate 2 v2 execution remains unauthorized
  pending separate authorization against the runner hash above.
