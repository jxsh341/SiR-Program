# M1 Stage 3 Gate 2 — Runner Safety Remediation Report

**Work package:** Gate 2 Runner Safety Remediation (D1, D2, D3, R1, R3)
**Starting point:** implementation commit `ee17744`, independent review `0058a09` (verdict: NOT YET SAFE TO AUTHORIZE)
**Remediation commit:** `a17866e` (this change set; docs commit follows with this report)
**Reviewed frozen protocol:** `M1-STAGE3-GATE1` v1.0.0, `execution_authorized=false` throughout

**Final status: GATE 2 NOT AUTHORIZED.** Nothing in this remediation authorizes execution; a fresh independent review and a separate human authorization decision are still required.

## 1. Files changed (commit `a17866e`)

| file | change |
|---|---|
| `src/m1/stage3_lock.py` | NEW — `ExecutionLock`: exclusive cross-process OS lock per experimental namespace (D1) |
| `src/m1/attempt_ledger.py` | NEW — `AttemptLedger`: append-only attempt history + hash-chained journal verification helpers (D3, R3) |
| `src/m1/stage3_matrix.py` | runner rewritten around the ledger + lock; D2 absolute-path check; R1 scope enforcement; R3 journal persistence; module docstring updated (runner safety documentation) |
| `tests/test_m1_stage3_remediation.py` | NEW — 14 substrate-free adversarial tests (12 pass, 2 host-skipped symlink cases) |
| `tests/test_m1_stage3_runner_safety.py` | updated for the strict R1 scope contract |
| `tests/test_m1_stage3_runner_recovery.py` | updated for ledger-derived unit views |
| `.gitignore` | ignore runtime lock dir `results/.m1_stage3_locks/` |

## 2. Finding-by-finding implementation

### D1 — exclusive cross-process execution lock (critical)
- `ExecutionLock` uses an OS-level advisory lock: `msvcrt.locking(fd, LK_NBLCK, 1)` on Windows, `fcntl.flock(LOCK_EX|LOCK_NB)` on POSIX. Acquisition is a single atomic syscall — no check-then-create window.
- The lock is taken in `execute()` **before** the lazy `real_als`/`real_icarus` imports, before adapter construction and before any acquisition, and is held through ledger checkpointing, view writes, aggregation and finalization; released in a `finally` (normal completion and handled interruption). `main()` takes the same lock before calling `execute()` and records release afterwards.
- **Namespace, not path:** the namespace id is `sha256(protocol_id | prereg_sha256 | seed_manifest_sha256)[:16]` — deliberately excluding the runner hash and every filesystem path. A different `--out` or `--authorization` file therefore contends for the *same* lock (verified by test).
- **Fail closed:** a second process gets exit code 6, prints `LOCK_REFUSED`, creates no output directory, no ledger, imports no substrate. If the lock dir is unusable or ownership cannot be verified (owner record written atomically, fsynced, read back and compared), acquisition returns `False` and execution stops.
- **Stale locks:** the kernel drops the lock when the owner dies (incl. SIGKILL); a leftover lock *file* is never judged by timestamp. Owner metadata lives in a separate `<ns>.owner.json` (on Windows the byte-range-locked file is not readable through other handles) and events in `<ns>.lock_events.jsonl` (acquire_attempt / acquired / refused / released), embedded into `stage3_results.json["lock"]` as execution evidence.
- **Guarantees:** mutual exclusion across cooperating processes on one host; atomicity; kernel-based release. **Limitations:** advisory — a foreign process that ignores the module could still write into an evidence dir (mitigated by atomic writes + ledger duplicate/conflict rejection); one namespace per process (nested acquisition refused); no protection across hosts or network filesystems.

### D2 — absolute authorization path
- `verify_authorization` rejects any non-absolute `--authorization` value **before** `Path.resolve()` / any filesystem access — the first and only check is `{"check": "path_is_absolute", "ok": false}`, exit 3, no substrate import, no lock, no output. Symlinks are still resolved afterwards and a record resolving onto a freeze-pinned file is rejected (`record_not_a_pinned_file`); records outside the frozen outdir are accepted.

### D3 — append-only attempt history
- Every attempt is an immutable record in `attempts.jsonl`: `attempt_begin` (unique `attempt_id` = `<unit>.r<index>`, seeds, adapter instance id, provenance hashes, `resumes_attempt_id`) followed by exactly one terminal event (`attempt_end` with status, or `attempt_excluded`).
- Unit status is **derived** from the complete history (first final status wins; `EXCLUDED` from the exclusion event); the previous per-unit overwrite `units.json` is now a derived atomic view.
- Resume creates a **new** attempt with a fresh adapter and the same seeds, referencing the interrupted attempt; after `MAX_ATTEMPTS_PER_UNIT` (2) the unit is `EXCLUDED` with the reason recorded. Completed units are never re-run.
- Integrity: duplicate attempt ids, duplicate indexes, begin-without-end ordering violations, conflicting statuses, and a torn trailing line (crash mid-write) all raise `CorruptAttemptHistory` → exit 5, fail closed, never silently reconstructed.

### R1 — machine-checked authorization scope
- Exactly one permitted scope is accepted: `permitted_scope(manifest)` = `"M1-STAGE3-GATE1 v1.0.0 full matrix"`, derived from the frozen preregistration identity. Missing / modified / broader / other-protocol scopes are rejected even when all hashes are valid; the `statement` must contain the exact permitted scope string. Authorization provenance remains a human governance decision — the runner only verifies the record is self-consistent; it never creates one.

### R3 — persisted, verifiable journal evidence
- Each attempt carries a real hash-chained `ExecutionJournal` (entries persisted in the ledger's `journal` block: seq, actor, kind, payload, prev_hash, hash, plus `complete` flag); interrupted attempts are marked `complete: false` with the entries that exist. Subsystem journals (acquisition steps, coordinator journal) are persisted as `subsystem_journal` and chain-verified.
- `verify_journal_block` detects altered, reordered, missing, truncated or inconsistent entries and rejects them (a subsystem integrity failure fails the attempt `FAILED`); `journal_hash` in the outcome is the chain head and is never used to regenerate missing entries. Aggregation retains all attempts (`results["attempts"]`) — interrupted, failed, guarded, resumed and excluded.

## 3. Tests executed and results

- `tests/test_m1_stage3_remediation.py`: **12 passed, 2 skipped** (the two symlink cases skip when the host denies `os.symlink`; both paths are otherwise covered by the pinned-file and absolute-path tests).
- Stage 3 files together (remediation + safety + recovery): **25 passed, 2 skipped**.
- Full Hybrid suite: **221 passed, 5 skipped, 0 failed** (47.9 s).
- `python scripts/stage3_prereg.py freeze-check`: **FREEZE_INTACT=True**, `execution_authorized still false`.

### Concurrency methodology and observed outcomes
Two and three independent OS processes (substrate-free fake runner, barrier-synchronized so all contend simultaneously) raced for one namespace with distinct `--out` dirs:
- 2 contenders: rcs `[0, 6]` — exactly one executed (`EXECUTION_COMPLETE units=2`), the other printed `LOCK_REFUSED … held_by_other_process`, created no `attempts.jsonl`, and neither process had `torch`/`fly`/`artificial_cns` in `sys.modules`.
- 3 contenders with different output paths: rcs `[0, 6, 6]`, exactly **one** lock file in the lock dir, each unit acquired exactly once (marker check) — no duplicate acquisition.
- Lock release after normal completion and after a handled `KeyboardInterrupt` (rc 130) verified by re-acquisition; stale lock file with ancient mtime acquired (kernel decides, not the clock); malformed owner record overwritten and re-verified; unusable lock path → rc 6, no ledger.
- Cross-finding: valid hashes + invalid scope → rejected; relative auth path → exit 3 before lock/output; interrupt-then-resume preserves the original attempt (`.r0` INTERRUPTED, `.r1` fresh adapter COMPLETED); corrupted journal → fail closed; completed unit on resume → skipped.

## 4. Hashes and invariants

- New runner sha256: `0684ddc6f6a03128402be58fcbbc1439e9a488f9f7d754ba35039206537a0a36` (expected to change; the frozen manifest was NOT updated — a subsequent independent review must pin it).
- Preregistration sha256: `719a8130f6a4f8d40315d5a38701bcbc960b8e428eb9368902016e1c9043318f` (unchanged).
- Seed manifest sha256: `7c735b915e73110d5e5fb7a713c7bb724b8c43181c2bf6a0f5c082bc1eda14f6` (unchanged).
- Freeze check after commit: `FREEZE_INTACT=True`; `results/m1_stage3/` contains only the four frozen files; no `execution/` dir exists.
- ALS repo (`Artificial Learning System/artificial_cns`, @ `f901870`) and Icarus repo (`fly-cognition`, @ `8a757c7`) untouched — clean working trees.
- No substrate was initialized, no acquisition/retrieval/learning run or pilot was performed, no authorization record was created, `execution_authorized` remains `false`, no historical n=8 results were promoted, and no M1 capability claim is made. Working tree clean after commits.

## 5. Remaining defects / limitations

- Advisory locks do not stop a foreign process that bypasses the module (documented in `stage3_lock.py`); mitigations are atomic writes + ledger conflict rejection, not prevention.
- Windows byte-range locks protect one host only; NFS/network shares are out of scope.
- The 2 symlink tests are host-dependent (skipped here); D2 symlink-into-frozen-dir rejection is covered by unit logic but not exercised on this host.
- Authorization provenance (that a human actually approved) is unverifiable by the runner by construction — governance, not code.
- One resume attempt per unit then EXCLUDED remains the frozen policy; a third attempt is not attempted.
